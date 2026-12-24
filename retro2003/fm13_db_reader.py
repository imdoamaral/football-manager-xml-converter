"""FM13 database reader (late overlay source of the 2003/04 work: user 2026-12-13, FM13 replaces FM17).

The FM13 save is encrypted (container "afe.", each file [u32 16][u32 16][16 bytes][cipher]); the game's own
database is not: data/db/1330/*.dat = "\\x02\\x01tad." + 3 bytes + one zlib stream. Read from the install:

    python -m retro2003.fm13_db_reader <country> [--db "<FM13 data/db/1330 folder>"]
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
  1 GK, 2 sweeper (no FM24 position, not taken; 2026-12-16: Bonucci 19, Nesta 14 - read as GK before), 3 DL, 4 DC, 5 DR, 6 DM, 7 ML, 8 MC, 9 MR, 10 AML, 11 AMC, 12 AMR, 13 ST, 14 WBL, 15 WBR;
  40 left foot, 41 right foot; hidden: 57 dirtiness, 60 consistency, 63 important matches,
  64 injury proneness, 65 versatility.
Player history (pl_hist_*.dat, raw): see player_history. Height / weight: see heights_weights.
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
import struct
import sys
import unicodedata
import zlib
from collections import defaultdict

from fmretro import db_profile as DB
DEFAULT_DB = r"C:\Program Files (x86)\Steam\steamapps\common\Football Manager 2013\data\db\1330"
CACHE = os.path.join(DB.SRC_DIR, "save_cache", "fm13")
MULT = 2 ** 32 + 1
NONE = 0xFFFFFFFF
FILE_SHIFT = 20                                   # file birth dates = real + 20 years (2003/04 as 2023/24)
PERSONALITY = ["Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"]
POSITIONS = {1: "Pgoa", 3: "Pdls", 4: "Pdce", 5: "Pdrs", 6: "Pdmc", 7: "Pmls", 8: "Pmce", 9: "Pmrs",
             10: "Paml", 11: "Pamc", 12: "Pamr", 13: "Pace", 14: "Pwbl", 15: "Pwbr"}
FEET = {40: "PDlf", 41: "PDri"}
HIDDEN = {57: "PDdt", 60: "PDcy", 63: "PDim", 64: "PDij", 65: "PDvt"}   # PDvt = versatility (FM24 prop)
# staff record (42 bytes, table found from Ancelotti 20178): byte -> FM24 property. Same order as FM17's staff
# block (fm17_save_reader FM17_STAFF_*: FM17 byte - 23), every value checked on Ancelotti's FM13 editor screens
# (user 2026-12-15). Scale 1-20 like the file; 0 = not set in FM13 (the game fills it) -> not taken. One
# goalkeeping attribute -> FM24's three. Tactical-style bytes with no known FM24 property (3, 6, 8, 9, 17-19,
# 27: free roles, marking, offside trap, sitting back, playmaker, substitutes...) and chairman bytes not taken.
STAFF = {1: "NDat", 4: "NDdi", 5: "NDld", 11: "NDpr", 13: "NDwy", 14: "NDde", 15: "NDbp", 16: "NDmg", 20: "NDdp",
         21: "NDfm", 22: "NDfx", 23: "NDht", 24: "NDsr", 25: "NDto", 26: "NDwd", 28: ("NDgs", "NDgh", "NDgd"),
         29: "NDja", 30: "NDjp", 31: "NDmm", 32: "NDmo", 33: "NDph", 34: "NDtk", 35: "NDca", 36: "NDdf",
         37: "NDfi", 38: "NDmn", 39: "NDth", 40: "NDtc"}
# relation list right after the identity block (+19 from the birth date): [01][u8 n] then n x
# [u8 table][u8 kind][u8 level][u8 extra][u32 index][u8 reason 0-10]; table 3 persons (kind 1 favourite, 2 disliked),
# table 1 clubs (kind 3 favourite, 4 disliked); extra 79 = permanent (as in the saves); index -1 = none.
# Checked on Totti against the FM13 editor (user 2026-12-15): every target, level and permanent flag.
RELATION_KIND = {(3, 1): "Pfvp", (3, 2): "Pdsp", (1, 3): "Pfvc", (1, 4): "Pdsc"}
# preferred moves: u64 right before the first-name id, same bits as the FM21 save (Totti: 7 killer balls,
# 21 lobs keeper, 36 / 8 long shots / long free kicks, 45 free kicks with power = his 5 moves in the editor)
from fmretro.fm21_save_reader import PREFERRED_MOVES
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
    t_pers, t_play, t_staff = find_table(pb, 9), find_table(pb, 70), find_table(pb, 42, 20178)
    staff = {struct.unpack_from("<I", pb, pos + 4)[0]: pb[t_staff[i - 1] + 12:pos]
             for i, pos in t_staff.items() if i - 1 in t_staff}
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
        moves = struct.unpack_from("<Q", pb, q - 24)[0]
        if moves:
            v["moves"] = [PREFERRED_MOVES[k] for k in range(64) if moves >> k & 1
                          and k < len(PREFERRED_MOVES) and PREFERRED_MOVES[k]]
        rel = relations(pb, p + 19)
        if rel:
            v["relations_raw"] = rel
        # person table: the record ends with [u32 index][id][id]; relations name persons by that index
        k = pb.find(struct.pack("<II", pid, pid), p, p + 8000)
        if k > 0:
            v["index"] = struct.unpack_from("<I", pb, k - 4)[0]
        # club contract: [02 ff 00 x6][u16 day][u16 year start][00][19][squad number][00 x7][u32 person index]
        # [u32 team index][u8 job] - job codes as FM17's (1 player, 16 manager, 20 assistant...): Totti 1, Ancelotti
        # 16; squad number Totti 10, De Rossi 16, Giovinco 12 (FM13 editor, user 2026-12-15)
        mk = pb.rfind(b"\x02\xff\x00\x00\x00\x00\x00\x00", max(0, p - 400), p)
        if mk > 0 and pb[mk + 12:mk + 14] == b"\x00\x19" and "index" in v \
                and struct.unpack_from("<I", pb, mk + 22)[0] == v["index"]:
            v["job"] = pb[mk + 30]
        r = staff.get(pid)
        if r and len(r) == 42 and any(r):
            v["staff"] = {}
            for j, f in STAFF.items():
                if r[j]:
                    for g in (f if isinstance(f, tuple) else (f,)):
                        v["staff"][g] = r[j]
            if "index" in v:     # [index][01][u16 reputation current, home, world][u16 CA][u16 PA] (Ancelotti)
                j = pb.rfind(struct.pack("<I", v["index"]) + b"\x01", max(0, p - 4000), p)
                if j > 0:
                    rep, home, world, ca, pa = struct.unpack_from("<5H", pb, j + 5)
                    if 0 < ca <= pa <= 200:
                        v["staff"].update(Ncra=ca, Npta=pa)
        r = pers.get(pid)
        if r and len(r) == 9 and any(r[1:]):
            v["personality"] = dict(zip(PERSONALITY, r[1:9]))
        r = play.get(pid)
        if r and len(r) == 70 and any(r[16:]):
            v["positions"] = {k: r[j] for j, k in POSITIONS.items()}
            v["feet"] = {k: r[j] for j, k in FEET.items()}
            v["hidden"] = {k: r[j] for j, k in HIDDEN.items()}
        out.setdefault(pid, v)
    hw = heights_weights(pb)
    for v in out.values():
        h, w = hw.get(v.get("index"), (0, 0))
        if 140 <= h <= 220:
            v["Phes"] = h
        if 40 <= w <= 130:
            v["Pwes"] = w
    return out


def heights_weights(pb):
    """{person-table index: (height cm, weight kg)} of FM13 players. Player block in people_db.dat:
    [u32 person index][02][u16 x5 reputations / ability][u32]...[+28 10 27 00 00 10 27 ..]
    [+38 flag][+39 u16 weight][+41 u16 height]; 0 = not set. Found 2026-12-20 on the user's FM13 editor
    values (Totti 180 / 82, Buffon 190 / 80, Del Piero 173 / 73); 255 of 410 Italy heights = FM19's, most of
    the rest 1-2 cm off. Non-players of 2012/13 (Brunner, Jancker, Longo) have a [index][01] block: none."""
    out = {}
    for m in re.finditer(rb"\x10\x27\x00\x00\x10\x27", pb):
        k = m.start() - 28
        if k < 0 or pb[k + 4] != 2:
            continue
        i = struct.unpack_from("<I", pb, k)[0]
        w, h = struct.unpack_from("<HH", pb, k + 39)
        out.setdefault(i, (h, w))
    return out


def relations(pb, p):
    """Raw relation rows [(list, level, permanent, target index, reason)] at p, or [] when the list does not
    parse. The 9th byte of an entry is the reason (0-10; Buffon's, Kaka's... are not 0 - read as a parse failure
    until 2026-12-18, when only 1,157 of 2,593 Italy persons got club relations)."""
    if pb[p] != 1:
        return []
    n, out = pb[p + 1], []
    for e in range(n):
        o = p + 2 + 9 * e
        table, kind, level, extra, idx = struct.unpack_from("<BBBBI", pb, o)
        if table > 4 or level > 100:
            return []
        if (table, kind) in RELATION_KIND and idx != NONE:
            out.append((RELATION_KIND[(table, kind)], level, extra == 79, idx, pb[o + 8]))
    return out


# achievements ("Feitos"), server_db.dat: one record per row, [u32 index][ff x8][00][u32 person id][u8 place]
# [u32 n fields], then n x [4-char tag, bytes reversed][u8 type][value]: type 1 / 2 u32 ('team' club id, 'nati'
# nation id, 'comp' competition id, 'year', 'job '), 13 date [00][u16 day of year from 0][u16 year], 3 one byte
# ('prom'). SI ids = FM24 ids (Roma 1100, Italy 776, Serie A 32, Coppa Italia 1301412). Places as FM19 / FM24
# (1 winner, 2 runner-up, 3, 4...). Checked on Totti (25 rows, the editor's list in the same order, first row
# Coppa Italia runner-up 19.6.1993) and Pirlo (user prints 2026-12-15).
ACH_RE = re.compile(rb"(?s)\xff{8}\x00(.{4})([\x00-\x3f])(.)\x00\x00\x00(?=maet|itan|pmoc|etad|raey| boj)")


def achievements(db):
    """{FM13 person id: [{team (club or nation id), comp, plac, year, date}]}."""
    b = load(db, "server_db.dat")
    out = defaultdict(list)
    for m in ACH_RE.finditer(b):
        k, row, ok = m.end(), {"plac": m.group(2)[0]}, True
        for _ in range(m.group(3)[0]):
            tag, t = b[k:k + 4][::-1].decode("latin1").strip(), b[k + 4]
            k += 5
            if t in (1, 2):
                row[tag] = struct.unpack_from("<I", b, k)[0]
                k += 4
            elif t == 13:
                day, year = struct.unpack_from("<HH", b, k + 1)
                row["date"] = (datetime.date(year, 1, 1) + datetime.timedelta(days=day)).isoformat()
                k += 5
            elif t == 3:
                row[tag] = b[k]
                k += 1
            else:
                ok = False
                break
        if not ok or "comp" not in row or not ("team" in row or "nati" in row):
            continue
        year = int(row["date"][:4]) if "date" in row else row.get("year")
        if not year:
            continue
        r = {"team": row.get("team", row.get("nati")), "comp": row["comp"], "plac": row["plac"], "year": year}
        if "date" in row:
            r["date"] = row["date"]
        out[struct.unpack_from("<I", m.group(1))[0]].append(r)
    return out


def player_history(db):
    """{FM13 person id: [{year, Ttea, competition, apps, goals, flag}]} from pl_hist_*.dat (stored raw, no zlib;
    2026-12-20). pl_hist_index: [u32 n] at +9, then n x [u32 person id][u32 slot]; pl_hist_id: from +9 one
    [u32 first row][u32 last row] per slot (byte offsets into dt, rows contiguous); pl_hist_dt: from +9 rows
    of 30 bytes [u16 season start year][u8 flag: 1 loan, 2 youth][u8 apps][u8 goals][i32 fee, -1 none]
    [u32 team][u32 team][i32 competition][i32 competition][u8 order in the year][u32 next row, -1 last].
    Team / competition are FM ids (Totti 12230: Roma 1100 / Serie A 32 every season, 2002: 24 apps 14 goals)."""
    raw = lambda n: open(os.path.join(db, n), "rb").read()
    ix, idf, dt = raw("pl_hist_index.dat"), raw("pl_hist_id.dat"), raw("pl_hist_dt.dat")
    n = struct.unpack_from("<I", ix, 9)[0]
    out = {}
    for i in range(n):
        pid, slot = struct.unpack_from("<II", ix, 13 + 8 * i)
        a, z = struct.unpack_from("<II", idf, 9 + 8 * slot)
        rows = []
        for o in range(a, z + 1, 30):
            y, flag, apps, goals, _fee, team, _t2, comp, _c2, _order, _nxt = struct.unpack_from(
                "<HBBBiIIiiBI", dt, 9 + o)
            rows.append({"year": y, "Ttea": team, "competition": comp, "apps": apps, "goals": goals, "flag": flag})
        out[pid] = rows
    return out


def club_ids(db):
    """{FM13 club index: club id} - the club table in server_db.dat (records followed by [index][id][id]),
    found from Roma (id 1100 = the FM24 id; SI club ids are stable)."""
    sv = load(db, "server_db.dat")
    best = {}
    k = sv.find(struct.pack("<II", 1100, 1100))
    while k >= 0:              # the club record holds its name: "AS Roma" shortly before the trailer
        if sv.rfind("AS Roma".encode("utf-16-le"), max(0, k - 6000), k) >= 0:
            best = walk_trailers(sv, struct.unpack_from("<I", sv, k - 4)[0], k - 4)
            break
        k = sv.find(struct.pack("<II", 1100, 1100), k + 1)
    return {i: struct.unpack_from("<I", sv, pos + 4)[0] for i, pos in best.items()}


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
        stat["with staff"] += "staff" in v
        stat["with a club job"] += "job" in v
        stat["with moves"] += bool(v.get("moves"))
    path = DB.src(f"{country}_fm13.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"FM13 persons decoded {len(p13):,}; {dict(stat)} → {path}")


if __name__ == "__main__":
    main()
