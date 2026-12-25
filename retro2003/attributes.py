"""
attributes.py
Player attributes of a country file: the values other versions have for them (anchors) and the REPAIRS of what the file
has wrong or lacks. Called by fm24_layer in every build. The repairs correct data; they do not judge it: a value that is
possible stays as the retro database has it (changing those is extras/player_balancing, off by default).

Anchor of an attribute: FM13 (player record of people_db.dat, matched in <country>_fm13.json), else FM 2008's own database
(<country>_fm08.json, fm08_db_reader), when it names 10 or more attributes of the player (user 2026-12-23; the 2007/08 retro
XML between the two was retired on 2026-12-24). Its CA / PA are of 2007/08 and are not used.

Repairs (user 2026-12-23), players only:
    - an attribute no record names, or 0 → the anchor's value. Also for a base person: left alone, Piqué and Busquets came
      out with attributes the game had drawn
    - 100 or more is a typing error of the port ('131', '1113') → the anchor's value
    - 21 to 99 → 20 (the game cuts it: Messi's acceleration 22)
    - no anchor → nothing is changed
    - a PA no record names: for a base person (Messi) the one of the port's day-one save; a created person's is a number the
      game drew (Onwuachi 187, FM13 115) → stays empty
    - goalkeeping attributes only for goalkeepers; hidden attributes and feet are the overlay's matter (fm24_layer)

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

from fmretro import db_profile as DB
from fmretro.readers import fm13 as R
from fmretro.readers.fm13 import FM13_BYTES, FM13_GK_BYTES
from retro2003 import fm13_db_reader as X

MULT = 2 ** 32 + 1
ATTRIBUTES = [*FM13_BYTES, *FM13_GK_BYTES]
HIDDEN = ("PDcy", "PDdt", "PDim", "PDij", "PDvt")          # not repaired or balanced here (the overlay's matter)
POSITIONS = ("Pgoa", "Pdce", "Pdls", "Pdrs", "Pwbl", "Pwbr", "Pdmc", "Pmce", "Pmls", "Pmrs", "Paml", "Pamr", "Pamc", "Pace")
KEY = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                 r'<unsigned id="property" value="(\d+)"')


FM08_MIN = 10              # attributes a player of FM 2008 needs to be an anchor (fewer: a stub of the database), a goalkeeper's
                           # own ones counted; but for the players the 2007/08 XML, with the same few values, already anchored:
FM08_SPARSE = {"3103206", "2441338328690884273", "3159038492112747753", "1868401747377683700", "3267681180303400244",
               "4654"}     # Tonelotto, Redondo, Fagoaga, Benja, Lizoain, Mareggini


def fm13_values(fm13):
    """({file key: {attribute: value}}, {file key: (CA, PA)}) of the matched persons (decoded by fmretro.readers.fm13)."""
    pb = R.load(R.DEFAULT_DB, "people_db.dat")
    play = R.player_records(pb)
    matched = {key: v for key, v in fm13.items() if v.get("fm13_id") and v.get("Phes")}
    able = R.abilities(pb, {v["fm13_id"]: (v.get("Pwes"), v["Phes"]) for v in matched.values()})
    attrs = {}
    for key, v in fm13.items():
        r = play.get(v.get("fm13_id"))
        if r and len(r) == 70 and any(r[16:]):
            attrs[key] = R.attributes(r)
    return attrs, {key: able[v["fm13_id"]] for key, v in matched.items() if v["fm13_id"] in able}


def original(v):
    """The 2003/04 value as the game reads it (see the module docstring)."""
    return 0 if not v or v >= 100 or v < 0 else min(v, 20)


@functools.lru_cache(maxsize=None)
def anchors(country, only13=False):
    """(function file key, attribute → (value or None, "FM13" / "FM 2008"), {file key: (CA, PA)} of FM13, function
    file key → source of the person's anchor or None)."""
    fm13 = json.load(open(DB.src(f"{country}_fm13.json"), encoding="utf-8"))
    attrs13, able13 = fm13_values(fm13)
    path, fm08 = DB.src(f"{country}_fm08.json"), {}
    if os.path.exists(path) and not only13:
        fm08 = json.load(open(path, encoding="utf-8"))
    elif not only13:
        print(f"  FM 2008 attributes: {path} missing - run python -m retro2003.fm08_db_reader {country}")

    @functools.lru_cache(maxsize=None)
    def of08(k):
        v = fm08.get(k) or {}
        d = {a: x for a, x in (v.get("attributes") or {}).items() if 1 <= x <= 20}
        keeper = (v.get("positions") or {}).get("Pgoa", 0) >= 18
        n = len(d) if keeper else sum(a in d for a in FM13_BYTES)
        return d if n >= FM08_MIN or k in FM08_SPARSE else {}

    def value(k, a):
        a13 = attrs13.get(k) or {}
        return (a13[a], "FM13") if a in a13 else (of08(k).get(a), "FM 2008")

    def source(k):
        return "FM13" if attrs13.get(k) else "FM 2008" if of08(k) else None
    return value, able13, source


def file_key(u):
    return str(u // MULT) if u % MULT == 0 else str(u)


def players(out, prop_id, addr_id):
    """({uid: {property: last value}} of the living players with a CA and a birth date, uids the file creates, a
    template record per property, {property id: property})."""
    pid = {prop_id(p): p for p in [*ATTRIBUTES, *HIDDEN, *POSITIONS, "PCAB", "PPAB", "PDlf", "PDri", "Ptyp", "Pdob", "Pfna",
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
    if not all(os.path.exists(DB.src(f"{country}_{x}.json")) for x in ("fm13", "fm08")):
        print("  attribute repairs: skipped, run fm13_db_reader and fm08_db_reader first")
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
