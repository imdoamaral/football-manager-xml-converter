"""
fm24_save_reader.py
Current job of the country's persons in an FM24 save (new game on the FM24 database, "Ligas Jogáveis"): who
became a coach / director after 2016 (Pirlo, Sampdoria 2023) - the future-coach rule takes the most recent FM.

Usage: python -m fmretro.fm24_save_reader "<FM24 save .fm>" <country>
    reads  output/2001/src/<country>_save_persons.json
    writes output/2001/src/<country>_fm24_jobs.json   {FM21 uid: {"fm24_type", "job", "team", "since"}}

Format (2026-12-05): person records and trailers as the FM21 save ([index][u64 uid], fm21_save_reader);
non-player records (type 1) have the same block of 3 x r[1] bytes before the reputations. Club contract:
[end date][start date] ... [u32 team index +47] ... [u8 job +59] (Sarri Lazio, Gasperini Atalanta,
Ancelotti Real Madrid, Pirlo Sampdoria: job 16). Team table: the [index][id][id] table where Sarri's index
is Lazio 1140 and Gasperini's Atalanta 1106. Job codes as FM17 (16 Treinador, 34 Treinador de GR, 10 Director
Desportivo...); FM24 editor (user): 58 Analista de Recrutamento, 62 Analista de Desempenho Profissional, 86 Gestor de
Empréstimos, 88 Diretor Técnico.
Matching: by uid (FM24 base persons keep the FM21 id; retro ids 2,000,040,000-2,000,070,000 via the
converter's formula / ID_OVERRIDE). The FM24 record does not hold the name ids like FM21 (identity not
decoded), so mod-created persons (random uid) are NOT matched.
"""

import ast
import json
import os
from fmretro import db_profile as DB
import re
import struct
import sys

from fmretro import fm21_save_reader as R
from fmretro import fm17_save_reader as F
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MULT = 2 ** 32 + 1
ANCHOR = 20178 * MULT          # Ancelotti, a base person present in every FM24 game


def id_override():
    """OFFSET and ID_OVERRIDE as convert_to_fm24.py holds them (not imported: that module runs on import)."""
    src = open(os.path.join(BASE_DIR, "retro2001", "convert_to_fm24.py"), encoding="utf-8").read()
    offset = int(re.search(r"^OFFSET\s*=\s*(\d+)", src, re.M).group(1))
    block = re.search(r"^ID_OVERRIDE = (\{.*?^\})", src, re.M | re.S).group(1)
    return offset, ast.literal_eval(re.sub(r"#[^\n]*", "", block))


def fm24_uid(uid, offset, override):
    if uid % MULT:
        return None                                    # mod-created: random uid, not in FM24
    eid = uid // MULT
    if 2_000_040_000 <= eid <= 2_000_070_000:
        target = override.get(eid, eid - offset)
        return None if target is None else target * MULT
    return uid


def team_table(b, rec):
    probes = [(34281681640344322, 1140), (16324453436358401, 1106)]   # Sarri Lazio, Gasperini Atalanta
    for c in F._table_candidates(b, 1100):
        t = R.walk_index_table(b, c)
        if all(any(t.get(i) == club for i in contract_team_indices(b, rec, u)) for u, club in probes):
            return t
    sys.exit("FM24 team table not found")


def staff_view(r):
    return r[:3] + r[3 + 3 * r[1]:] if r[0] == 1 and r[1] != 255 else r


def contracts(r):
    for q in range(20, len(r) - 62):
        d1, y1, d2, y2 = struct.unpack_from("<HHHH", r, q)
        # the day can carry flag bits above bit 8 (De Rossi's Roma contract: start day 0x1ab8 = 184 + flags)
        d1, d2 = d1 & 0x1FF, d2 & 0x1FF
        if 1950 <= y2 <= 2024 and 2023 <= y1 <= 2035 and 1 <= d1 <= 366 and 1 <= d2 <= 366:
            yield q, y2


def contract_team_indices(b, rec, u):
    if u not in rec:
        return []
    r = staff_view(b[rec[u][0]:rec[u][1]])
    return [struct.unpack_from("<I", r, q + 47)[0] for q, _ in contracts(r)]


def job(r, teams):
    for q, since in contracts(r):
        team = teams.get(struct.unpack_from("<I", r, q + 47)[0])
        if team and r[q + 59]:
            return {"job": r[q + 59], "team": team, "since": since}
    return None


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save_path, country = sys.argv[1], sys.argv[2].lower()
    persons = json.load(open(DB.src(f"{country}_save_persons.json"),
                             encoding="utf-8"))
    b = R.load_game_db(save_path)
    rec = R.walk_person_records(b, ANCHOR)
    teams = team_table(b, rec)
    offset, override = id_override()
    out, stats = {}, {"matched": 0, "not matched": 0, "with job": 0}
    for u, p in persons.items():
        if p.get("rtype") not in (1, 2, 3):
            continue
        v = fm24_uid(int(u), offset, override)
        if v is None or v not in rec:
            stats["not matched"] += 1
            continue
        stats["matched"] += 1
        r = b[rec[v][0]:rec[v][1]]
        x = {"fm24_type": r[0]}
        if r[0] == 1:
            j = job(staff_view(r), teams)
            if j:
                x.update(j)
                stats["with job"] += 1
        out[u] = x
    path = DB.src(f"{country}_fm24_jobs.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=0)
    print(f"FM24 persons: {len(rec):,} | {stats} → {path}")


if __name__ == "__main__":
    main()
