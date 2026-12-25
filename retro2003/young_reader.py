"""
young_reader.py
Young players of 2003 whom the retro databases do not have and later versions show as high potentials (Dedé), as records of the
country's source file (user, 2026-12-24). Unlike the players of CM 03/04 they have no 2003/04 values at all:

  - who, club, CA and PA: reference/2003/young_players/<country>.csv (fm13_id, person, birth, club = FM24 club id, club_name, ca, pa,
    basis). Club = the first one FM13's career names from 2003 on that FM24 has; empty = none. PA = FM13's, else FM17's;
    CA = PA - the age's gap (extras/player_balancing, rule 2).
  - names, birth date, positions, seasons before 2003: FM13, by id. No reputation: the game works it out.
  - attributes, personality, feet, height...: not here. The next readers pair the player by his id, and the build fills what is
    missing from FM13, then FM 2008, as for every other person.

Usage:
    python -m retro2003.young_reader <country>      (before fmretro.split_fm_xml, which adds the records)
        writes output/2003/src/<country>_young.xml
"""
import collections
import csv
import datetime
import json
import sys

from fmretro import db_profile as DB
from fmretro.person_builder import Builder
from retro2003 import fm13_db_reader as X
from retro2003.cm0304_reader import FILE_YEARS, MULT
from retro2003.fm24_layer import history_rows


def records(w, v, history, home):
    b = Builder(int(w["fm13_id"]) * MULT)
    b.integer("Ptyp", 2, 1)
    for prop in ("Plhs", "Pnph", "Pacl"):        # an id FM24 has comes back with its modern career: cleared (cm0304_reader)
        b.rec(prop, ['<record id="new_value">', '\t<integer id="lsop" value="3"/>', "</record>"])
    for prop in ("Pfna", "Psna", "Pcna"):
        if v.get(prop):
            b.string(prop, v[prop])
    d = datetime.date.fromisoformat(v["dob"])
    b.date("Pdob", d.replace(year=d.year + FILE_YEARS, day=28 if (d.month, d.day) == (2, 29) else d.day).isoformat())
    b.ref("Pnti", "Nnat", home)
    if w["club"]:
        b.ref("Pcti", "Ttea", int(w["club"]))
    b.integer("PCAB", int(w["ca"]))
    b.integer("PPAB", int(w["pa"]))
    for prop, x in (v.get("positions") or {}).items():
        b.integer(prop, 0 if x <= 1 else x)
    b.list_row("Phgn", {"nati": home, "hgty": 1})
    for row, yror in history_rows(history, DB.SEASON_END_YEAR):
        b.history_row(row, yror)
    return b.out


def main():
    country = sys.argv[1].lower()
    with open(DB.ref("young_players", f"{country}.csv"), encoding="utf-8") as f:
        wanted = list(csv.DictReader(f))
    with open(DB.ref("nations", f"{country}.json"), encoding="utf-8") as f:
        home = json.load(f)["nation"]
    with open(DB.src("fm24_club_ids.json"), encoding="utf-8") as f:
        clubs = set(json.load(f))
    p13, careers = X.persons(X.DEFAULT_DB), X.player_history(X.DEFAULT_DB)
    out, stats = [], collections.Counter()
    for w in wanted:
        i = int(w["fm13_id"])
        v = p13.get(i)
        if not v or v["dob"] != w["birth"] or w["club"] and int(w["club"]) not in clubs:
            raise SystemExit(f"{i} {w['person']} {w['birth']} club {w['club']}: FM13 has {v and v['dob']}, or FM24 lacks the club")
        history = [r for r in careers.get(i, []) if r["year"] < DB.SEASON_END_YEAR - 1 and r["Ttea"] in clubs]
        rec = records(w, v, history, home)
        out += rec
        stats["players"] += 1
        stats["records"] += len(rec)
        stats["without a club"] += not w["club"]
        stats["without positions"] += not any((v.get("positions") or {}).values())
        stats["with seasons before 2003"] += bool(history)
    path = DB.src(f"{country}_young.xml")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(country, dict(stats), "→", path)


if __name__ == "__main__":
    main()
