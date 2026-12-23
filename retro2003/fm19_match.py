"""
fm19_match.py
Match every person of the original FM19 2003/04 database (MadScientistFM) to the person that represents him in
the FM23 port (the conversion base), so that FM19 values can be read for an FM23 person.

Usage: python -m retro2003.fm19_match          (FM_DB=2003; needs output/2003/src/fm19_save_persons.json)
    writes output/2003/src/fm19_fm23_match.json  {FM23 uid: {"fm19": FM19 uid, "how": rule}}

FM19 persons: the live persons of the FM19 save (base, keyed by id) + the persons the FM19 XML creates (ADDR,
random uid; identity from the XML). FM23 persons: the persons the FM23 XML creates (ADDR) or changes, identity =
last value of Pfna / Psna / Pcna / Pdob in the XML (later layers win), else the FM23 save's base record.

Rules, in order (2026-12-06):
  uid      same uid in both and the FM23 side exists (created in the FM23 file, or a base person of the FM23
           save) - checked: surname must agree when both sides have one
  name     FM19 person whose uid has no living FM23 counterpart (orphan: Totti 12230 left the FM23 base and was
           re-created by the FM20 port) → an FM23-created person with the same surname and first/common name and
           birth date + 4 years (the porter shifted every date in the XML text: FM19 starts in 2018, FM23 in 2022)
  dob      same, birth date + 4 and surname only, when exactly one candidate
  name, year +-1   as name, the year one off (the port mis-shifted some re-creations: Lanzaro, Curci; 2026-12-16)
  name + day/month (user 2026-12-16) - the country files' persons still without an FM19 person (identity from
           the built country file, real birth date; FM23 base persons included) → an FM19 person nobody uses
           with the same surname, first name and day / month of birth, any year (Pirlo, Del Piero, Lippi: other
           FM19 id; Materazzi: FM19 year not shifted). Unique on both sides. Review list
           output/2003/fm24/fm19_loose_matches.md; rows marked "REJECTED (user)" there stay out on the next run.
Persons the FM23 file deletes are not targets.
"""

import collections
import json
import re
import sys
import unicodedata

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from fmretro import fm21_save_reader as R
MULT = 2 ** 32 + 1
NAME_PROPS = {"1348890209": "f", "1349742177": "s", "1348693601": "c", "1348759394": "dob"}
ADDR, DELE = "1094992978", "1145392197"
YEAR_SHIFT = 4      # FM19 → FM23 dates (2,595 of 2,666 persons created in FM19 and kept)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def scan_xml(path):
    """uid → {f, s, c, dob}, ADDR-created uids, uids with any non-delete change, uids deleted (last DELE true)."""
    ident = collections.defaultdict(dict)
    created, changed, deleted = set(), set(), {}
    for r in H.records(path):
        m = re.search(r'<unsigned id="property" value="(\d+)"', r)
        if not m:
            continue
        prop = m.group(1)
        if prop == ADDR:
            u = re.findall(r'<large id="db_unique_id" value="(\d+)"', r)
            if u and 'database_table_type" value="1"' in r.split("new_value", 1)[-1]:
                created.add(int(u[-1]))
            continue
        if '<integer id="database_table_type" value="1"/>' not in r[:120]:
            continue
        mu = re.search(r'db_unique_id" value="(\d+)"', r)
        if not mu:              # a few records carry no (or a negative) uid
            continue
        u = int(mu.group(1))
        if prop == DELE:
            deleted[u] = '<boolean id="new_value" value="true"/>' in r
            continue
        changed.add(u)
        key = NAME_PROPS.get(prop)
        if key == "dob":
            d = re.search(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"', r)
            if d:
                ident[u]["dob"] = (int(d.group(3)), int(d.group(2)), int(d.group(1)))
        elif key:
            s = re.search(r'<string id="new_value" value="(.*?)"/>', r)
            if s:
                ident[u][key] = s.group(1)
    return ident, created, changed, {u for u, v in deleted.items() if v}


def base_uids(path):
    """uids of the person records of an FM23 save's game_db (the FM23 BASE database: 331,224 persons)."""
    b = R.load_game_db(path)
    return set(R.walk_person_records(b, 20178 * MULT))     # Ancelotti, a base person in every database


def save_identity(path, wanted):
    """Base persons of an FM23 save: uid → {f, s, c, dob} for the uids in `wanted`."""
    b = R.load_game_db(path)
    names = R.find_name_tables(b)
    recs = R.walk_person_records(b, 20178 * MULT)          # Ancelotti, a base person in every database
    out = {}
    for u in wanted & set(recs):
        s, e = recs[u]
        i = R.locate_identity(b[s:e], *names)
        if i:
            p, f, su, c, _ = i
            day, year = R.struct.unpack_from("<HH", b, s + p)
            d = R.datetime.date(year, 1, 1) + R.datetime.timedelta(days=day - 1)
            out[u] = {"f": names[0].get(f), "s": names[1].get(su), "c": names[2].get(c),
                      "dob": (d.year, d.month, d.day)}
    return out, set(recs)


def main():
    if DB.NAME != "2003":
        sys.exit("FM_DB=2003 only")
    fm19 = {}
    for pid, p in json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8")).items():
        if p.get("Psna") or p.get("Pcna"):
            y, mo, d = map(int, p["Pdob"].split("-"))
            fm19[int(pid) * MULT] = {"f": p.get("Pfna"), "s": p.get("Psna"), "c": p.get("Pcna"), "dob": (y, mo, d)}
    print("reading the FM19 XML (created persons)...")
    id19, created19, _, _ = scan_xml(DB.VALIDATION_XML)
    for u in created19:
        if id19.get(u, {}).get("dob"):
            fm19[u] = id19[u]
    print(f"FM19 persons with identity: {len(fm19):,} ({len(created19):,} created in the FM19 file)")

    print("reading the FM23 XML...")
    id23, created23, changed23, deleted23 = scan_xml(DB.MASTER)
    base23 = {u for u in changed23 if u % MULT == 0}
    print("reading the FM23 save (base persons)...")
    alive_base = base_uids(DB.SAVE)
    # uid targets: persons the FM23 file creates, or base persons alive in the FM23 base, not deleted by the file
    alive = (created23 | alive_base) - deleted23
    # name targets: identity from the FM23 XML only (the FM23 save's base records do not decode with the FM21
    # identity layout: Ancelotti → garbage, 2026-12-06)
    targets = {u: x for u, x in id23.items() if u in created23 and u not in deleted23
               and x.get("dob") and (x.get("s") or x.get("c"))}
    print(f"FM23: {len(alive):,} living persons, {len(targets):,} created ones with identity")

    by_name, by_dob = collections.defaultdict(list), collections.defaultdict(list)
    for u, x in targets.items():
        by_dob[(norm(x.get("s") or x.get("c")), x["dob"])].append(u)
        by_name[(norm(x.get("s") or x.get("c")), norm(x.get("f") or x.get("c")), x["dob"])].append(u)

    match, stats, used = {}, collections.Counter(), collections.Counter()
    for u, p in fm19.items():
        sur = norm(p.get("s") or p.get("c"))
        if u in alive:
            t = id23.get(u, {})
            tsur = norm(t.get("s") or t.get("c"))
            if not tsur or not sur or tsur == sur:
                match[u] = (u, "uid")
                used[u] += 1
                stats["uid"] += 1
            else:
                stats["uid, surname differs"] += 1
            continue
        dob = (p["dob"][0] + YEAR_SHIFT, p["dob"][1], p["dob"][2])
        c = by_name.get((sur, norm(p.get("f") or p.get("c")), dob), [])
        how = "name"
        if len(c) != 1:
            c, how = by_dob.get((sur, dob), []), "dob"
        if not c:       # the port shifted a few re-created persons by one year more / less (Lanzaro, Curci)
            c = [t for y in (-1, 1) for t in by_name.get((sur, norm(p.get("f") or p.get("c")),
                                                          (dob[0] + y, dob[1], dob[2])), [])]
            how = "name, year +-1"
        if len(c) == 1:
            match[u] = (c[0], how)
            used[c[0]] += 1
            stats[how] += 1
        else:
            stats["no match" if not c else "ambiguous"] += 1
    dup = {t for t, n in used.items() if n > 1}
    out = {}
    for u, (t, how) in match.items():
        if t in dup:
            stats["dropped: two FM19 persons → one FM23"] += 1
            continue
        out[str(t)] = {"fm19": str(u), "how": how}
    loose_matches(fm19, out, stats)
    path = DB.src("fm19_fm23_match.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=0)
    print(dict(stats))
    print(f"matched: {len(out):,} FM23 persons → {path}")
    totti = out.get("3965281820113271952")
    print("check Totti (FM23 3965281820113271952):", totti)


def loose_matches(fm19, out, stats):
    """Last rule: surname + first name + day / month, any year, between the country files' unmatched persons and the
    unused FM19 persons (see the module docstring). Adds to `out` and writes the review list."""
    import glob, os
    review = DB.out("fm19_loose_matches.md")
    rejected, kept, shown = set(), [], {}
    if os.path.exists(review):
        for line in open(review, encoding="utf-8"):
            if line.startswith("|") and line.count("|") >= 6:
                shown[line.split("|")[1].strip()] = line.rstrip("\n")
            if "REJECTED (user)" in line and line.startswith("|") and line.count("|") >= 6:
                cells = [c.strip() for c in line.split("|")]
                rejected.add((cells[1], cells[3]))
                kept.append(line.rstrip("\n"))           # kept in the rewritten list
    used19 = {int(v["fm19"]) for v in out.values()}
    key = lambda f, s, c, mo, d: (norm(s or c), norm(f or c), mo, d)
    side19 = collections.defaultdict(list)
    for u, p in fm19.items():
        if u not in used19:
            side19[key(p.get("f"), p.get("s"), p.get("c"), p["dob"][1], p["dob"][2])].append(u)
    from retro2003 import fm13_db_reader as X
    side23 = collections.defaultdict(list)
    for path in glob.glob(DB.src("*.xml")):            # the country files (split), identity from the built file
        country = os.path.basename(path)[:-4]
        if not os.path.exists(DB.out(f"{country}_fm24_final.xml")):
            continue
        for u, (f, sur, c, dob) in X.file_persons(country).items():
            if str(u) in out or not dob or not (sur or c):
                continue
            p = {"Pfna": f, "Psna": sur, "Pcna": c}
            side23[key(f, sur, c, dob.month, dob.day)].append((u, p, dob.year))
    # a pair of the last run stays while its person is still in a built file: the build writes FM13's birth day,
    # which can hide the day / month the pair was found by (Raul Garcia 2225657449266191893, 2026-12-22)
    path = DB.src("fm19_fm23_match.json")
    old = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    built = {str(u) for l in side23.values() for u, _, _ in l}
    for u, m in old.items():
        k23 = str(int(u) // MULT if int(u) % MULT == 0 else u)
        k19 = str(int(m["fm19"]) // MULT if int(m["fm19"]) % MULT == 0 else m["fm19"])
        if (m["how"] == "name + day/month" and u in built and u not in out and int(m["fm19"]) not in used19
                and (k23, k19) not in rejected):
            out[u] = m
            used19.add(int(m["fm19"]))
            stats["name + day/month: kept from the last run"] += 1
            if k23 in shown:
                kept.append(shown[k23])
    side19 = {k: [x for x in l if x not in used19] for k, l in side19.items()}
    side23 = {k: [x for x in l if str(x[0]) not in out] for k, l in side23.items()}
    rows = []
    for k, l23 in side23.items():
        l19 = side19.get(k, [])
        if len(l23) != 1 or len(l19) != 1:
            continue
        (u, p, y), u19 = l23[0], l19[0]
        k23 = str(u // MULT if u % MULT == 0 else u)
        k19 = str(u19 // MULT if u19 % MULT == 0 else u19)
        name = " ".join(x for x in (p.get("Pfna"), p.get("Psna") or p.get("Pcna")) if x)
        if (k23, k19) in rejected:
            stats["name + day/month: rejected (user)"] += 1
            continue
        out[str(u)] = {"fm19": str(u19), "how": "name + day/month"}
        stats["name + day/month"] += 1
        y19 = fm19[u19]["dob"][0]
        note = "" if y19 - y in (0, 15) else "check the year"      # FM19 save = real + 15; FM19 XML creations real
        rows.append(f"| {k23} | {name} | {k19} | {y} | {y19} | {note} |")
    lines = ["# FM19 loose matches (name + day / month, any year)", "",
             "Persons of the country files matched to an unused FM19 person by surname, first name and day / month of "
             "birth (fm19_match.loose_matches, user 2026-12-16). Birth years: the file's (real) and FM19's (FM19 save, "
             "real + 15; persons the FM19 file creates: real). Rows marked 'check the year' have neither gap. Write REJECTED (user) in the last column of a wrong row: it stays out on the next run.", "",
             "| File person | Name | FM19 person | Year (file) | Year (FM19) | Review |", "|---|---|---|---|---|---|"]
    open(review, "w", encoding="utf-8").write("\n".join(lines + sorted(rows + kept, key=lambda r: r.split("|")[2])) + "\n")
    print(f"loose matches (name + day/month): {len(rows)} → {review}")


if __name__ == "__main__":
    main()
