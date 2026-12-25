"""FM 2008 database reader: the second overlay source, after FM13 (user 2026-12-24; it replaced the 2007/08 retro XML,
a database another author built on this one - 90 % of the attributes, 91 % of the staff attributes equal).

The game's own databases, read from the install (container as FM13's: "\\x02\\x01tad." + 3 bytes + one zlib stream): patch
8.0.2, completed by the release database for players the patch retired (Stam, Romário: no attributes left):

    python -m retro2003.fm08_db_reader <country> [--db "<FM 2008 db folder>"]
    → output/2003/src/<country>_fm08.json          {file key: FM 2008 values} of every matched person
      output/2003/fm24/<country>_fm08_matches.md   pairs to check and the players whose attributes come from here

Reads the BUILT file output/2003/fm24/<country>_fm24_final.xml (its players) and <country>_fm13.json (pairs already known, who
has an anchor). fm24_layer.fm08_fill takes the field groups FM13 lacks (positions, feet, hidden attributes, preferred
moves, personality, staff attributes / CA / PA, height / weight), retro2003/attributes.py the attributes.

Players' CA / PA are of 2007/08 (many in decline): for information only, never copied.

Layout: docs/formats/fm08_database.md. Attribute bytes found by comparing 6,383 players with the 2007/08 XML, which has the
same ids: 81-97 % of the values equal in one byte, at most 32 % (feet 58 %, positions 64 %) in any other.

Matching, one candidate each: the FM13 pair's id, else the file's own id (surname or birth date must agree), else
surname + birth date, else full or common name + birth date, else fm13_db_reader.loose_match (always reviewed). A pair found by
name needs both names to agree or a club in common until 2004 (fm13_db_reader.same_person).
Review list: mark a wrong row REJECTED in the last column and run the reader again (kept out, kept in the list).
"""
import collections
import datetime
import json
import os
import re
import struct
import sys
import zlib

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from retro2003 import attributes as A
from retro2003 import fm13_db_reader as X

DEFAULT_DB = r"C:\Program Files (x86)\Sports Interactive\Football Manager 2008\data\updates\update-802\db\802"
RELEASE_DB = r"C:\Program Files (x86)\Sports Interactive\Football Manager 2008\data\db\800"
MULT = 2 ** 32 + 1
# pairs the rules miss (2026-12-24): the retro database has four of these persons twice, under two spellings, and the
# rules give one FM 2008 person to nobody then; Castedo's day and Oliveira's day / month differ
CONFIRMED = {1915386557: 106993, 1490530224112573532: 9350, 3810701665134493203: 308379, 837276: 837276,
             2178743169219984711: 311418}   # Vaschuk, David Castedo, Ricardo Oliveira, Mohamed Sars / Sarr, Possado / Possato
NONE = 0xFFFFFFFF
RELATIONS = re.compile(rb"(?s)\x00\x19.\x00{5}\x01")
PERSONALITY = X.PERSONALITY                       # bytes 1-8 of the 9-byte record, FM13's order
POSITIONS = {1: "Pgoa", 13: "Pdls", 14: "Pdce", 15: "Pdrs", 16: "Pdmc", 17: "Pmls", 18: "Pmce", 19: "Pmrs", 20: "Paml",
             21: "Pamc", 22: "Pamr", 23: "Pace", 24: "Pwbl", 25: "Pwbr"}
FEET = {51: "PDlf", 52: "PDri"}
HIDDEN = {68: "PDdt", 71: "PDcy", 74: "PDim", 75: "PDij", 76: "PDvt"}
OUTFIELD = {
    26: "PDcr", 27: "PDdr", 28: "PDfn", 29: "PDhd", 30: "PDls", 31: "PDmr", 32: "PDmv", 33: "PDps", 34: "PDpn",
    35: "PDtk", 36: "PDvs", 44: "PDan", 45: "PDdc", 47: "PDpt", 49: "PDft", 50: "PDtc", 53: "PDfl", 54: "PDcs",
    55: "PDtm", 56: "PDwr", 57: "PDlt", 61: "PDac", 62: "PDfk", 63: "PDst", 64: "PDsm", 65: "PDpc", 66: "PDjm",
    67: "PDld", 69: "PDbl", 70: "PDbr", 72: "PDag", 73: "PDal", 77: "PDnf", 78: "PDde", 79: "PDcp", 80: "PDcc"}
KEEPING = {37: "PDhn", 38: "PDae", 39: "PDca", 40: "PDcm", 41: "PDkc", 42: "PDth", 46: "PDoo", 48: "PDrf", 58: "PDec",
           59: "PDro", 60: "PDtp"}
MAX_MOVES = 12                                    # more bits set: not a list of moves
FULL = 30                                         # of the 36 outfield attributes: a full record


def load(db, name):
    d = open(os.path.join(db, name), "rb").read()
    if d[2:6] != b"tad.":
        sys.exit(f"{name}: not a database file of this format")
    return zlib.decompress(d[9:])


def name_tables(sv):
    """First names, surnames, common names {position: name}. Entries [00][u32 n][n UTF-16 chars][00 00][extra]
    [u32 position][u32 id]; each table starts at position 0."""
    ents = []
    for m in X.NAME_RE.finditer(sv):
        e = m.end() + 2 * m.group(1)[0]
        if sv[e:e + 2] != b"\0\0":
            continue
        try:
            s = sv[m.end():e].decode("utf-16-le")
        except UnicodeDecodeError:
            continue
        if s and s.isprintable():
            ents.append((m.start(), s))
    tables, last = [], None
    for (a, s), (b, _) in zip(ents, ents[1:]):
        if not 0 <= b - a - 7 - 2 * len(s) - 8 <= 52:
            continue
        i = struct.unpack_from("<I", sv, b - 8)[0]
        if i == 0:
            tables.append({0: s})
            last = 0
        elif last is not None and last < i < last + 400:     # a name the pattern misses leaves a gap
            tables[-1][i] = s
            last = i
    tables = [t for t in tables if len(t) > 1000]
    if len(tables) != 3:
        sys.exit(f"name tables: {len(tables)} found, 3 expected")
    return tables


def table(pb, o, size):
    """([(person id, record)], end) of [u32 count] + count x [record][u32 position][u32 person id]."""
    n, o, out = struct.unpack_from("<I", pb, o)[0], o + 4, []
    for i in range(n):
        pos, pid = struct.unpack_from("<II", pb, o + size)
        if pos != i:
            sys.exit(f"table of {size}-byte records breaks at {i}")
        out.append((pid, pb[o:o + size]))
        o += size + 8
    return out, o


def club_ids(sv):
    """{club position: club id}: every club record ends with [u32 position][u32 id] and the next one starts with
    [00][u32 nation, FFFFFFFF = none]; walked both ways from Roma (780, 1100). 23,393 clubs."""
    def near(p, i, d):
        """Offsets of position i after (d = 1) or before (-1) the record end p, the nearest first."""
        pat, found = struct.pack("<I", i), []
        a, z = (p + 40, p + 12_000) if d > 0 else (max(0, p - 12_000), p - 40)
        o = sv.find(pat, a, z)
        while o >= 0:
            if 0 < struct.unpack_from("<I", sv, o + 4)[0] < 2 ** 31 and sv[o + 8] == 0 \
                    and (struct.unpack_from("<I", sv, o + 9)[0] < 400 or sv[o + 9:o + 13] == b"\xff" * 4):
                found.append(o)
            o = sv.find(pat, o + 1, z)
        return found[::d]
    start = sv.find(struct.pack("<II", 780, 1100))
    if start < 0:
        sys.exit("club table not found")
    at = {780: start}
    for d in (1, -1):
        i, p = 780, start
        while i + d >= 0:
            cand = near(p, i + d, d)
            if not cand:
                break
            p = next((o for o in cand if i + 2 * d < 0 or near(o, i + 2 * d, d)), cand[0])      # the next one follows it
            i += d
            at[i] = p
    ids = {i: struct.unpack_from("<I", sv, o + 4)[0] for i, o in at.items()}
    twice = {c for c, n in collections.Counter(ids.values()).items() if n > 1}                  # a misread record
    return {i: c for i, c in ids.items() if c not in twice}


def club_relations(pb, p, clubs):
    """Favourite / disliked clubs: the relation list after the birth date p: [00 19][squad number][00 x5][01][u8 n], then n x
    [table][kind][level][extra][u32 position], as FM13's without the last byte. Marques: Atletico Mineiro, 100."""
    m = RELATIONS.search(pb, p + 80, p + 200)
    out = []
    for e in range(pb[m.end()] if m else 0):
        t, kind, level, _, i = struct.unpack_from("<BBBBI", pb, m.end() + 1 + 8 * e)
        if t > 4 or level > 100:
            return []
        lst = X.RELATION_KIND.get((t, kind))
        if lst in ("Pfvc", "Pdsc") and i in clubs:
            out.append({"list": lst, "club": clubs[i], "leve": level})
    return out


def persons(db):
    """{person id: values}."""
    pb = load(db, "people_db.dat")
    clubs = club_ids(load(db, "server_db.dat")) if db == DEFAULT_DB else {}
    first, sur, common = name_tables(load(db, "server_db.dat"))
    limit = [max(t) + 400 for t in (first, sur, common)]
    m = re.search(rb"(?s)..[\x01-\x0f]\x00(?=.{9}\0\0\0\0.{4}.{9}\1\0\0\0.{4}.{9}\2\0\0\0.{4}.{9}\3\0\0\0)"
                  .replace(rb"\1", rb"\x01").replace(rb"\2", rb"\x02").replace(rb"\3", rb"\x03"), pb)
    if not m:
        sys.exit("personality table not found")
    start = m.start()                             # personality, player and staff tables follow each other
    pers, o = table(pb, start, 9)
    play, o = table(pb, o, 81)
    play = dict(play)
    staff = dict(table(pb, o, 41)[0])
    # player block: [u32 person position][02][i16 x5: reputation current, home, world, CA, PA] ... +40 weight, +42 height,
    # +95 u64 preferred moves (bits as the FM21 save; 584 of 595 persons with the retro XML's exact set have it there)
    block, moves = {}, {}
    for m in re.finditer(rb"\x10\x27\x00\x00\x10\x27", pb):
        k = m.start() - 28
        if k >= 0 and pb[k + 4] == 2:
            i = struct.unpack_from("<I", pb, k)[0]
            if i not in block:
                block[i] = struct.unpack_from("<hh", pb, k + 11) + struct.unpack_from("<HH", pb, k + 40)
                moves[i] = struct.unpack_from("<Q", pb, k + 95)[0]
    out = {}
    for m in re.finditer(rb"(?s)(?=\0\0.[\0\1](?:[\x6c-\xff]\x07|[\0-\xd7]\x07)[\0\1])", pb[:start]):
        p = m.start() + 2                          # the birth date
        day, year = struct.unpack_from("<HH", pb, p)
        if day > 366 or not 1900 <= year <= 2007:
            continue
        if year == 1900 and (day or pb[p - 4:p] != bytes(4)):      # unknown date: 1900, day 0
            continue
        for n in range(60):                        # [first][surname][common][u32 n][n chars + 00 00][00 00][date]
            q = p - 2 - 2 * n - (2 if n else 0)
            if q >= 16 and struct.unpack_from("<I", pb, q - 4)[0] == n:
                break
        else:
            continue
        ids = struct.unpack_from("<III", pb, q - 16)
        if any(i != NONE and i > x for i, x in zip(ids, limit)) or ids[1] == ids[2] == NONE:
            continue
        i = struct.unpack_from("<I", pb, p + 38)[0]
        if i >= len(pers) or not struct.unpack_from("<I", pb, p + 7)[0] < 400:
            continue
        pid, r = pers[i]
        # the record ends with [00][flag][u32 person position][u32 person id]: proof that it is this person's
        k, pat, pos = p, struct.pack("<I", pid), None
        while pos is None:
            k = pb.find(pat, k + 1, p + 20000)
            if k < 0:
                break
            x = struct.unpack_from("<I", pb, k - 4)[0]
            if x < len(pers) and pb[k - 6] == 0 and pb[k - 5] in (0, 0x40, 0x80, 0xC0):
                pos = x
        if pos is None or pid in out:
            continue
        v = {"Pfna": first.get(ids[0]), "Psna": sur.get(ids[1]), "Pcna": common.get(ids[2]),
             "dob": (datetime.date(year, 1, 1) + datetime.timedelta(days=day)).isoformat() if year > 1900 else None}
        rel = club_relations(pb, p, clubs) if clubs else []
        if rel:
            v["relations"] = rel
        if any(r[1:]):
            v["personality"] = dict(zip(PERSONALITY, r[1:9]))
        if pos in block:
            v["CA"], v["PA"], w, h = block[pos]
            if 140 <= h <= 220:
                v["Phes"] = h
            if 40 <= w <= 130:
                v["Pwes"] = w
            if moves[pos].bit_count() <= MAX_MOVES:
                v["moves"] = [m for j, m in enumerate(X.PREFERRED_MOVES[:64]) if m and moves[pos] >> j & 1]
        r = staff.get(pid)
        if r and any(r):
            v["staff"] = {f: r[j] for j, fs in X.STAFF.items() if j != 33 and 1 <= r[j] <= 20
                          for f in (fs if isinstance(fs, tuple) else (fs,))}
            # staff block [u32 person position][01][u16 x5: reputation current, home, world, CA, PA], as FM13's
            j = pb.rfind(struct.pack("<I", pos) + b"\x01", max(0, q - 716), q - 16)
            if j > 0:
                ca, pa = struct.unpack_from("<HH", pb, j + 11)
                if 0 < ca <= pa <= 200:
                    v["staff"].update(Ncra=ca, Npta=pa)
        r = play.get(pid)
        if r and any(r[26:]):
            v["positions"] = {f: r[j] for j, f in POSITIONS.items()}
            v["feet"] = {f: r[j] for j, f in FEET.items()}
            v["hidden"] = {f: r[j] for j, f in HIDDEN.items()}
            v["attributes"] = {f: r[j] for j, f in {**OUTFIELD, **KEEPING}.items() if 1 <= r[j] <= 20}
        out[pid] = v
    print(f"FM 2008 persons decoded: {len(out):,} of {len(pers):,}; with attributes "
          f"{sum(bool(v.get('attributes')) for v in out.values()):,}")
    return out


def both(db):
    """The patch's persons; what it lacks of a player it retired comes from the release database."""
    p, old = persons(db), persons(RELEASE_DB)
    n = 0
    for i, v in p.items():
        o = old.get(i) or {}
        if o.get("attributes") and not v.get("attributes"):
            v.update({k: x for k, x in o.items() if k not in v or k in ("positions", "feet", "hidden", "attributes")}, release=True)
            n += 1
    print(f"players the patch retired, taken from the release database: {n:,}")
    return p


def overlay(v):
    """The field groups of a person as fm24_layer.fm08_fill takes them: only what FM 2008 names (0 = no value; position 1 =
    none, written 0)."""
    g = {k: x for k, x in v.items() if k not in ("personality", "positions", "feet", "hidden", "staff", "moves", "Phes", "Pwes")}
    for k in ("personality", "feet", "hidden", "staff"):
        x = {f: y for f, y in (v.get(k) or {}).items() if 1 <= y <= (200 if f in ("Ncra", "Npta") else 20)}
        if x:
            g[k] = x
    pos = v.get("positions") or {}
    if any(y > 1 for y in pos.values()):
        g["positions"] = {f: y if y > 1 or f == "Pgoa" else 0 for f, y in pos.items()}
    if v.get("moves"):
        g["moves"] = v["moves"]
    g["body"] = {f: v[f] for f in ("Phes", "Pwes") if v.get(f)}
    return g


def careers(db):
    """{person id: [(year, club id)]}. pl_hist_dt.dat, from byte 9: 22-byte rows [u16 year][flag][apps][goals][i32 fee]
    [u32 club][u8][i32][u32 order]; pl_hist_index.dat: [u32 person][u32 slot]; pl_hist_id.dat: [u32 first][u32 last]
    row offset of a slot. Checked on Totti: Roma 1992-2006, his appearances and goals."""
    dt, slots, ix = (open(os.path.join(db, f"pl_hist_{x}.dat"), "rb").read() for x in ("dt", "id", "index"))
    out = {}
    for i in range(struct.unpack_from("<I", ix, 9)[0]):
        pid, slot = struct.unpack_from("<II", ix, 13 + 8 * i)
        a, z = struct.unpack_from("<II", slots, 9 + 8 * slot)
        out[pid] = [(struct.unpack_from("<H", dt, 9 + o)[0], struct.unpack_from("<I", dt, 18 + o)[0]) for o in range(a, z + 1, 22)]
    return out


def compact(s):
    return X.norm(s).replace(" ", "")


def match(fps, p08, f13, rejected, clubs_of, career, cm):
    """({uid: (FM 2008 id, rule)}, {uid: candidates}) - see the module docstring."""
    by_day, by_fdm, by_fd, by_sdm = (collections.defaultdict(list) for _ in range(4))
    for i, v in p08.items():
        if v["dob"]:
            by_day[v["dob"]].append(i)
            by_fd[(X.norm(v["Pfna"]), v["dob"])].append(i)
            for s in {X.norm(v["Psna"]), X.norm(v["Pcna"])} - {""}:
                by_fdm[(X.norm(v["Pfna"]), s, v["dob"][5:])].append(i)
                by_sdm[(s, v["dob"][5:])].append(i)
    hit, several = {}, {}

    def proved(u, cand):          # as fm13_db_reader: the names agree, or a club in common until 2004
        return [i for i in cand if (u, i) not in rejected and (
            X.same_person(fps[u][:3], (p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"]), fps[u][3].isoformat(), p08[i]["dob"])
            or clubs_of.get(u, set()) & {t for y, t in career.get(i, []) if y <= 2004})]
    for u, (f, s, c, dob) in fps.items():
        k, day = A.file_key(u), dob.isoformat() if dob else None
        mine = {compact(s), compact(c)} - {""}
        for how, i in (("FM13 pair", (f13.get(k) or {}).get("fm13_id")),
                       ("id", u // MULT if u % MULT == 0 else None)):
            v = p08.get(i)
            if not v or (u, i) in rejected:
                continue
            theirs = {compact(v["Psna"]), compact(v["Pcna"])} - {""}
            if how != "id" or mine & theirs or day and day == v["dob"] or any(X.similar(a, b) for a in mine for b in theirs):
                hit[u] = i, how
                break
        if u in hit or not day or not mine:
            continue
        same = by_day.get(day, [])
        cand = proved(u, [i for i in same if mine & {compact(p08[i]["Psna"]), compact(p08[i]["Pcna"])}])
        how = "surname + date"
        if len(cand) > 1:
            cand = [i for i in cand if X.norm(p08[i]["Pfna"]) == X.norm(f)] or cand
        if not cand:
            w = X.whole_names(f, s, c)
            cand = proved(u, [i for i in same if w & X.whole_names(p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"])])
            how = "full name + date"
        if not cand:
            cand, how = X.loose_match(f, s, c, dob, p08, by_fdm, by_fd, by_sdm)
            cand, how = proved(u, cand), f"loose: {how}"
        if len(cand) == 1:
            hit[u] = cand[0], how
        elif cand:
            several[u] = cand
    # another birth date in the file: the same person of CM 03/04, by full name, has FM 2008's id and date (Marques: 12 February in
    # the file, 12 March in both; user 2026-12-24)
    taken = {i for i, _ in hit.values()}
    by_name = collections.defaultdict(list)
    for i, v in cm.items():
        if v["birth"]:
            by_name[X.norm(" ".join(n for n in v["names"][:2] if n))].append(i)
    for u, (f, s, c, dob) in fps.items():
        if u in hit or u in several or not dob:
            continue
        cand = [i for i in by_name.get(X.norm(" ".join(n for n in (f, s) if n)), [])
                if abs(int(cm[i]["birth"][:4]) - dob.year) <= 1]
        i = cand[0] if len(cand) == 1 else None
        if i in p08 and i not in taken and (u, i) not in rejected and p08[i]["dob"] == cm[i]["birth"] \
                and X.names_agree((f, s, c), (p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"])) \
                and X.same_person((f, s, c), cm[i]["names"], dob.isoformat(), cm[i]["birth"]):
            hit[u] = i, "CM 03/04 id, name and date"
    twice = {i for i, n in collections.Counter(i for i, _ in hit.values()).items() if n > 1}
    for u in [u for u, (i, _) in hit.items() if i in twice]:      # one FM 2008 person for two of the file: neither
        several[u] = [hit.pop(u)[0]]
    for k, i in CONFIRMED.items():
        u = k * MULT if k < 2 ** 32 else k
        if u in fps and i in p08:
            hit[u] = i, "confirmed"
            several.pop(u, None)
    return hit, several


def full_name(f, s, c):
    n = " ".join(x for x in (f, s) if x)
    return f"{n} ({c})" if n and c else n or c or "?"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else DEFAULT_DB
    p08 = both(db)
    f13 = json.load(open(DB.src(f"{country}_fm13.json"), encoding="utf-8"))
    from retro2003 import fm24_layer as L
    who = A.players(H.records(DB.out(f"{country}_fm24_final.xml")), L.prop_id, L.ADDR_ID)[0]
    source = A.anchors(country, only13=True)[2]
    path, rejected = DB.out(f"{country}_fm08_matches.md"), {}
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            c = [x.strip() for x in line.split("|")]
            if len(c) > 10 and "REJECTED" in c[-2] and c[1].isdigit() and c[5].isdigit():
                k = int(c[1])
                rejected[(k * MULT if k < 2 ** 32 else k, int(c[5]))] = c[-2]
    fps = X.file_persons(country)
    from retro2003 import cm0304_find
    cm = cm0304_find.cm_players()
    hit, several = match(fps, p08, f13, rejected, X.file_clubs(country), careers(db), cm)
    # the birth date of FM 2008 is written only where CM 03/04 has the same for that id and the full names agree
    # (fm24_layer.fm08_fill)
    sure = {u for u, (i, _) in hit.items() if p08[i]["dob"] and (cm.get(i) or {}).get("birth") == p08[i]["dob"]
            and X.same_name(fps[u][:3], (p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"]))}
    json.dump({A.file_key(u): dict(overlay(p08[i]), fm08_id=i, match=how, dob_confirmed=u in sure) for u, (i, how) in hit.items()},
              open(DB.src(f"{country}_fm08.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    def row(u, i, how, note):
        v, (f, s, c, dob) = p08[i], fps.get(u) or (None,) * 4
        n = sum(a in (v.get("attributes") or {}) for a in OUTFIELD.values())
        return (f"| {A.file_key(u)} | {full_name(f, s, c)} | {dob or ''} | {(who.get(u) or {}).get('PCAB', '')} | {i} | "
                f"{full_name(v['Pfna'], v['Psna'], v['Pcna'])} | {v['dob'] or ''} | {v.get('CA', '')} | {n} | {how} | {note} |")

    check, sure, stat = [], [], collections.Counter()
    for u in sorted(fps, key=lambda u: -((who.get(u) or {}).get("PCAB") or 0)):
        for i in several.get(u, []):
            if p08[i].get("attributes"):
                check.append(row(u, i, "several candidates", "not used"))
        if u not in hit:
            stat["no match"] += 1
            continue
        i, how = hit[u]
        v = p08[i]
        f, s, c, dob = fps.get(u) or (None,) * 4
        a, b = {compact(s), compact(c)} - {""}, {compact(v["Psna"]), compact(v["Pcna"])} - {""}
        same = X.same_name((f, s, c), (v["Pfna"], v["Psna"], v["Pcna"])) and dob and dob.isoformat() == v["dob"]
        confirmed = how in ("confirmed", "FM13 pair", "CM 03/04 id, name and date")
        note = "" if same or confirmed else ", ".join(x for x, y in (
            ("loose rule", how.startswith("loose")), ("name differs", a and not a & b),
            ("first name differs", f and v["Pfna"] and not c and X.norm(f)[:3] != X.norm(v["Pfna"])[:3]),
            ("birth date differs", dob and v["dob"] and dob.isoformat() != v["dob"]), ("no name in the file", not a)) if y)
        stat["matched, to check" if note else "matched"] += 1
        alone = u in who and v.get("attributes") and not source(A.file_key(u))
        stat["players whose attributes come from FM 2008"] += bool(alone)
        if note:
            check.append(row(u, i, how, note))
        elif alone:
            sure.append(row(u, i, how, note))
    for (u, i), note in rejected.items():
        if u in fps and i in p08:
            check.append(row(u, i, "", note))
    head = ["| File key | Name in the file | Born | CA | FM 2008 id | Name in FM 2008 | Born | CA in 2008 | Attributes (of 36) | "
            "Rule | Note |", "|" + "---|" * 11]
    lines = [f"# {country.title()}: persons paired with FM 2008", "",
             "A wrong pair gives the person another one's values: write REJECTED in the last column of its row and run the reader again.",
             "", f"## To check ({len(check)})", "", *head, *check, "",
             f"## Players without FM13 attributes, same person by name and birth date or already confirmed ({len(sure)})", "", *head, *sure]
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"{country}: {len(fps):,} persons in the file, {len(hit):,} matched: {dict(stat)} → {path}")


if __name__ == "__main__":
    main()
