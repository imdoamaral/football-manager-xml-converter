"""FM 2008 database reader: attributes of players that neither FM13 nor the 2007/08 XML describes (user 2026-12-23).

The game's own database, read from the install (container as FM13's: "\\x02\\x01tad." + 3 bytes + one zlib stream):

    python -m retro2003.fm08_db_reader <country> [--db "<FM 2008 db folder>"]
    → output/2003/src/<country>_fm08.json          {file key: FM 2008 values} of every matched person
      output/2003/fm24/<country>_fm08_matches.md   the players without another source of attributes, for review

Reads the BUILT file output/2003/fm24/<country>_fm24_final.xml (its players), <country>_fm13.json and
<country>_fm0708.json (pairs already known, who has an anchor). fm24_layer takes the attributes of
the players without another source from the output (retro2003/attributes.py: 10 or more of the 36).

Order of the sources (user 2026-12-23): FM13, then the 2007/08 XML, then FM 2008. CA / PA are of 2007/08 (many players in
decline): for information only, never copied.

Layout: docs/formats/fm08_database.md. Attribute bytes found by comparing 6,383 players with the 2007/08 XML, which has the
same ids: 81-97 % of the values equal in one byte, at most 32 % (feet 58 %, positions 64 %) in any other.

Matching, one candidate each: the FM13 / 2007/08 pair's id, else the file's own id (surname or birth date must agree), else
surname + birth date, else full or common name + birth date, else fm13_db_reader.loose_match (always reviewed). A pair found by
name needs both names to agree or a club in common until 2004 (fm13_db_reader.same_person).
Review list: mark a wrong row REJECTED in the last column and run the reader again (kept out, kept in the list).
"""
import collections
import datetime
import json
import os
import re
import struct
import sys
import zlib

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from retro2003 import attributes as A
from retro2003 import fm13_db_reader as X

DEFAULT_DB = r"C:\Program Files (x86)\Sports Interactive\Football Manager 2008\data\updates\update-802\db\802"
MULT = 2 ** 32 + 1
NONE = 0xFFFFFFFF
PERSONALITY = X.PERSONALITY                       # bytes 1-8 of the 9-byte record, FM13's order
POSITIONS = {1: "Pgoa", 13: "Pdls", 14: "Pdce", 15: "Pdrs", 16: "Pdmc", 17: "Pmls", 18: "Pmce", 19: "Pmrs", 20: "Paml",
             21: "Pamc", 22: "Pamr", 23: "Pace", 24: "Pwbl", 25: "Pwbr"}
FEET = {51: "PDlf", 52: "PDri"}
HIDDEN = {68: "PDdt", 71: "PDcy", 74: "PDim", 75: "PDij", 76: "PDvt"}
OUTFIELD = {
    26: "PDcr", 27: "PDdr", 28: "PDfn", 29: "PDhd", 30: "PDls", 31: "PDmr", 32: "PDmv", 33: "PDps", 34: "PDpn",
    35: "PDtk", 36: "PDvs", 44: "PDan", 45: "PDdc", 47: "PDpt", 49: "PDft", 50: "PDtc", 53: "PDfl", 54: "PDcs",
    55: "PDtm", 56: "PDwr", 57: "PDlt", 61: "PDac", 62: "PDfk", 63: "PDst", 64: "PDsm", 65: "PDpc", 66: "PDjm",
    67: "PDld", 69: "PDbl", 70: "PDbr", 72: "PDag", 73: "PDal", 77: "PDnf", 78: "PDde", 79: "PDcp", 80: "PDcc"}
KEEPING = {37: "PDhn", 38: "PDae", 39: "PDca", 40: "PDcm", 41: "PDkc", 42: "PDth", 46: "PDoo", 48: "PDrf", 58: "PDec",
           59: "PDro", 60: "PDtp"}
FULL = 30                                         # of the 36 outfield attributes: a full record


def load(db, name):
    d = open(os.path.join(db, name), "rb").read()
    if d[2:6] != b"tad.":
        sys.exit(f"{name}: not a database file of this format")
    return zlib.decompress(d[9:])


def name_tables(sv):
    """First names, surnames, common names {position: name}. Entries [00][u32 n][n UTF-16 chars][00 00][extra]
    [u32 position][u32 id]; each table starts at position 0."""
    ents = []
    for m in X.NAME_RE.finditer(sv):
        e = m.end() + 2 * m.group(1)[0]
        if sv[e:e + 2] != b"\0\0":
            continue
        try:
            s = sv[m.end():e].decode("utf-16-le")
        except UnicodeDecodeError:
            continue
        if s and s.isprintable():
            ents.append((m.start(), s))
    tables, last = [], None
    for (a, s), (b, _) in zip(ents, ents[1:]):
        if not 0 <= b - a - 7 - 2 * len(s) - 8 <= 52:
            continue
        i = struct.unpack_from("<I", sv, b - 8)[0]
        if i == 0:
            tables.append({0: s})
            last = 0
        elif last is not None and last < i < last + 400:     # a name the pattern misses leaves a gap
            tables[-1][i] = s
            last = i
    tables = [t for t in tables if len(t) > 1000]
    if len(tables) != 3:
        sys.exit(f"name tables: {len(tables)} found, 3 expected")
    return tables


def table(pb, o, size):
    """([(person id, record)], end) of [u32 count] + count x [record][u32 position][u32 person id]."""
    n, o, out = struct.unpack_from("<I", pb, o)[0], o + 4, []
    for i in range(n):
        pos, pid = struct.unpack_from("<II", pb, o + size)
        if pos != i:
            sys.exit(f"table of {size}-byte records breaks at {i}")
        out.append((pid, pb[o:o + size]))
        o += size + 8
    return out, o


def persons(db):
    """{person id: values}."""
    pb = load(db, "people_db.dat")
    first, sur, common = name_tables(load(db, "server_db.dat"))
    limit = [max(t) + 400 for t in (first, sur, common)]
    m = re.search(rb"(?s)..[\x01-\x0f]\x00(?=.{9}\0\0\0\0.{4}.{9}\1\0\0\0.{4}.{9}\2\0\0\0.{4}.{9}\3\0\0\0)"
                  .replace(rb"\1", rb"\x01").replace(rb"\2", rb"\x02").replace(rb"\3", rb"\x03"), pb)
    if not m:
        sys.exit("personality table not found")
    start = m.start()                             # personality, player and staff tables follow each other
    pers, o = table(pb, start, 9)
    play, o = table(pb, o, 81)
    play = dict(play)
    # player block: [u32 person position][02][i16 x5: reputation current, home, world, CA, PA] ... +40 weight, +42 height
    block = {}
    for m in re.finditer(rb"\x10\x27\x00\x00\x10\x27", pb):
        k = m.start() - 28
        if k >= 0 and pb[k + 4] == 2:
            block.setdefault(struct.unpack_from("<I", pb, k)[0],
                             struct.unpack_from("<hh", pb, k + 11) + struct.unpack_from("<HH", pb, k + 40))
    out = {}
    for m in re.finditer(rb"(?s)(?=\0\0.[\0\1](?:[\x6c-\xff]\x07|[\0-\xd7]\x07)[\0\1])", pb[:start]):
        p = m.start() + 2                          # the birth date
        day, year = struct.unpack_from("<HH", pb, p)
        if day > 366 or not 1900 <= year <= 2007:
            continue
        if year == 1900 and (day or pb[p - 4:p] != bytes(4)):      # unknown date: 1900, day 0
            continue
        for n in range(60):                        # [first][surname][common][u32 n][n chars + 00 00][00 00][date]
            q = p - 2 - 2 * n - (2 if n else 0)
            if q >= 16 and struct.unpack_from("<I", pb, q - 4)[0] == n:
                break
        else:
            continue
        ids = struct.unpack_from("<III", pb, q - 16)
        if any(i != NONE and i > x for i, x in zip(ids, limit)) or ids[1] == ids[2] == NONE:
            continue
        i = struct.unpack_from("<I", pb, p + 38)[0]
        if i >= len(pers) or not struct.unpack_from("<I", pb, p + 7)[0] < 400:
            continue
        pid, r = pers[i]
        # the record ends with [00][flag][u32 person position][u32 person id]: proof that it is this person's
        k, pat, pos = p, struct.pack("<I", pid), None
        while pos is None:
            k = pb.find(pat, k + 1, p + 20000)
            if k < 0:
                break
            x = struct.unpack_from("<I", pb, k - 4)[0]
            if x < len(pers) and pb[k - 6] == 0 and pb[k - 5] in (0, 0x40, 0x80, 0xC0):
                pos = x
        if pos is None or pid in out:
            continue
        v = {"Pfna": first.get(ids[0]), "Psna": sur.get(ids[1]), "Pcna": common.get(ids[2]),
             "dob": (datetime.date(year, 1, 1) + datetime.timedelta(days=day)).isoformat() if year > 1900 else None}
        if any(r[1:]):
            v["personality"] = dict(zip(PERSONALITY, r[1:9]))
        if pos in block:
            v["CA"], v["PA"], w, h = block[pos]
            if 140 <= h <= 220:
                v["Phes"] = h
            if 40 <= w <= 130:
                v["Pwes"] = w
        r = play.get(pid)
        if r and any(r[26:]):
            v["positions"] = {f: r[j] for j, f in POSITIONS.items()}
            v["feet"] = {f: r[j] for j, f in FEET.items()}
            v["hidden"] = {f: r[j] for j, f in HIDDEN.items()}
            v["attributes"] = {f: r[j] for j, f in {**OUTFIELD, **KEEPING}.items() if 1 <= r[j] <= 20}
        out[pid] = v
    print(f"FM 2008 persons decoded: {len(out):,} of {len(pers):,}; with attributes "
          f"{sum(bool(v.get('attributes')) for v in out.values()):,}")
    return out


def careers(db):
    """{person id: [(year, club id)]}. pl_hist_dt.dat, from byte 9: 22-byte rows [u16 year][flag][apps][goals][i32 fee]
    [u32 club][u8][i32][u32 order]; pl_hist_index.dat: [u32 person][u32 slot]; pl_hist_id.dat: [u32 first][u32 last]
    row offset of a slot. Checked on Totti: Roma 1992-2006, his appearances and goals."""
    dt, slots, ix = (open(os.path.join(db, f"pl_hist_{x}.dat"), "rb").read() for x in ("dt", "id", "index"))
    out = {}
    for i in range(struct.unpack_from("<I", ix, 9)[0]):
        pid, slot = struct.unpack_from("<II", ix, 13 + 8 * i)
        a, z = struct.unpack_from("<II", slots, 9 + 8 * slot)
        out[pid] = [(struct.unpack_from("<H", dt, 9 + o)[0], struct.unpack_from("<I", dt, 18 + o)[0]) for o in range(a, z + 1, 22)]
    return out


def compact(s):
    return X.norm(s).replace(" ", "")


def match(fps, p08, f13, f07, rejected, clubs_of, career):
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
        pair = (f07.get(k) or {}).get("fm0708_uid") or 1
        for how, i in (("FM13 pair", (f13.get(k) or {}).get("fm13_id")),
                       ("2007/08 pair", pair // MULT if pair % MULT == 0 else None),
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
    twice = {i for i, n in collections.Counter(i for i, _ in hit.values()).items() if n > 1}
    for u in [u for u, (i, _) in hit.items() if i in twice]:      # one FM 2008 person for two of the file: neither
        several[u] = [hit.pop(u)[0]]
    return hit, several


def full_name(f, s, c):
    n = " ".join(x for x in (f, s) if x)
    return f"{n} ({c})" if n and c else n or c or "?"


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else DEFAULT_DB
    p08 = persons(db)
    f13, f07 = (json.load(open(DB.src(f"{country}_{x}.json"), encoding="utf-8")) for x in ("fm13", "fm0708"))
    from retro2003 import fm24_layer as L
    who = A.players(H.records(DB.out(f"{country}_fm24_final.xml")), L.prop_id, L.ADDR_ID)[0]
    source = A.anchors(country)[2]
    path, rejected = DB.out(f"{country}_fm08_matches.md"), {}
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            c = [x.strip() for x in line.split("|")]
            if len(c) > 10 and "REJECTED" in c[-2] and c[1].isdigit() and c[5].isdigit():
                k = int(c[1])
                rejected[(k * MULT if k < 2 ** 32 else k, int(c[5]))] = c[-2]
    fps = X.file_persons(country)
    hit, several = match(fps, p08, f13, f07, rejected, X.file_clubs(country), careers(db))
    json.dump({A.file_key(u): dict(p08[i], fm08_id=i, match=how) for u, (i, how) in hit.items()},
              open(DB.src(f"{country}_fm08.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    def row(u, i, how, note):
        v, (f, s, c, dob) = p08[i], fps.get(u) or (None,) * 4
        n = sum(a in (v.get("attributes") or {}) for a in OUTFIELD.values())
        return (f"| {A.file_key(u)} | {full_name(f, s, c)} | {dob or ''} | {who[u]['PCAB']} | {i} | "
                f"{full_name(v['Pfna'], v['Psna'], v['Pcna'])} | {v['dob'] or ''} | {v.get('CA', '')} | {n} | {how} | {note} |")

    alone = [u for u in who if source(A.file_key(u)) in (None, "FM 2008")]
    check, sure, stat = [], [], collections.Counter()
    for u in sorted(alone, key=lambda u: -(who[u]["PCAB"] or 0)):
        for i in several.get(u, []):
            if p08[i].get("attributes"):
                check.append(row(u, i, "several candidates", "not used"))
        if u not in hit:
            stat["no match"] += 1
            continue
        i, how = hit[u]
        v = p08[i]
        if not v.get("attributes"):
            stat["matched, FM 2008 has no attributes"] += 1
            continue
        f, s, c, dob = fps.get(u) or (None,) * 4
        a, b = {compact(s), compact(c)} - {""}, {compact(v["Psna"]), compact(v["Pcna"])} - {""}
        same = X.same_name((f, s, c), (v["Pfna"], v["Psna"], v["Pcna"])) and dob and dob.isoformat() == v["dob"]
        confirmed = how == "FM13 pair" and f13[A.file_key(u)].get("match") == "confirmed"
        note = "" if same or confirmed else ", ".join(x for x, y in (
            ("loose rule", how.startswith("loose")), ("name differs", a and not a & b),
            ("first name differs", f and v["Pfna"] and not c and X.norm(f)[:3] != X.norm(v["Pfna"])[:3]),
            ("birth date differs", dob and v["dob"] and dob.isoformat() != v["dob"]), ("no name in the file", not a)) if y)
        (check if note else sure).append(row(u, i, how, note))
        n = sum(x in v["attributes"] for x in OUTFIELD.values())
        stat["with attributes: " + ("30-36" if n >= FULL else "10-29" if n >= 10 else "under 10")] += 1
        stat["to check"] += bool(note)
    for (u, i), note in rejected.items():
        if u in who and i in p08:
            check.append(row(u, i, "", note))
    head = ["| File key | Name in the file | Born | CA | FM 2008 id | Name in FM 2008 | Born | CA in 2008 | Attributes (of 36) | "
            "Rule | Note |", "|" + "---|" * 11]
    lines = [f"# {country.title()}: players whose attributes would come from FM 2008", "",
             f"Only players without attributes in FM13 and in the 2007/08 XML. The build uses those with {A.FM08_MIN} or more. A wrong pair would "
             "give the player another one's attributes: write REJECTED in the last column of its row and run the reader again.",
             "", f"## To check ({len(check)})", "", *head, *check, "", f"## Same person by name and birth date, or already confirmed ({len(sure)})", "", *head, *sure]
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"{country}: {len(fps):,} persons in the file, {len(hit):,} matched; players without another source {len(alone):,}: "
          f"{dict(stat)} → {path}")


if __name__ == "__main__":
    main()
