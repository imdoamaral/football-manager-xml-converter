"""
cm0304_history.py
Careers of the Championship Manager 03/04 original database for the players the port created: most have no history row there
(user, 2026-12-24: Marques, seen in a game of Brazil). fm24_layer.cm0304_careers writes them only for the players whose history
is empty; a history that exists is never touched.

The pair player - CM 03/04 person needs a proof, one candidate on each side:
    - the id of his FM 2008 / FM13 pair (the ids are the same in the three databases) and names or birth date that agree
    - else the same full name and the same birth date
    - else the same first name and surname, and the same day or month in the same year or the next (fm13_db_reader.same_person)

Usage: python -m retro2003.cm0304_history <country>      (after fm08_db_reader; reads the BUILT file)
    → output/2003/src/<country>_cm0304_history.json  {uid: {cm_id, how, rows}} of every pair with a career
"""
import collections
import json
import os
import sys

from fmretro import db_profile as DB
from retro2003 import attributes as A
from retro2003 import cm0304_find as F
from retro2003 import cm0304_reader as P
from retro2003 import fm13_db_reader as X

MULT = 2 ** 32 + 1


def pairs(persons, cm, known):
    """{uid: (CM 03/04 id, rule)}. persons: {uid: (first, surname, common, birth date)}, known: {uid: ids of other databases}."""
    by_name = collections.defaultdict(list)
    for i, v in cm.items():
        if v["birth"]:
            by_name[X.norm(" ".join(n for n in v["names"][:2] if n))].append(i)
    hit = {}
    for u, (f, s, c, dob) in persons.items():
        if u % MULT == 0 or not dob:
            continue
        day = dob.isoformat()
        for i in known.get(u, ()):
            v = cm.get(i)
            if v and v["birth"] and (X.names_agree((f, s, c), v["names"]) and abs(int(v["birth"][:4]) - dob.year) <= 1
                                     or v["birth"] == day and X.words(f, s, c) & X.words(*v["names"])):
                hit[u] = i, "id of the FM 2008 / FM13 pair"
                break
        if u in hit:
            continue
        same = by_name.get(X.norm(" ".join(n for n in (f, s) if n)), [])
        for rule, cand in (("full name and birth date", [i for i in same if cm[i]["birth"] == day]),
                           ("full name, birth date near", [i for i in same if abs(int(cm[i]["birth"][:4]) - dob.year) <= 1
                                                           and X.same_person((f, s, c), cm[i]["names"], day, cm[i]["birth"])])):
            if len(cand) == 1:
                hit[u] = cand[0], rule
            if cand:
                break
    claimed = collections.Counter(i for i, _ in hit.values())
    return {u: (i, how) for u, (i, how) in hit.items() if claimed[i] == 1 and i * MULT not in persons}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    persons, known = X.file_persons(country), collections.defaultdict(list)
    for name, field in (("fm08", "fm08_id"), ("fm13", "fm13_id")):
        path = DB.src(f"{country}_{name}.json")
        for k, v in (json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}).items():
            if v.get(field):
                known[int(k) * MULT if int(k) < 2 ** 32 else int(k)].append(v[field])
    hit, career = pairs(persons, F.cm_players(), known), P.careers()
    clubs = set(json.load(open(DB.src("fm24_club_ids.json"), encoding="utf-8")))
    clubs = {int(c) for c in clubs}
    out, stats, absent = {}, collections.Counter(), collections.Counter()
    for u, (i, how) in hit.items():
        rows = career(i)
        for r in rows:
            absent[r["Ttea"]] += r["Ttea"] not in clubs
        rows = [r for r in rows if r["Ttea"] in clubs]         # a club FM24 lacks: the editor refuses the row
        stats[how] += 1
        stats["with a career"] += bool(rows)
        if rows:
            out[str(u)] = {"cm_id": i, "how": how, "rows": rows}
    with open(DB.src(f"{country}_cm0304_history.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=0)
    print(country, dict(stats), "| rows left out, club not in FM24:", sum(absent.values()), "of", sum(1 for c in absent if absent[c]), "clubs")


if __name__ == "__main__":
    main()
