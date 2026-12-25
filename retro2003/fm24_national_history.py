"""
fm24_national_history.py
Results of the national team (Tchl) of FM24's own database, as installed: the tournaments the game has not played yet, which
fm24_layer.national_history_deletes deletes. It needs neither a save nor an editor export.

The FM19 original deletes FM19's rows (2004-2018). One of them is not FM24's (Brazil, Copa America 2016: failed in the editor,
user 2026-12-25) and the later tournaments are missing, so the rows are read where they have to match.

server_db.dat, table_34.dat (decoded 2026-12-25, equal to 47 of the 48 rows of the FM19 original): u32 competition INDEX, u32 team
INDEX, u16 start year, u16 end year, u32 stage INDEX, u32 second stage INDEX, u8 won, u8 how (1 normal, 2 extra time, 3, 7;
255 = no match), u32 INDEX of the competition qualified for, u8 position in the group, u32 opponent's team INDEX; then
[u32 index][u32 id][u32 id]. All ones = none. Stages: table_23.dat, header 15 bytes, rows of 14:
[u32 index][u32 id][u32 id][2 bytes].
In the XML dbrt = how, + 9 for a defeat; 0 = no match.

Usage: python -m retro2003.fm24_national_history <country>
    writes output/2003/src/<country>_national_history.json, rows from the first year after the start of the game on
"""
import json
import struct
import sys

from fmretro import db_profile as DB
from retro2003 import fm24_club_history as H

NONE = 0xFFFFFFFF
ROW = struct.Struct("<IIHHIIBBIBI")


def stage_ids(x):
    out = {}
    for n, o in enumerate(range(15, len(x) - 11, 14)):
        i, a, b = struct.unpack_from("<III", x, o)
        if a != b or i != n:
            sys.exit(f"table_23: no row at {o}")
        out[i] = a
    return out


def rows(nation, first_year):
    t = H.server_tables(H.FM24_DB, ["table_23.dat", "table_24.dat", "table_25.dat", "table_34.dat"])
    teams, comps = H.index_table(t["table_24.dat"]), H.index_table(t["table_25.dat"])
    stages, x = stage_ids(t["table_23.dat"]), t["table_34.dat"]
    team = [i for i, v in teams.items() if v == nation]
    if len(team) != 1:
        sys.exit(f"nation {nation}: teams {team}")
    look = lambda table, i: None if i == NONE else table[i]        # an unknown index stops the script
    out, o, pat = [], -1, struct.pack("<I", team[0])
    while (o := x.find(pat, o + 1)) >= 0:
        if o < 4 or o - 4 + ROW.size + 12 > len(x):
            continue
        comp, _, start, end, stage, second, won, how, qualified, position, opponent = ROW.unpack_from(x, o - 4)
        a, b = struct.unpack_from("<II", x, o - 4 + ROW.size + 4)
        if a != b or not 1850 < start < 2050 or end - start not in (0, 1) or won > 1 or start < first_year:
            continue
        out.append({"competition": look(comps, comp), "start_year": start, "edyr": end, "mstn": look(stages, stage),
                    "sstn": look(stages, second), "dbrt": 0 if how == 255 else how + (0 if won else 9),
                    "cquf": look(comps, qualified), "posi": None if position == 255 else position,
                    "tcop": look(teams, opponent)})
    return sorted(out, key=lambda r: (r["start_year"], r["competition"]))


def main():
    country = sys.argv[1].lower()
    with open(DB.ref("nations", f"{country}.json"), encoding="utf-8") as f:
        nation = json.load(f)["nation"]
    out = rows(nation, DB.SEASON_END_YEAR)
    path = DB.src(f"{country}_national_history.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=0)
    print(country, len(out), "rows →", path)


if __name__ == "__main__":
    main()
