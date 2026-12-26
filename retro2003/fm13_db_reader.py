"""FM13 overlay of the 2003/04 case: which person of a country file is which person of FM13, and their FM13 values
(late overlay source: user 2026-12-13, FM13 replaces FM17). The database itself is read by fmretro/readers/fm13.py.

The FM13 save is encrypted; the game's own database is not. Read from the install:

    python -m retro2003.fm13_db_reader <country> [--db "<FM13 data/db/1330 folder>"]
    -> output/2003/src/<country>_fm13.json  {file person id or uid: FM13 values}

Match to the file's persons: surname (accent-free) + real birth date (file dates = real + 20 years), else
first name + surname + birth year when one candidate, else the same full or common name + exact birth date (Fábio /
Aurélio = Fábio Aurélio Rodrigues, "Fábio Aurélio"; user 2026-12-23), else the loose rules of loose_match (another year,
surname spelling, first-name variant; 2026-12-16) → review list output/2003/fm24/<country>_fm13_loose_matches.md;
matches the user rejects: mark the row's Note "REJECTED (user)" in that list (read back on the next run).
A pair needs both names to agree (same_person), the file's own id, or a club in common until 2004 (user 2026-12-23).
Pairs confirmed one by one (name + career, the birth date differs or two persons fit) come first, from
reference/2003/fm13_matches/<country>.csv (user 2026-12-23); the file's birth date stays for them.
"""
import csv
import datetime
import difflib
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict

from fmretro import db_profile as DB
from fmretro.readers.fm13 import (DEFAULT_DB, MULT, NAME_RE, NONE, PERSONALITY, PREFERRED_MOVES, RELATION_KIND, STAFF,
                                achievements, club_ids, find_table, load, persons, player_history)

# pairs a common name and a club in common prove wrongly: (file uid, FM13 id)
NOT_SAME = {(96125682231712957, 6703243)}         # Roberto Gomez Lopez (815002 in FM 2008 and CM 03/04) / Roberto Gonzalez Fernandez, both
                                                  # goalkeepers once at the same club (2026-12-25)
FILE_SHIFT = 20                                   # file birth dates = real + 20 years (2003/04 as 2023/24)


def norm(s):
    return re.sub(r"[^a-z ]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def whole_names(first, sur, common):
    """The names a person can be known by, without spaces: first name + surname, common name."""
    return {norm(x).replace(" ", "") for x in ((first or "") + (sur or ""), common)} - {""}


def file_persons(country):
    """{uid: (first, surname, common, real birth date)} of the country file's persons (merged_check's reader). The birth
    date is the source's: where the build wrote FM13's, the one before it (<country>_original_dob.json) - a pair must not
    be proved by a date it wrote itself."""
    from retro2003 import merged_check as MC
    fp, _ = MC.file_persons(country)
    path, before, out = DB.src(f"{country}_original_dob.json"), {}, {}
    if os.path.exists(path):
        before = json.load(open(path, encoding="utf-8"))
    for u, d in fp.items():
        if d.get("deleted"):
            continue
        dob = d.get("dob")
        if dob:
            try:
                dob = dob.replace(year=dob.year - FILE_SHIFT)
            except ValueError:
                dob = dob.replace(year=dob.year - FILE_SHIFT, day=28)
        if str(u) in before:
            dob = datetime.date.fromisoformat(before[str(u)])
        out[u] = (d.get("Pfna"), d.get("Psna"), d.get("Pcna"), dob)
    return out


def similar(a, b):
    """Surname spelling variant: one contains the other, or difflib ratio >= 0.75 (Chiumento / Chiumiento 0.95,
    Sars / Sarr 0.75; homonyms with the same birth date measured <= 0.55: Banello / Farina 0.31)."""
    a, b = a.replace(" ", ""), b.replace(" ", "")
    return bool(a and b) and (a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.75)


def loose_match(first, sur, common, dob, p13, by_fdm, by_fd, by_sdm):
    """Fallback rules when surname + exact date and first name + surname + year fail (2026-12-16; Italy: the
    port shifted a few persons' birth year - Lanzaro / Curci by one, officials and coaches by 2-14: Capello,
    Trapattoni, Berlusconi; surname spellings differ - Chiumento / Chiumiento). One candidate each:
      year     first name + surname + day and month, any year
      surname  first name + exact date, surname a spelling variant (similar())
      first    surname + day and month, first name a variant (Walter / Walter Alfredo Novellino, year +2;
               Mauricio / Maurizio Zamparini)"""
    names, f, dm = {norm(sur), norm(common)} - {""}, norm(first), dob.isoformat()[5:]
    if f:
        c = list(dict.fromkeys(x for s in names for x in by_fdm.get((f, s, dm), [])))
        if c:
            return c, "year"
        c = [x for x in by_fd.get((f, dob.isoformat()), [])
             if any(similar(s, t) for s in names for t in {norm(p13[x]["Psna"]), norm(p13[x]["Pcna"])} - {""})]
        if c:
            return c, "surname"
        c = list(dict.fromkeys(x for s in names for x in by_sdm.get((s, dm), [])
                               if norm(p13[x]["Pfna"]) != f and similar(f, norm(p13[x]["Pfna"]))))
        if c:
            return c, "first"
    return [], ""


def words(*names):
    return {w for w in norm(" ".join(x for x in names if x)).split() if w not in ("de", "da", "do", "dos", "das", "la", "del")}


def same_name(a, b):
    """The full name of one holds the other's (Jorge Sola Ruiz / Jorge Sola), two words at least in common."""
    a, b = words(*a), words(*b)
    return len(a & b) >= 2 and (a <= b or b <= a)


def names_agree(a, b):
    """First name and surname of the two persons (first, surname, common) agree. False for a pair that shares only a
    common name (Moises Teixeira dos Reis / Moises Trujillo) or only a surname (Joan Manuel / Pedro Antonio Nieto): with the
    same birth date these were another person in about 50 of 80 cases (careers, 2026-12-23), so they need a common club."""
    def near(x, y, prefix=False):
        return any(prefix and i[:3] == j[:3] or difflib.SequenceMatcher(None, i, j).ratio() >= 0.75
                   for i in words(x) for j in words(y))
    if same_name(a, b):
        return True
    if not near(a[1], b[1]):
        return False
    return not words(a[0]) or not words(b[0]) or near(a[0], b[0], True) or bool(norm(a[2]) and norm(a[2]) == norm(b[2]))


def same_person(a, b, dob, other):
    """Whether the names (first, surname, common) and birth dates (ISO) prove the pair without a common club. Same date:
    names_agree. Another date: the same first name and surname, and the same day or month, or the two swapped
    (Ruben Souto 6 May / 5 June; not Sergio Garcia 4 January / 7 February)."""
    if dob == other:
        return names_agree(a, b)
    if not dob or not other or not norm(a[1]) or (norm(a[0]), norm(a[1])) != (norm(b[0]), norm(b[1])):
        return False
    (_, m, d), (_, n, e) = dob.split("-"), other.split("-")
    return m == n or d == e or (m, d) == (e, n)


def file_clubs(country):
    """{uid: club ids of the person's contract, loan and career rows in the built file}."""
    from fmretro import fm21_club_history as H
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    props = {str(int.from_bytes(x, "big")) for x in (b"Plhs", b"Pcti", b"Plci")}
    out = defaultdict(set)
    for r in H.records(DB.out(f"{country}_fm24_final.xml")):
        m = key.search(r[:400])
        if m and m.group(2) in props and '"lsop" value="2"' not in r:
            t = re.search(r'"Ttea" value="(\d+)"', r)
            if t:
                out[int(m.group(1))].add(int(t.group(1)) & 0xFFFFFFFF)
    return out


def confirmed_matches(country):
    """{file uid: FM13 id} of the pairs confirmed one by one (reference/2003/fm13_matches/<country>.csv)."""
    path = os.path.join(DB.REF_DIR, "fm13_matches", f"{country}.csv")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8", newline="") as fh:
        return {int(r["uid"]): int(r["fm13_id"]) for r in csv.DictReader(fh)}


def write_review(country, review, fps, p13):
    path = DB.out(f"{country}_fm13_loose_matches.md")
    lines = [f"# FM13 loose matches ({country})", "",
             "Persons matched to FM13 by a fallback rule (fm13_db_reader.loose_match): year = same first name, surname,"
             " day and month, another year; surname = same first name and date, surname spelled differently; first ="
             " same surname, day and month, first name a variant. The FM13 pass writes FM13's birth date (+20) for"
             " them. Check the doubtful ones.", "",
             "| File person | File birth | FM13 person | FM13 birth | Rule | Note |", "|---|---|---|---|---|---|"]
    for u, pid, how, note in sorted(review, key=lambda r: (r[2], fps[r[0]][1] or fps[r[0]][2] or "")):
        f, s, c, dob = fps[u]
        v = p13[pid]
        fm = " ".join(x for x in (v["Pfna"], v["Psna"]) if x) or v["Pcna"]
        if v["Pcna"] and v["Psna"]:
            fm += f" ({v['Pcna']})"
        lines.append(f"| {' '.join(x for x in (f, s) if x) or c} ({u & 0xFFFFFFFF}) | {dob} | {fm} ({pid}) | {v['dob']} | {how} | {note} |")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"loose matches: {len(review)} → {path}")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else DEFAULT_DB
    p13 = persons(db)
    by_sd, by_fsy = defaultdict(list), defaultdict(list)
    by_fdm, by_fd, by_sdm = defaultdict(list), defaultdict(list), defaultdict(list)
    by_whole = defaultdict(list)
    for pid, v in p13.items():
        if v["dob"]:
            for s in whole_names(v["Pfna"], v["Psna"], v["Pcna"]):
                by_whole[(s, v["dob"])].append(pid)
            by_fd[(norm(v["Pfna"]), v["dob"])].append(pid)
        for sur in {norm(v["Psna"]), norm(v["Pcna"])} - {""}:
            if v["dob"]:
                by_sd[(sur, v["dob"])].append(pid)
                by_fsy[(norm(v["Pfna"]), sur, v["dob"][:4])].append(pid)
                by_fdm[(norm(v["Pfna"]), sur, v["dob"][5:])].append(pid)
                by_sdm[(sur, v["dob"][5:])].append(pid)
    out, stat, loose = {}, defaultdict(int), {}
    fps = file_persons(country)
    clubs_of, hist, unproved = file_clubs(country), player_history(db), {}

    def proved(u, cand):
        """Candidates whose name agrees, with the file's own id, or with a club in common until 2004."""
        ok = []
        for c in cand:
            if (u, c) in NOT_SAME:
                continue
            v = p13[c]
            if u == c * MULT or same_person(fps[u][:3], (v["Pfna"], v["Psna"], v["Pcna"]), fps[u][3].isoformat(), v["dob"]) \
                    or clubs_of.get(u, set()) & {r["Ttea"] for r in hist.get(c, []) if r["year"] <= 2004}:
                ok.append(c)
            else:
                unproved[(u, c)] = v
        return ok
    # loose matches the user did not confirm (2026-12-16): rows marked "REJECTED (user)" in the review list
    # output/2003/fm24/<country>_fm13_loose_matches.md, read before it is rewritten - (file person id, FM13 id)
    rejected = set()
    rp = DB.out(f"{country}_fm13_loose_matches.md")
    if os.path.exists(rp):
        for line in open(rp, encoding="utf-8"):
            if "REJECTED (user)" in line:
                ids = re.findall(r"\((\d+)\) \|", line)
                if len(ids) >= 2:
                    rejected.add((int(ids[0]), int(ids[1])))
    confirmed = confirmed_matches(country)
    for u, pid in confirmed.items():
        if u not in fps or pid not in p13:
            stat["confirmed match not in the file / FM13"] += 1
            continue
        v = dict(p13[pid], fm13_id=pid, match="confirmed")
        if fps[u][3]:              # FM13's date is not taken: public sources gave the file's right in 2 of 3
            v["fm13_dob"], v["dob"] = v["dob"], fps[u][3].isoformat()
        out[str(u // MULT if u % MULT == 0 else u)] = v
        stat["matched"] += 1
        stat["matched: confirmed one by one"] += 1
    for u, (first, sur, common, dob) in fps.items():
        if u in confirmed:
            continue
        if not dob or not (sur or common):
            stat["no birth date / name in the file"] += 1
            continue
        cand = []
        for s in {norm(sur), norm(common)} - {""}:
            cand += by_sd.get((s, dob.isoformat()), [])
        cand = proved(u, dict.fromkeys(cand))
        if len(cand) > 1:          # twins (Danilo / Dario D'Ambrosio, 1988-09-09): the first name decides
            cand = [c for c in cand if norm(p13[c]["Pfna"]) == norm(first)] or cand
        if not cand:
            for s in {norm(sur), norm(common)} - {""}:
                cand += by_fsy.get((norm(first), s, str(dob.year)), [])
            cand = proved(u, dict.fromkeys(cand))
        how = "exact" if cand else ""
        if not cand:       # Fábio Aurélio: the file's surname is part of FM13's first and common name
            cand = proved(u, dict.fromkeys(x for s in whole_names(first, sur, common)
                                           for x in by_whole.get((s, dob.isoformat()), [])))
            how = "full name"
        if not cand:       # loose rules (2026-12-16): one candidate only, listed for review
            cand, how = loose_match(first, sur, common, dob, p13, by_fdm, by_fd, by_sdm)
            cand = proved(u, cand)
        if len(cand) == 1 and (u & 0xFFFFFFFF, cand[0]) in rejected:
            # rejected by the user: never matched (after a build the date may match exactly), kept in the list
            loose.setdefault(cand[0], []).append((u, how if how != "exact" else "surname"))
            continue
        if len(cand) != 1:
            stat["not found" if not cand else "several candidates"] += 1
            continue
        if how != "exact":
            loose.setdefault(cand[0], []).append((u, how))
            continue
        v = dict(p13[cand[0]], fm13_id=cand[0])
        if v["dob"] and v["dob"] != dob.isoformat():
            v["file_dob"] = dob.isoformat()          # matched on first name + surname + year: the day differs
        out[str(u // MULT if u % MULT == 0 else u)] = v
        stat["matched"] += 1
        for k in ("personality", "positions", "hidden"):
            stat[f"with {k}"] += k in v
    exact_ids = {v["fm13_id"] for v in out.values()}
    review = []
    for pid, lst in loose.items():
        if len(lst) == 1 and (lst[0][0] & 0xFFFFFFFF, pid) in rejected:
            stat["loose match rejected by the user"] += 1
            review.append((lst[0][0], pid, lst[0][1], "REJECTED (user)"))
            continue
        if len(lst) > 1 or pid in exact_ids:     # two file persons → one FM13 person (Aldo Spinelli): port duplicate
            stat["loose match skipped: FM13 person claimed twice"] += len(lst)
            for u, how in lst:
                review.append((u, pid, how, "SKIPPED (FM13 person claimed twice)"))
            continue
        u, how = lst[0]
        v = dict(p13[pid], fm13_id=pid, match=how)
        dob = fps[u][3]
        if v["dob"] and v["dob"] != dob.isoformat():
            v["file_dob"] = dob.isoformat()
        out[str(u // MULT if u % MULT == 0 else u)] = v
        stat["matched"] += 1
        stat[f"matched loosely: {how}"] += 1
        for k in ("personality", "positions", "hidden"):
            stat[f"with {k}"] += k in v
        review.append((u, pid, how, ""))
    # same birth date but only a common name or a surname in common, no common club: not matched, listed
    done = {v["fm13_id"] for v in out.values()}
    left = [(u, c, "", "NOT USED (names differ, no common club)") for u, c in unproved
            if str(u // MULT if u % MULT == 0 else u) not in out and c not in done]
    stat["left out: names differ, no common club"] = len(left)
    write_review(country, review + left, fps, p13)
    # relations: persons only when the target is one of the file's persons (merge_rules), clubs by id
    by_index = {v["index"]: pid for pid, v in p13.items() if "index" in v}
    file_uid = {v["fm13_id"]: k for k, v in out.items()}
    clubs = club_ids(db)
    ach = achievements(db)
    for v in out.values():
        if hist.get(v["fm13_id"]):
            v["history"] = hist[v["fm13_id"]]
            stat["with player history"] += 1
        rows = []
        for prop, level, perm, idx, reason in v.pop("relations_raw", []):
            if prop in ("Pfvp", "Pdsp"):
                t = file_uid.get(by_index.get(idx))
                if t is None:
                    stat["relations: person target not in the file"] += 1
                    continue
                rows.append({"list": prop, "pers": int(t), "leve": level, "perm": perm})
            elif clubs.get(idx):
                rows.append({"list": prop, "club": clubs[idx], "leve": level, "reason": reason})
        if rows:
            v["relations"] = rows
            stat["with relations"] += 1
        if ach.get(v["fm13_id"]):
            v["achievements"] = ach[v["fm13_id"]]
            stat["with achievements"] += 1
        v.pop("index", None)
        v.pop("team_index", None)
        stat["with staff"] += "staff" in v
        stat["with a club job"] += "job" in v
        stat["with moves"] += bool(v.get("moves"))
    path = DB.src(f"{country}_fm13.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"FM13 persons decoded {len(p13):,}; {dict(stat)} → {path}")


if __name__ == "__main__":
    main()
