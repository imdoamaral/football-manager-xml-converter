"""
fm21_save_reader.py
Read person data (FM21 base + mod) from an FM 2021 save game (.fm).

Usage:
    python -m fmretro.fm21_save_reader <save.fm> <country>
        reads the persons of output/<profile>/src/<country>.xml from the save,
        writes output/<profile>/src/<country>_save_persons.json and prints a validation
        against the values the XML (MASTER patch) sets for mod-created persons.

Requires: pip install zstandard
Format notes and evidence: docs/formats/fm21_save.md.

Key facts:
- The save is a container of zstd chunks; game_db.dat (~134 MB) is the live database.
- A person record ENDS with [u32 sequential index][u64 db_unique_id]; the bytes after
  that trailer belong to the next person.
- References inside records (nation, city, team) are table INDEXES; each entity table
  starts its records with [u32 index][u32 id][u32 id].
- CA-weighted attributes are stored as 5 x editor + d (one shift d per person, set by the
  game so the attributes fit the fixed CA); values are reported as stored (1-100) and /5.
"""

import json
import os
from fmretro import db_profile as DB
import re
import struct
import sys
import datetime
from collections import Counter, defaultdict

MULT = 2 ** 32 + 1

try:
    import zstandard
except ImportError:
    sys.exit("zstandard missing: pip install zstandard")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NONE32 = 0xFFFFFFFF

# ── Player record (type 2), offsets from the record start ─────────
POSITIONS = {  # 1-20
    "Pdls": 28, "Pdce": 29, "Pdrs": 30, "Pdmc": 31, "Pmls": 32, "Pmce": 33, "Pmrs": 34,
    "Paml": 35, "Pamc": 36, "Pamr": 37, "Pace": 38, "Pwbl": 39, "Pwbr": 40,
}
SHIFTED = {  # CA-weighted, stored 5 x editor + d
    "PDcr": 41, "PDdr": 42, "PDfn": 43, "PDhd": 44, "PDls": 45, "PDmr": 46, "PDmv": 47,
    "PDps": 48, "PDpn": 49, "PDtk": 50, "PDvs": 51, "PDan": 58, "PDdc": 59, "PDpt": 61,
    "PDft": 63, "PDtc": 64, "PDcs": 68, "PDtm": 69, "PDwr": 70, "PDlt": 71, "PDac": 75,
    "PDfk": 76, "PDst": 77, "PDsm": 78, "PDpc": 79, "PDjm": 80, "PDbl": 83, "PDal": 87,
    "PDcp": 93, "PDcc": 94,
    # goalkeeping
    "PDhn": 52, "PDae": 53, "PDca": 54, "PDcm": 55, "PDkc": 56, "PDth": 57, "PDoo": 60, "PDrf": 62,
}
NON_CA = {  # stored 5 x editor (or 1-100 directly for some FM21-base persons)
    "PDlf": 65, "PDri": 66, "PDfl": 67, "PDld": 81, "PDdt": 82, "PDbr": 84, "PDcy": 85,
    "PDag": 86, "PDim": 88, "PDij": 89, "PDvt": 90, "PDnf": 91, "PDde": 92,
    "PDec": 72, "PDro": 73, "PDtp": 74,  # goalkeeper tendencies
}
PERSONALITY = ["Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"]  # DOB + 13..20
# staff (record type 1), offsets from the record start
STAFF_RAW = {  # stored 1-20 as is
    "NDat": 19, "NDbs": 20, "NDdi": 22, "NDld": 23, "NDin": 25, "NDpt": 28, "NDpr": 29, "NDrs": 30,
    "NDwy": 31, "NDbp": 33, "NDmg": 34, "NDdp": 38, "NDfm": 39, "NDfx": 40, "NDht": 41, "NDsr": 42,
    "NDto": 43, "NDwd": 44,
}
STAFF_SHIFTED = {  # 5 x editor + d (staff CA balance; 63-80% exact on 300 staff - verify)
    "NDde": 32, "NDja": 47, "NDjp": 48, "NDmm": 49, "NDmo": 50, "NDtk": 52, "NDth": 57,
    "NDfi": 55, "NDda": 59,  # 3/3 each in the full MASTER
}
# x5 exact; goalkeeping order from MASTER staff whose three values differ (NDgd 2/2 at 61, NDgh at 60)
STAFF_X5 = {"NDph": 51, "NDgs": 46, "NDgh": 60, "NDgd": 61}


def to_date(day, year):
    return (datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)).isoformat()


def find_caps(r):
    """International data block: [u32 ?][u8 caps][u8 goals][u8 U21 apps][u8 U21 goals][date][date][u16][u32]
    [05 00 01]. Italy v5: 288/288 Piap, 148/148 Pigl, 48/48 Puia, 29/29 Puig exact where found (1,499 of 1,579
    players; the other 80 have no 05 00 01 marker). Totti: 24/5/8/4 as in the FM21 editor."""
    def isdate(k):
        d, y = struct.unpack_from("<HH", r, k)
        return 1 <= d <= 366 and 1900 <= y < 2100
    hits = [o for o in range(4, len(r) - 21)
            if r[o + 18:o + 21] == bytes([5, 0, 1]) and isdate(o + 4) and isdate(o + 8)]
    if len(hits) != 1:
        return None
    o = hits[0]
    return dict(Piap=r[o], Pigl=r[o + 1], Puia=r[o + 2], Puig=r[o + 3])


def find_contract(r):
    """Contract block: [end date][start date][u8 type][9 flag bytes][date +18][squad number +25]...[date +37]
    [u32 ? +41][u32 team index +45][u32 wage +49][01 0b 00 +53]."""
    def isdate(k):
        d, y = struct.unpack_from("<HH", r, k)
        return 1 <= d <= 366 and 1990 <= y <= 2050
    for k in range(0, len(r) - 56):
        if isdate(k) and isdate(k + 4) and r[k + 53:k + 56] == b"\x01\x0b\x00" and (isdate(k + 37) or r[k + 37:k + 41] == b"\x01\x00l\x07"):
            return dict(Pcex=to_date(*struct.unpack_from("<HH", r, k)),
                        Pcjd=to_date(*struct.unpack_from("<HH", r, k + 4)),
                        date_18=to_date(*struct.unpack_from("<HH", r, k + 18)) if isdate(k + 18) else None,
                        contract_type=r[k + 8], Psnu=r[k + 25],
                        team_index=struct.unpack_from("<I", r, k + 45)[0],
                        Pcwg=struct.unpack_from("<I", r, k + 49)[0])
    return None


def find_languages(r, limit):
    """Last [FF FF FF FF 00][u8 n][n x (u32 language index, u8 proficiency)] before the name ids."""
    found = None
    for q in range(0, limit - 6):
        if r[q:q + 5] == bytes([255, 255, 255, 255, 0]) and 1 <= r[q + 5] <= 8:
            out = []
            for j in range(r[q + 5]):
                p = q + 6 + 5 * j
                if p + 5 > limit:
                    break
                li, prof = struct.unpack_from("<I", r, p)[0], r[p + 4]
                if li >= 400 or prof > 20:
                    break
                out.append((li, prof))
            else:
                found = out
    return found


# relations list after the personality: (reference kind, subtype) -> patch property
RELATIONS = {
    (1, 3): "Pfvc", (1, 4): "Pdsc", (1, 72): "Phgc",   # clubs: favourite, disliked, heritage/home-grown
    (2, 70): "Phgn", (2, 9): "PNRs", (2, 14): "nation_sub14",  # nations
    (3, 1): "Pfvp", (3, 2): "Pdsp",                    # persons: favourite, disliked
}
# preferred moves: u64 bitfield right before the first-name id (bit -> patch property)
PREFERRED_MOVES = [
    "PMrl", "PMrr", "PMrc", "PMoa", "PMmc", "PMgf", "PMss", "PMkb", "PMsl", "PMsp", "PMps", "PMcb",
    "PMrk", "PMot", "PMoo", "PMmt", "PMWu", "PMao", "PMbg", "PMcd", "PM12", "PMlk", "PMdi", "PMok",
    "PMlp", "PMnt", "PMst", "PMpo", "PMMR", "PMML", "PMdb", "PMaa", "PMpw", "PMsb", "PMaw", "PMtt",
    "PMlr", "PMdt", "PMnd", "PMci", "PMhl", "PMGc", "PMft", "PMrp", "PMb2", "PMfp", "PMBM", "PMof",
    None, None, None, "PMro",  # bits 48-50: rare codes (PMcl, PMcr, PMsq, PMlf, PMbp?) not seen yet
]


# ── Container ─────────────────────────────────────────────────────
def read_container(path):
    """Return {inner path: (offset, stored, original)} and the raw bytes."""
    d = open(path, "rb").read()
    if d[2:6] != b"fmf.":
        sys.exit("not an FM save container (expected 'fmf.')")
    trailer = d.rfind(b"\x02\x01fmf.")
    z = d.find(b"\x28\xb5\x2f\xfd", trailer)
    toc = zstandard.ZstdDecompressor().decompressobj().decompress(d[z:])
    files = {}

    def rs(i):
        n = struct.unpack_from("<I", toc, i)[0]
        return toc[i + 4:i + 4 + n].decode("latin1"), i + 4 + n

    def pdir(i, prefix):
        n = struct.unpack_from("<I", toc, i)[0]; i += 4
        for _ in range(n):
            name, i = rs(i); ext, i = rs(i)
            off, stored, orig = struct.unpack_from("<QQQ", toc, i); i += 40
            files[prefix + name + ext] = (off, stored, orig)
        m = struct.unpack_from("<I", toc, i)[0]; i += 4
        for _ in range(m):
            name, i = rs(i); i = pdir(i, prefix + name + "/")
        return i

    _, i = rs(0)
    pdir(i, "")
    return files, d


ZSTD_MAGIC = bytes([0x28, 0xB5, 0x2F, 0xFD])


def extract(d, entry, base=None):
    off, stored, orig = entry
    if base is None:   # data start: 0x1A in FM21 saves, 0x16 in FM24 saves (shorter header)
        base = next(b for b in (0x1A, 0x16, *range(64)) if d[b + off + 4:b + off + 8] == ZSTD_MAGIC)
    p, end, out = base + off, base + off + stored, bytearray()
    while p < end:
        n = struct.unpack_from("<I", d, p)[0]
        out += zstandard.ZstdDecompressor().decompressobj().decompress(d[p + 4:p + 4 + n])
        p += 4 + n
    if len(out) != orig:
        sys.exit("size mismatch while extracting")
    return bytes(out)


def load_game_db(save_path):
    cache = DB.src("save_cache",
                         os.path.basename(save_path) + ".game_db.dat")
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(save_path):
        return open(cache, "rb").read()
    files, d = read_container(save_path)
    b = extract(d, files["game_db.dat"])
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    open(cache, "wb").write(b)
    return b


# ── Tables ────────────────────────────────────────────────────────
NAME_START_RE = re.compile(  # [u32 id 0][u32 len][text][u32 id 1][u32 len][text]: a table head
    rb"\x00\x00\x00\x00[\x01-?]\x00\x00\x00[^\x00]{1,63}\x01\x00\x00\x00[\x01-?]\x00\x00\x00", re.S)


def read_name_table(b, k):
    """Name table entries are [u32 id][u32 len][utf-8 text]; ids ascending from 0."""
    d, last = {}, -1
    while k + 8 <= len(b):
        i, n = struct.unpack_from("<II", b, k)
        if i <= last or not 1 <= n <= 300 or k + 8 + n > len(b):
            break
        d[i] = b[k + 8:k + 8 + n].decode("utf-8", "replace")
        last, k = i, k + 8 + n
    return d


def find_name_tables(b):
    """First names, surnames, common names: the three largest tables, in file order."""
    tables = []
    for m in NAME_START_RE.finditer(b):
        n = struct.unpack_from("<I", b, m.start() + 4)[0]
        if b[m.start() + 8 + n:m.start() + 12 + n] != b"\x01\x00\x00\x00":
            continue
        t = read_name_table(b, m.start())
        if len(t) > 20000:
            tables.append((m.start(), t))
    tables = sorted(sorted(tables, key=lambda x: -len(x[1]))[:3])
    if len(tables) < 3:
        sys.exit("name tables not found")
    return [t for _, t in tables]


def find_language_table(b):
    """Start of the language table: the first [0][1][1][00][u32 len][name] record followed by >= 100 named
    records with consecutive indexes. The first [7][8][8] in the save (used before 2026-12-04) belongs to
    another table ~47 KB earlier with the same record start (ids 1-32 equal, then different)."""
    pat = struct.pack("<III", 0, 1, 1) + b"\x00"
    k = b.find(pat)
    while k >= 0:
        t = walk_language_table(b, k)
        if len(t) >= 100 and _named(b, k):
            return k
        k = b.find(pat, k + 1)
    return -1


def _named(b, k):
    """[idx][id][id][00][u32 len][utf-8 name] at k?"""
    if k < 0 or b[k + 12] != 0:
        return False
    n = struct.unpack_from("<I", b, k + 13)[0]
    if not 2 <= n <= 40:
        return False
    try:
        return b[k + 17:k + 17 + n].decode("utf-8").isprintable()
    except UnicodeDecodeError:
        return False


def walk_language_table(b, anchor, maxgap=200):
    """Language table: records [u32 index][u32 id][u32 id][00][u32 len][name][~13 bytes], ids alphabetical
    like the FM database (1 Albanian, 2 Arabic … 15 Italian, 53 Slovenian, 62 Bosnian, 116 Montenegrin).
    walk_index_table (3 MB search window, index skips) drifted here from index 32 on and ran into another
    table past 113 (Javorcic: Slovenian/Bosnian/Montenegrin came out as 54 Somali / 64 Zulu / 2000066298).
    Strict walk: the next index must follow within `maxgap` bytes."""
    table = {}
    for fwd in (False, True):
        pos, i = anchor, struct.unpack_from("<I", b, anchor)[0]
        last = struct.unpack_from("<I", b, anchor + 4)[0]
        table[i] = last
        while True:
            j = i + (1 if fwd else -1)
            if j < 0:
                break
            pat = struct.pack("<I", j)
            lo, hi = (pos + 1, pos + maxgap) if fwd else (max(0, pos - maxgap), pos)
            hit = None
            k = b.find(pat, lo, hi) if fwd else b.rfind(pat, lo, hi)
            while k >= 0:
                x, y = struct.unpack_from("<II", b, k + 4)
                if x == y and (x > last if fwd else 0 < x < last) and _named(b, k):
                    hit = (k, x)
                    break
                k = b.find(pat, k + 1, hi) if fwd else b.rfind(pat, lo, k)
            if not hit:
                break
            pos, last = hit
            table[j], i = last, j
    return table


def walk_index_table(b, anchor, maxgap=3_000_000):
    """Entity table records start [u32 index][u32 id][u32 id], ids ascending."""
    idx0, id0, _ = struct.unpack_from("<III", b, anchor)

    def step(idx, pos, fwd, last):
        pat, k = struct.pack("<I", idx), pos
        while True:
            k = b.find(pat, k + 1, pos + maxgap) if fwd else b.rfind(pat, max(0, pos - maxgap), k)
            if k < 0:
                return None
            x, y = struct.unpack_from("<II", b, k + 4)
            if x == y and x and (x > last if fwd else x < last):
                return k, x

    table = {idx0: id0}
    for fwd in (False, True):
        p, i, last = anchor, idx0, id0
        while i > 0 or fwd:
            r = None
            for skip in range(1, 4):  # a few records have another layout: skip up to 2 indexes
                j = i + (skip if fwd else -skip)
                if j < 0:
                    break
                r = step(j, p, fwd, last)
                if r:
                    break
            if not r:
                break
            p, last = r
            i = j
            table[i] = last
    return table


def chain_index_table(b, anchor, span=1_500_000, max_index=5000):
    """Fallback for tables whose records are far apart or irregular (nations): longest chain of
    [index][id][id] candidates with position, index and id all increasing around the anchor."""
    lo, hi = max(0, anchor - span), min(len(b) - 12, anchor + span)
    cand = []
    for k in range(lo, hi):
        i = struct.unpack_from("<I", b, k)[0]
        if i < max_index:
            x, y = struct.unpack_from("<II", b, k + 4)
            if x == y and 0 < x < 100_000_000:
                cand.append((k, i, x))
    best, prev = [1] * len(cand), [-1] * len(cand)
    for a in range(len(cand)):
        for c in range(max(0, a - 400), a):
            if cand[c][1] < cand[a][1] and cand[c][2] < cand[a][2] and best[c] + 1 > best[a]:
                best[a], prev[a] = best[c] + 1, c
    a = max(range(len(cand)), key=best.__getitem__) if cand else -1
    table = {}
    while a >= 0:
        table[cand[a][1]] = cand[a][2]
        a = prev[a]
    return table


def table_from_pairs(b, pairs):
    """pairs: [(index, id)] seen in person records + XML. Anchor on the most common pair."""
    for (ix, eid), _ in Counter(pairs).most_common(20):
        k = b.find(struct.pack("<III", ix, eid, eid))
        if k >= 0:
            t = walk_index_table(b, k)
            if sum(1 for i, e in set(pairs) if t.get(i) == e) < 0.9 * len(set(pairs)):
                t = chain_index_table(b, k)
            if sum(1 for i, e in set(pairs) if t.get(i) == e) >= 0.9 * len(set(pairs)):
                return t
    return {}


# ── Person records ────────────────────────────────────────────────
def uid_shape(lo, hi):
    return hi == lo or lo >= 2_000_000_000


def walk_person_records(b, anchor_uid):
    """Return {uid: (start, end)} for every person record, walking the trailers."""
    def step(idx, pos, fwd):
        pat, k = struct.pack("<I", idx), pos
        while True:
            k = b.find(pat, k + 1, pos + 30000) if fwd else b.rfind(pat, max(0, pos - 30000), k)
            if k < 0:
                return None
            if uid_shape(*struct.unpack_from("<II", b, k + 4)):
                return k

    p = b.find(struct.pack("<Q", anchor_uid))
    while p >= 0:  # the anchor must be a trailer: the next index follows within one record
        idx = struct.unpack_from("<I", b, p - 4)[0]
        if step(idx + 1, p - 4, True) is not None and step(idx - 1, p - 4, False) is not None:
            break
        p = b.find(struct.pack("<Q", anchor_uid), p + 1)
    if p < 0:
        sys.exit("anchor person not found")
    trailers = {idx: p - 4}

    for fwd in (False, True):
        i, pos = idx, p - 4
        while fwd or i > 0:
            k = step(i + (1 if fwd else -1), pos, fwd)
            if k is None:
                break
            i += 1 if fwd else -1
            trailers[i] = pos = k
    out = {}
    for i in sorted(trailers):
        if i - 1 in trailers:
            start, end = trailers[i - 1] + 12, trailers[i]
            out[struct.unpack_from("<Q", b, end + 4)[0]] = (start, end)
    return out


def locate_identity(r, F, SU, C):
    """Position of the DOB, validated by the name ids and full-name length before it."""
    for p in range(len(r) - 21, 16, -1):
        day, year = struct.unpack_from("<HH", r, p)
        if not (1 <= day <= 366 and 1850 <= year <= 2015):
            continue
        for L in range(0, 160):
            if p - L - 16 < 0:
                break
            if struct.unpack_from("<I", r, p - L - 4)[0] != L:
                continue
            f, s, c = struct.unpack_from("<III", r, p - L - 16)
            if (f in F or f == NONE32) and s in SU and (c in C or c == NONE32) and (f != NONE32 or c != NONE32):
                return p, f, s, c, r[p - L:p].decode("utf-8", "replace")
    return None


def decode(r, names, tables):
    F, SU, C = names
    out = {"rtype": r[0]}
    ident = locate_identity(r, F, SU, C)
    if ident:
        p, f, s, c, full = ident
        day, year = struct.unpack_from("<HH", r, p)
        out.update(
            Pfna=F.get(f), Psna=SU[s], Pcna=C.get(c), Pfln=full or None,
            Pdob=(datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)).isoformat(),
            Peth=r[p + 5], Phcl=r[p + 6], Pskt=r[p + 8],
            Pnti_index=struct.unpack_from("<I", r, p + 9)[0],
            Pcbi_index=struct.unpack_from("<I", r, p + 21)[0],
            personality=dict(zip(PERSONALITY, r[p + 13:p + 21])),
        )
        out["Pnti"] = tables["nation"].get(out["Pnti_index"])
        out["Pcbi"] = tables["city"].get(out["Pcbi_index"])
        out["Phln"] = r[p + 7]
        rel = []
        for j in range(r[p + 26]):
            q = p + 27 + 12 * j
            if q + 12 > len(r):
                break
            ref, kind, sub = struct.unpack_from("<I", r, q)[0], r[q + 6], r[q + 7]
            target = {1: tables["club"].get(ref), 2: tables["nation"].get(ref),
                      3: tables["person"].get(ref)}.get(kind, ref)
            rel.append({"list": RELATIONS.get((kind, sub), f"kind{kind}_sub{sub}"), "target": target,
                        "level": r[q + 8], "extra": r[q + 9], "raw": r[q:q + 12].hex()})
        out["relations"] = rel
        names_at = p - len(full.encode("utf-8")) - 16
        langs = find_languages(r, names_at)
        if langs:
            out["languages"] = [{"lang": tables["language"].get(i, i + 1), "proficiency": pr} for i, pr in langs]
        if r[0] in (2, 3) and names_at >= 8:
            word = int.from_bytes(r[names_at - 8:names_at], "little")
            out["preferred_moves"] = [PREFERRED_MOVES[k] if k < len(PREFERRED_MOVES) and PREFERRED_MOVES[k]
                                      else f"bit{k}" for k in range(64) if word >> k & 1]
    if r[0] in (2, 3) and len(r) > 125:   # 3 = player with a staff job too (Modica, Bonetti): same layout
        out.update(
            PHRP=struct.unpack_from("<H", r, 1)[0] / 50, PCRP=struct.unpack_from("<H", r, 3)[0] / 50,
            PWRP=struct.unpack_from("<H", r, 5)[0] / 50,
            PCAB=struct.unpack_from("<h", r, 7)[0], PPAB=struct.unpack_from("<h", r, 9)[0],
            Pwes=r[119], Phes=r[121], Pgoa=r[26], PkCA=r[116], PkPA=r[117], PnrI=r[114],
            positions={k: r[o] for k, o in POSITIONS.items()},
            attributes_ca_shifted_1_100={k: r[o] for k, o in SHIFTED.items()},
            attributes_non_ca_1_100={k: r[o] for k, o in NON_CA.items()},
        )
        contract = find_contract(r)
        if contract:
            contract["Ttea"] = tables["team"].get(contract["team_index"])
            out["contract"] = contract
        caps = find_caps(r)
        if caps:
            out["international"] = caps
    elif r[0] == 1 and len(r) > 12 and r[1] != 255:
        # r[1] = number of 3-byte entries ([02][u16]) before the reputations: every staff offset moves by
        # 3 x r[1] (Ancelotti 1, Sarri 4; ~515 staff in the save). Checked on the patch values of those staff:
        # Ncra / Npta / raw attributes 22/22 right with the shift, 0/22 without (before 2026-12-05 they were
        # read unshifted: Ancelotti CA 34, GK coaching 18, physio 19)
        sh = 3 * r[1]
        r = r[:3] + r[3 + sh:]
        out.update(
            Nhmr=struct.unpack_from("<H", r, 3)[0] / 50, Ncrr=struct.unpack_from("<H", r, 5)[0] / 50,
            Nwrr=struct.unpack_from("<H", r, 7)[0] / 50, Ncra=r[9], Npta=r[11],
        )
        if len(r) > 62:
            out["staff_raw_1_20"] = {k: r[o] for k, o in STAFF_RAW.items()}
            out["staff_ca_shifted_1_100"] = {k: r[o] for k, o in STAFF_SHIFTED.items()}
            out["staff_non_ca_1_100"] = {k: r[o] for k, o in STAFF_X5.items()}
    return out


# ── XML (patch) values, for table anchors and validation ──────────
def read_patch_persons(xml_path):
    rec_re = re.compile(r"\t\t<record>\n(.*?)\n\t\t</record>", re.S)
    vals, created = defaultdict(dict), set()
    txt = open(xml_path, encoding="utf-8").read()
    for r in rec_re.findall(txt):
        m = re.search(r'<unsigned id="property" value="(\d+)"/>', r)
        if not m:
            continue
        fc = int(m.group(1)).to_bytes(4, "big").decode("latin1")
        if fc == "ADDR":
            u = re.search(r'<record id="new_value">.*?db_unique_id" value="(\d+)"', r, re.S)
            if u and 'value="1"' in r:
                created.add(int(u.group(1)))
            continue
        if '<integer id="database_table_type" value="1"/>' not in r:
            continue
        uid = int(re.search(r'<large id="db_unique_id" value="(\d+)"/>', r).group(1))
        vals[uid].setdefault("_seen", True)
        nv = re.search(r'<(?:integer|string) id="new_value" value="([^"]*)"', r)
        if nv:
            vals[uid][fc] = nv.group(1)
        d = re.search(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"', r)
        if d:
            vals[uid][fc] = datetime.date(int(d[3]), int(d[2]), int(d[1])).isoformat()
        # FM23 file form: <unsigned id="id"/> line first, <large> uid refs for created entities
        inner = re.search(r'<record id="new_value">\s*(?:<unsigned id="id" value="\d+"/>\s*)?'
                          r'<(?:integer|large) id="(Nnat|city|Ttea)" value="(\d+)"', r)
        club = re.search(r'<record id="value">\s*<integer id="Cclu" value="(\d+)"', r)
        if club and fc in ("Pfvc", "Pdsc"):
            vals[uid].setdefault("_clubs_" + fc, []).append(int(club.group(1)))
        if inner:
            v = int(inner.group(2))
            vals[uid][fc] = v // MULT if v > 2 ** 32 and v % MULT == 0 else v
    return vals, created


MOD_AGE_SHIFT = 19  # the mod's DOBs are real DOB + 19 years; history years are real


def read_history(save_path):
    """Blocks of pl_hist_dt.cmt (36-byte rows), in pl_hist_ls.dat order."""
    files, d = read_container(save_path)
    ls, dt = extract(d, files["pl_hist_ls.dat"]), extract(d, files["pl_hist_dt.cmt"])
    starts, k = [], 16
    for _ in range(struct.unpack_from("<I", ls, 12)[0]):
        n = struct.unpack_from("<I", ls, k)[0]
        starts.append(struct.unpack_from("<I", ls, k + 4)[0])
        k += 4 + 4 * n
    blocks = []
    for i, a in enumerate(starts):
        e = starts[i + 1] if i + 1 < len(starts) else len(dt) - 8
        rows = []
        for p in range(a + 8, e + 8 - 35, 36):
            rows.append({"year": struct.unpack_from("<H", dt, p)[0], "flag": dt[p + 4], "apps": dt[p + 5],
                         "goals": dt[p + 6], "cash": struct.unpack_from("<i", dt, p + 7)[0],
                         "Ttea": struct.unpack_from("<I", dt, p + 11)[0],
                         "competition": struct.unpack_from("<i", dt, p + 19)[0],
                         # +27 = order within the year (yror: 0 alone, 1, 2... when the year has several
                         # rows - FM21 editor, Kolousek/Samuel); +28/+32 join/leaving date (day of year,
                         # real year; (1, 1900) = none), not written yet (FM24 column id unknown)
                         "order": dt[p + 27],
                         "join": to_date(*struct.unpack_from("<HH", dt, p + 28)),
                         "leave": to_date(*struct.unpack_from("<HH", dt, p + 32))})
        blocks.append(rows)
    return blocks


def claim_orphan_blocks(b, records, blocks, hist, uids, names, tables):
    """Second pass: blocks no flagged person got → players among `uids` without a block, when the block's
    first season fits the real age, the match is unique both ways, and either its last season is at the
    contract team or (no contract) the block's direct neighbours belong to the persons just before / after
    him in index order (Antonino Piazza: re-keyed by the game, record not flagged, his block 221 unowned)."""
    owned = {j for j, _ in hist.values()}
    block_idx = {j: struct.unpack_from("<I", b, records[u][1])[0] for u, (j, _) in hist.items() if u in records}
    free = [j for j in range(len(blocks)) if j not in owned and blocks[j]]
    cand, pos = {}, {}
    for u in uids:
        if u in hist or u not in records:
            continue
        r = b[records[u][0]:records[u][1]]
        if r[0] not in (2, 3):
            continue
        o = decode(r, names, tables)
        team = (o.get("contract") or {}).get("Ttea")
        if not o.get("Pdob"):
            continue
        dob = int(o["Pdob"][:4]) - MOD_AGE_SHIFT
        idx = struct.unpack_from("<I", b, records[u][1])[0]
        for j in free:
            rows = blocks[j]
            years = [x["year"] for x in rows if x["year"] > 1900]
            y1 = max(x["year"] for x in rows)
            if not years or min(years) < dob + 10:
                continue
            # position: the block sits between the blocks of the persons just before / after him in index
            # order (Piazza, no contract) - stronger than the team test, which any squad-mate passes
            if j - 1 in block_idx and j + 1 in block_idx and block_idx[j - 1] < idx < block_idx[j + 1]:
                pos.setdefault(u, []).append(j)
            elif team and team in {x["Ttea"] for x in rows if x["year"] == y1}:
                cand.setdefault(u, []).append(j)
    out = {}
    for cands, ev in ((pos, "position (orphan block)"), (cand, "team (orphan block)")):
        taken = {j for j, _ in out.values()}
        cands = {u: [j for j in js if j not in taken] for u, js in cands.items() if u not in out}
        by_block = {}
        for u, js in cands.items():
            for j in js:
                by_block.setdefault(j, []).append(u)
        for u, js in cands.items():
            if len(js) == 1 and len(by_block[js[0]]) == 1:
                out[u] = (js[0], ev)
    return out


def align_history(b, records, blocks, names, tables):
    """Blocks follow person-index order, one per person whose record flags 'has history' (bit 3 of the
    second-to-last byte) - but flagged persons with an empty history get no block. Align by dynamic
    programming: a block fits a person when its last season is at the contract team, its teams overlap the
    person's heritage/favourite clubs, and its first season fits the (real) age. Returns {uid: (block, evidence)}."""
    order = sorted(records, key=lambda u: struct.unpack_from("<I", b, records[u][1])[0])
    flagged = [u for u in order if b[records[u][1] - 2] >> 3 & 1]
    info = []
    for u in flagged:
        o = decode(b[records[u][0]:records[u][1]], names, tables)
        clubs = {x["target"] for x in o.get("relations", []) if x["list"] in ("Phgc", "Pfvc")}
        team = (o.get("contract") or {}).get("Ttea")
        info.append((int(o["Pdob"][:4]) - MOD_AGE_SHIFT if o.get("Pdob") else None, team, clubs | {team}))

    def score(i, j):
        dob, team, clubs = info[i]
        rows = blocks[j]
        if not rows:
            return 0.0
        y1 = max(x["year"] for x in rows)
        s = 0.0
        years = [x["year"] for x in rows if x["year"] > 1900]  # 1900 = no year (Music's first row)
        if dob and years:
            # youth rows start as early as 12 (Zambrotta, Bari 1989, born 1977)
            s += -6.0 if min(years) < dob + 10 else 0.5
        if team and team in {x["Ttea"] for x in rows if x["year"] == y1}:
            s += 3.0
        if {x["Ttea"] for x in rows} & clubs:
            s += 2.0
        return s

    # Banded alignment (2026-12-04): a flagged person may own no block (empty history) AND a block may
    # belong to no flagged person (the flag misses some owners: Samuel's block sits 3 blocks after his
    # position, the old one-sided version gave him another player's career). Person skip: free; block
    # skip: BLOCK_SKIP; match: score(). Offset k = person index - block index, kept within a band.
    n_p, n_b = len(flagged), len(blocks)
    lo, hi = -BAND, n_p - n_b + BAND
    width = hi - lo + 1
    neg = float("-inf")
    prev = [neg] * width
    for k in range(lo, 1):                       # i = 0: the first -k blocks unowned
        if -k <= n_b:
            prev[k - lo] = k * BLOCK_SKIP
    back = []
    for i in range(1, n_p + 1):
        cur, bk = [neg] * width, bytearray(width)
        for x in range(width):
            j = i - (x + lo)
            if j < 0 or j > n_b:
                continue
            if x > 0 and prev[x - 1] > cur[x]:   # person i: no block (from (i-1, j), offset k-1)
                cur[x], bk[x] = prev[x - 1], 1
            if j and prev[x] > neg:              # person i owns block j
                v = prev[x] + score(i - 1, j - 1)
                if v > cur[x]:
                    cur[x], bk[x] = v, 2
        for x in range(width - 2, -1, -1):       # block j unowned (from (i, j-1), offset k+1)
            j = i - (x + lo)
            if 0 < j <= n_b and cur[x + 1] - BLOCK_SKIP > cur[x]:
                cur[x], bk[x] = cur[x + 1] - BLOCK_SKIP, 3
        back.append(bk)
        prev = cur
    out, i, x = {}, n_p, (n_p - n_b) - lo
    while i > 0:
        step = back[i - 1][x]
        if step == 2:
            j = i - (x + lo) - 1
            sc = score(i - 1, j)
            out[flagged[i - 1]] = (j, "team" if sc >= 2.5 else "order only")
            i -= 1
        elif step == 1:
            x -= 1
            i -= 1
        elif step == 3:
            x += 1
        else:
            break
    return out


BAND = 300
BLOCK_SKIP = 1.0


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save_path, country = sys.argv[1], sys.argv[2].lower()
    extra_file = sys.argv[sys.argv.index("--uids-file") + 1] if "--uids-file" in sys.argv else None
    xml_path = DB.src(f"{country}.xml")
    print("reading", xml_path)
    vals, created = read_patch_persons(xml_path)
    print("persons in XML:", len(vals), "| mod-created:", len(created))

    b = load_game_db(save_path)
    names = find_name_tables(b)
    print("name tables:", [len(t) for t in names])
    anchor = next(u for u in sorted(created) if u in vals)
    records = walk_person_records(b, anchor)
    print("person records in save:", len(records))
    # persons the game re-keyed at start (Antonino Piazza 2418 → 72057594021151754, high word 0xFFFFFF;
    # Fabio Rossitto 14437 → 17179869183, low word 0xFFFFFFFF): matched back to the patch uid by the
    # patch's birth date
    rekeyed = {}
    for u, (s, e) in records.items():
        if u >> 32 == 0xFFFFFF or (u & 0xFFFFFFFF) == 0xFFFFFFFF:
            ident = locate_identity(b[s:e], *names)
            if ident:
                rekeyed.setdefault(to_date(*struct.unpack_from("<HH", b, s + ident[0])), []).append(u)
    for u in vals:
        dob = str(vals[u].get("Pdob") or "")[:10]
        if u not in records and len(rekeyed.get(dob, [])) == 1:
            records[u] = records.pop(rekeyed[dob][0])
            print(f"  re-keyed person matched by birth date: {u} ({dob})")

    # entity tables, anchored on (index in record, id in XML) pairs of created persons
    nat_pairs, city_pairs = [], []
    for u in created:
        if u not in records or u not in vals:
            continue
        s, e = records[u]
        ident = locate_identity(b[s:e], *names)
        if not ident:
            continue
        p, r = ident[0], b[s:e]
        if isinstance(vals[u].get("Pnti"), int):
            nat_pairs.append((struct.unpack_from("<I", r, p + 9)[0], vals[u]["Pnti"]))
        if isinstance(vals[u].get("Pcbi"), int):
            city_pairs.append((struct.unpack_from("<I", r, p + 21)[0], vals[u]["Pcbi"]))
    club_pairs = []  # persons with exactly one favourite club in both the patch and the save
    for u in created:
        if u in records and len(vals.get(u, {}).get("_clubs_Pfvc", [])) == 1:
            r = b[records[u][0]:records[u][1]]
            ident = locate_identity(r, *names)
            if not ident:
                continue
            p = ident[0]
            refs = [struct.unpack_from("<I", r, p + 27 + 12 * j)[0] for j in range(r[p + 26])
                    if p + 39 + 12 * j <= len(r) and r[p + 33 + 12 * j] == 1 and r[p + 34 + 12 * j] == 3]
            if len(refs) == 1:
                club_pairs.append((refs[0], vals[u]["_clubs_Pfvc"][0]))
    team_pairs = []
    for u in created:
        if u in records and isinstance(vals.get(u, {}).get("Pcti"), int):
            c = find_contract(b[records[u][0]:records[u][1]])
            if c:
                team_pairs.append((c["team_index"], vals[u]["Pcti"]))
    lang_anchor = find_language_table(b)
    tables = {"language": walk_language_table(b, lang_anchor) if lang_anchor >= 0 else {},
              "nation": table_from_pairs(b, nat_pairs), "city": table_from_pairs(b, city_pairs),
              "team": table_from_pairs(b, team_pairs),
              "club": table_from_pairs(b, club_pairs),
              "person": {struct.unpack_from("<I", b, e)[0]: uid for uid, (s, e) in records.items()}}
    print("tables:", {k: len(v) for k, v in tables.items()})

    out, missing = {}, 0
    for u in vals:
        if u not in records:
            missing += 1
            continue
        s, e = records[u]
        out[str(u)] = decode(b[s:e], names, tables)

    print("aligning player history blocks...")
    blocks = read_history(save_path)
    hist = align_history(b, records, blocks, names, tables)
    print("history blocks:", len(blocks), "| assigned:", len(hist),
          "| with team evidence:", sum(1 for _, ev in hist.values() if ev == "team"))
    orphans = claim_orphan_blocks(b, records, blocks, hist, [u for u in vals if u not in created], names, tables)
    hist.update(orphans)
    print("orphan blocks claimed by unflagged patch players:", len(orphans))
    for u, o in out.items():
        if int(u) in hist:
            j, ev = hist[int(u)]
            o["history"] = {"evidence": ev, "rows": blocks[j]}
    path = DB.src(f"{country}_save_persons.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"written {path}: {len(out)} persons, {missing} not in the save")

    # record type in the save of every person a relation names (save relations + the patch's Pers cells):
    # 16 = deleted, 5 = stub without data, absent = not in the save. the 2001/02 converter drops relation rows
    # to those (Behrami's favourite persons included two deleted ones → empty "Progenitor" rows in FM24)
    refs = {x["target"] for o in out.values() for x in o.get("relations") or []
            if x["list"] in ("Pfvp", "Pdsp") and isinstance(x["target"], int)}
    xml = open(xml_path, encoding="utf-8").read()
    refs |= {int(v) * MULT if k == "integer" else int(v)
             for k, v in re.findall(r'<(integer|large) id="Pers" value="(\d+)"', xml)}
    status = {str(u): (b[records[u][0]] if u in records else None) for u in refs}
    spath = DB.src(f"{country}_save_ref_status.json")
    json.dump(status, open(spath, "w", encoding="utf-8"))
    print(f"written {spath}: {len(status)} referenced persons,",
          dict(Counter(status.values())))
    # full data of the referenced persons the patch does not touch (alive in the save): candidates for
    # re-creation when FM24 lacks them (Gian Piero Ventura 705184, Abeijón's disliked person)
    others = {}
    for u in refs:
        if str(u) not in out and status[str(u)] in (1, 2, 3):
            o = decode(b[records[u][0]:records[u][1]], names, tables)
            if u in hist:
                j, ev = hist[u]
                o["history"] = {"evidence": ev, "rows": blocks[j]}
            others[str(u)] = o
    opath = DB.src(f"{country}_save_refs.json")
    json.dump(others, open(opath, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"written {opath}: {len(others)} referenced persons outside the patch (alive)")
    if extra_file:   # decode any other persons (one uid per line): --uids-file <path>
        extra = {}
        for line in open(extra_file, encoding="utf-8"):
            u = int(line.split()[0]) if line.strip() else None
            if u in records:
                extra[str(u)] = dict(decode(b[records[u][0]:records[u][1]], names, tables),
                                     rtype=b[records[u][0]])
        epath = DB.src(f"{country}_save_extra.json")
        json.dump(extra, open(epath, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print(f"written {epath}: {len(extra)} persons from {extra_file}")
        # nationality of every decoded person, merged into the global file split_fm_xml.py reads
        npath = DB.src("save_nationality.json")
        nat = json.load(open(npath, encoding="utf-8")) if os.path.exists(npath) else {}
        nat.update({u: o["Pnti"] for u, o in extra.items() if isinstance(o.get("Pnti"), int)})
        json.dump(nat, open(npath, "w", encoding="utf-8"))
        print(f"written {npath}: {len(nat)} nationalities")

    # validation against the patch values of mod-created persons
    stat = Counter()
    for u in vals:  # every person the mod touches (caps are set on base persons too)
        o, v = out.get(str(u)), vals.get(u, {})
        if not o:
            continue
        checks = [("Psna", o.get("Psna")), ("Pfna", o.get("Pfna")), ("Pdob", o.get("Pdob")),
                  ("Pnti", o.get("Pnti")), ("Pcbi", o.get("Pcbi")),
                  ("PCAB", o.get("PCAB")), ("PPAB", o.get("PPAB")), ("Phes", o.get("Phes")),
                  ("PnrI", o.get("PnrI"))]
        checks += [(k, x) for k, x in o.get("personality", {}).items() if k != "Pcvy"]
        checks += list((o.get("international") or {}).items())
        for k, got in checks:
            if k in v:
                want = v[k]
                ok = str(want) == str(got) or (isinstance(got, int) and str(want).lstrip("0") == str(got))
                stat[k, ok] += 1
    print("validation (persons in the patch, save vs XML new values):")
    for k in sorted({k for k, _ in stat}):
        t, f = stat[k, True], stat[k, False]
        print(f"  {k}: {t}/{t + f}")


if __name__ == "__main__":
    main()
