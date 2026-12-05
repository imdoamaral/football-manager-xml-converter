"""
save_club_nations.py
Club → nation of every club in the FM21 save, for the person ownership rule of split_fm_xml.py
(the 2001/02 club decides which file creates a person; clubs of nations without a configured competition
— Serbia, Belgium, Switzerland… — have no nation in the MASTER).

Save club record: [u32 index][u32 id][u32 id] 00 [u32 nation index at +13] ff ff ff ff [u32 +21] [u32 +25].
+13 is the nation (Barcelona: +13/+25 Spain, +21 another index); when +13 is not a nation index, +25 then
+21 are used. Nation index → id from the save's nation table, anchored on the (index, id) pairs of the
decoded persons (output/fm21/*_save_persons.json). Checked 2026-12-05 against the FM21 league rosters of
Italy and Spain: 435 of 438 clubs right (Vicenza, Vis Pesaro, Xerez wrong) - split_fm_xml.py uses the
configured competitions first and this table only as a fallback.

Usage: python save_club_nations.py ["<FM21 save .fm>"]  → output/fm21/save_club_nations.json
"""

import glob
import json
import os
import struct
import sys

import fm21_club_history as CH
import fm21_save_reader as R

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SAVE = os.path.join(BASE_DIR, "anexos-claude", "The 2001 02 DB v5.fm")
OUT_PATH = os.path.join(BASE_DIR, "output", "fm21", "save_club_nations.json")


def build(save_path):
    pairs = []
    for path in glob.glob(os.path.join(BASE_DIR, "output", "fm21", "*_save_persons.json")):
        for p in json.load(open(path, encoding="utf-8")).values():
            if p.get("Pnti") and p.get("Pnti_index") is not None:
                pairs.append((p["Pnti_index"], p["Pnti"]))
    if not pairs:
        sys.exit("no output/fm21/*_save_persons.json: run fm21_save_reader.py for a country first")
    b = R.load_game_db(save_path)
    nations = R.table_from_pairs(b, pairs)
    roster_ids = []
    for path in glob.glob(os.path.join(BASE_DIR, "reference", "rosters", "*.json")):
        roster_ids += [int(x) for cl in json.load(open(path, encoding="utf-8")).get("fm21", {}).values() for x in cl]
    clubs = CH.entity_table(b, sorted(set(roster_ids)))
    out, pos = {}, 0
    for i in sorted(clubs):
        k = b.find(struct.pack("<III", i, clubs[i], clubs[i]), pos)
        if k < 0:
            continue
        pos = k
        for off in (13, 25, 21):
            ni = struct.unpack_from("<I", b, k + off)[0]
            if ni in nations:
                out[str(clubs[i])] = nations[ni]
                break
    print(f"nation table: {len(nations)} | club table: {len(clubs):,} | clubs with a nation: {len(out):,}")
    return out


def load():
    """{club id (int): nation id} from the cache, {} when it was not built."""
    if not os.path.exists(OUT_PATH):
        return {}
    return {int(k): v for k, v in json.load(open(OUT_PATH, encoding="utf-8")).items()}


if __name__ == "__main__":
    data = build(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SAVE)
    json.dump(data, open(OUT_PATH, "w", encoding="utf-8"))
    print(f"written {OUT_PATH}")
