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

FM24 save (optional 3rd argument; a new game on the FM24 database, the country's league loaded): each club's
FM24 rows absent from its FM21 history are stored as "fm24_extra" - the converter then deletes only those
(far fewer changes than clearing and re-adding the list).

Usage: python fm21_club_history.py "<FM21 save.fm>" <country> ["<FM24 save.fm>"]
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
            (y, comp, pos, teams, _b1, _b2, x, play, won, drawn, lost, gf, ga,
             pts) = struct.unpack_from("<HHBBBBiHBBHHHH", dt, 8 + start + 24 * i)
            rows.append({"year": y, "comp_index": comp, "posi": pos + 1, "teams": teams, "play": play,
                         "wins": won, "draw": drawn, "lost": lost, "gfor": gf, "gaga": ga, "poin": pts, "x": x})
        blocks.append(rows)
        k += 4 + 4 * n
    return blocks


def entity_tables(b, ids, start=0, limit=15):
    """Candidate index → id tables ([u32 index][u32 id][u32 id] records) holding some of `ids`."""
    seen, out = set(), []
    for eid in ids[:limit]:
        k = b.find(struct.pack("<II", eid, eid), start)
        tries = 0
        while k >= 0 and tries < 40:
            tries += 1
            if k >= 4 and struct.unpack_from("<I", b, k - 4)[0] <= 1_000_000:   # [index][id][id] record
                t = R.walk_index_table(b, k - 4)
                key = (len(t), next(iter(t.items()), None))
                if t and key not in seen:
                    seen.add(key)
                    out.append(t)
            k = b.find(struct.pack("<II", eid, eid), k + 1)
    return out


def entity_table(b, ids, start=0, pairs=None, prefer_small=False):
    """The candidate table holding most of `ids`; with `pairs` ({index: id} known from the data) the one
    agreeing with most of them (FM24: a larger table also holds the competition ids, with other indices)."""
    def score(t):
        vals = set(t.values())
        agree = sum(1 for i, x in (pairs or {}).items() if t.get(i) == x)
        return agree, sum(1 for x in ids if x in vals), -len(t) if prefer_small else len(t)
    cands = entity_tables(b, ids, start)
    return max(cands, key=score) if cands else {}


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


def delete_record(club_id, r, version=2961):
    """FM21-format row delete (lsop 2) of an FM24 row; the olvl must equal the stored row (orde null: not in
    the save row; the MASTER's matching deletes have it null except a few 2005/2006 rows, kept as the mod's)."""
    lines = ['<integer id="lsop" value="2"/>', '<record id="olvl">', f'\t<unsigned id="year" value="{r["year"]}"/>']
    if r.get("competition") is None:
        lines.append('\t<null id="divi"/>')
    else:
        lines += ['\t<record id="divi">', f'\t\t<integer id="competition" value="{r["competition"]}"/>', "\t</record>"]
    vals = dict(r, maximum_number_teams=r["teams"])
    lines += [f'\t<integer id="{c}" value="{vals[c]}"/>' for c in CLHS_COLUMNS[2:]]
    lines += ['\t<null id="orde"/>', "</record>"]
    return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                      f'\t\t\t<large id="db_unique_id" value="{club_id * MULT}"/>',
                      f'\t\t\t<unsigned id="property" value="{CLHS_PROP}"/>',
                      '\t\t\t<record id="new_value">', *["\t\t\t\t" + x for x in lines], "\t\t\t</record>",
                      f'\t\t\t<integer id="version" value="{version}"/>',
                      f'\t\t\t<integer id="db_random_id" value="{__import__("random").randint(1, 999_999_999)}"/>',
                      "\t\t</record>"])


def plan_deletes(entry):
    """FM24 rows to delete for one club of the json: every FM24-only row after 2001, and older FM24 rows whose
    season the FM21 history has with other content (FM24-only older seasons are kept: real history the
    FM21 database lacked, e.g. 1945/46 Serie A)."""
    years = {r["year"] for r in entry["rows"]}
    return [r for r in entry.get("fm24_extra", []) if r["year"] > 2001 or r["year"] in years]


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save_path, country = sys.argv[1], sys.argv[2].lower()
    fm24_save = sys.argv[3] if len(sys.argv) > 3 else None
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
    comps = entity_table(b, comp_ids, prefer_small=True)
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
    print(f"{len(out)} clubs; no confident block (kept as the mod's deletes): {skipped}")

    if fm24_save:
        add_fm24_extras(out, fm24_save)
    path = os.path.join(BASE_DIR, "output", "fm21", f"{country}_save_club_history.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=0)
    print(f"written {path}")


def row_key(r):
    return tuple(r[k] for k in ROW_KEY)


ROW_KEY = ["year", "posi", "play", "wins", "draw", "lost", "gfor", "gaga", "poin"]


def add_fm24_extras(out, fm24_save):
    """FM24 save (new game, FM24 database): find each club's FM24 block by its rows (every FM21 row up to
    2001 is in FM24 unchanged - Italy: 2,373 of 2,373) and store the FM24 rows absent from the club's FM21
    final history ("fm24_extra": FM24-only seasons 2021-2023, 2002-2020 rows the mod cuts, the odd older
    row) with their FM24 competition id. The converter deletes exactly those rows (olvl = the FM24 row)."""
    blocks = read_blocks(fm24_save)
    where = {}
    for j, rows in enumerate(blocks):
        for r in rows:
            where.setdefault(row_key(r), Counter())[j] += 1
    pairs, found = {}, {}
    for c, x in out.items():
        cnt = Counter(j for r in x["rows"] for j in where.get(row_key(r), ()))
        if not cnt:
            continue
        j, n = cnt.most_common(1)[0]
        if n < 0.9 * len(x["rows"]):
            continue
        found[c] = j
        by_key = {row_key(r): r for r in x["rows"]}
        for r in blocks[j]:
            if row_key(r) in by_key and by_key[row_key(r)]["competition"] is not None:
                pairs[r["comp_index"]] = by_key[row_key(r)]["competition"]
    b24 = R.load_game_db(fm24_save)
    comps = entity_table(b24, sorted(set(pairs.values())), pairs=pairs, prefer_small=True)
    agree = sum(1 for i, cid in pairs.items() if comps.get(i) == cid)
    print(f"FM24 save: {len(blocks)} blocks, {len(found)} clubs found; competition table {len(comps)} "
          f"({agree}/{len(pairs)} known indices agree)")
    stat = Counter()
    for c, j in found.items():
        mine = {row_key(r) for r in out[c]["rows"]}
        extra = []
        for r in blocks[j]:
            if row_key(r) in mine:
                continue
            r = dict(r)
            r["competition"] = comps.get(r.pop("comp_index"))
            extra.append(r)
            stat["<=2001" if r["year"] <= 2001 else "2002-2020" if r["year"] <= 2020 else ">=2021"] += 1
        out[c]["fm24_block"], out[c]["fm24_extra"] = j, extra
    print("FM24-only rows to delete:", dict(stat), "| clubs without an FM24 block:",
          sorted(set(out) - set(found)))


if __name__ == "__main__":
    main()
