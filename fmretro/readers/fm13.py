"""
fm13.py
Reader of FM13's installed database: everything it can decode, with no country and no case.

    python -m fmretro.readers.fm13 [--db "<FM13 data/db/1330 folder>"]
    -> output/extract/fm13/persons.json  {person id: values} of every person whose identity block decodes
       output/extract/fm13/clubs.json, nations.json  {id: name, short name}

Format notes: docs/formats/fm13_database.md. Keys are the property names of the editor XML. "nation", "club" and "team" are
ids; competitions are ids only (their names are not decoded). CA / PA of a player are there when
their block is found with the person's height and weight; a negative PA is one the game draws.

Layout (found 2026-12-15 on Totti / Pirlo / Del Piero, field order by correlation with the FM19 save over
~1,900-3,100 matched persons; confirmed in the FM13 editor on Totti / Pirlo):
- server_db.dat: name tables, entries [00][u32 n][n UTF-16 chars][00 00][extra bytes] followed by the trailer
  [u32 idx][u32 id][u32 id]; persons reference the idx. Three tables in file order: first names, surnames, common names.
- people_db.dat: person records hold [u32 first][u32 surname][u32 common][u32 L][L UTF-16 chars + 00 00][u16 day]
  [u16 year] (day from 0); after the birth date: +7 nation, +11 index into the personality table (9 bytes a record).
  Player table: 70-byte records followed by [idx][person id][person id] (1-20, 0 = none).
"""
import collections
import datetime
import json
import os
import re
import struct
import sys
import zlib
from collections import defaultdict

import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DB = r"C:\Program Files (x86)\Steam\steamapps\common\Football Manager 2013\data\db\1330"
OUT_DIR = os.path.join(BASE_DIR, "output", "extract", "fm13")
CACHE = os.path.join(OUT_DIR, "cache")
MULT = 2 ** 32 + 1
NONE = 0xFFFFFFFF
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
# byte of FM13's 70-byte player record (docs/formats/fm13_database.md)
FM13_BYTES = {
    "PDcr": 16, "PDdr": 17, "PDfn": 18, "PDhd": 19, "PDls": 20, "PDmr": 21, "PDmv": 22, "PDps": 23, "PDpn": 24,
    "PDtk": 25, "PDvs": 26, "PDan": 33, "PDdc": 34, "PDpt": 36, "PDft": 38, "PDtc": 39, "PDfl": 42, "PDcs": 43,
    "PDtm": 44, "PDwr": 45, "PDlt": 46, "PDac": 50, "PDfk": 51, "PDst": 52, "PDsm": 53, "PDpc": 54, "PDjm": 55,
    "PDld": 56, "PDbl": 58, "PDbr": 59, "PDag": 61, "PDal": 62, "PDnf": 66, "PDde": 67, "PDcp": 68, "PDcc": 69}
FM13_GK_BYTES = {"PDhn": 27, "PDae": 28, "PDca": 29, "PDcm": 30, "PDkc": 31, "PDth": 32, "PDoo": 35, "PDrf": 37,
                 "PDec": 47, "PDro": 48, "PDtp": 49}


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
            v["team_index"] = struct.unpack_from("<I", pb, mk + 26)[0]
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


def player_records(pb):
    """{person id: the 70-byte player record}."""
    t = find_table(pb, 70)
    return {struct.unpack_from("<I", pb, pos + 4)[0]: pb[t[i - 1] + 12:pos] for i, pos in t.items() if i - 1 in t}


def attributes(r):
    """{property: 1-20} of a player record; {} when the record has none."""
    if not r or len(r) != 70 or not any(r[16:]):
        return {}
    return {a: r[j] for a, j in {**FM13_BYTES, **FM13_GK_BYTES}.items() if 1 <= r[j] <= 20}


def abilities(pb, wanted):
    """{person id: (CA, PA)} for wanted = {person id: (weight, height)}: the player block of heights_weights, +11 / +13
    i16, accepted when its weight and height are the person's."""
    block = {}
    for m in re.finditer(rb"\x10\x27\x00\x00\x10\x27", pb):
        k = m.start() - 28
        if k >= 0 and pb[k + 4] == 2:
            block.setdefault(struct.unpack_from("<I", pb, k)[0],
                             struct.unpack_from("<hh", pb, k + 11) + struct.unpack_from("<HH", pb, k + 39))
    # person index of an id: a record ends with [u32 index][id][id]; one scan of the file for every id
    index = collections.defaultdict(set)
    want = np.array(sorted(wanted), "<u4")
    for o in range(4):
        z = np.frombuffer(pb, "<u4", (len(pb) - o) // 4, o)
        k = np.nonzero(z[1:-1] == z[2:])[0]
        k = k[np.isin(z[k + 1], want)]
        for i, pid in zip(z[k].tolist(), z[k + 1].tolist()):
            index[pid].add(i)
    out = {}
    for pid, size in wanted.items():
        found = {block[i][:2] for i in index[pid] if i in block and block[i][2:] == size}
        if len(found) == 1:
            out[pid] = found.pop()
    return out


def text(b, k, end):
    """(string, offset after it) of a [u32 n][n UTF-16 chars][00 00] at k, or None."""
    if k + 6 > end:
        return None
    e = k + 4 + 2 * struct.unpack_from("<I", b, k)[0]
    if not k + 4 < e <= k + 204 or e + 2 > end or b[e:e + 2] != b"\0\0":
        return None
    s = b[k + 4:e].decode("utf-16-le", "replace")
    return (s, e + 2) if s.isprintable() else None


def name_pair(b, a, end, before=b""):
    """(long name, short name): the first two strings that follow each other in b[a:end], after `before`."""
    k = b.find(before, a, end) if before else a
    while 0 <= k < end:
        x = text(b, k + len(before), end)
        y = x and text(b, x[1], end)
        if y:
            return x[0], y[0]
        k = b.find(before, k + 1, end) if before else k + 1
    return None


def entity_table(b, idx, pos, span=60000):
    """{index: trailer position} as walk_trailers, for tables of variable records: a trailer's id is never 0 or -1."""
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
                if lo == hi and 0 < lo < NONE:
                    found = k
                    break
            if found is None:
                break
            i, p = i + d, found
            tr[i] = p
    return tr


def table_names(b, table, before=b"", last=None):
    """{id: (long name, short name)} of the records of a table (a record starts after the trailer before it)."""
    out = {}
    for i in sorted(table):
        if last is not None and i > last:
            break
        end = table[i]
        a = table[i - 1] + 12 if i - 1 in table and end - table[i - 1] < 20000 else max(0, end - 6000)
        found = name_pair(b, a, end, before)
        if found:
            out[struct.unpack_from("<I", b, end + 4)[0]] = found
    return out


NATION_MARK = bytes.fromhex("0000000001000000")   # the bytes before a nation's name (people of the nation come first)


def nations(db):
    """({id: (name, short name)}, {table position: id}); found from Italy (id 776)."""
    sv = load(db, "server_db.dat")
    k = sv.find(NATION_MARK + struct.pack("<I", 5) + "Italy".encode("utf-16-le"))
    k = sv.find(struct.pack("<II", 776, 776), k)
    if k < 0:
        sys.exit("nation table not found")
    table = entity_table(sv, struct.unpack_from("<I", sv, k - 4)[0], k - 4)
    names = table_names(sv, table, NATION_MARK)
    return names, {i: struct.unpack_from("<I", sv, pos + 4)[0] for i, pos in table.items()
                   if struct.unpack_from("<I", sv, pos + 4)[0] in names}


def clubs(db):
    """{club id: (name, short name)}; the table of club_ids."""
    sv = load(db, "server_db.dat")
    k = sv.find(struct.pack("<II", 1100, 1100))
    while k >= 0:
        if sv.rfind("AS Roma".encode("utf-16-le"), max(0, k - 6000), k) >= 0:
            return table_names(sv, walk_trailers(sv, struct.unpack_from("<I", sv, k - 4)[0], k - 4))
        k = sv.find(struct.pack("<II", 1100, 1100), k + 1)
    sys.exit("club table not found")


def teams(db, index):
    """{team position: team id}; a first team's id is its club's. index = Roma's team position (Totti's contract)."""
    sv = load(db, "server_db.dat")
    k = sv.find(struct.pack("<III", index, 1100, 1100))
    if k < 0:
        sys.exit("team table not found")
    return {i: struct.unpack_from("<I", sv, pos + 4)[0] for i, pos in entity_table(sv, index, k).items()}


def extract(db):
    """persons() with what is kept in other tables: attributes, CA / PA, career, achievements, relation targets."""
    out = persons(db)
    pb = load(db, "people_db.dat")
    play = player_records(pb)
    able = abilities(pb, {pid: (v.get("Pwes"), v["Phes"]) for pid, v in out.items() if v.get("Phes")})
    by_index = {v["index"]: pid for pid, v in out.items() if "index" in v}
    by_club, hist, ach = club_ids(db), player_history(db), achievements(db)
    nation_at, team_at = nations(db)[1], teams(db, out[12230]["team_index"])      # Totti, at Roma
    named = clubs(db)
    for pid, v in out.items():
        attrs = attributes(play.get(pid))
        if attrs:
            v["attributes"] = attrs
        if pid in able:
            v["Pcab"], v["Ppab"] = able[pid]
        rows = []
        for prop, level, perm, idx, reason in v.pop("relations_raw", []):
            if prop in ("Pfvp", "Pdsp"):
                if idx in by_index:
                    rows.append({"list": prop, "pers": by_index[idx], "leve": level, "perm": perm})
            elif by_club.get(idx):
                rows.append({"list": prop, "club": by_club[idx], "leve": level, "reason": reason})
        if rows:
            v["relations"] = rows
        if hist.get(pid):
            v["history"] = hist[pid]
        if ach.get(pid):
            v["achievements"] = ach[pid]
        v.pop("index", None)
        v["nation"] = nation_at.get(v["nation"])
        team = team_at.get(v.pop("team_index", None))
        if team:
            v["team"] = team                      # the club of the contract
            if team in named:
                v["club"] = team                  # its first team; other teams' clubs are not decoded
    return out


def main():
    db = sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else DEFAULT_DB
    out = extract(db)
    os.makedirs(OUT_DIR, exist_ok=True)
    for file, names in (("clubs.json", clubs(db)), ("nations.json", nations(db)[0])):
        with open(os.path.join(OUT_DIR, file), "w", encoding="utf-8") as f:
            json.dump({i: {"name": a, "short_name": b} for i, (a, b) in names.items()}, f, ensure_ascii=False, indent=0)
        print(f"{file}: {len(names):,}")
    path = os.path.join(OUT_DIR, "persons.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
    n = collections.Counter(k for v in out.values() for k in v)
    print(f"FM13 persons {len(out):,}; " + ", ".join(f"{k} {n[k]:,}" for k in (
        "personality", "positions", "attributes", "Pcab", "staff", "history", "relations", "achievements", "nation",
        "team", "club")), "->", path)


if __name__ == "__main__":
    main()
