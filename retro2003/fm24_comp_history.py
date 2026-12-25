"""
fm24_comp_history.py
Competition history (chst) of FM24's own database, as installed: the rows of the seasons the game has not played yet, which
fm24_layer.comp_history_records deletes. For a country without the file of fmretro.fm21_club_history (Brazil); it needs neither
a save nor an editor export, the last season (2023 / 2022-23) included.

server_db.dat, table_26.dat (decoded 2026-12-24): header 15 bytes, then 90,128 rows of 69 bytes, whose first 55 are the save's
(fmretro.fm21_club_history.read_comp_history): u32 competition INDEX, u32 year, 3 x u32 team INDEX (first, second, third), u32
play-off winner, 5 x u32 (the 4th = the final's stadium), u8 yror, u8 chtf, u8, u16 chsy, u16 chey, u16 day of the year, u16
year; [u32 index][u32 id][u32 id]; 2 bytes. Checked on the user's editor export of Spain's 12 rows of 2022/23: the clubs of all 12 equal.

Why: the port's deletes are rows of FM19 / FM23. FM24's differ in chtf (the state championships: 2, not 0) and in the date
(the port has it two years later), and end in 2023: 138 rows of 11 Brazilian competitions stayed.

Which: the competitions whose rows the port deletes one by one, from the first year it deletes on (2003, or 2004 where the
2003 edition was over before the game starts). A list the file clears is left alone.

Usage: python -m retro2003.fm24_comp_history <country>      (after fmretro.split_fm_xml)
    writes output/2003/src/<country>_save_comp_history.json
"""
import collections
import datetime
import json
import re
import struct
import sys

from fmretro import db_profile as DB
from fmretro import fm21_club_history as F
from retro2003 import fm24_club_history as H

MULT, NONE = 2 ** 32 + 1, 0xFFFFFFFF


def installed_rows():
    """{competition id: rows}; -1 = an index that is not in the table."""
    t = H.server_tables(H.FM24_DB, ["table_24.dat", "table_25.dat", "table_26.dat"])
    teams, comps, x = H.index_table(t["table_24.dat"]), H.index_table(t["table_25.dat"]), t["table_26.dat"]
    team = lambda i: None if i == NONE else teams.get(i, -1)
    out = collections.defaultdict(list)
    for o in range(15, len(x) - 66, 69):
        a, b = struct.unpack_from("<II", x, o + 59)
        if a != b:
            sys.exit(f"table_26: no row at {o}")
        ci, year, p1, p2, p3, play_off, *extra = struct.unpack_from("<11I", x, o)
        yror, chtf, other = x[o + 44:o + 47]
        chsy, chey, day, dy = struct.unpack_from("<4H", x, o + 47)
        d = datetime.date(dy, 1, 1) + datetime.timedelta(days=day - 1)
        out[comps.get(ci)].append({"year": year, "pla": [team(p) for p in (p1, p2, p3)], "plwn": team(play_off), "yror": yror,
                                   "chtf": chtf, "chsy": chsy, "chey": chey, "dtdc": [d.day, d.month, d.year], "host": None,
                                   "known": other == 0 and all(e == NONE for e in extra)})
    return out


def main():
    country = sys.argv[1].lower()
    first = {}
    for r in F.records(DB.src(f"{country}.xml")):
        if f'property" value="{F.CHST_PROP}"' in r and 'lsop" value="2"' in r:
            c = int(re.search(r'db_unique_id" value="(\d+)"', r).group(1)) // MULT
            y = int(re.search(r'id="year" value="(\d+)"', r).group(1))
            first[c] = min(y, first.get(c, y))
    rows, out = installed_rows(), {}
    for c, y0 in sorted(first.items()):
        dels, manual = [], []
        for r in rows.get(c, []):
            if r["year"] >= y0 and r["chsy"] >= DB.SEASON_END_YEAR - 1:
                ok = r.pop("known") and -1 not in r["pla"] and r["plwn"] != -1
                (dels if ok else manual).append(r)
        out[str(c)] = {"delete": dels, "manual": manual}
        print(f"  competition {c}: from {y0}, {len(dels)} deletes, {len(manual)} by hand")
    path = DB.src(f"{country}_save_comp_history.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=0)
    print("written", path)


if __name__ == "__main__":
    main()
