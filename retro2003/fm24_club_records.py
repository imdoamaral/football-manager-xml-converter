"""
fm24_club_records.py
Club records (player / transfer records of the club screen "Registos") of FM24's installed database that belong
after the retro season: the port nulls only what FM23's base had, so records FM23 and FM24 share stay (user's
check of Roma 2026-12-12: Dzeko 39 goals in 2016/17, De Sanctis clean sheets 2013/14, Totti's fastest goal 2009).

Source: server_db.dat (fm24_club_history.server_tables), inner file table_45 = club records, one entry each:
  [u32 seq][u32 id][u32 id] 00 [u32 owner club][u8 type][u32 person x2][8 bytes][u32 club x2][8 bytes]
  [u32 len][name utf8][u16 day-of-year, u16 year] x3 (start / end / birth) [14 bytes: values]
Type → editor property family (FM23 port odvl names matched against the entries, Roma sample
anexos-claude/italy_roma_finances_numbers_records.xml): 1 CMA league apps, 2 CMG league goals, 5 CHF record
fee paid, 6 CHR record fee received, 10 CYP youngest player, 11 COP oldest player, 20 CHG league goals in a
season, 21 CGL / 23 CGM goals in a game, 22 CMO goals in a season, 24 CFG fastest goal, 27 CYS youngest scorer,
28 COS oldest scorer, 34 CMC clean sheets in a season, streaks 12-15, 18, 19 (CW*, CLR), match records 7-9, 25,
26, 29, 30. Types 3 / 4 (apps / goals in every competition) have no editor field (sample): left.
A record is wrong for the retro season when its start or end date is from the season start on (1 July of
DB.SEASON_END_YEAR - 1) → listed for fm24_layer.club_record_nulls.

Legend / icon rows (same table, legend_rows) → <country>_fm24_legends.json for fm24_layer.legend_records.

Usage: python -m retro2003.fm24_club_records <country>  → output/2003/src/<country>_fm24_club_records.json
"""

import json
import re
import struct
import sys
from collections import Counter

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from retro2003 import fm24_club_history as C24
TYPE_FAMILY = {1: "CMA", 2: "CMG", 5: "CHF", 6: "CHR", 10: "CYP", 11: "COP", 20: "CHG", 21: "CGL", 22: "CMO",
               23: "CGM", 24: "CFG", 27: "CYS", 28: "COS", 34: "CMC",
               # streaks (sample anexos-claude/italy_club_records_delete.xml, Roma's dates / counts): 12 CWR won,
               # 13 CLR lost, 14 CWL unbeaten, 15 CWW without a win, 18 CWC clean sheets; 19 CWS without scoring
               # (the one streak family left, Roma has none)
               12: "CWR", 13: "CLR", 14: "CWL", 15: "CWW", 18: "CWC", 19: "CWS",
               # match records (sample anexos-claude/italy_fm24_club_records_player_records_games.xml, Roma's
               # opponents / dates): 7 CHA highest attendance, 8 CBW biggest win, 9 CBD biggest defeat, 25 CHS
               # (Roma: = 8, 10-1 1962; order next to the others decides), 26 CLA lowest attendance, 29 CAA
               # average attendance, 30 CHL (9-0 in the league, 1929)
               7: "CHA", 8: "CBW", 9: "CBD", 25: "CHS", 26: "CLA", 29: "CAA", 30: "CHL"}


def entries(x):
    """Every record entry of table_45 (≈45,000)."""
    out, i, n = [], 13, len(x)
    while i < n - 60:
        if x[i] == 0:
            owner, typ = struct.unpack_from("<IB", x, i + 1)
            p1, p2 = struct.unpack_from("<II", x, i + 6)
            c1, c2 = struct.unpack_from("<II", x, i + 22)
            L = struct.unpack_from("<I", x, i + 38)[0]
            if p1 == p2 and c1 == c2 and L < 80 and 1 <= typ <= 60:
                q = i + 42 + L
                d = [struct.unpack_from("<HH", x, q + 4 * j) for j in range(3)]
                if all(1 <= a <= 366 for a, _ in d) and x[q + 25] == 0:
                    out.append({"owner": owner, "type": typ, "person": p1, "club": c1,
                                "name": x[i + 42:q].decode("utf-8", "replace"), "dates": d})
                    i = q + 26 + 12
                    continue
        i += 1
    return out


def legend_rows(x):
    """Legend / icon rows of table_45: [u32 seq][u32 id][u32 id] 00 [u32 club] ff [i32 person, -1 = name only]
    [4 x 00][24 x ff][u32 len][stage name][3 dates][10 x ff][u8 ratio][u8 kind: 79 legend, 0 icon][u8 rrea]
    [u8 cnst] (Roma: Sensi 100 legend reason 4 = president, Totti cnst 1, Ghiggia icon 80)."""
    rx = re.compile(rb"\x00(.{4})\xff(.{4})\x00{4}\xff{24}(.{4})", re.S)
    out = []
    for m in rx.finditer(x):
        L = struct.unpack("<I", m.group(3))[0]
        q = m.end()
        if L > 80 or x[q + L + 12:q + L + 22] != b"\xff" * 10:
            continue
        r = q + L + 22
        if x[r + 1] not in (0, 79):
            continue
        out.append({"club": struct.unpack("<I", m.group(1))[0], "person": struct.unpack("<i", m.group(2))[0],
                    "stage_name": x[q:q + L].decode("utf-8", "replace"), "ratio": x[r],
                    "list": "legend" if x[r + 1] == 79 else "icon", "rrea": x[r + 2], "cnst": x[r + 3]})
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    x = C24.server_tables(C24.FM24_DB, ["table_45.dat"])["table_45.dat"]
    E = entries(x)
    ros = json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8"))
    clubs = {int(c) for side in ("fm24", "target") for cl in ros[side].values() for c in cl}
    start = (182, DB.SEASON_END_YEAR - 1)                    # ~1 July of the retro season's start year
    late = lambda dy: dy[1] > start[1] or (dy[1] == start[1] and dy[0] >= start[0])
    out, stat = [], Counter()
    for e in E:
        if e["owner"] not in clubs:
            continue
        fam = TYPE_FAMILY.get(e["type"])
        if any(late(dy) for dy in e["dates"][:2]):
            if fam:
                out.append({"club": e["owner"], "family": fam, "name": e["name"],
                            "dates": [f"{y}/{d}" for d, y in e["dates"][:2]]})
                stat[f"null {fam}"] += 1
            else:
                stat[f"late, type {e['type']} not mapped (team record)"] += 1
    path = DB.src(f"{country}_fm24_club_records.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    leg = [r for r in legend_rows(x) if r["club"] in clubs]
    lpath = DB.src(f"{country}_fm24_legends.json")
    json.dump(leg, open(lpath, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"legend / icon rows of the {country} clubs: {len(leg)} → {lpath}")
    print(f"{len(E):,} record entries; {country} clubs {len(clubs)}")
    for k, v in sorted(stat.items()):
        print(f"  {k}: {v}")
    print("→", path)


if __name__ == "__main__":
    main()
