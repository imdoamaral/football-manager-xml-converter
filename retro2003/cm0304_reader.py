"""
cm0304_reader.py
Players of the Championship Manager 03/04 original database (2003-11-21) that no retro file has, as records of the
country's source file. The retro databases come from this one, so its values are theirs; it completes the squads only and
is not a reference of attributes for the other players (user, 2026-12-24).

Who: reference/2003/cm0304_players/<country>.csv (cm_id, person, birth, club = FM24 club id, club_name, basis), proposed
by retro2003.cm0304_find, which leaves out everybody who may already be in the retro databases.
The database is read by fmretro/readers/cm0304.py. Format: docs/formats/cm0304_database.md.

Usage:
    python -m retro2003.cm0304_reader <country>      (before fmretro.split_fm_xml, which adds the records)
        writes output/2003/src/<country>_cm0304.xml  - records only, in the form and with the dates of the FM23 port
"""

import collections
import csv
import json
import sys

from fmretro import db_profile as DB
from fmretro.person_builder import Builder
from fmretro.readers import cm0304 as R
from fmretro.readers.cm0304 import (ATTRIBUTES, NONE, PERSONALITY, TABLES, day, load, name_tables, nation_ids, person,
                                    positions, u32)
from retro2003.fm24_layer import history_rows

MULT = 2 ** 32 + 1
FILE_YEARS = 19                     # 2003 dates → the FM23 port's
DRAWN_PA = {-1: -8, -2: -9}         # the retro's own conversion of the drawn potential
def careers():
    """{person id: history rows} of the seasons before the case's."""
    of = R.careers()
    return lambda uid: [x for x in of(uid) if x["year"] < DB.SEASON_END_YEAR - 1]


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
    out, stats = [], collections.Counter()
    for w in wanted:
        uid = int(w["cm_id"])
        v = person(p, uid, names, TABLES)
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
