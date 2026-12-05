"""
fm21_club_history.py
Club league history (the FM editor's "Historial" of a club, Clhs) from an FM21 save, for the clubs of a
country file whose history the mod cuts (Clhs row deletes) → output/fm21/<country>_save_club_history.json.

Why: the mod deletes the FM21 rows 2002-2020 row by row; FM24 has other rows (2021-2023 that FM21 never had,
years whose content FM24 corrected) that survive. With the FM21 final rows the converter can clear the FM24
list and add them back: the result equals the FM21 editor (mod loaded).

Save format (FM21, reverse-engineered 2026-12-05):
  tc_league_history_dt.cmt: header 8 bytes, then 24-byte rows
      u16 year (season end: 2001 = 2000/01), u16 competition INDEX, u8 position (0 = first), u8 teams,
      u8 u8 (0), i32 (mostly -1, unknown), u16 played, u8 won, u8 drawn, u16 lost, u16 goals for,
      u16 goals against, u16 points.  Checked: Roma 2000/01 = 1st, 22-9-3, 68-33, 75 pts; Celtic 0/97.
  tc_league_history_ls.dat: u32 count at 12, then per block [u32 n][n u32]: block = n rows from the first
      value (dt offset). Blocks follow the club table index order, one per club WITH history (no club id
      stored; the 'has history' flag in the club record was not located reliably).
  Competition table in game_db: [u32 index][u32 id][u32 id] records (index 22 → 32 Serie A).
Block → club: monotonic alignment of the blocks the mod cut (last season 2001 or earlier) with the clubs
that have Clhs deletes anywhere in the MASTER (all countries), the club index gap >= the block gap between
consecutive matches. Validated on the 16 Serie A 2000/01 clubs identified by their statistics (all correct).
Only matches whose block ends in 2000/2001 are kept (a cut history ends at 2001).

Usage: python fm21_club_history.py "<save.fm>" <country>
"""

import json
import os
import re
import struct
import sys
from collections import Counter

import fm21_save_reader as R

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MULT = 2 ** 32 + 1
CLHS_PROP = "1131178099"
MASTER_CANDIDATES = [os.path.join(BASE_DIR, "The 2001 02 DB MASTER.xml"),
                     os.path.join(BASE_DIR, "anexos-claude", "The 2001 02 DB MASTER.xml")]


def records(path):
    buf = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("\t\t<record>"):
                buf = [line]
            elif buf:
                buf.append(line)
                if line.startswith("\t\t</record>"):
                    yield "".join(buf)
                    buf = []


def clhs_clubs(path):
    """Base club ids with Clhs row deletes in an XML (country file or MASTER) → {club id: n deletes}."""
    out = Counter()
    for r in records(path):
        if f'property" value="{CLHS_PROP}"' in r and 'lsop" value="2"' in r:
            u = int(re.search(r'db_unique_id" value="(\d+)"', r).group(1))
            if u % MULT == 0:
                out[u // MULT] += 1
    return out


def read_blocks(save_path):
    files, d = R.read_container(save_path)
    ls = R.extract(d, files["tc_league_history_ls.dat"])
    dt = R.extract(d, files["tc_league_history_dt.cmt"])
    blocks, k = [], 16
    for _ in range(struct.unpack_from("<I", ls, 12)[0]):
        n = struct.unpack_from("<I", ls, k)[0]
        start = struct.unpack_from("<I", ls, k + 4)[0] if n else 0
        rows = []
        for i in range(n):
            (y, comp, pos, teams, _b1, _b2, _x, play, won, drawn, lost, gf, ga,
             pts) = struct.unpack_from("<HHBBBBiHBBHHHH", dt, 8 + start + 24 * i)
            rows.append({"year": y, "comp_index": comp, "posi": pos + 1, "teams": teams, "play": play,
                         "wins": won, "draw": drawn, "lost": lost, "gfor": gf, "gaga": ga, "poin": pts})
        blocks.append(rows)
        k += 4 + 4 * n
    return blocks


def entity_table(b, ids, start=0):
    """index → id table ([u32 index][u32 id][u32 id] records) holding most of `ids`."""
    best = {}
    for eid in ids[:15]:
        k = b.find(struct.pack("<II", eid, eid), start)
        tries = 0
        while k >= 0 and tries < 40:
            tries += 1
            if k < 4 or struct.unpack_from("<I", b, k - 4)[0] > 1_000_000:   # not an [index][id][id] record
                k = b.find(struct.pack("<II", eid, eid), k + 1)
                continue
            t = R.walk_index_table(b, k - 4)
            if sum(1 for x in ids if x in set(t.values())) > sum(1 for x in ids if x in set(best.values())):
                best = t
            if sum(1 for x in ids if x in set(best.values())) >= 0.9 * len(ids):
                return best
            k = b.find(struct.pack("<II", eid, eid), k + 1)
    return best


def align(club_index_with_deletes, cut_blocks, window=40):
    """Monotonic matching: club indices D (sorted) with block indices E (sorted); the club gap between
    consecutive matches >= the block gap (clubs without history are skipped, blocks are not)."""
    D, E = club_index_with_deletes, cut_blocks
    f, back = {}, {}
    for a in range(len(D)):
        for e in range(len(E)):
            off = D[a] - E[e]
            if off < 0:
                continue
            best = (1, None)
            for a2 in range(max(0, a - window), a):
                for e2 in range(max(0, e - window), e):
                    v = f.get((a2, e2))
                    if v and D[a2] - E[e2] <= off and v + 1 > best[0]:
                        best = (v + 1, (a2, e2))
            f[(a, e)], back[(a, e)] = best
    if not f:
        return {}
    x, out = max(f, key=f.get), {}
    while x:
        out[D[x[0]]] = E[x[1]]
        x = back[x]
    return out


def fourcc(s):
    return int.from_bytes(s.encode("latin1"), "big")


# columns of a Clhs row as the mod writes them (MASTER: a created club's added row, version 2961)
CLHS_COLUMNS = ["year", "divi", "posi", "poin", "play", "wins", "draw", "lost", "gfor", "gaga",
                "maximum_number_teams"]
COLUMN_ID = {c: fourcc(c) for c in CLHS_COLUMNS[:-1]}
COLUMN_ID["maximum_number_teams"] = 1836610669        # as in the MASTER sample


def build_records(club_id, rows, version=2961):
    """FM21-format records (converted to FM24 by convert_to_fm24.py): clear the club's Clhs list, then add
    every row: add (lsop 0) → year first (keeps the row unique) → the numbers → division last; each set names the
    full current row in its olvl (blank row: year 0, divi null, numbers 0, 24 teams, orde null)."""
    uid = club_id * MULT
    rnd = __import__("random")

    def rec(new_value_lines):
        return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                          f'\t\t\t<large id="db_unique_id" value="{uid}"/>',
                          f'\t\t\t<unsigned id="property" value="{CLHS_PROP}"/>',
                          '\t\t\t<record id="new_value">', *["\t\t\t\t" + x for x in new_value_lines],
                          "\t\t\t</record>", f'\t\t\t<integer id="version" value="{version}"/>',
                          f'\t\t\t<integer id="db_random_id" value="{rnd.randint(1, 999_999_999)}"/>',
                          "\t\t</record>"])

    def olvl(st):
        lines = ['<record id="olvl">', f'\t<unsigned id="year" value="{st["year"]}"/>']
        if st["divi"] is None:
            lines.append('\t<null id="divi"/>')
        else:
            lines += ['\t<record id="divi">', f'\t\t<integer id="competition" value="{st["divi"]}"/>', "\t</record>"]
        lines += [f'\t<integer id="{c}" value="{st[c]}"/>' for c in CLHS_COLUMNS[2:]]
        lines += ['\t<null id="orde"/>', "</record>"]
        return lines

    out = [rec(['<integer id="lsop" value="3"/>'])]
    for r in rows:
        st = {"year": 0, "divi": None, **{c: 0 for c in CLHS_COLUMNS[2:-1]}, "maximum_number_teams": 24}
        want = {"year": r["year"], "divi": r.get("competition"), "posi": r["posi"], "poin": r["poin"],
                "play": r["play"], "wins": r["wins"], "draw": r["draw"], "lost": r["lost"], "gfor": r["gfor"],
                "gaga": r["gaga"], "maximum_number_teams": r["teams"] or 24}
        out.append(rec(['<integer id="lsop" value="0"/>']))
        # division LAST: an FM21 competition absent in FM24 then only leaves the division empty (a failed set
        # makes every later set of the row fail - same lesson as the player history club, Nuova Avezzano)
        for c in [x for x in CLHS_COLUMNS if x != "divi"] + ["divi"]:
            if want[c] == st[c]:
                continue
            if c == "divi":
                val = ['<record id="value">', f'\t<integer id="competition" value="{want[c]}"/>', "</record>"]
            else:
                val = [f'<integer id="value" value="{want[c]}"/>']
            out.append(rec([f'<unsigned id="id" value="{COLUMN_ID[c]}"/>', *val,
                            '<integer id="lsop" value="1"/>', *olvl(st)]))
            st[c] = want[c]
    return out


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save_path, country = sys.argv[1], sys.argv[2].lower()
    master = next((p for p in MASTER_CANDIDATES if os.path.exists(p)), None)
    if not master:
        sys.exit("MASTER not found")
    country_xml = os.path.join(BASE_DIR, "output", "fm21", f"{country}.xml")
    want = clhs_clubs(country_xml)
    print(f"{country}: {len(want)} clubs with Clhs deletes")
    print("reading the MASTER's Clhs deletes (all countries)...")
    everywhere = clhs_clubs(master)

    b = R.load_game_db(save_path)
    clubs = entity_table(b, sorted(want))
    inv = {v: k for k, v in clubs.items()}
    print("club table:", len(clubs))
    comp_ids = sorted({int(c) for r in records(country_xml) if f'property" value="{CLHS_PROP}"' in r
                       for c in re.findall(r'id="competition" value="(\d+)"', r)})
    comps = entity_table(b, comp_ids)
    print("competition table:", len(comps))

    blocks = read_blocks(save_path)
    cut = [j for j, rows in enumerate(blocks) if rows and max(r["year"] for r in rows) <= 2001]
    D = sorted(inv[c] for c in everywhere if c in inv)
    match = align(D, cut)
    print(f"blocks: {len(blocks)}, cut by the mod: {len(cut)}, clubs with deletes: {len(D)}, matched: {len(match)}")

    out, skipped = {}, []
    for c in sorted(want):
        j = match.get(inv.get(c))
        rows = blocks[j] if j is not None else []
        if not rows or max(r["year"] for r in rows) < 2000:
            skipped.append(c)
            continue
        for r in rows:
            r["competition"] = comps.get(r.pop("comp_index"))
        out[str(c)] = {"block": j, "rows": rows}
    path = os.path.join(BASE_DIR, "output", "fm21", f"{country}_save_club_history.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=0)
    print(f"written {path}: {len(out)} clubs; no confident block (kept as the mod's deletes): {skipped}")


if __name__ == "__main__":
    main()
