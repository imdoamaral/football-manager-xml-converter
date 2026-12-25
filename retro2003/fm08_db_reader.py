"""FM 2008 database reader: the second overlay source, after FM13 (user 2026-12-24; it replaced the 2007/08 retro XML,
a database another author built on this one - 90 % of the attributes, 91 % of the staff attributes equal).

The game's own databases, read from the install (container as FM13's: "\\x02\\x01tad." + 3 bytes + one zlib stream): patch
8.0.2, completed by the release database for players the patch retired (Stam, Romário: no attributes left):

    python -m retro2003.fm08_db_reader <country> [--db "<FM 2008 db folder>"]
    → output/2003/src/<country>_fm08.json          {file key: FM 2008 values} of every matched person
      output/2003/fm24/<country>_fm08_matches.md   pairs to check and the players whose attributes come from here

Reads the BUILT file output/2003/fm24/<country>_fm24_final.xml (its players) and <country>_fm13.json (pairs already known, who
has an anchor). fm24_layer.fm08_fill takes the field groups FM13 lacks (positions, feet, hidden attributes, preferred
moves, personality, staff attributes / CA / PA, height / weight), retro2003/attributes.py the attributes.

Players' CA / PA are of 2007/08 (many in decline): for information only, never copied.

The database is read by fmretro/readers/fm08.py. Layout: docs/formats/fm08_database.md. Attribute bytes found by comparing 6,383 players with the 2007/08 XML, which has the
same ids: 81-97 % of the values equal in one byte, at most 32 % (feet 58 %, positions 64 %) in any other.

Matching, one candidate each: the FM13 pair's id, else the file's own id (surname or birth date must agree), else
surname + birth date, else full or common name + birth date, else fm13_db_reader.loose_match (always reviewed). A pair found by
name needs both names to agree or a club in common until 2004 (fm13_db_reader.same_person).
Review list: mark a wrong row REJECTED in the last column and run the reader again (kept out, kept in the list).
"""
import collections
import json
import os
import sys

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from retro2003 import attributes as A
from retro2003 import fm13_db_reader as X

from fmretro.readers.fm08 import DEFAULT_DB, OUTFIELD, both, careers

MULT = 2 ** 32 + 1
# pairs the rules miss (2026-12-24): the retro database has four of these persons twice, under two spellings, and the
# rules give one FM 2008 person to nobody then; Castedo's day and Oliveira's day / month differ
CONFIRMED = {1915386557: 106993, 1490530224112573532: 9350, 3810701665134493203: 308379, 837276: 837276,
             2178743169219984711: 311418}   # Vaschuk, David Castedo, Ricardo Oliveira, Mohamed Sars / Sarr, Possado / Possato
FULL = 30                                         # of the 36 outfield attributes: a full record


def overlay(v):
    """The field groups of a person as fm24_layer.fm08_fill takes them: only what FM 2008 names (0 = no value; position 1 =
    none, written 0)."""
    g = {k: x for k, x in v.items() if k not in ("personality", "positions", "feet", "hidden", "staff", "moves", "Phes", "Pwes",
                                                  "nation_at", "team_at")}
    for k in ("personality", "feet", "hidden", "staff"):
        x = {f: y for f, y in (v.get(k) or {}).items() if 1 <= y <= (200 if f in ("Ncra", "Npta") else 20)}
        if x:
            g[k] = x
    pos = v.get("positions") or {}
    if any(y > 1 for y in pos.values()):
        g["positions"] = {f: y if y > 1 or f == "Pgoa" else 0 for f, y in pos.items()}
    if v.get("moves"):
        g["moves"] = v["moves"]
    g["body"] = {f: v[f] for f in ("Phes", "Pwes") if v.get(f)}
    return g


def compact(s):
    return X.norm(s).replace(" ", "")


def match(fps, p08, f13, rejected, clubs_of, career, cm):
    """({uid: (FM 2008 id, rule)}, {uid: candidates}) - see the module docstring."""
    by_day, by_fdm, by_fd, by_sdm = (collections.defaultdict(list) for _ in range(4))
    for i, v in p08.items():
        if v["dob"]:
            by_day[v["dob"]].append(i)
            by_fd[(X.norm(v["Pfna"]), v["dob"])].append(i)
            for s in {X.norm(v["Psna"]), X.norm(v["Pcna"])} - {""}:
                by_fdm[(X.norm(v["Pfna"]), s, v["dob"][5:])].append(i)
                by_sdm[(s, v["dob"][5:])].append(i)
    hit, several = {}, {}

    def proved(u, cand):          # as fm13_db_reader: the names agree, or a club in common until 2004
        return [i for i in cand if (u, i) not in rejected and (
            X.same_person(fps[u][:3], (p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"]), fps[u][3].isoformat(), p08[i]["dob"])
            or clubs_of.get(u, set()) & {t for y, t in career.get(i, []) if y <= 2004})]
    for u, (f, s, c, dob) in fps.items():
        k, day = A.file_key(u), dob.isoformat() if dob else None
        mine = {compact(s), compact(c)} - {""}
        for how, i in (("FM13 pair", (f13.get(k) or {}).get("fm13_id")),
                       ("id", u // MULT if u % MULT == 0 else None)):
            v = p08.get(i)
            if not v or (u, i) in rejected:
                continue
            theirs = {compact(v["Psna"]), compact(v["Pcna"])} - {""}
            if how != "id" or mine & theirs or day and day == v["dob"] or any(X.similar(a, b) for a in mine for b in theirs):
                hit[u] = i, how
                break
        if u in hit or not day or not mine:
            continue
        same = by_day.get(day, [])
        cand = proved(u, [i for i in same if mine & {compact(p08[i]["Psna"]), compact(p08[i]["Pcna"])}])
        how = "surname + date"
        if len(cand) > 1:
            cand = [i for i in cand if X.norm(p08[i]["Pfna"]) == X.norm(f)] or cand
        if not cand:
            w = X.whole_names(f, s, c)
            cand = proved(u, [i for i in same if w & X.whole_names(p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"])])
            how = "full name + date"
        if not cand:
            cand, how = X.loose_match(f, s, c, dob, p08, by_fdm, by_fd, by_sdm)
            cand, how = proved(u, cand), f"loose: {how}"
        if len(cand) == 1:
            hit[u] = cand[0], how
        elif cand:
            several[u] = cand
    # another birth date in the file: the same person of CM 03/04, by full name, has FM 2008's id and date (Marques: 12 February in
    # the file, 12 March in both; user 2026-12-24)
    taken = {i for i, _ in hit.values()}
    by_name = collections.defaultdict(list)
    for i, v in cm.items():
        if v["birth"]:
            by_name[X.norm(" ".join(n for n in v["names"][:2] if n))].append(i)
    for u, (f, s, c, dob) in fps.items():
        if u in hit or u in several or not dob:
            continue
        cand = [i for i in by_name.get(X.norm(" ".join(n for n in (f, s) if n)), [])
                if abs(int(cm[i]["birth"][:4]) - dob.year) <= 1]
        i = cand[0] if len(cand) == 1 else None
        if i in p08 and i not in taken and (u, i) not in rejected and p08[i]["dob"] == cm[i]["birth"] \
                and X.names_agree((f, s, c), (p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"])) \
                and X.same_person((f, s, c), cm[i]["names"], dob.isoformat(), cm[i]["birth"]):
            hit[u] = i, "CM 03/04 id, name and date"
    twice = {i for i, n in collections.Counter(i for i, _ in hit.values()).items() if n > 1}
    for u in [u for u, (i, _) in hit.items() if i in twice]:      # one FM 2008 person for two of the file: neither
        several[u] = [hit.pop(u)[0]]
    for k, i in CONFIRMED.items():
        u = k * MULT if k < 2 ** 32 else k
        if u in fps and i in p08:
            hit[u] = i, "confirmed"
            several.pop(u, None)
    return hit, several


def full_name(f, s, c):
    n = " ".join(x for x in (f, s) if x)
    return f"{n} ({c})" if n and c else n or c or "?"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else DEFAULT_DB
    p08 = both(db)
    f13 = json.load(open(DB.src(f"{country}_fm13.json"), encoding="utf-8"))
    from retro2003 import fm24_layer as L
    who = A.players(H.records(DB.out(f"{country}_fm24_final.xml")), L.prop_id, L.ADDR_ID)[0]
    source = A.anchors(country, only13=True)[2]
    path, rejected = DB.out(f"{country}_fm08_matches.md"), {}
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            c = [x.strip() for x in line.split("|")]
            if len(c) > 10 and "REJECTED" in c[-2] and c[1].isdigit() and c[5].isdigit():
                k = int(c[1])
                rejected[(k * MULT if k < 2 ** 32 else k, int(c[5]))] = c[-2]
    fps = X.file_persons(country)
    from retro2003 import cm0304_find
    cm = cm0304_find.cm_players()
    hit, several = match(fps, p08, f13, rejected, X.file_clubs(country), careers(db), cm)
    # the birth date of FM 2008 is written only where CM 03/04 has the same for that id and the full names agree
    # (fm24_layer.fm08_fill)
    sure = {u for u, (i, _) in hit.items() if p08[i]["dob"] and (cm.get(i) or {}).get("birth") == p08[i]["dob"]
            and X.same_name(fps[u][:3], (p08[i]["Pfna"], p08[i]["Psna"], p08[i]["Pcna"]))}
    json.dump({A.file_key(u): dict(overlay(p08[i]), fm08_id=i, match=how, dob_confirmed=u in sure) for u, (i, how) in hit.items()},
              open(DB.src(f"{country}_fm08.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    def row(u, i, how, note):
        v, (f, s, c, dob) = p08[i], fps.get(u) or (None,) * 4
        n = sum(a in (v.get("attributes") or {}) for a in OUTFIELD.values())
        return (f"| {A.file_key(u)} | {full_name(f, s, c)} | {dob or ''} | {(who.get(u) or {}).get('PCAB', '')} | {i} | "
                f"{full_name(v['Pfna'], v['Psna'], v['Pcna'])} | {v['dob'] or ''} | {v.get('CA', '')} | {n} | {how} | {note} |")

    check, sure, stat = [], [], collections.Counter()
    for u in sorted(fps, key=lambda u: -((who.get(u) or {}).get("PCAB") or 0)):
        for i in several.get(u, []):
            if p08[i].get("attributes"):
                check.append(row(u, i, "several candidates", "not used"))
        if u not in hit:
            stat["no match"] += 1
            continue
        i, how = hit[u]
        v = p08[i]
        f, s, c, dob = fps.get(u) or (None,) * 4
        a, b = {compact(s), compact(c)} - {""}, {compact(v["Psna"]), compact(v["Pcna"])} - {""}
        same = X.same_name((f, s, c), (v["Pfna"], v["Psna"], v["Pcna"])) and dob and dob.isoformat() == v["dob"]
        confirmed = how in ("confirmed", "FM13 pair", "CM 03/04 id, name and date")
        note = "" if same or confirmed else ", ".join(x for x, y in (
            ("loose rule", how.startswith("loose")), ("name differs", a and not a & b),
            ("first name differs", f and v["Pfna"] and not c and X.norm(f)[:3] != X.norm(v["Pfna"])[:3]),
            ("birth date differs", dob and v["dob"] and dob.isoformat() != v["dob"]), ("no name in the file", not a)) if y)
        stat["matched, to check" if note else "matched"] += 1
        alone = u in who and v.get("attributes") and not source(A.file_key(u))
        stat["players whose attributes come from FM 2008"] += bool(alone)
        if note:
            check.append(row(u, i, how, note))
        elif alone:
            sure.append(row(u, i, how, note))
    for (u, i), note in rejected.items():
        if u in fps and i in p08:
            check.append(row(u, i, "", note))
    head = ["| File key | Name in the file | Born | CA | FM 2008 id | Name in FM 2008 | Born | CA in 2008 | Attributes (of 36) | "
            "Rule | Note |", "|" + "---|" * 11]
    lines = [f"# {country.title()}: persons paired with FM 2008", "",
             "A wrong pair gives the person another one's values: write REJECTED in the last column of its row and run the reader again.",
             "", f"## To check ({len(check)})", "", *head, *check, "",
             f"## Players without FM13 attributes, same person by name and birth date or already confirmed ({len(sure)})", "", *head, *sure]
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"{country}: {len(fps):,} persons in the file, {len(hit):,} matched: {dict(stat)} → {path}")


if __name__ == "__main__":
    main()
