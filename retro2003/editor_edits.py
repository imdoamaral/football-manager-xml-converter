"""Capture the user's manual edits made in the FM24 editor on top of a country file (2026-12-16).

The user imports <country>_fm24_final.xml over the default FM24 database, edits persons by hand (attribute
calibration, positions...) and saves the database as XML. The editor writes back EVERY record of the file
(some re-serialised: extra <unsigned id="id"> tags) plus one record per edit; persons the file creates are
renumbered (same high 32 bits of the uid, new entity id). This script finds the edits and stores them in
reference/2003/manual_edits/<country>.csv; fm24_layer.manual_edits applies them LAST, after every overlay
(the user's value wins over FM13 / FM19 / the port), as a replace: the file's records of that property for the
person are dropped and one set record with the user's value is written - no extra change in the database.

Usage: python -m retro2003.editor_edits <country> "<editor-saved XML>" "<file the user imported>"
    The third argument must be the build the user imported (compare by content, db_random_id ignored: a later
    build has other random ids). Keep a copy of each build handed to the user.

Rules: an edit = a person record of the editor file with no identical record in the imported file. Scalar
properties only (attributes, CA / PA, personality, positions, weight, booleans...); list edits (relations,
history rows) are reported, not captured. A property edited twice: the last value (user 2026-12-16). Rows
already in the csv for the same person and property are replaced.
"""
import collections
import csv
import datetime
import os
import re
import sys

from fmretro import db_profile as DB

MULT = 2 ** 32 + 1
REC = re.compile(r"\t\t<record>.*?\n\t\t</record>", re.S)
UID = re.compile(r'db_unique_id" value="(\d+)"')
PROP = re.compile(r'<unsigned id="property" value="(\d+)"')
SCALAR = re.compile(r'<(integer|string|unsigned|boolean) id="new_value" value="([^"]*)"')
ODVL = re.compile(r'<(?:integer|string|unsigned|boolean) id="odvl" value="([^"]*)"')
NAME_PROPS = {int.from_bytes(n.encode(), "big"): n for n in ("Pfna", "Psna", "Pcna")}
FIELDS = ["uid", "person_id", "name", "property", "value", "type", "before", "edited_file", "captured"]


def csv_path(country):
    return DB.ref("manual_edits", f"{country}.csv")


def load(country):
    p = csv_path(country)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def norm(r):
    r = re.sub(r'\s*<unsigned id="id" value="\d+"/>', "", r)
    return re.sub(r'\s*<integer id="db_random_id" value="-?\d+"/>', "", r)


def pname(n):
    return n.to_bytes(4, "big").decode("latin1")


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    country, edited, base = sys.argv[1].lower(), sys.argv[2], sys.argv[3]
    a = REC.findall(open(base, encoding="utf-8").read())
    b = REC.findall(open(edited, encoding="utf-8").read())
    have = collections.Counter(norm(r) for r in a)
    by_hi, names = {}, collections.defaultdict(dict)
    for r in a:
        if '<integer id="database_table_type" value="1"/>' not in r[:120]:
            continue
        m = UID.search(r)
        if not m:
            continue
        u = int(m.group(1))
        by_hi.setdefault(u >> 32, u)
        p = PROP.search(r)
        if p and int(p.group(1)) in NAME_PROPS:
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v:
                names[u][NAME_PROPS[int(p.group(1))]] = v.group(1)
    edits, first, skipped = {}, {}, collections.Counter()
    for r in b:
        n = norm(r)
        if have[n] > 0:
            have[n] -= 1
            continue
        if '<integer id="database_table_type" value="1"/>' not in r[:120]:
            skipped["not a person record (re-serialised club / kit records)"] += 1
            continue
        u, p = UID.search(r), PROP.search(r)
        if not u or not p:
            skipped["no uid / property"] += 1
            continue
        u = by_hi.get(int(u.group(1)) >> 32)
        if u is None:
            skipped["person not in the imported file"] += 1
            continue
        s = SCALAR.search(r)
        if not s or '<integer id="lsop"' in r:
            skipped[f"list edit, not captured: {pname(int(p.group(1)))}"] += 1
            continue
        k = (u, pname(int(p.group(1))))
        o = ODVL.search(r)
        first.setdefault(k, o.group(1) if o else "")
        edits[k] = (s.group(2), s.group(1))           # the last edit wins
    today = datetime.date.today().isoformat()
    rows = {(int(x["uid"]), x["property"]): x for x in load(country)}
    for (u, prop), (val, typ) in edits.items():
        d = names.get(u, {})
        rows[(u, prop)] = {"uid": u, "person_id": u & 0xFFFFFFFF,
                           "name": d.get("Pcna") or f"{d.get('Pfna', '')} {d.get('Psna', '')}".strip(),
                           "property": prop, "value": val, "type": typ, "before": first[(u, prop)],
                           "edited_file": os.path.basename(edited), "captured": today}
    p = csv_path(country)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for k in sorted(rows, key=lambda k: (rows[k]["name"], k[1])):
            w.writerow(rows[k])
    print(f"{len(edits):,} edits of {len({u for u, _ in edits})} persons captured; csv {len(rows):,} rows → {p}")
    for k, n in sorted(skipped.items()):
        print(f"  skipped - {k}: {n}")


if __name__ == "__main__":
    main()
