"""Mass check of the merged database (item 4): reads a day-one save started on the merged FM24 database
(file imported + Empty Database merge) and compares its persons with the persons of the country's FM24 file.

    python -m retro2003.merged_check "<merged save .fm>" <country>
    → output/2003/fm24/<country>_merged_check.md

Persons are matched by NAME + BIRTH DATE, never by uid: the merge gives the persons it re-creates new ids
(Nedved 8440 → 2002042462). Checks:
  - missing: changed by the file, not deleted, no person in the game with that name (and birth date, when the
    file gives one);
  - duplicates: a file person found twice in the game with the same name and birth date;
  - deleted but present: deleted by the file (DELE) and still in the game with that name and birth date.
Names / birth dates of a file person: the file's own records, else the FM24 identity json (base persons the
file does not rename), else the port's FM23 save json.
"""
import datetime
import json
import os
import re
import struct
import sys
import unicodedata
from collections import Counter, defaultdict

from fmretro import db_profile as DB
from fmretro import fm21_save_reader as R
from retro2003.fm24_identity import identity

MULT = 2 ** 32 + 1
PROPS = {"1348890209": "Pfna", "1349742177": "Psna", "1348693601": "Pcna", "1348759394": "Pdob",
         "1145392197": "DELE", "1094992978": "ADDR", "1348695145": "Pcti"}
CNAM = re.compile(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                  r'<unsigned id="property" value="1131307373"/>.*?<string id="new_value" value="([^"]*)"', re.S)
KEY = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                 r'<unsigned id="property" value="(\d+)"')


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()


def keys(first, sur, common):
    """Name keys of a person: common name, 'first surname', surname alone (last resort)."""
    out = []
    if common:
        out.append(norm(common))
    if sur:
        out.append(norm(f"{first or ''} {sur}"))
    return [k for k in out if k]


def file_persons(country):
    path = DB.out(f"{country}_fm24_final.xml")
    text = open(path, encoding="utf-8").read()
    p = defaultdict(dict)
    for rec in text.split("\t\t<record>"):
        m = KEY.search(rec, 0, 400)
        if not m or m.group(2) not in PROPS:
            continue
        u, prop = int(m.group(1)), PROPS[m.group(2)]
        d = p[u]
        if prop == "DELE":
            d["deleted"] = True
        elif prop == "Pdob":
            v = re.search(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"', rec)
            if v:
                d["dob"] = datetime.date(int(v.group(3)), int(v.group(2)), int(v.group(1)))
        elif prop == "Pcti":
            v = re.search(r'id="Ttea" value="(\d+)"', rec)
            d["club"] = int(v.group(1)) & 0xFFFFFFFF if v else None
        elif prop != "ADDR":
            v = re.search(r'<string id="new_value" value="([^"]*)"', rec)
            if v:
                d[prop] = v.group(1)
    # every person the file changes
    for m in re.finditer(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"', text):
        p[int(m.group(1))]
    ident = json.load(open(DB.src(f"{country}_fm24_identity.json"), encoding="utf-8"))
    fm23 = json.load(open(DB.src(f"{country}_fm23_persons.json"), encoding="utf-8"))
    for u, d in p.items():
        pid = str(u // MULT) if u % MULT == 0 else None
        for src in ([ident.get(pid)] if pid else []) + ([fm23.get(pid)] if pid else []):
            if src and not (d.get("Psna") or d.get("Pcna")):
                for k in ("Pfna", "Psna", "Pcna"):
                    d.setdefault(k, src.get(k))
        if pid and "dob" not in d and fm23.get(pid, {}).get("Pdob"):
            try:
                d["dob"] = datetime.date.fromisoformat(fm23[pid]["Pdob"])
            except ValueError:
                pass
    clubs = {int(m.group(1)) & 0xFFFFFFFF: m.group(2) for m in CNAM.finditer(text)}
    return p, clubs


def game_persons(save, anchors):
    b = R.load_game_db(save)
    F, SU, C = R.find_name_tables(b)
    recs = {}
    for a in anchors:
        if b.find(struct.pack("<Q", a)) < 0:
            continue
        try:
            w = R.walk_person_records(b, a)
        except SystemExit:
            continue
        # the walk from some anchors runs through another table (56,292 records, no identity): keep the walk
        # whose records decode as persons (sample of 50)
        sample = list(w.items())[::max(1, len(w) // 50)][:50]
        ok = sum(1 for _, (s, e) in sample if identity(b[s:e], F, SU, C))
        if ok >= 5 and len(w) > len(recs):
            recs = w
        if len(recs) > 40000:
            break
    out = []
    for u, (s, e) in recs.items():
        x = identity(b[s:e], F, SU, C)
        if not x:
            continue
        p, f, sn, c = x
        day, year = struct.unpack_from("<HH", b, s + p)
        try:
            dob = datetime.date(year, 1, 1) + datetime.timedelta(days=day)
        except (ValueError, OverflowError):
            dob = None
        out.append({"uid": u, "id": u & 0xFFFFFFFF, "Pfna": F.get(f), "Psna": SU.get(sn), "Pcna": C.get(c),
                    "dob": dob})
    return b, recs, out


def trailer_present(b, recs, u):
    """The walk can take a false trailer near the table's start (merged Italy save: Maldini 45, Baresi 52,
    Tassotti 68 - trailers 1-6 replaced by look-alikes): look for the person's own trailer [u32 index][uid] in
    the table's span - his uid, or (re-created by the merge) his old id as the uid's high half with a new id
    2000000000+ as the low half."""
    lo = min(s for s, _ in recs.values()) - 100000
    hi = max(e for _, e in recs.values()) + 100000
    n = len(recs) + 1000
    for pat, off in ((struct.pack("<Q", u), 0), (struct.pack("<I", u >> 32), 4)):
        k = b.find(pat, lo, hi)
        while k >= 0:
            q = k - off
            idx = struct.unpack_from("<I", b, q - 4)[0]
            low = struct.unpack_from("<I", b, q)[0]
            if idx < n and (off == 0 or 2000000000 <= low < 2100000000):
                return True
            k = b.find(pat, k + 1, hi)
    return False


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save, country = sys.argv[1], sys.argv[2].lower()
    fp, clubs = file_persons(country)
    anchors = [u for u in sorted(fp) if u % MULT == 0][::40]
    b, recs, gp = game_persons(save, anchors)
    n_recs = len(recs)
    # the merge keeps the old id in the uid's high half when it re-creates a person under a new id
    # (Nedved 8440 → 8440 << 32 | 2002042462): a file person is in the game when his uid is, or his old id
    # (base person) / random high half (created person) is a high half there
    his = {u >> 32 for u in recs}
    by_hi = defaultdict(list)
    for g in gp:
        by_hi[g["uid"] >> 32].append(g)
    by_key = defaultdict(list)
    for g in gp:
        for k in keys(g["Pfna"], g["Psna"], g["Pcna"]):
            by_key[k].append(g)

    def matches(d):
        found = []
        for k in keys(d.get("Pfna"), d.get("Psna"), d.get("Pcna")):
            for g in by_key.get(k, []):
                if d.get("dob") and g["dob"] and abs((g["dob"] - d["dob"]).days) > 2:
                    continue
                if g not in found:
                    found.append(g)
        return found

    missing, dups, present, noname = [], [], [], 0
    for u, d in fp.items():
        walk = u in recs or (u >> 32) in his
        m = matches(d) if keys(d.get("Pfna"), d.get("Psna"), d.get("Pcna")) else []
        if d.get("deleted"):
            # a live person only (name and birth date decoded): a deleted person keeps a nameless record in the
            # save (De Rossi 829412 - the port's re-creation is the live one)
            if by_hi.get(u >> 32):
                present.append((u, d, by_hi[u >> 32]))
        elif not walk and not m and not trailer_present(b, recs, u):
            if not keys(d.get("Pfna"), d.get("Psna"), d.get("Pcna")):
                noname += 1
            missing.append((u, d))
        elif d.get("dob") and len({g["uid"] for g in m}) > 1:
            dups.append((u, d, m))

    def name(d):
        return d.get("Pcna") or f'{d.get("Pfna") or ""} {d.get("Psna") or ""}'.strip()

    def fid(u):
        return u // MULT if u % MULT == 0 else u

    lines = [f"# {country} — merged database check", "",
             f"Save: `{os.path.basename(save)}` — person records read {n_recs:,}, with identity {len(gp):,}.",
             f"File persons {len(fp):,}; missing without a name anywhere: {noname}.", "",
             f"## Missing in the game ({len(missing)})", "",
             "Changed by the file, not deleted; neither the id (uid or old id in the uid's high half) nor a person "
             "with that name and birth date is in the game. Club = the file's last contract.", "",
             "| file id | name | birth date | club |", "|---|---|---|---|"]
    lines += [f"| {fid(u)} | {name(d) or '?'} | {d.get('dob') or '?'} | {clubs.get(d.get('club'), d.get('club') or '-')} |"
              for u, d in sorted(missing, key=lambda x: (str(clubs.get(x[1].get('club'), x[1].get('club') or '')), name(x[1])))]
    lines += ["", f"## Duplicates ({len(dups)})", "", "| file id | name | birth date | game ids |", "|---|---|---|---|"]
    lines += [f"| {fid(u)} | {name(d)} | {d['dob']} | {', '.join(str(g['id']) for g in m)} |" for u, d, m in dups]
    lines += ["", f"## Deleted by the file but present ({len(present)})", "",
              "| file id | name | birth date | game ids |", "|---|---|---|---|"]
    lines += [f"| {fid(u)} | {name(d)} | {d.get('dob') or '?'} | {', '.join(str(g['id']) for g in m)} |" for u, d, m in present]
    path = DB.out(f"{country}_merged_check.md")
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"records {n_recs:,}, identity {len(gp):,}; missing {len(missing)}, duplicates {len(dups)}, "
          f"deleted but present {len(present)} → {path}")


if __name__ == "__main__":
    main()
