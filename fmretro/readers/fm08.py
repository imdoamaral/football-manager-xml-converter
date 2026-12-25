"""
fm08.py
Reader of FM 2008's installed database: everything it can decode, with no country and no case.

    python -m fmretro.readers.fm08 [--db "<FM 2008 db folder>"]
    -> output/extract/fm08/persons.json             {person id: values}
       output/extract/fm08/clubs.json, nations.json  {id: name, short name}

Patch 8.0.2, completed by the release database for players the patch retired. Keys are the property names of the editor
XML. "nation", "club" and "team" are ids; competitions are not decoded. Format notes: docs/formats/fm08_database.md.
"""
import collections
import datetime
import os
import re
import struct
import sys
import zlib

from fmretro.readers.common import save
from fmretro.readers.fm13 import NAME_RE, PERSONALITY, PREFERRED_MOVES, RELATION_KIND, STAFF, text

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(BASE_DIR, "output", "extract", "fm08")
DEFAULT_DB = r"C:\Program Files (x86)\Sports Interactive\Football Manager 2008\data\updates\update-802\db\802"
RELEASE_DB = r"C:\Program Files (x86)\Sports Interactive\Football Manager 2008\data\db\800"
NONE = 0xFFFFFFFF
RELATIONS = re.compile(rb"(?s)\x00\x19.\x00{5}\x01")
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


def load(db, name):
    d = open(os.path.join(db, name), "rb").read()
    if d[2:6] != b"tad.":
        sys.exit(f"{name}: not a database file of this format")
    return zlib.decompress(d[9:])


def name_tables(sv):
    """First names, surnames, common names {position: name}. Entries [00][u32 n][n UTF-16 chars][00 00][extra]
    [u32 position][u32 id]; each table starts at position 0."""
    ents = []
    for m in NAME_RE.finditer(sv):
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


def club_records(sv):
    """{club position: offset of its trailer}: every club record ends with [u32 position][u32 id] and the next one starts with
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
    return at


def club_ids(sv):
    """{club position: club id}."""
    at = club_records(sv)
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
        lst = RELATION_KIND.get((t, kind))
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
                v["moves"] = [m for j, m in enumerate(PREFERRED_MOVES[:64]) if m and moves[pos] >> j & 1]
        r = staff.get(pid)
        if r and any(r):
            v["staff"] = {f: r[j] for j, fs in STAFF.items() if j != 33 and 1 <= r[j] <= 20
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
        v["nation_at"] = struct.unpack_from("<I", pb, p + 7)[0]
        v["team_at"] = struct.unpack_from("<I", pb, p + 28)[0]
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


# before a club's name (people of the club come first): this, then 2 bytes that vary
CLUB_MARK = bytes.fromhex("ff00006c070000")


def club_names(sv):
    """{club id: (name, short name)}; a record starts after the trailer before it."""
    at, ids = club_records(sv), club_ids(sv)
    out = {}
    for i, c in ids.items():
        end = at[i]
        a = at[i - 1] + 8 if i - 1 in at and end - at[i - 1] < 20_000 else max(0, end - 6000)
        k = sv.find(CLUB_MARK, a, end)
        found = None
        while k >= 0 and not found:
            x = text(sv, k + len(CLUB_MARK) + 2, end)
            y = x and text(sv, x[1], end)
            found = (x[0], y[0]) if y else None
            k = sv.find(CLUB_MARK, k + 1, end)
        if found:
            out[c] = found
    return out


NATION_MARK = bytes.fromhex("0000000000010000")   # the bytes before a nation's name


def nations(sv):
    """{table position: (nation id, name, short name)}. A record holds its names, then [u32 position][u32 id][00]; the
    positions grow along the file, from Italy (position 150, id 776). A few nations whose name is not preceded by
    NATION_MARK are missing."""
    recs, k = [], sv.find(NATION_MARK)
    while k >= 0:
        x = text(sv, k + 8, len(sv))
        y = x and text(sv, x[1], len(sv))
        if y:
            recs.append((k + 8, x[0], y[0]))
        k = sv.find(NATION_MARK, k + 1)
    italy = sv.find(struct.pack("<II", 150, 776))
    base = max((n for n, r in enumerate(recs) if r[1] == "Italy" and r[0] < italy), default=None)
    if base is None:
        sys.exit("nation table not found")

    def trailer(n, lo, hi):
        o = recs[n][0]
        end = min(recs[n + 1][0] if n + 1 < len(recs) else o + 600, o + 600)
        for q in range(o + 50, end):
            pos, nid = struct.unpack_from("<II", sv, q)
            if lo <= pos <= hi and 5 <= nid < 100_000_000 and sv[q + 8] == 0 and sv[q - 1] != 0xff:
                return pos, nid
        return None
    out = {}
    for step, first in ((1, base), (-1, base - 1)):
        last, n = (149 if step > 0 else 150), first
        while 0 <= n < len(recs) and abs(recs[n][0] - italy) < 400_000:
            found = trailer(n, last + 1, last + 8) if step > 0 else trailer(n, max(1, last - 8), last - 1)
            if found:
                last = found[0]
                out[found[0]] = (found[1], recs[n][1], recs[n][2])
            n += step
    return out


def teams(sv, index):
    """{team position: team id}, records followed by [u32 position][u32 id]; a first team's id is its club's. index =
    Roma's team position (Totti's contract)."""
    k = sv.find(struct.pack("<II", index, 1100))
    if k < 0:
        sys.exit("team table not found")
    at = {index: k}
    for d in (1, -1):
        i, p = index, k
        while i + d >= 0:
            pat, q, found = struct.pack("<I", i + d), p, None
            while True:
                q = sv.find(pat, q + 1, p + 20_000) if d > 0 else sv.rfind(pat, max(0, p - 20_000), q)
                if q < 0:
                    break
                if 0 < struct.unpack_from("<I", sv, q + 4)[0] < 2 ** 31:
                    found = q
                    break
            if found is None:
                break
            i, p = i + d, found
            at[i] = p
    return {i: struct.unpack_from("<I", sv, p + 4)[0] for i, p in at.items()}


def history(db):
    """careers() with every column: {person id: [{year, Ttea, apps, goals, flag}]}."""
    dt, slots, ix = (open(os.path.join(db, f"pl_hist_{x}.dat"), "rb").read() for x in ("dt", "id", "index"))
    out = {}
    for i in range(struct.unpack_from("<I", ix, 9)[0]):
        pid, slot = struct.unpack_from("<II", ix, 13 + 8 * i)
        a, z = struct.unpack_from("<II", slots, 9 + 8 * slot)
        rows = []
        for o in range(a, z + 1, 22):
            year, flag, apps, goals = struct.unpack_from("<HBBB", dt, 9 + o)
            rows.append({"year": year, "Ttea": struct.unpack_from("<I", dt, 18 + o)[0], "apps": apps, "goals": goals,
                         "flag": flag})
        out[pid] = rows
    return out


def extract(db):
    """persons() with careers, and nation and club ids in place of table positions."""
    out, sv = both(db), load(db, "server_db.dat")
    nation_at, named, hist = nations(sv), club_names(sv), history(db)
    team_at = teams(sv, out[12230]["team_at"])                                           # Totti, at Roma
    for pid, v in out.items():
        n = nation_at.get(v.pop("nation_at", None))
        if n:
            v["nation"] = n[0]
        team = team_at.get(v.pop("team_at", None))
        if team:
            v["team"] = team
            if team in named:
                v["club"] = team
        if hist.get(pid):
            v["history"] = hist[pid]
        if "CA" in v:
            v["Pcab"], v["Ppab"] = v.pop("CA"), v.pop("PA")
    return out, named, {nid: (a, b) for nid, a, b in nation_at.values()}


def main():
    db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else DEFAULT_DB
    save("FM 2008", OUT_DIR, *extract(db))


if __name__ == "__main__":
    main()
