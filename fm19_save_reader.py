"""
fm19_save_reader.py
Person data from the FM19 save of the original 2003/04 retro database (MadScientistFM; the save the FM19 editor
file corresponds to). Source for the 2003/04 work (reference/merge_rules.md): fields the later ports lost
(Totti's history, weight...), names / birth dates of the FM19 persons that are orphaned in the FM23 file, and
FM19 values of player / real-world fields.

Usage: python fm19_save_reader.py [<FM19 save .fm>]      (default: the 2003 profile's validation_save)
    writes output/2003/src/fm19_save_persons.json   {FM19 person id: {...}}

Format (2026-12-06): zlib container version 07 (fm17_save_reader.load_file); game_db.dat holds the database WITH
the patch applied (Totti born 1991 = the mod's 1976 + 15, FM19 starts in 2018). Person trailers
[u32 index][u32 id][u32 id] as FM17 (fm17_save_reader.walk_persons: 120,475 persons). The person record is the
FM21 layout (fm21_save_reader.decode) except weight / height at +116 / +118 (FM21 +119 / +121). Checked against
the values the FM19 XML sets (MadScientist's edits, last value per property): CA 5054/5054, PA 4201/4202,
height 3254/3255, weight 3206/3208, personality (DOB + 13..20) ~99.6%, positions 97-99%, non-CA attributes
~99.9% except bravery PDbr 1972/2725 and leadership PDld 2061/3129 (open). CA-weighted attributes are stored
5 x editor + d as in FM21 (d constant for 2,383 of 3,051 checked persons). Lookup tables (nation, club,
person index → id) are not resolved yet: relations and nationality keep the save indexes.
"""

import json
import os
import sys
from collections import defaultdict

import db_profile as DB
import fm17_save_reader as F
import fm21_save_reader as R

FM19_WEIGHT, FM19_HEIGHT = 116, 118


class _NoTable(dict):
    def get(self, k, d=None):
        return None


def read(save_path):
    b = F.load_file(save_path, "game_db.dat")
    names = R.find_name_tables(b)
    recs = F.walk_persons(b, names)
    tables = defaultdict(_NoTable)
    out = {}
    for pid, (s, e, _) in recs.items():
        r = b[s:e]
        try:
            d = R.decode(r, names, tables)
        except Exception as ex:          # a record the FM21 layout does not fit: keep the id, flag it
            out[pid] = {"rtype": r[0], "error": type(ex).__name__}
            continue
        for k in ("Pnti", "Pcbi", "contract"):
            d.pop(k, None)
        if r[0] in (2, 3) and len(r) > 125:
            d["Pwes"], d["Phes"] = r[FM19_WEIGHT], r[FM19_HEIGHT]
            for k in ("PkCA", "PkPA", "PnrI"):     # FM21 offsets, not checked in FM19
                d.pop(k, None)
        out[pid] = d
    return out


def main():
    save = sys.argv[1] if len(sys.argv) > 1 else DB.P.get("validation_save")
    if not save:
        sys.exit("no FM19 save: give its path or use FM_DB=2003")
    persons = read(save)
    path = DB.src("fm19_save_persons.json")
    json.dump(persons, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    named = sum(1 for p in persons.values() if p.get("Psna"))
    print(f"FM19 persons: {len(persons):,} ({named:,} with identity) → {path}")


if __name__ == "__main__":
    main()
