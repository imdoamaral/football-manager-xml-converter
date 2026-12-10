"""
fm23_history.py
Player history of the FM23 day-one save (2003/04 database, port applied) for the persons the FM24 layer leaves
without pre-2003 rows (part 2 of the recovery, 2026-12-10).

Usage: python fm23_history.py "<FM23 day-one save .fm>" <country>
    reads  output/2003/src/<country>_history_missing.json   (fm24_layer: persons cleared, no FM19 block)
           output/2003/src/<country>.xml                     (port: Pcti club, Plhs row deletes)
           output/2003/src/fm19_history_blocks.json          (FM19 blocks of known persons: anchors)
    writes output/2003/src/<country>_fm23_history.json       {person id: {"block", "evidence", "rows"}}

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

import db_profile as DB
import fm21_club_history as H
import fm21_save_reader as R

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


def anchors(blocks, index):
    """(person index, block) pairs from the FM19 blocks of known persons, increasing in both."""
    inv = collections.defaultdict(set)
    for j, rows in enumerate(blocks):
        for r in rows:
            inv[(r["year"], r["Ttea"])].add(j)
    h = json.load(open(DB.src("fm19_history_blocks.json"), encoding="utf-8"))
    pairs = []
    for pid, bj in h["assigned"].items():
        u = int(pid) * MULT
        keys = {(r["year"], r["Ttea"]) for r in h["blocks"][bj] if r["year"] <= 2002}
        if u not in index or len(keys) < 3:
            continue
        c = collections.Counter(j for k in keys for j in inv.get(k, ())).most_common(2)
        if c and c[0][1] >= 3 and c[0][1] >= 0.6 * len(keys) and (len(c) == 1 or c[0][1] > c[1][1]):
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
    index = {u: struct.unpack_from("<I", b, e)[0] for u, (s, e) in R.walk_person_records(b, ANCHOR).items()}
    A, n_pairs = anchors(blocks, index)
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


if __name__ == "__main__":
    main()
