"""
fm0708_reader.py
FM07-08 overlay source (user 2026-12-16): the 2007/08 retro database for FM24 (anexos-claude/The 2007 08 DB v7.xml,
editor change file over the FM24 database, FM24 ids, birth years = real + 16). It fills the field groups the FM13
pass (fm13_db_reader.py) has no value for - the 2003/04 persons FM13 lacks or knows only as retired (Maldini,
Montella...): positions, feet, hidden attributes, preferred moves, personality, staff attributes / CA / PA,
height / weight.

Usage:
    python -m retro2003.fm0708_reader <country>
        reads the FM07-08 XML, output/2003/src/<country>.xml (the file's persons), <country>_fm13.json
        writes output/2003/src/<country>_fm0708.json   {file key: {group: values}} (same groups as the FM13 json)
               output/2003/fm24/<country>_fm0708_matches.md  persons matched by surname + birth date whose
               FM07-08 data is used (a group FM13 has no value for) - review

Matching: the file's base persons by their FM24 id (both FM24 ids; a person whose FM07-08 surname AND birth date
both differ is left out), else the FM13 match's id; then surname + birth date, unique on both sides (FM07-08's
created persons, renamed ones); then birth date + the same first name and a similar surname, or the same common
name (spelling variants: Cafu de Morais / de Moraes), or the same full name (Fábio Aurélio, user 2026-12-23).
The change file holds only what differs from FM24: a group's fields it does not name are not taken (fields the
FM24 database already has stay as the file has them).
"""

import collections
import datetime
import json
import os
import re
import sys
import unicodedata

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from retro2003 import fm13_db_reader as X

MULT = 2 ** 32 + 1
SOURCE = os.path.join(DB.ANEXOS, "The 2007 08 DB v7.xml")
YEAR_SHIFT = 16                                       # FM07-08 birth years = real + 16
GROUPS = {
    "personality": {"Pada", "Pamb", "Pcvy", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem"},
    "positions": {"Pace", "Pamc", "Paml", "Pamr", "Pdce", "Pdls", "Pdmc", "Pdrs", "Pgoa", "Pmce", "Pmls", "Pmrs",
                  "Pwbl", "Pwbr"},
    "feet": {"PDlf", "PDri"},
    "hidden": {"PDcy", "PDdt", "PDij", "PDim", "PDvt"},
    "staff": {"NDat", "NDbp", "NDca", "NDde", "NDdf", "NDdi", "NDdp", "NDfi", "NDfm", "NDfx", "NDgd", "NDgh", "NDgs",
              "NDht", "NDja", "NDjp", "NDld", "NDmg", "NDmm", "NDmn", "NDmo", "NDph", "NDpr", "NDsr", "NDtc", "NDth",
              "NDtk", "NDto", "NDwd", "NDwy", "Ncra", "Npta"},
    "body": {"Phes", "Pwes"},           # height / weight (user 2026-12-20): FM07-08 over FM13, created persons only
}
GROUP_OF = {f: g for g, fs in GROUPS.items() for f in fs}
NAMES = {"Pfna": "f", "Psna": "s", "Pcna": "c"}
KEY = re.compile(r'<integer id="database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                 r'<unsigned id="property" value="(\d+)"')


def fourcc(n):
    return int(n).to_bytes(4, "big").decode("latin1")


def norm(x):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower())


def read(path):
    """{uid: {"vals": {prop: value}, "moves": set, "f"/"s"/"c": name, "dob": (y, m, d) real}} - scalar records only
    (no lsop / list rows), last record wins."""
    p = collections.defaultdict(lambda: {"vals": {}, "moves": set()})
    for r in H.records(path):
        m = KEY.search(r[:300])
        if not m or "<integer id=\"lsop\"" in r:
            continue
        u, prop = int(m.group(1)), fourcc(m.group(2))
        if prop in GROUP_OF:
            v = re.search(r'<(?:integer|string|unsigned) id="new_value" value="(-?\d+)"', r)
            if v:
                p[u]["vals"][prop] = int(v.group(1))
        elif prop.startswith("PM"):
            v = re.search(r'<boolean id="new_value" value="(\w+)"', r)
            if v:
                (p[u]["moves"].add if v.group(1) == "true" else p[u]["moves"].discard)(prop)
        elif prop in NAMES:
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v:
                p[u][NAMES[prop]] = v.group(1)
        elif prop == "Pdob":
            v = re.search(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"', r)
            if v:
                p[u]["dob"] = (int(v.group(3)) - YEAR_SHIFT, int(v.group(2)), int(v.group(1)))
    return p


def groups(d):
    out = collections.defaultdict(dict)
    for f, x in d["vals"].items():
        out[GROUP_OF[f]][f] = x
    res = dict(out)
    if d["moves"]:
        res["moves"] = sorted(d["moves"])
    return res


def fills(v13, g):
    """True when FM07-08 gives this person a group FM13 has no value for (fm24_layer.fm0708_fill's rule).
    Height / weight not here: the build lists the pairs whose value it writes (fm24_layer.fm0708_body_review)."""
    for grp in ("personality", "positions", "feet", "hidden", "staff"):
        mine = v13.get(grp) or {}
        if g.get(grp) and not any(x for x in mine.values() if x) and not (grp == "personality" and mine):
            return True
    return bool(g.get("moves") and not v13.get("moves"))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    fp = X.file_persons(country)
    f13 = json.load(open(DB.src(f"{country}_fm13.json"), encoding="utf-8"))
    print(f"reading {SOURCE} ...")
    src = read(SOURCE)
    print(f"FM07-08 persons with data: {len(src):,}")
    idx, by_dob = collections.defaultdict(list), collections.defaultdict(list)
    for u, d in src.items():
        if d.get("dob") and (d.get("s") or d.get("c")):
            idx[(norm(d.get("s") or d.get("c")),) + d["dob"]].append(u)
        if d.get("dob"):
            by_dob[d["dob"]].append(u)
    # pairs the user marked REJECTED in the review list (read before it is rewritten): (file key, FM07-08 uid)
    rejected = set()
    md = DB.out(f"{country}_fm0708_matches.md")
    if os.path.exists(md):
        for line in open(md, encoding="utf-8"):
            c = [x.strip() for x in line.split("|")]
            if len(c) >= 7 and "REJECTED" in c[5] and c[3].isdigit():
                rejected.add((c[1], int(c[3])))
    used, out, review, stats = set(), {}, [], collections.Counter()
    for u, (f, s, c, dob) in fp.items():
        k = str(u // MULT) if u % MULT == 0 else str(u)
        if (f13.get(k) or {}).get("dob"):       # the FM13 pair is proved without its birth date: here that date may be used
            dob = datetime.date.fromisoformat(f13[k]["dob"])
        cand = [u] if u % MULT == 0 else []
        if (f13.get(k) or {}).get("fm13_id"):
            cand.append(f13[k]["fm13_id"] * MULT)
        hit, how = None, None
        for x in cand:
            d = src.get(x)
            if not d or not groups(d):
                continue
            sur, dd = d.get("s") or d.get("c"), d.get("dob")
            if sur and dd and dob and norm(sur) != norm(s or c) and dd != (dob.year, dob.month, dob.day):
                stats["id: surname and birth date differ, left out"] += 1
                continue
            hit, how = x, "id"
            break
        if hit is None and dob and (s or c):
            h = idx.get((norm(s or c), dob.year, dob.month, dob.day), [])
            if len(h) == 1 and groups(src[h[0]]):
                hit, how = h[0], "surname + birth date"
        if hit is None and dob:
            # spelling variants (user 2026-12-18: Cafu "de Morais" / "de Moraes"): same birth date and the same
            # first name with a similar surname, or the same common name; one candidate
            h = [x for x in by_dob.get((dob.year, dob.month, dob.day), [])
                 if (f and norm(src[x].get("f")) == norm(f) and X.similar(norm(src[x].get("s")), norm(s)))
                 or (c and norm(src[x].get("c")) == norm(c))
                 or X.whole_names(f, s, c) & X.whole_names(src[x].get("f"), src[x].get("s"), src[x].get("c"))]
            # the common name alone does not prove a pair when the source has the surname too (user 2026-12-23)
            h = [x for x in h if not src[x].get("s")
                 or X.names_agree((f, s, c), (src[x].get("f"), src[x].get("s"), src[x].get("c")))]
            if len(h) == 1 and groups(src[h[0]]):
                hit, how = h[0], "first or common name + birth date, surname variant"
        if hit is not None and (k, hit) in rejected:
            stats["rejected (user)"] += 1
            review.append((k, " ".join(x for x in (f, s or c) if x), hit, dob, "REJECTED (user)"))
            continue
        if hit is None or hit in used:
            continue
        used.add(hit)
        g = groups(src[hit])
        out[k] = dict(g, fm0708_uid=hit, match=how)
        stats[f"matched: {how}"] += 1
        if how != "id" and fills(f13.get(k) or {}, g):
            review.append((k, " ".join(x for x in (f, s or c) if x), hit, dob, "surname variant - check" if how.startswith("first") else ""))
    json.dump(out, open(DB.src(f"{country}_fm0708.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    lines = [f"# {country.title()}: FM07-08 persons matched by name + birth date", "",
             "Review: a wrong pair gives the person another player's positions / personality. "
             "Mark a wrong row 'REJECTED' in the last column and rerun the reader (kept out, kept in the list).", "",
             "| File key | Name | FM07-08 uid | Birth date | Review |", "|---|---|---|---|---|"]

    lines += [f"| {k} | {n} | {h} | {d} | {r} |" for k, n, h, d, r in sorted(review, key=lambda x: x[1])]
    open(DB.out(f"{country}_fm0708_matches.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(dict(stats), f"→ {DB.src(f'{country}_fm0708.json')}")


if __name__ == "__main__":
    main()
