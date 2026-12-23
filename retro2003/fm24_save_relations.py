"""
fm24_save_relations.py
Favourite / disliked clubs (Pfvc / Pdsc) that the default FM24 database gives the persons of
output/2003/src/<country>_fm13.json and <country>_fm24_identity.json, read from an FM24 save on the default database. The FM13 pass
(fm24_layer.fm13_records) needs them: a club FM13 names that FM24 already holds gets a set on FM24's row,
not a second row (merge_rules.md: the source row wins).

Usage:
    python -m retro2003.fm24_save_relations "<FM24 save>" <country>
        → output/2003/src/<country>_fm24_relations.json {file person key: [{list, club, leve, rrea}]}
        → output/2003/src/<country>_fm24_jobs.json {file person key: {job, team, since}} - the club job of the
          persons who are non-players in FM24 (future-coach rule: who became a coach / director after 2012 -
          Pirlo, Nesta, Gattuso; fm24_save_reader.job). FM24 uid = the FM13 (SI) id x MULT: SI ids are stable,
          and it also finds persons the file re-created under new ids (Totti).
        → output/2003/src/fm24_club_ids.json - the club ids of the FM24 database (fm24_layer's CLUB CHECK)

Format (FM24 save, checked on De Rossi 829412 - Pirlo, Gerrard, Conte, Guardiola, Mourinho favourite, Zeman
disliked; Roma favourite 100, Lazio disliked 100): right after the identity block's personality bytes,
[01][u8 n] at identity +33, then n x 16 bytes [u32 index][u32 0][u16 reason = rrea][u8 table][u8 kind]
[u8 level][u8 extra][00][ff]; table 1 = clubs (kind 3 favourite, 4 disliked), indexes into the club table
(index -> club id, found from the FM24 club ids of the country's rosters; Roma 741 -> 1100, Lazio 777 -> 1140).
Extra 255 = rows the game generates at start, not database rows - left out.
Persons absent from the save (retired, pruned at start: Totti, Cassano) have no rows here.
"""
import json
import os
import struct
import sys
from collections import Counter

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from fmretro import fm21_save_reader as R
from retro2003 import merged_check as MC
MULT = 2 ** 32 + 1
KIND = {(1, 3): "Pfvc", (1, 4): "Pdsc"}


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save, country = sys.argv[1], sys.argv[2].lower()
    fm13 = json.load(open(DB.src(f"{country}_fm13.json"), encoding="utf-8"))
    keys = {int(k) * MULT: k for k in fm13 if int(k) < 2 ** 32}
    # the file's persons without an FM13 match too (fm24_identity.py): the Empty Database deletes their rows as well
    idp = DB.src(f"{country}_fm24_identity.json")
    if os.path.exists(idp):
        for k in json.load(open(idp, encoding="utf-8")):
            if k.isdigit() and int(k) < 2 ** 32:
                keys.setdefault(int(k) * MULT, k)
    b, recs, _ = MC.game_persons(save, list(keys)[:200])
    F, SU, C = R.find_name_tables(b)
    ros = json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8"))      # "fm24": FM24's divisions
    ids = sorted({c for v in ros["fm24"].values() for c in v if isinstance(c, int)})
    clubs = max(H.entity_tables(b, ids, limit=40), key=lambda t: sum(1 for x in ids if x in set(t.values())))
    out, stat = {}, Counter()
    for u, k in keys.items():
        if u not in recs:
            stat["not in the save"] += 1
            continue
        r = b[recs[u][0]:recs[u][1]]
        x = MC.identity(r, F, SU, C)
        if not x:
            stat["no identity"] += 1
            continue
        p = x[0] + 33
        if r[p] != 1:
            stat["no relation list"] += 1
            continue
        rows, ok = [], True
        for j in range(r[p + 1]):
            q = p + 2 + 16 * j
            if q + 16 > len(r) or r[q + 14:q + 16] != b"\x00\xff":
                ok = False
                break
            ref, reason = struct.unpack_from("<IH", r, q)[0], r[q + 8]
            lst = KIND.get((r[q + 10], r[q + 11]))
            if r[q + 12] > 100:      # negative (i8): a disliked club among the favourites (Schopp, -10; also in the disliked)
                stat["level below 0 left out"] += 1
            elif lst and r[q + 13] != 255 and clubs.get(ref):
                rows.append({"list": lst, "club": clubs[ref], "leve": r[q + 12], "rrea": reason})
        if not ok:
            stat["list does not parse"] += 1
            continue
        stat["read"] += 1
        if rows:
            out[k] = rows
    from fmretro import fm24_save_reader as S
    teams = S.team_table(b, recs)
    # every club of the FM24 database (the save's team table): fm24_layer's CLUB CHECK lists the persons the file
    # puts at a club FM24 lacks (Buglio 6100166, D'Arrigo 1133: their job fails - manual, user 2026-12-16)
    cpath = DB.src("fm24_club_ids.json")
    json.dump(sorted(set(teams.values())), open(cpath, "w", encoding="utf-8"))
    print(f"FM24 clubs: {len(set(teams.values())):,} → {cpath}")
    jobs = {}
    for k, v in fm13.items():
        u = v["fm13_id"] * MULT
        if u in recs and b[recs[u][0]] == 1:
            j = S.job(S.staff_view(b[recs[u][0]:recs[u][1]]), teams)
            if j:
                jobs[k] = j
    jpath = DB.src(f"{country}_fm24_jobs.json")
    json.dump(jobs, open(jpath, "w", encoding="utf-8"), indent=0)
    print(f"FM24 club jobs of non-players: {len(jobs)} → {jpath}")
    path = DB.src(f"{country}_fm24_relations.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=0)
    print(f"club table {len(clubs):,}; {dict(stat)}; persons with club rows {len(out)} → {path}")


if __name__ == "__main__":
    main()
