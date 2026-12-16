"""
fm23_history.py
Player history of the FM23 day-one save (2003/04 database, port applied) for the persons the FM24 layer leaves
without pre-2003 rows (part 2 of the recovery, 2026-12-10).

Usage: python -m retro2003.fm23_history "<FM23 day-one save .fm>" <country>
    reads  output/2003/src/<country>_history_missing.json   (fm24_layer: persons cleared, no FM19 block)
           output/2003/src/<country>.xml                     (port: Pcti club, Plhs row deletes)
           output/2003/src/fm19_history_blocks.json          (FM19 blocks of known persons: anchors)
    writes output/2003/src/<country>_fm23_history.json       {person id: {"block", "evidence", "rows"}}
           output/2003/src/<country>_fm19_check.json         FM19 blocks the FM23 save contradicts → FM23 rows
           output/2003/src/<country>_orphans.json            base persons absent from FM23, re-created by the port
Run order: fm24_layer.py (writes the missing list) → fm23_history.py → fm24_layer.py.

Format (2026-12-10): pl_hist_ls.dat = u32 count at +12, then per block [u32 n][n x u32] (first value = block
start in dt); pl_hist_dt.cmt = rows of 40 bytes from +8: [u16 year][u16 year][flag][apps][goals][i32 cash]
[u32 team x2][i32 competition x2][order][3 x (u16 day, u16 year)]. Team / competition are IDS. Blocks are
contiguous and in person-index order (trailer index of the game_db person records, as the FM21 save):
2,317 FM19 blocks matched to FM23 blocks by (year, team) rows - 2,242 in increasing order. "Has history" flag
= bit 3 of the byte 6 before the trailer (2,316 of 2,317), but persons the port changes do not follow it
(game_db is the FM23 BASE; the port's changes live in person_db_changes.cmt, not decoded).
Assignment: the increasing anchors bound each person's blocks (between the anchors before / after its index);
the block with the best evidence wins, needed: rows the port deletes (the port's deletes did not apply in FM23
either: the FM23 rows differ), the 2003 club in the 2002+ rows, continuity (last row at the team of the first
deleted row). Del Piero 8074: Padova 1988-92, Juventus 1993-2002; Pirlo 703963: Brescia, Inter, Reggina, Milan.
Persons with no block between their anchors have no history in the FM23 save (retired in FM23's base:
Helveg, Antonioli).
"""

import bisect
import collections
import json
import re
import struct
import sys
import unicodedata

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from fmretro import fm21_save_reader as R
MULT = 2 ** 32 + 1
ANCHOR = 20178 * MULT            # Ancelotti, walks the FM23 base person table
PLHS_ID = str(int.from_bytes(b"Plhs", "big"))
PCTI_ID = str(int.from_bytes(b"Pcti", "big"))
DATE_SHIFT = 20                  # port dates: real year + 20 (Totti 1976 → 1996)


def read_blocks(files, d):
    ls, dt = R.extract(d, files["pl_hist_ls.dat"]), R.extract(d, files["pl_hist_dt.cmt"])
    blocks, k = [], 16
    for _ in range(struct.unpack_from("<I", ls, 12)[0]):
        n, a = struct.unpack_from("<II", ls, k)
        k += 4 + 4 * n
        rows = []
        for i in range(n):
            p = 8 + a + 40 * i
            rows.append({"year": struct.unpack_from("<H", dt, p)[0], "flag": dt[p + 4], "apps": dt[p + 5],
                         "goals": dt[p + 6], "Ttea": struct.unpack_from("<I", dt, p + 11)[0],
                         "competition": struct.unpack_from("<i", dt, p + 19)[0], "order": dt[p + 27]})
        blocks.append(rows)
    return blocks


def keys(rows):
    return {(r["year"], r["Ttea"]) for r in rows if 1900 < r["year"] <= 2002}


def first_year(rows):
    return min([r["year"] for r in rows if r["year"] > 1900] or [0])


def anchors(blocks, index, h):
    """(person index, block) pairs from the FM19 blocks of known persons, increasing in both. A match whose FM23
    block starts before the person's 13th birthday is a shifted FM19 alignment (Nesta 8432 had Chamot's block:
    Rosario Central 1988 at 12) and is dropped."""
    inv = collections.defaultdict(set)
    for j, rows in enumerate(blocks):
        for r in rows:
            inv[(r["year"], r["Ttea"])].add(j)
    birth = {int(k): int(v) for k, v in h["birth"].items()}
    pairs = []
    for pid, bj in h["assigned"].items():
        u = int(pid) * MULT
        k19 = keys(h["blocks"][bj])
        if u not in index or len(k19) < 3:
            continue
        c = collections.Counter(j for k in k19 for j in inv.get(k, ())).most_common(2)
        if c and c[0][1] >= 3 and c[0][1] >= 0.6 * len(k19) and (len(c) == 1 or c[0][1] > c[1][1]):
            y = first_year(blocks[c[0][0]])
            if int(pid) in birth and y and y - birth[int(pid)] < 13:
                continue
            pairs.append((index[u], c[0][0]))
    pairs.sort()
    tails, tidx, prev = [], [], [-1] * len(pairs)       # longest increasing subsequence of the blocks
    for k, (_, j) in enumerate(pairs):
        p = bisect.bisect_left(tails, j)
        if p == len(tails):
            tails.append(j)
            tidx.append(k)
        else:
            tails[p], tidx[p] = j, k
        prev[k] = tidx[p - 1] if p else -1
    out, k = [], tidx[-1]
    while k >= 0:
        out.append(pairs[k])
        k = prev[k]
    return out[::-1], len(pairs)


def align_all(blocks, index, flagged, A, h):
    """{person id: FM23 block} for every flagged FM23-base person: between two anchors, in order when the counts
    match, else by dynamic programming (similarity to the person's FM19 block, -5 for a block starting before 13;
    persons may own no block, an unowned block costs 0.3). Reliable only where the person has an FM19 block:
    used to CHECK the FM19 alignment, not as a source on its own (Colucci: the DP gave another block)."""
    pid_of = {i: u // MULT for u, i in index.items() if u % MULT == 0}
    birth = {int(k): int(v) for k, v in h["birth"].items()}
    k23 = [keys(r) for r in blocks]
    f23 = [first_year(r) for r in blocks]

    def sim(p, j):
        s = 0.0
        j19 = h["assigned"].get(str(p))
        if j19 is not None:
            k = keys(h["blocks"][j19])
            if k:
                s += 3 * len(k & k23[j]) / len(k)
        if p in birth and f23[j] and f23[j] - birth[p] < 13:
            s -= 5
        return s

    owner = {}
    bounds = [(-1, -1)] + A + [(10 ** 12, len(blocks))]
    for (i1, j1), (i2, j2) in zip(bounds, bounds[1:]):
        if i1 in pid_of:
            owner[j1] = pid_of[i1]
        P = [pid_of.get(i) for i in flagged[bisect.bisect_right(flagged, i1):bisect.bisect_left(flagged, i2)]]
        B = list(range(j1 + 1, j2))
        n, m = len(P), len(B)
        if not n or not m:
            continue
        if n == m and all(p is None or sim(p, b) >= 0 for p, b in zip(P, B)):
            owner.update({b: p for p, b in zip(P, B) if p is not None})
            continue
        D = [[0.0] * (m + 1) for _ in range(n + 1)]
        T = [[0] * (m + 1) for _ in range(n + 1)]
        for j in range(1, m + 1):
            D[0][j], T[0][j] = -0.3 * j, 3
        for i in range(1, n + 1):
            T[i][0] = 1
            for j in range(1, m + 1):
                best, t = D[i - 1][j], 1
                if D[i][j - 1] - 0.3 > best:
                    best, t = D[i][j - 1] - 0.3, 3
                v = D[i - 1][j - 1] + (sim(P[i - 1], B[j - 1]) if P[i - 1] is not None else 0.1)
                if v > best:
                    best, t = v, 2
                D[i][j], T[i][j] = best, t
        i, j = n, m
        while i > 0 and j > 0:
            if T[i][j] == 2:
                if P[i - 1] is not None:
                    owner[B[j - 1]] = P[i - 1]
                i, j = i - 1, j - 1
            elif T[i][j] == 1:
                i -= 1
            else:
                j -= 1
    return {p: j for j, p in owner.items()}


def facts_score(rows, club, by, dele):
    """Port facts a pre-2003 block agrees with: the 2003 club in 2002, continuity (last row at the team of the
    first row the port deletes), minus 2 for a first season before 13."""
    s = 0
    if club and any(r["Ttea"] == club for r in rows if r["year"] == 2002):
        s += 1
    early = [r for r in rows if 1900 < r["year"] < 2003]
    if dele and early and max(early, key=lambda r: r["year"])["Ttea"] == dele[0][1]:
        s += 1
    if by and early and min(r["year"] for r in early) - by < 13:
        s -= 2
    return s


def orphans(country, index):
    """{person id: uid of the port's re-creation} for the base persons of the country file that are NOT in the
    FM23 base (their records, FM19-era layers, applied to nobody in FM23) and that a port-created person with the
    same first name and surname replaces (the FM20 port re-created them: Totti, Roque Junior 3300184, Pelizzoli
    3801694). FM24's base has many of them again: the records brought them back next to the re-creation -
    duplicated players in game (user 2026-12-10: Roque Junior, Kaladze at Milan, Pelizzoli at Roma). Names of
    the base persons: FM19 save (same id). Also returns the absent base persons without a unique re-creation."""
    def norm(x):
        return unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower().strip()
    fn, sn = str(int.from_bytes(b"Pfna", "big")), str(int.from_bytes(b"Psna", "big"))
    rx = re.compile(r'<integer id="database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>'
                    r'\s*<unsigned id="property" value="(\d+)"')
    base, created = set(), collections.defaultdict(dict)
    for r in H.records(DB.src(f"{country}.xml")):
        m = rx.search(r, 0, 400)
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        if u % MULT == 0:
            base.add(u // MULT)
        elif prop in (fn, sn):
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v:
                created[u]["fn" if prop == fn else "sn"] = norm(v.group(1))
    by_name = collections.defaultdict(list)
    for u, c in created.items():
        by_name[(c.get("fn"), c.get("sn"))].append(u)
    f19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))
    out, rest = {}, {}
    for p in sorted(x for x in base if x * MULT not in index):
        v = f19.get(str(p)) or {}
        cands = by_name.get((norm(v.get("Pfna")), norm(v.get("Psna")))) if v.get("Psna") else None
        if cands and len(cands) == 1:
            out[p] = cands[0]
        else:
            rest[p] = "no FM19 name" if not v.get("Psna") else ("several" if cands else "no re-creation")
    return out, rest


def port_facts(country, pids):
    """{person id: (2003 club, birth year, [(year, team) of the rows the port deletes])}."""
    want = {p * MULT: p for p in pids}
    club, born, dele = {}, {}, collections.defaultdict(list)
    for r in H.records(DB.src(f"{country}.xml")):
        m = re.search(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"', r)
        if not m or int(m.group(1)) not in want:
            continue
        p, prop = want[int(m.group(1))], m.group(2)
        if prop == PCTI_ID:
            t = re.search(r'<record id="new_value">.*?id="Ttea" value="(\d+)"', r, re.S)
            club[p] = int(t.group(1)) if t else None
        elif prop == str(int.from_bytes(b"Pdob", "big")):
            d = re.search(r'<date id="new_value" day="\d+" month="\d+" year="(\d+)"', r)
            if d:
                born[p] = int(d.group(1)) - DATE_SHIFT
        elif prop == PLHS_ID and 'lsop" value="2"' in r:
            o = r[r.find('id="olvl"'):]
            y, t = re.search(r'id="year" value="(\d+)"', o), re.search(r'id="Ttea" value="(\d+)"', o)
            if y and t:
                dele[p].append((int(y.group(1)), int(t.group(1))))
    return {p: (club.get(p), born.get(p), sorted(dele.get(p, []))) for p in pids}


def score(rows, club, born, dele):
    s, ev = 0, []
    if {(r["year"], r["Ttea"]) for r in rows} & set(dele):
        s += 3
        ev.append("port-deleted rows")
    if club and any(r["Ttea"] == club for r in rows if r["year"] >= 2002):
        s += 2
        ev.append("2003 club")
    if dele and max(rows, key=lambda r: (r["year"], r["order"]))["Ttea"] == dele[0][1]:
        s += 2
        ev.append("continuity")
    elif dele and any(r["year"] == 2002 and r["Ttea"] == dele[0][1] for r in rows):
        s += 1
        ev.append("2002 at next club")
    ys = [r["year"] for r in rows if r["year"] > 1900]
    if born and ys and not 14 <= min(ys) - born <= 33:
        s -= 3
        ev.append(f"first season at {min(ys) - born}")
    return s, ev


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save_path, country = sys.argv[1], sys.argv[2].lower()
    missing = [int(p) for p in json.load(open(DB.src(f"{country}_history_missing.json"), encoding="utf-8"))]
    files, d = R.read_container(save_path)
    blocks = read_blocks(files, d)
    b = R.load_game_db(save_path)
    recs = R.walk_person_records(b, ANCHOR)
    index = {u: struct.unpack_from("<I", b, e)[0] for u, (s, e) in recs.items()}
    flagged = sorted(index[u] for u, (s, e) in recs.items() if b[e - 6] >> 3 & 1 and b[s] != 16)
    h = json.load(open(DB.src("fm19_history_blocks.json"), encoding="utf-8"))
    A, n_pairs = anchors(blocks, index, h)
    Ai = [i for i, _ in A]
    facts = port_facts(country, missing)
    stats, best = collections.Counter(), {}
    for p in missing:
        if p * MULT not in index:
            stats["not in the FM23 base"] += 1
            continue
        k = bisect.bisect_left(Ai, index[p * MULT])
        j1 = A[k - 1][1] if k else -1
        j2 = A[k][1] if k < len(A) else len(blocks)
        cand = sorted(((score(blocks[j], *facts[p]), j) for j in range(j1 + 1, j2)), key=lambda x: -x[0][0])
        if not cand:
            stats["no block between the anchors (no FM23 history)"] += 1
        elif cand[0][0][0] < 3:
            stats["no block with evidence"] += 1
        elif len(cand) > 1 and cand[1][0][0] == cand[0][0][0]:
            stats["tie"] += 1
        else:
            best[p] = (cand[0][0][0], cand[0][1], cand[0][0][1])
    owner = {}
    for p, (s, j, _) in sorted(best.items(), key=lambda x: -x[1][0]):
        if j in owner:
            stats["block taken by a better match"] += 1
            del best[p]
        else:
            owner[j] = p
    out = {str(p): {"block": j, "evidence": ev, "rows": blocks[j]} for p, (s, j, ev) in best.items()}
    stats["assigned"] = len(out)
    path = DB.src(f"{country}_fm23_history.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=0)
    print(f"FM23 blocks {len(blocks):,}, anchors {len(A):,} of {n_pairs:,} matches; persons {len(missing)}: "
          f"{dict(stats)} → {path}")

    # check of the FM19 blocks the layer writes (same id): against the person's FM23 block (align_all); where
    # they disagree (< 50% of the rows in common) the block the port facts support better wins - FM23 only when
    # strictly better (Nesta: FM19 = Chamot's career, Rosario Central at 12; Schopp kept: FM19 at Brescia 2002)
    base = set()
    for r in H.records(DB.src(f"{country}.xml")):
        m = re.search(r'<integer id="database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"', r)
        if m and int(m.group(1)) % MULT == 0:
            base.add(int(m.group(1)) // MULT)
    block_of = align_all(blocks, index, flagged, A, h)
    birth = {int(k): int(v) for k, v in h["birth"].items()}
    todo = [p for p in base if str(p) in h["assigned"] and p in block_of]
    facts = port_facts(country, todo)
    check, cs = {}, collections.Counter()
    for p in todo:
        r19, r23 = h["blocks"][h["assigned"][str(p)]], blocks[block_of[p]]
        k19, k23 = keys(r19), keys(r23)
        if len(k19 & k23) >= 0.5 * max(1, len(k19 | k23)):
            cs["agree"] += 1
            continue
        club, born, dele = facts[p]
        s19 = facts_score(r19, club, birth.get(p) or born, dele)
        s23 = facts_score(r23, club, birth.get(p) or born, dele)
        if s23 > s19:
            check[str(p)] = {"fm19_block": h["assigned"][str(p)], "fm23_block": block_of[p],
                             "score": [s19, s23], "rows": r23}
            cs["disagree: FM23 rows used"] += 1
        else:
            cs["disagree: FM19 kept"] += 1
    path = DB.src(f"{country}_fm19_check.json")
    json.dump(check, open(path, "w", encoding="utf-8"), indent=0)
    print(f"FM19 blocks checked against FM23: {len(todo)} persons, {dict(cs)} → {path}")

    orph, rest = orphans(country, index)
    path = DB.src(f"{country}_orphans.json")
    json.dump({"replaced": {str(k): str(v) for k, v in orph.items()}, "absent": {str(k): v for k, v in rest.items()}},
              open(path, "w", encoding="utf-8"), indent=0)
    print(f"base persons absent from the FM23 base: {len(orph) + len(rest)} - re-created by the port {len(orph)} "
          f"(records dropped by fm24_layer), {dict(collections.Counter(rest.values()))} → {path}")


if __name__ == "__main__":
    main()
