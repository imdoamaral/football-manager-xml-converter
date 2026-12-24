"""
attributes.py
Player attributes of a country file: the values other versions have for them (anchors) and the REPAIRS of what the file
has wrong or lacks. Called by fm24_layer in every build. The repairs correct data; they do not judge it: a value that is
possible stays as the retro database has it (changing those is extras/player_balancing, off by default).

Anchor of an attribute: FM13 (player record of people_db.dat, matched in <country>_fm13.json), else FM07-08
(<country>_fm0708.json; values cached in output/2003/src/fm0708_attributes.json), else - only for a player neither of them
has - FM 2008's own database (<country>_fm08.json, fm08_db_reader), when it names 10 or more of the 36 outfield attributes
(user 2026-12-23). Attributes only: its CA / PA are of 2007/08 and are not used.

Repairs (user 2026-12-23), players only:
    - an attribute no record names, or 0 → the anchor's value. Also for a base person: left alone, Piqué and Busquets came
      out with attributes the game had drawn
    - 100 or more is a typing error of the port ('131', '1113') → the anchor's value
    - 21 to 99 → 20 (the game cuts it: Messi's acceleration 22)
    - no anchor → nothing is changed
    - a PA no record names: for a base person (Messi) the one of the port's day-one save; a created person's is a number the
      game drew (Onwuachi 187, FM13 115) → stays empty
    - goalkeeping attributes only for goalkeepers; hidden attributes and feet are the FM13 / FM07-08 passes' matter

Writes output/2003/fm24/<country>_attribute_repairs.csv (every repaired value).
"""
import collections
import csv
import functools
import glob
import json
import os
import re
import struct

import numpy as np

from fmretro import db_profile as DB
from retro2003 import fm13_db_reader as X

MULT = 2 ** 32 + 1
# byte of FM13's 70-byte player record (docs/formats/fm13_database.md)
FM13_BYTES = {
    "PDcr": 16, "PDdr": 17, "PDfn": 18, "PDhd": 19, "PDls": 20, "PDmr": 21, "PDmv": 22, "PDps": 23, "PDpn": 24,
    "PDtk": 25, "PDvs": 26, "PDan": 33, "PDdc": 34, "PDpt": 36, "PDft": 38, "PDtc": 39, "PDfl": 42, "PDcs": 43,
    "PDtm": 44, "PDwr": 45, "PDlt": 46, "PDac": 50, "PDfk": 51, "PDst": 52, "PDsm": 53, "PDpc": 54, "PDjm": 55,
    "PDld": 56, "PDbl": 58, "PDbr": 59, "PDag": 61, "PDal": 62, "PDnf": 66, "PDde": 67, "PDcp": 68, "PDcc": 69}
FM13_GK_BYTES = {"PDhn": 27, "PDae": 28, "PDca": 29, "PDcm": 30, "PDkc": 31, "PDth": 32, "PDoo": 35, "PDrf": 37,
                 "PDec": 47, "PDro": 48, "PDtp": 49}
ATTRIBUTES = [*FM13_BYTES, *FM13_GK_BYTES]
POSITIONS = ("Pgoa", "Pdce", "Pdls", "Pdrs", "Pwbl", "Pwbr", "Pdmc", "Pmce", "Pmls", "Pmrs", "Paml", "Pamr", "Pamc", "Pace")
KEY = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                 r'<unsigned id="property" value="(\d+)"')


FM08_MIN = 10              # attributes of the 36 a player of FM 2008 needs to be an anchor (fewer: a stub of the database)


def fm13_values(fm13):
    """({file key: {attribute: value}}, {file key: (CA, PA)}) of the matched persons. CA / PA: the player block of
    heights_weights, +11 / +13 i16; the block is accepted when its weight and height are the person's."""
    pb = X.load(X.DEFAULT_DB, "people_db.dat")
    t = X.find_table(pb, 70)
    play = {struct.unpack_from("<I", pb, pos + 4)[0]: pb[t[i - 1] + 12:pos] for i, pos in t.items() if i - 1 in t}
    block = {}
    for m in re.finditer(rb"\x10\x27\x00\x00\x10\x27", pb):
        k = m.start() - 28
        if k >= 0 and pb[k + 4] == 2:
            block.setdefault(struct.unpack_from("<I", pb, k)[0],
                             struct.unpack_from("<hh", pb, k + 11) + struct.unpack_from("<HH", pb, k + 39))
    # person index of an id: a record ends with [u32 index][id][id]; one scan of the file for every id
    ids, index = {v.get("fm13_id") for v in fm13.values()} - {None}, collections.defaultdict(set)
    want = np.array(sorted(ids), "<u4")
    for o in range(4):
        z = np.frombuffer(pb, "<u4", (len(pb) - o) // 4, o)
        k = np.nonzero(z[1:-1] == z[2:])[0]
        k = k[np.isin(z[k + 1], want)]
        for i, pid in zip(z[k].tolist(), z[k + 1].tolist()):
            index[pid].add(i)
    attrs, able = {}, {}
    for key, v in fm13.items():
        pid = v.get("fm13_id")
        r = play.get(pid)
        if r and len(r) == 70 and any(r[16:]):
            attrs[key] = {a: r[j] for a, j in {**FM13_BYTES, **FM13_GK_BYTES}.items() if 1 <= r[j] <= 20}
        if not pid or not v.get("Phes"):
            continue
        found = {block[i][:2] for i in index[pid] if i in block and block[i][2:] == (v.get("Pwes"), v.get("Phes"))}
        if len(found) == 1:
            able[key] = found.pop()
    return attrs, able


def fm0708_values():
    """{FM07-08 uid: {attribute: value}}, cached."""
    from retro2003 import fm0708_reader as F
    path = DB.src("fm0708_attributes.json")
    if not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(F.SOURCE):
        F.GROUP_OF.update({a: "attributes" for a in ATTRIBUTES})
        d = {str(u): {a: x for a, x in p["vals"].items() if a in ATTRIBUTES and 1 <= x <= 20}
             for u, p in F.read(F.SOURCE).items()}
        json.dump({u: v for u, v in d.items() if v}, open(path, "w", encoding="utf-8"))
    return json.load(open(path, encoding="utf-8"))


def original(v):
    """The 2003/04 value as the game reads it (see the module docstring)."""
    return 0 if not v or v >= 100 or v < 0 else min(v, 20)


@functools.lru_cache(maxsize=None)
def anchors(country):
    """(function file key, attribute → (value or None, "FM13" / "FM07-08" / "FM 2008"), {file key: (CA, PA)} of FM13, function
    file key → source of the person's anchor or None)."""
    fm13 = json.load(open(DB.src(f"{country}_fm13.json"), encoding="utf-8"))
    fm07 = json.load(open(DB.src(f"{country}_fm0708.json"), encoding="utf-8"))
    attrs13, able13 = fm13_values(fm13)
    path, fm08 = DB.src(f"{country}_fm08.json"), {}
    if os.path.exists(path):
        fm08 = json.load(open(path, encoding="utf-8"))
    else:
        print(f"  FM 2008 attributes: {path} missing - run python -m retro2003.fm08_db_reader {country}")
    attrs07 = fm0708_values()

    def of07(k):
        return attrs07.get(str((fm07.get(k) or {}).get("fm0708_uid"))) or {}

    def of08(k):
        d = (fm08.get(k) or {}).get("attributes") or {}
        return {a: x for a, x in d.items() if 1 <= x <= 20} if sum(a in d for a in FM13_BYTES) >= FM08_MIN else {}

    def value(k, a):
        a13 = attrs13.get(k) or {}
        if not a13 and not of07(k):
            return of08(k).get(a), "FM 2008"
        return (a13[a], "FM13") if a in a13 else (of07(k).get(a), "FM07-08")

    def source(k):
        return "FM13" if attrs13.get(k) else "FM07-08" if of07(k) else "FM 2008" if of08(k) else None
    return value, able13, source


def file_key(u):
    return str(u // MULT) if u % MULT == 0 else str(u)


def players(out, prop_id, addr_id):
    """({uid: {property: last value}} of the living players with a CA and a birth date, uids the file creates, a
    template record per property, {property id: property})."""
    pid = {prop_id(p): p for p in [*ATTRIBUTES, *POSITIONS, "PCAB", "PPAB", "PDlf", "PDri", "Ptyp", "Pdob", "Pfna",
                                   "Psna", "Pcna", "DELE"]}
    val = re.compile(r'<(?:integer|unsigned|string|boolean) id="new_value" value="([^"]*)"')
    day = re.compile(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"')
    who, created, tpl = collections.defaultdict(dict), set(), {}
    for r in out:
        if f'value="{addr_id}"' in r[:400]:
            created.add(int(re.findall(r'db_unique_id" value="(\d+)"', r)[-1]))
            continue
        m = KEY.search(r[:400])
        p = pid.get(m.group(2)) if m else None
        if not p:
            continue
        d = who[int(m.group(1))]
        if p == "Pdob":
            v = day.search(r)
            d[p] = (int(v.group(3)) - X.FILE_SHIFT, int(v.group(2)), int(v.group(1))) if v else None
            continue
        v = val.search(r)
        if not v or (not v.group(1) and p not in ("Pfna", "Psna", "Pcna")):
            d[p] = 0
        elif p in ("Pfna", "Psna", "Pcna", "DELE"):
            d[p] = v.group(1)
        else:
            d[p] = int(v.group(1))
            if re.search(r'<(?:integer|unsigned|string) id="odvl"', r) or p not in tpl:
                tpl[p] = r
    return ({u: d for u, d in who.items() if not d.get("DELE") and d.get("Ptyp") != 1 and d.get("PCAB") and d.get("Pdob")},
            created, tpl, pid)


def display_name(d):
    return d.get("Pcna") or " ".join(x for x in (d.get("Pfna"), d.get("Psna")) if x)


def replace_values(out, new, tpl, pid, from_template):
    """The records with new = {uid: {property: value}}: the old records of a changed property are dropped, one set
    record is written."""
    res = []
    for r in out:
        m = KEY.search(r[:400])
        if m and pid.get(m.group(2)) in new.get(int(m.group(1)), {}):
            continue
        res.append(r)
    return res + [from_template(tpl[p], u, x) for u, vals in new.items() for p, x in vals.items()]


def write_csv(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["uid", "name", "born", "property", "original", "reference", "source", "new"])
        w.writerows(sorted(rows, key=lambda r: (r[1], r[0])))


def repair(country, out, stats, prop_id, from_template, addr_id):
    """The file's records with the repairs of the module docstring."""
    if not all(os.path.exists(DB.src(f"{country}_{x}.json")) for x in ("fm13", "fm0708")):
        print("  attribute repairs: skipped, run fm13_db_reader and fm0708_reader first")
        return out
    value, _, _ = anchors(country)
    who, created, tpl, pid = players(out, prop_id, addr_id)
    saves = {}
    for p in glob.glob(DB.src("*_fm23_persons.json")):
        saves.update(json.load(open(p, encoding="utf-8")))
    new, rows = collections.defaultdict(dict), []
    for u, d in who.items():
        k, name, born = file_key(u), display_name(d), d["Pdob"][0]
        keeper = (d.get("Pgoa") or 0) >= 18
        for a in ATTRIBUTES:
            ref, source = value(k, a)
            if not ref or (a in FM13_GK_BYTES and not keeper):
                continue
            old = d.get(a) or 0
            x = original(old) or ref
            if x != old:
                new[u][a] = x
                rows.append((u, name, born, a, old, ref, source, x))
                kind = "above 20 → 20" if 20 < old < 100 else "typing error (100 or more) → anchor" if old else \
                       "missing → anchor" + ("" if a in d or u in created else " (base person)")
                stats[f"attribute repairs: {kind}"] += 1
        if not d.get("PPAB") and u % MULT == 0:
            pa = (saves.get(k) or {}).get("PPAB") or 0
            if pa:
                new[u]["PPAB"] = pa
                rows.append((u, name, born, "PPAB", 0, "", "port's save", pa))
                stats["attribute repairs: missing PA → the port's save"] += 1
    write_csv(DB.out(f"{country}_attribute_repairs.csv"), rows)
    return replace_values(out, new, tpl, pid, from_template)
