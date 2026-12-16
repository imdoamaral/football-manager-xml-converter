"""
fm24_club_history.py
Club league history (Clhs) of the 2003/04 retro DB: FM24's rows of the seasons the game has not played yet
(year = season END >= 2004, i.e. 2003/04 on) are deleted for every club of the country.

Why: the port deletes the FM19-FM23 base rows 2004-2022 row by row (124 Italian clubs); FM24 has the 2022/23
row the port never saw, rows whose content FM24 changed, and the clubs the port never touched (modern Serie
C / D clubs) - all of them showed future seasons in the club's history.

Source: FM24's own database, as installed (data/database/db/2430/2430_fm/server_db.dat: 8-byte header, then
an fmf. container like a save). Decoded 2026-12-10:
  table_37.dat  team league history: header 13 bytes, then 465,712 records of 40 bytes
                  u32 competition INDEX, u32 team INDEX, i32 (mostly -1), u16 year (season end), u8 position
                  (1 = first), u8 played, u8 won, u8 drawn, u8 lost, u16 goals for, u16 goals against,
                  i16 points (Mezzocorona 2017: -2), u8 orde (0 = null), u8 teams, then [u32 index][u32 id][u32 id] (the row's own entity)
  table_24.dat  teams: [u32 index][u32 team id][u32 team id] records (84,507); a club's first team has the
                  club's id (82,512 of 84,506)
  table_25.dat  competitions: [u32 index][u32 id][u32 id] records (index 22 = Serie A 32)
Checked against the FM24 save: Roma 1100 = team 953, its 78 rows = the save's block; Monterosi 43269673 rows
2010-2023 (the user's editor). The save (new game) has no club id in its history blocks - an alignment by
order gave Monterosi a wrong block (test 2026-12-10); this source has none of that guessing.

Clubs: every club with a row from 2003/04 on in an upper competition of the country (see main), the division
clubs of the rosters json and the clubs the port deletes rows of.
A club with no rows of its own whose port deletes match another team's rows (Reggina 1165: FM24 keeps the
history under 813966, the 2023 successor; Giulianova 1133 → Real Giulianova 43315321) is "rebuilt": fm24_layer
clears its list and adds the played seasons of that team (the user's test 2026-12-10: OK).

Usage: python -m retro2003.fm24_club_history <country> [<FM24 database folder, default: Steam's 2430_fm>] [--all]
    writes output/2003/src/<country>_fm24_club_history.json
           {club id: {"delete": [FM24 rows of seasons >= 2003/04, with "competition"]} or {"keep": [...]}}
fm24_layer.py then writes those deletes (the port's delete of the same row is kept as it is: its olvl has the
row's orde, which this table does not hold - 2004/05 and 2005/06 get both forms, orde null and 1).
"""

import json
import os
import re
import struct
import sys
from collections import Counter, defaultdict

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from fmretro import fm21_save_reader as R
MULT = 2 ** 32 + 1
FM24_DB = r"C:\Program Files (x86)\Steam\steamapps\common\Football Manager 2024\data\database\db\2430\2430_fm"


def server_tables(folder, names):
    """{name: bytes} of server_db.dat's inner files (the file is an fmf. container after 8 bytes)."""
    cache = DB.src("save_cache", "fm24_server_db.fmf")
    src = os.path.join(folder, "server_db.dat")
    if not os.path.exists(cache) or os.path.getmtime(cache) < os.path.getmtime(src):
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        open(cache, "wb").write(open(src, "rb").read()[8:])
    files, d = R.read_container(cache)
    return {n: R.extract(d, files[n]) for n in names}


def index_table(x, maxgap=300_000):
    """{index: id} of a table of [u32 index][u32 id][u32 id] records, indices ascending (a few skipped)."""
    out, pos, i, miss = {}, 0, 0, 0
    while miss < 50:
        pat, k, hit = struct.pack("<I", i), pos, None
        while True:
            k = x.find(pat, k + 1, pos + maxgap if pos else len(x))
            if k < 0:
                break
            a, b = struct.unpack_from("<II", x, k + 4)
            if a == b and a:
                hit = (k, a)
                break
        if hit:
            out[i], pos, miss = hit[1], hit[0], 0
        else:
            miss += 1
        i += 1
    return out


def history_rows(x):
    n = struct.unpack_from("<I", x, 8)[0]
    rows, k = [], 13
    for _ in range(n):
        (comp, team, _x, year, pos, play, won, drawn, lost, gf, ga, pts, orde,
         teams) = struct.unpack_from("<xIIiHBBBBBHHhBB", x, k)
        # orde (u8 before teams; 2026-12-12: equals the port deletes' orde on 1,934 rows - 0 = null)
        rows.append({"comp_index": comp, "team_index": team, "year": year, "posi": pos, "teams": teams,
                     "play": play, "wins": won, "draw": drawn, "lost": lost, "gfor": gf, "gaga": ga, "poin": pts,
                     "orde": orde or None})
        if pts == -1:   # blank points (65535; such deletes passed as null) - real negatives: Mezzocorona 2017 -2
            rows[-1]["poin"] = 65535
        k += 40
    return rows


def port_deletes(country):
    """{club id: [olvl rows]} of the port's Clhs row deletes in the country file."""
    out = defaultdict(list)
    for r in H.records(DB.src(f"{country}.xml")):
        if f'property" value="{H.CLHS_PROP}"' not in r or 'lsop" value="2"' not in r:
            continue
        u = int(re.search(r'db_unique_id" value="(\d+)"', r).group(1))
        if u % MULT:
            continue
        o = r[r.index('<record id="olvl">'):]
        out[u // MULT].append({k: int(x) for k, x in re.findall(r'id="(\w+)" value="(-?\d+)"', o)})
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    folder = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else FM24_DB
    t = server_tables(folder, ["table_37.dat", "table_24.dat", "table_25.dat"])
    teams, comps = index_table(t["table_24.dat"]), index_table(t["table_25.dat"])
    rows = history_rows(t["table_37.dat"])
    by_team = defaultdict(list)
    for r in rows:
        r["club"] = teams.get(r.pop("team_index"))
        r["competition"] = comps.get(r.pop("comp_index"))
        by_team[r["club"]].append(r)
    print(f"FM24 database: {len(rows):,} history rows, {len(teams):,} teams, {len(comps):,} competitions "
          f"(Serie A index check: {comps.get(22)})")

    ros = json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8"))
    division = {int(c) for side in ("fm24", "target") for cl in ros[side].values() for c in cl}
    dels = port_deletes(country)
    # the country's upper competitions: those whose rows from 2003/04 on are mostly (>= 30%) of division clubs
    # (Italy: Serie A, B, C1 34-35, C2 36-38, Serie C groups, Serie D groups; Eccellenza <= 23%). With --all:
    # every competition the division clubs ever played in (Italy: 4,475 clubs, 33,940 rows instead of ~11,000)
    tot, mine_n = Counter(), Counter()
    for c, rr in by_team.items():
        for r in rr:
            if r["year"] >= DB.SEASON_END_YEAR:
                tot[r["competition"]] += 1
                mine_n[r["competition"]] += c in division
    if "--all" in sys.argv:
        own = {r["competition"] for c in division for r in by_team.get(c, ())}
    else:
        own = {k for k in tot if mine_n[k] >= 0.3 * tot[k]}
    clubs = division | set(dels) | {c for c, rr in by_team.items()
                                    if any(r["year"] >= DB.SEASON_END_YEAR and r["competition"] in own for r in rr)}
    where = defaultdict(Counter)
    for c, rr in by_team.items():
        for r in rr:
            where[H.row_key(r)][c] += 1
    res, stat = {}, Counter()
    for c in sorted(x for x in clubs if x is not None):
        mine = by_team.get(c, [])
        if not mine and dels.get(c):
            cnt = Counter(o for r in dels[c] for o in where.get(tuple(r.get(k) for k in H.ROW_KEY), ()))
            if cnt and cnt.most_common(1)[0][1] >= 0.5 * len(dels[c]):
                other = cnt.most_common(1)[0][0]
                res[str(c)] = {"from": other,
                               "keep": [r for r in by_team[other] if r["year"] < DB.SEASON_END_YEAR]}
                stat["rebuilt from another club's rows"] += 1
                continue
        rr = [r for r in mine if r["year"] >= DB.SEASON_END_YEAR]
        if rr:
            res[str(c)] = {"delete": rr}
            stat["clubs with rows to delete"] += 1
            stat["rows"] += len(rr)
            stat["no competition id"] += sum(1 for r in rr if r["competition"] is None)
        elif c in division:
            stat["division clubs without later rows"] += 1
    path = DB.src(f"{country}_fm24_club_history.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=0)
    names = ros.get("names", {})
    print(f"{len(clubs)} clubs (division {len(division)}, port {len(dels)}): {dict(stat)}")
    print("rebuilt:", [(c, names.get(c), e["from"]) for c, e in res.items() if "keep" in e])
    print(f"→ {path}")


if __name__ == "__main__":
    main()
