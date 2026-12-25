"""
cm0304_reader.py
Players of the Championship Manager 03/04 original database (2003-11-21) that no retro file has, as records of the
country's source file. The retro databases come from this one, so its values are theirs; it completes the squads only and
is not a reference of attributes for the other players (user, 2026-12-24).

Who: reference/2003/cm0304_players/<country>.csv (cm_id, person, birth, club = FM24 club id, club_name, basis), proposed
by retro2003.cm0304_find, which leaves out everybody who may already be in the retro databases.
Format: docs/formats/cm0304_database.md.

Usage:
    python -m retro2003.cm0304_reader <country>      (before fmretro.split_fm_xml, which adds the records)
        writes output/2003/src/<country>_cm0304.xml  - records only, in the form and with the dates of the FM23 port
"""

import collections
import csv
import datetime
import json
import os
import re
import struct
import sys

from fmretro import db_profile as DB
from fmretro.person_builder import Builder
from retro2003.fm24_layer import history_rows

SOURCE = os.path.join(DB.BASE_DIR, "anexos-claude", "CM 03-04 - Original database (2003-11-21)")
MULT, NONE = 2 ** 32 + 1, 0xFFFFFFFF
FILE_YEARS = 19                     # 2003 dates → the FM23 port's
DRAWN_PA = {-1: -8, -2: -9}         # the retro's own conversion of the drawn potential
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
    return datetime.date(y, 1, 1) + datetime.timedelta(d) if y > 1900 and d < 367 else None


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
                    reps = struct.unpack_from("<5h", p, o + 5)
                    raw = q + 16
                    pers = u32(p, q + 43)
                    return {"type": p[o + 4], "home": reps[0], "current": reps[1], "world": reps[2], "ca": reps[3], "pa": reps[4],
                            "player": p[tables["player"] + 75 * u32(p, o + 15):][:67],
                            "names": (first.get(a[0]), sur.get(a[1]), com.get(a[2])), "birth": day(dd, y),
                            "nation": u32(p, q + 16),
                            "personality": p[tables["personality"] + 17 * pers:][:9] if pers != NONE else b"\0" * 9,
                            "joined": day(*struct.unpack_from("<HH", p, raw + 22)), "wage": u32(p, raw + 79),
                            "expires": day(*struct.unpack_from("<HH", p, raw + 83))}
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
        return [r for r in out if r["year"] < DB.SEASON_END_YEAR - 1 and r["Ttea"] not in (0, NONE)]
    return of


def positions(r):
    """FM's 14 positions from the role (GK SW D DM M AM ST WB: bytes 1-8) and the side (right, left, centre: 10-12): the
    lower of the two. 85-94 % equal to the retro's familiarity (15 or more / less) on 2,700 players in both."""
    right, left, centre = r[10], r[11], r[12]
    return {"Pgoa": r[1], "Pdls": min(r[3], left), "Pdce": min(r[3], centre), "Pdrs": min(r[3], right),
            "Pwbl": min(r[8], left), "Pwbr": min(r[8], right), "Pdmc": r[4], "Pmls": min(r[5], left),
            "Pmce": min(r[5], centre), "Pmrs": min(r[5], right), "Paml": min(r[6], left), "Pamc": min(r[6], centre),
            "Pamr": min(r[6], right), "Pace": r[7]}


def records(uid, club, v, history, nations, home):
    b = Builder(uid * MULT)
    iso = lambda d: d.replace(year=d.year + FILE_YEARS, day=28 if (d.month, d.day) == (2, 29) else d.day).isoformat()
    b.integer("Ptyp", 2, 1)
    # an id FM24 has comes back from the merge with its modern career: cleared (the layer drops the clears of the persons
    # it creates, whose lists are empty)
    for prop in ("Plhs", "Pnph", "Pacl"):
        b.rec(prop, ['<record id="new_value">', '\t<integer id="lsop" value="3"/>', "</record>"])
    for prop, name in zip(("Pfna", "Psna", "Pcna"), v["names"]):
        if name:
            b.string(prop, name)
    b.date("Pdob", iso(v["birth"]))
    b.ref("Pnti", "Nnat", nations[v["nation"]])
    b.ref("Pcti", "Ttea", club)
    if v["joined"]:
        b.date("Pcjd", iso(v["joined"]))
    if v["expires"] and v["expires"].year >= DB.SEASON_END_YEAR:
        b.date("Pcex", iso(v["expires"]))
    if v["wage"]:
        b.integer("Pcwg", v["wage"])
    for prop, k in (("PHRP", "home"), ("PCRP", "current"), ("PWRP", "world"), ("PCAB", "ca")):
        b.integer(prop, v[k])
    b.integer("PPAB", DRAWN_PA.get(v["pa"], v["pa"]))
    for prop, x in zip(PERSONALITY, v["personality"][1:]):
        if x:
            b.integer(prop, x, 10)
    for prop, x in positions(v["player"]).items():
        b.integer(prop, 0 if x <= 1 else x)
    for i, a in ATTRIBUTES.items():
        if v["player"][i]:                      # 0 = not set: left to the game, as in the original
            b.attribute("PD" + a, v["player"][i])
    if nations[v["nation"]] == home:                # home-grown in the country of the file
        b.list_row("Phgn", {"nati": home, "hgty": 1})
    for row, yror in history_rows(history, DB.SEASON_END_YEAR):
        b.history_row(row, yror)
    return b.out


def main():
    country = sys.argv[1].lower()
    with open(DB.ref("cm0304_players", f"{country}.csv"), encoding="utf-8") as f:
        wanted = list(csv.DictReader(f))
    server = load("server_db.dat")
    with open(DB.ref("nations", f"{country}.json"), encoding="utf-8") as f:
        home = json.load(f)["nation"]
    p, names, career, nations = load("people_db.dat"), name_tables(server), careers(), nation_ids(server)
    tables = {"personality": 50186439 - 9, "player": 54168751 - 67}
    out, stats = [], collections.Counter()
    for w in wanted:
        uid = int(w["cm_id"])
        v = person(p, uid, names, tables)
        full = " ".join(n for n in v["names"][:2] if n) if v else None
        if not v or not w["person"].startswith(full) or v["birth"].isoformat() != w["birth"]:
            raise SystemExit(f"{uid} {w['person']} {w['birth']}: the database has {full} {v and v['birth']}")
        rec = records(uid, int(w["club"]), v, career(uid), nations, home)
        out += rec
        stats["players"] += 1
        stats["records"] += len(rec)
        stats["without attributes"] += not any(v["player"][i] for i in ATTRIBUTES if i not in (38, 39))
        stats["without a career"] += not career(uid)
    path = DB.src(f"{country}_cm0304.xml")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(country, dict(stats), "→", path)


if __name__ == "__main__":
    main()
