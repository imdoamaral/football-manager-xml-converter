"""FM13 database reader (late overlay source of the 2003/04 work: user 2026-12-13, FM13 replaces FM17).

The FM13 save is encrypted (container "afe.", each file [u32 16][u32 16][16 bytes][cipher]); the game's own
database is not: data/db/1330/*.dat = "\\x02\\x01tad." + 3 bytes + one zlib stream. Read from the install:

    python fm13_db_reader.py <country> [--db "<FM13 data/db/1330 folder>"]
    → output/2003/src/<country>_fm13.json  {file person id or uid: FM13 values}

Layout (found 2026-12-15 on Totti / Pirlo / Del Piero, field order by correlation with the FM19 save over
~1,900-3,100 matched persons; confirmed by the user in the FM13 editor 2026-12-15 on Totti / Pirlo - Totti's adaptability is 0 there too):
- server_db.dat: name tables, entries [00][u32 n][n UTF-16 chars][00 00][extra bytes] followed by the trailer
  [u32 idx][u32 id][u32 id]; persons reference the idx. Three tables in file order: first names, surnames,
  common names (starts found by idx 0: Jesper / Brown... / Juanito).
- people_db.dat: person records hold [u32 first][u32 surname][u32 common][u32 L][L UTF-16 chars + 00 00, the
  full name, mostly empty][u16 day][u16 year] (day of the year from 0); after the birth date: +7 u32 nation, +11 u32 index into the personality table.
  Personality table: 9-byte records, each followed by its trailer [idx][person id][person id]:
  [0][Pada][Pamb][Ploy][Ppre][Ppro][Pspo][Ptem][Pcvy] (the FM17 order). The trailer gives the person's id.
  Player table: 70-byte records followed by [idx][person id][person id] (1-20 scale, 0 = none):
  2 GK, 3 DL, 4 DC, 5 DR, 6 DM, 7 ML, 8 MC, 9 MR, 10 AML, 11 AMC, 12 AMR, 13 ST, 14 WBL, 15 WBR;
  40 left foot, 41 right foot; hidden: 57 dirtiness, 60 consistency, 63 important matches,
  64 injury proneness, 65 versatility.
Match to the file's persons: surname (accent-free) + real birth date (file dates = real + 20 years), else
first name + surname + birth year when one candidate.
"""
import datetime
import json
import os
import re
import struct
import sys
import unicodedata
import zlib
from collections import defaultdict

import db_profile as DB

DEFAULT_DB = r"C:\Program Files (x86)\Steam\steamapps\common\Football Manager 2013\data\db\1330"
CACHE = os.path.join(DB.SRC_DIR, "save_cache", "fm13")
MULT = 2 ** 32 + 1
NONE = 0xFFFFFFFF
FILE_SHIFT = 20                                   # file birth dates = real + 20 years (2003/04 as 2023/24)
PERSONALITY = ["Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"]
POSITIONS = {2: "Pgoa", 3: "Pdls", 4: "Pdce", 5: "Pdrs", 6: "Pdmc", 7: "Pmls", 8: "Pmce", 9: "Pmrs",
             10: "Paml", 11: "Pamc", 12: "Pamr", 13: "Pace", 14: "Pwbl", 15: "Pwbr"}
FEET = {40: "PDlf", 41: "PDri"}
HIDDEN = {57: "PDdt", 60: "PDcy", 63: "PDim", 64: "PDij", 65: "PDvt"}   # PDvt = versatility (FM24 prop)
NAME_RE = re.compile(rb"\x00([\x01-\x60])\x00\x00\x00")
NAME_TABLE_FIRST = ("Jesper", "Lars Erik")       # idx 0 / 1 of the first-name table


def load(db, name):
    """A database file, decompressed (cached)."""
    os.makedirs(CACHE, exist_ok=True)
    cache = os.path.join(CACHE, name)
    src = os.path.join(db, name)
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(src):
        return open(cache, "rb").read()
    d = open(src, "rb").read()
    if d[2:6] != b"tad.":
        sys.exit(f"{name}: not an FM13 database file")
    b = zlib.decompress(d[9:])
    open(cache, "wb").write(b)
    return b


def name_entries(b):
    out = []
    for m in NAME_RE.finditer(b):
        n = m.group(1)[0]
        e = m.end() + 2 * n
        if b[e:e + 2] != b"\x00\x00":
            continue
        try:
            s = b[m.end():e].decode("utf-16-le")
        except UnicodeDecodeError:
            continue
        if not s or not s.isprintable():
            continue
        # the trailer is followed by the next entry's [00][u32 n] (a look-alike inside the extra bytes is not:
        # 'Franklin' read as idx 256)
        for t in range(e + 2, e + 40):
            idx, a, c = struct.unpack_from("<III", b, t)
            if a == c and idx < 2_000_000 and NAME_RE.match(b, t + 12):
                out.append((m.start(), idx, s))
                break
    return out


def name_tables(b):
    """First names, surnames, common names {idx: name}: each table starts at an idx-0 entry followed by idx 1;
    the first-name table's (idx 1 'Lars Erik') and the next two, in file order."""
    ents = name_entries(b)
    starts = [n for n in range(len(ents) - 1) if (ents[n][1], ents[n + 1][1]) == (0, 1)]
    first = next((k for k, n in enumerate(starts) if ents[n + 1][2] in NAME_TABLE_FIRST), None)
    if first is None or first + 3 > len(starts):
        sys.exit("name tables not found")
    starts = [ents[n][0] for n in starts[first:first + 3]]      # Jesper / Ngamayama / Juanito (FM13 13.3)
    bounds = starts + [len(b)]
    tables = []
    for lo, hi in zip(bounds, bounds[1:]):
        d = {}
        for pos, idx, s in ents:
            if lo <= pos < hi:
                d.setdefault(idx, s)
        tables.append(d)
    return tables


def walk_trailers(b, idx, pos, span=60000):
    """{index: trailer position} of a table of records each followed by [u32 index][u32 id][u32 id]."""
    tr = {idx: pos}
    for d in (1, -1):
        i, p = idx, pos
        while i + d >= 0:
            pat, k, found = struct.pack("<I", i + d), p, None
            while True:
                k = b.find(pat, k + 1, p + span) if d == 1 else b.rfind(pat, max(0, p - span), k)
                if k < 0:
                    break
                lo, hi = struct.unpack_from("<II", b, k + 4)
                if lo == hi:
                    found = k
                    break
            if found is None:
                break
            i, p = i + d, found
            tr[i] = p
    return tr


def find_table(b, size, anchor_id=12230):
    """A trailer table of fixed-size records holding anchor_id (Totti): the trailer [i][id][id] whose
    neighbours are `size` bytes away."""
    pat = struct.pack("<II", anchor_id, anchor_id)
    k = b.find(pat)
    while k >= 0:
        i = struct.unpack_from("<I", b, k - 4)[0]
        nxt = k - 4 + 12 + size
        if i < 2_000_000 and b[nxt:nxt + 4] == struct.pack("<I", i + 1):
            return walk_trailers(b, i, k - 4)
        k = b.find(pat, k + 1)
    sys.exit(f"table of {size}-byte records not found")


def persons(db):
    """{FM13 person id: values} of every person whose identity block decodes."""
    sv, pb = load(db, "server_db.dat"), load(db, "people_db.dat")
    F, S, C = name_tables(sv)
    t_pers, t_play = find_table(pb, 9), find_table(pb, 70)
    pers = {struct.unpack_from("<I", pb, pos + 4)[0]: pb[t_pers[i - 1] + 12:pos]
            for i, pos in t_pers.items() if i - 1 in t_pers}
    play = {struct.unpack_from("<I", pb, pos + 4)[0]: pb[t_play[i - 1] + 12:pos]
            for i, pos in t_play.items() if i - 1 in t_play}
    out = {}
    for m in re.finditer(rb"(?=[\x00\x01][\x6c-\xdc]\x07)", pb):
        p = m.start() - 1
        if p < 16:
            continue
        day, year = struct.unpack_from("<HH", pb, p)
        if not (day <= 366 and 1900 <= year <= 2012):
            continue
        # [first][surname][common][u32 L][L UTF-16 chars: full name, mostly empty][day][year] (Obafemi Martins:
        # L 25 "Obafemi Akinwunmi Martins")
        for L in range(0, 60):
            q = p - 2 * L - (2 if L else 0)            # a non-empty full name ends with 00 00
            if q < 16 or struct.unpack_from("<I", pb, q - 4)[0] != L:
                continue
            f, s, c = struct.unpack_from("<III", pb, q - 16)
            if (s in S or s == NONE) and (f in F or f == NONE) and (c in C or c == NONE) and not (s == NONE and c == NONE):
                break
        else:
            continue
        i = struct.unpack_from("<I", pb, p + 11)[0]
        if i not in t_pers:
            continue
        pid = struct.unpack_from("<I", pb, t_pers[i] + 4)[0]
        v = {"Pfna": F.get(f), "Psna": S.get(s), "Pcna": C.get(c),
             "dob": (datetime.date(year, 1, 1) + datetime.timedelta(days=day)).isoformat() if year > 1900 else None,
             "nation": struct.unpack_from("<I", pb, p + 7)[0]}
        r = pers.get(pid)
        if r and len(r) == 9 and any(r[1:]):
            v["personality"] = dict(zip(PERSONALITY, r[1:9]))
        r = play.get(pid)
        if r and len(r) == 70 and any(r[16:]):
            v["positions"] = {k: r[j] for j, k in POSITIONS.items()}
            v["feet"] = {k: r[j] for j, k in FEET.items()}
            v["hidden"] = {k: r[j] for j, k in HIDDEN.items()}
        out.setdefault(pid, v)
    return out


def norm(s):
    return re.sub(r"[^a-z ]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).strip()


def file_persons(country):
    """{uid: (first, surname, common, real birth date)} of the country file's persons (merged_check's reader)."""
    import merged_check as MC
    fp, _ = MC.file_persons(country)
    out = {}
    for u, d in fp.items():
        if d.get("deleted"):
            continue
        dob = d.get("dob")
        if dob:
            try:
                dob = dob.replace(year=dob.year - FILE_SHIFT)
            except ValueError:
                dob = dob.replace(year=dob.year - FILE_SHIFT, day=28)
        out[u] = (d.get("Pfna"), d.get("Psna"), d.get("Pcna"), dob)
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else DEFAULT_DB
    p13 = persons(db)
    by_sd, by_fsy = defaultdict(list), defaultdict(list)
    for pid, v in p13.items():
        for sur in {norm(v["Psna"]), norm(v["Pcna"])} - {""}:
            if v["dob"]:
                by_sd[(sur, v["dob"])].append(pid)
                by_fsy[(norm(v["Pfna"]), sur, v["dob"][:4])].append(pid)
    out, stat = {}, defaultdict(int)
    for u, (first, sur, common, dob) in file_persons(country).items():
        if not dob or not (sur or common):
            stat["no birth date / name in the file"] += 1
            continue
        cand = []
        for s in {norm(sur), norm(common)} - {""}:
            cand += by_sd.get((s, dob.isoformat()), [])
        cand = list(dict.fromkeys(cand))
        if len(cand) > 1:          # twins (Danilo / Dario D'Ambrosio, 1988-09-09): the first name decides
            cand = [c for c in cand if norm(p13[c]["Pfna"]) == norm(first)] or cand
        if not cand:
            for s in {norm(sur), norm(common)} - {""}:
                cand += by_fsy.get((norm(first), s, str(dob.year)), [])
            cand = list(dict.fromkeys(cand))
        if len(cand) != 1:
            stat["not found" if not cand else "several candidates"] += 1
            continue
        v = dict(p13[cand[0]], fm13_id=cand[0])
        if v["dob"] and v["dob"] != dob.isoformat():
            v["file_dob"] = dob.isoformat()          # matched on first name + surname + year: the day differs
        out[str(u // MULT if u % MULT == 0 else u)] = v
        stat["matched"] += 1
        for k in ("personality", "positions", "hidden"):
            stat[f"with {k}"] += k in v
    path = DB.src(f"{country}_fm13.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"FM13 persons decoded {len(p13):,}; {dict(stat)} → {path}")


if __name__ == "__main__":
    main()
