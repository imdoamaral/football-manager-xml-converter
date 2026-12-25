"""
cm0304.py
Reader of the Championship Manager 03/04 installed database: everything it can decode, with no country and no case.

    python -m fmretro.readers.cm0304 [--db "<database folder>"]
    -> output/extract/cm0304/persons.json               {person id: values}
       output/extract/cm0304/clubs.json, nations.json   {id: name, short name}

Keys are the property names of the editor XML. "nation" and "club" are ids; a career row has no competition. CA / PA of -1 or
-2 are drawn by the game. Format notes: docs/formats/cm0304_database.md (the offsets of the fixed tables belong to the
database of 2003-11-21).
"""
import collections
import datetime
import json
import os
import re
import struct
import sys

from fmretro.readers.fm13 import text

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCE = os.path.join(BASE_DIR, "anexos-claude", "CM 03-04 - Original database (2003-11-21)")
OUT_DIR = os.path.join(BASE_DIR, "output", "extract", "cm0304")
NONE = 0xFFFFFFFF
TABLES = {"personality": 50186439 - 9, "player": 54168751 - 67}      # where the two fixed tables start in people_db.dat
FEET = ("PDlf", "PDri")
HIDDEN = ("PDdt", "PDcy", "PDim", "PDij", "PDvt")
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
PERSONALITY = ["Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"]      # bytes 1-8 of the block
ATTRIBUTES = {**{13 + i: a for i, a in enumerate("cr dr fn hd ls mr mv ps pn tk vs hn ae ca cm kc th an dc oo pt rf".split())},
              **{36 + i: a for i, a in enumerate("ft tc lf ri fl cs tm wr lt ec ro tp ac fk st sm pc jm ld dt bl br cy ag al "
                                                 "im ij vt nf de".split())}}
# identity block: distance from the record's start, by record type (1 staff, 2 player, 3 both, 4 other)
IDENT_AT = {1: (20,), 2: (97, 113), 3: (112, 128), 4: (29,)}
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]


def load(name):
    with open(os.path.join(SOURCE, name), "rb") as f:
        return f.read()


def name_tables(s):
    """First names, surnames, common names: {position: text}. Entries [u32 length][UTF-16][00 00][u32][u32 position]..."""
    tables, last = [], None
    for m in re.finditer(rb"(?s)(?=([\x01-\x3c])\0\0\0)", s[2_000_000:]):
        o = 2_000_000 + m.start()
        e = o + 4 + 2 * s[o]
        if s[e:e + 2] != b"\0\0" or e + 16 > len(s):
            continue
        try:
            text = s[o + 4:e].decode("utf-16-le")
        except UnicodeDecodeError:
            continue
        if not text.isprintable():
            continue
        i = u32(s, e + 8)
        if i == 0:
            tables.append({0: text})
            last = 0
        elif last is not None and last < i < last + 50:
            tables[-1][i] = text
            last = i
    tables = [t for t in tables if len(t) > 500]
    if len(tables) != 3:
        raise SystemExit(f"name tables: {len(tables)} found, 3 expected")
    return tables


def nation_ids(s):
    """{nation number (its position in the nation table): FM id}: every nation record is closed by [u32 position][u32 id][00];
    the longest unbroken series of positions, whose ids grow too. Italy 150 → 776."""
    found, at = [], {}                                  # (position, id, length of the series, previous)
    for m in re.finditer(rb"(?s)(?=(.\0\0\0)(.{2}\0\0)\0)", s[3_700_000:4_100_000]):
        pos, uid = u32(m.group(1), 0), u32(m.group(2), 0)
        if pos < 240 and uid:
            before = max((i for i in at.get(pos - 1, []) if 60 < m.start() - found[i][4] < 6000 and found[i][1] < uid), key=lambda i: found[i][2], default=None)
            at.setdefault(pos, []).append(len(found))
            found.append((pos, uid, 1 + (found[before][2] if before is not None else 0), before, m.start()))
    out, i = {}, max(range(len(found)), key=lambda i: found[i][2])
    while i is not None:
        out[found[i][0]], i = found[i][1], found[i][3]
    return out


def day(d, y):
    return datetime.date(y, 1, 1) + datetime.timedelta(d) if 1900 < y < 2100 and d < 367 else None


def decode(p, o, q, names, tables):
    """The values of the record at o whose identity block is at q."""
    first, sur, com = names
    a = struct.unpack_from("<III", p, q)
    dd, y = struct.unpack_from("<HH", p, q + 12)
    reps = struct.unpack_from("<5h", p, o + 5)
    raw, pers = q + 16, u32(p, q + 43)
    play, pers_at = tables["player"] + 75 * u32(p, o + 15), tables["personality"] + 17 * pers
    return {"type": p[o + 4], "home": reps[0], "current": reps[1], "world": reps[2], "ca": reps[3], "pa": reps[4],
            "player": p[play:play + 67],
            "names": (first.get(a[0]), sur.get(a[1]), com.get(a[2])), "birth": day(dd, y),
            "nation": u32(p, q + 16),
            "personality": p[pers_at:pers_at + 9] if pers != NONE else b"\0" * 9,
            "joined": day(*struct.unpack_from("<HH", p, raw + 22)), "wage": u32(p, raw + 79),
            "expires": day(*struct.unpack_from("<HH", p, raw + 83))}


def person(p, uid, names, tables):
    """One person record, found by its closing [u32 position][u32 id] (the record starts with the same position)."""
    first, sur, com = names
    for m in re.finditer(re.escape(struct.pack("<I", uid)), p[:tables["personality"]]):
        pos = p[m.start() - 4:m.start()]
        o = p.rfind(pos, max(0, m.start() - 6000), m.start() - 4)
        while o > 0:
            for d in IDENT_AT.get(p[o + 4], ()):
                q = o + d
                a = struct.unpack_from("<III", p, q)
                dd, y = struct.unpack_from("<HH", p, q + 12)
                if all(i == NONE or i in t for i, t in zip(a, names)) and a[1] != NONE and 1930 < y < 1995 and dd < 367 \
                        and u32(p, q + 16) < 400:
                    return decode(p, o, q, names, tables)
            o = p.rfind(pos, max(0, m.start() - 6000), o)
    return None


def careers():
    """{person id: history rows} (season start year, club id, games, goals)."""
    rows, first, index = (load(f"pl_hist_{x}.dat") for x in ("dt", "id", "index"))
    at = {u32(index, 16 + 8 * i): i for i in range(u32(index, 12))}

    def of(uid):
        if uid not in at:
            return []
        a, z = struct.unpack_from("<II", first, 12 + 8 * at[uid])
        out = []
        for o in range(a, z + 1, 13):
            year, flag, apps, goals, club = struct.unpack_from("<HBBBI", rows, 12 + o)
            out.append({"year": year, "flag": 0 if flag == 255 else flag, "apps": apps, "goals": goals, "Ttea": club,
                        "competition": 0})
        return [r for r in out if r["Ttea"] not in (0, NONE)]
    return of


def positions(r):
    """FM's 14 positions from the role (GK SW D DM M AM ST WB: bytes 1-8) and the side (right, left, centre: 10-12): the
    lower of the two. 85-94 % equal to the retro's familiarity (15 or more / less) on 2,700 players in both."""
    right, left, centre = r[10], r[11], r[12]
    return {"Pgoa": r[1], "Pdls": min(r[3], left), "Pdce": min(r[3], centre), "Pdrs": min(r[3], right),
            "Pwbl": min(r[8], left), "Pwbr": min(r[8], right), "Pdmc": r[4], "Pmls": min(r[5], left),
            "Pmce": min(r[5], centre), "Pmrs": min(r[5], right), "Paml": min(r[6], left), "Pamc": min(r[6], centre),
            "Pamr": min(r[6], right), "Pace": r[7]}


def club_chain(s):
    """[(position, club id, start of its record, end)]: every club record is closed by [u32 position][u32 id], and the next one
    starts with [00][u32 nation, FFFFFFFF = none]. The positions go up by one: the longest unbroken series is the table."""
    found, at = [], collections.defaultdict(list)       # (offset, id, length of the series that ends here, previous)
    for m in re.finditer(rb"(?s)(?=(.{2}\0\0)(.{4})\0(.\0\0\0|\xff{4}))", s[:7_000_000]):
        pos, uid = u32(m.group(1), 0), u32(m.group(2), 0)
        if 0 < pos < 16_300 and 0 < uid < 2 ** 31:
            before = max((i for i in at[pos - 1] if 60 < m.start() - found[i][0] < 9000), key=lambda i: found[i][2], default=None)
            at[pos].append(len(found))
            found.append((m.start(), uid, 1 + (found[before][2] if before is not None else 0), before, pos))
    out, i = [], max(range(len(found)), key=lambda i: found[i][2])
    while found[i][3] is not None:
        out.append((found[i][4], found[i][1], found[found[i][3]][0] + 8, found[i][0]))
        i = found[i][3]
    return out[::-1]


def scan(p, names):
    """(record offset, identity block offset, person id) of every record of people_db.dat, one after the other."""
    limits = [max(t) for t in names]

    def identity(o):
        if u32(p, o) >= 237_213 or p[o + 4] not in IDENT_AT:
            return None
        if p[o + 4] in (2, 3) and p[o + 29:o + 35] != b"\x10\x27\0\0\x10\x27":
            return None
        for d in IDENT_AT[p[o + 4]]:
            q = o + d
            a, (day, year) = struct.unpack_from("<III", p, q), struct.unpack_from("<HH", p, q + 12)
            if all(i == NONE or i <= n for i, n in zip(a, limits)) and any(i != NONE for i in a) and day <= 366 \
                    and 1880 <= year <= 2004 and (u32(p, q + 16) < 400 or u32(p, q + 16) == NONE) \
                    and (u32(p, q + 43) < 234_250 or u32(p, q + 43) == NONE):
                return q
        return None
    o, limit = 28, 50_186_000
    while o < limit - 50:
        q = identity(o)
        if q is None:
            break
        e, position = q + 40, p[o:o + 4]
        while True:                                     # the record's end: its position again, then a record that reads well
            e = p.find(position, e, q + 20_000)
            if e < 0 or e + 60 >= limit:
                gap = 0
                break
            gap = next((g for g in (0, 2) if p[e + 8 + g:e + 12 + g] != position and identity(e + 8 + g) is not None), None)
            if gap is not None:
                break
            e += 1
        if e < 0:
            break
        yield o, q, u32(p, e + 4)
        o = e + 8 + gap


def last_pair(s, a, end, mark):
    """The two strings that follow each other after the LAST match of mark in s[a:end]: a record names people before
    itself."""
    for m in reversed(list(re.finditer(mark, s[a:end]))):
        x = text(s, a + m.end(), end)
        y = x and text(s, x[1], end)
        if y:
            return x[0], y[0]
    return None


def club_names(s, chain):
    """{club id: (name, short name)}: the names follow d + 4 bytes + 00 + 2 bytes."""
    out = {}
    for _, cid, start, end in chain:
        found = last_pair(s, start, end, rb"(?s)\x64.{4}\0..")
        if found:
            out[cid] = found
    return out


def nations(s):
    """{nation number: (id, name, short name)}: the names follow 00 00 00 00 01 00 + 1 byte, the record ends with
    [number][id][00]."""
    ids, out, last = nation_ids(s), {}, 3_700_000
    for pos in sorted(ids):
        end = s.find(struct.pack("<II", pos, ids[pos]) + b"\0", last, 4_100_000)
        if end < 0:
            continue
        found = last_pair(s, max(last, end - 6000), end, rb"(?s)\0\0\0\0\x01\0.")
        out[pos] = (ids[pos], *(found or (None, None)))
        last = end + 9
    return out


def extract(source):
    """({person id: values}, {club id: names}, {nation id: names})."""
    global SOURCE
    SOURCE = source
    p, s = load("people_db.dat"), load("server_db.dat")
    names, career, chain = name_tables(s), careers(), club_chain(s)
    club_at, named, nation_at = {pos: cid for pos, cid, _, _ in chain}, club_names(s, chain), nations(s)
    out = {}
    for o, q, uid in scan(p, names):
        x = decode(p, o, q, names, TABLES)
        v = {"Pfna": x["names"][0], "Psna": x["names"][1], "Pcna": x["names"][2],
             "dob": x["birth"].isoformat() if x["birth"] else None, "type": x["type"],
             "Pcab": x["ca"], "Ppab": x["pa"], "PHRP": x["home"], "PCRP": x["current"], "PWRP": x["world"]}
        if nation_at.get(x["nation"], (0, None))[1]:          # only a nation whose record was read, with its name
            v["nation"] = nation_at[x["nation"]][0]
        if any(x["personality"][1:]):
            v["personality"] = dict(zip(PERSONALITY, x["personality"][1:]))
        r = x["player"]
        if x["type"] in (2, 3) and len(r) == 67:
            values = {"PD" + a: r[i] for i, a in ATTRIBUTES.items() if r[i]}
            v["positions"] = positions(r)
            for group, keys in (("feet", FEET), ("hidden", HIDDEN)):
                got = {k: values.pop(k) for k in keys if k in values}
                if got:
                    v[group] = got
            if values:
                v["attributes"] = values
        if p[q + 60] in (1, 2):                                                    # a contract (2 = co-ownership)
            if u32(p, q + 91) in club_at:
                v["club"] = club_at[u32(p, q + 91)]
            for k, date in (("Pcjd", x["joined"]), ("Pcex", x["expires"])):
                if date:
                    v[k] = date.isoformat()
            if x["wage"]:
                v["Pcwg"] = x["wage"]
        rows = career(uid)
        if rows:
            v["history"] = rows
        out[uid] = v
    return out, named, {nid: (a, b) for nid, a, b in nation_at.values() if a}


def main():
    source = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else SOURCE
    out, named, nats = extract(source)
    os.makedirs(OUT_DIR, exist_ok=True)
    for file, names in (("clubs.json", named), ("nations.json", nats)):
        with open(os.path.join(OUT_DIR, file), "w", encoding="utf-8") as f:
            json.dump({i: {"name": a, "short_name": b} for i, (a, b) in names.items()}, f, ensure_ascii=False, indent=0)
        print(f"{file}: {len(names):,}")
    path = os.path.join(OUT_DIR, "persons.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
    n = collections.Counter(k for v in out.values() for k in v)
    print(f"CM 03/04 persons {len(out):,}; " + ", ".join(f"{k} {n[k]:,}" for k in (
        "personality", "positions", "attributes", "history", "nation", "club")), "->", path)


if __name__ == "__main__":
    main()
