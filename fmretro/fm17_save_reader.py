"""
fm17_save_reader.py
Person data from an FM17 save (user's choice, 2026-12-05: FM17 holds most retro players in their mature,
definitive state) for the persons of a country file: personality, favourite / disliked persons and clubs.
Format notes: docs/formats/fm17_save.md.

Usage: python -m fmretro.fm17_save_reader "<FM17 save .fm>[;<older save .fm>...]" <country> [--uids uid1,uid2,...]
    reads  output/2001/src/<country>_save_persons.json (FM21 persons: identity used for the match)
    writes output/2001/src/<country>_fm17.json  {FM21 uid: {"fm17_id", "personality", "relations"}}

Match FM21 person → FM17 record: same entity id with the same surname and real birth date, else surname +
first/common name + real birth date (FM21 save dates are the real ones + 19 years, the mod's age shift).
Relation targets: clubs by id (SI club ids are stable: Roma 1100, Real Madrid 1736); persons only when the
FM17 person is found among the FM21 persons of any *_save_persons.json by the same rule (else dropped: an FM17
id can belong to someone else in FM24 - Totti is 12230 in FM17, 2000066931 in FM21).
"""

import datetime
import glob
import json
import os
import re
import struct
import sys
import zlib

from fmretro import fm21_save_reader as R
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MULT = 2 ** 32 + 1
AGE_SHIFT = 19
PERSONALITY = ["Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"]   # DOB + 11..18
RELATIONS = {(1, 3): "Pfvc", (1, 4): "Pdsc", (3, 1): "Pfvp", (3, 2): "Pdsp"}
# career plans: only the layout seen on Totti / Buffon / Palombo ("Quer ser / Jogador / <club>", FM17 editor):
# [count 1][06][03 = club][u32 club id][u32 club id][01] - other plans (nation, competition, several rows) are not
# decoded yet (2026-12-05: FM17 editor samples needed)
# achievements ("Feitos"): person_record_history_ls.dat = header 13 bytes, u32 block count, per block
# [u32 n][n u32 offsets into person_record_history_dt.cmt]; the person record points at its block with
# [u32 block][05] in the 450 bytes before the birth date (Totti 1578 at -191, Cassano 2977 at -138, Buffon 1991);
# a person with several candidates takes the one no other person claims (30,721 persons have one candidate)
ACH_BLOCK_RE = re.compile(rb"(?=(....)\x05)", re.S)
ACH_CUTOFF = datetime.date(2001, 7, 1)
# player block: FM21 offsets - 1 (checked: Buffon GK 20 at 25, feet 35/100 at 64/65 = FM21 save; Pirlo DM/MC 20)
FM17_POSITIONS = {k: o - 1 for k, o in R.POSITIONS.items()}
FM17_GK, FM17_FEET = 25, {"PDlf": 64, "PDri": 65}
# preferred-move bits: FM21's table as it is (bicycle kick PMok = bit 23 in both). Bit 49 is NOT a move: Totti
# (FM17 save bits 7 8 21 36 47 49, FM17 editor 5 moves) and Buffon (FM17/FM21 saves PMaw PMGc + bit 49; FM21
# editor 2 moves, FM17 editor 1 - FM17 has no "Puxa Pelos Adeptos") - a flag the editors do not show (2026-12-06)
# staff attributes of non-player records (type 1): FM21 offset + 5 (FM17 has reputations as u16 and CA/PA as
# u16). Checked on Ancelotti against the FM17 editor (all exact) and by correlation with the FM21 save on 148
# Italian staff (best offset = +5 for every coaching / mental / knowledge attribute). Raw 1-20 or 5 x editor.
# Not taken: chairman attributes NDbs/NDin/NDpt/NDrs (FM17 editor 0, save values = game-generated), NDda
# (meaning unknown), tactical-style bytes without a known FM24 code (FM17 26, 29, 31, 32, 40-42, 50).
# One goalkeeping attribute in FM17 (51) -> the three FM24 ones.
FM17_STAFF_RAW = {"NDat": 24, "NDdi": 27, "NDld": 28, "NDpr": 34, "NDwy": 36, "NDbp": 38, "NDmg": 39,
                  "NDdp": 43, "NDfm": 44, "NDfx": 45, "NDht": 46, "NDsr": 47, "NDto": 48, "NDwd": 49}
FM17_STAFF_X5 = {"NDde": 37, "NDgs": 51, "NDgh": 51, "NDgd": 51, "NDja": 52, "NDjp": 53, "NDmm": 54, "NDmo": 55,
                 "NDph": 56, "NDtk": 57, "NDca": 58, "NDdf": 59, "NDfi": 60, "NDmn": 61, "NDth": 62, "NDtc": 63}
FM17_MOVES = list(R.PREFERRED_MOVES)
# preferred number: after the relations, [00 00 00 02][?][00][squad number][01][preferred number][?][01]
# (Totti 10 / 10; Cassano ff / 99 = no club in 2016, prefers 99 - FM17 editor; Smeltz 99 / 9)
PREF_NUMBER_RE = re.compile(rb"\x00\x00\x00\x02.\x00.\x01([\x01-\x63]).\x01", re.S)
# career plans: [u32 count] then count x [u8 condition][u8 job][u8 type 03 = club][u32 club][u32 club]; only
# job codes checked by name are written (see FM17_PLAN_JOB).
# FM17 and FM24 share the job codes (FM24 sample anexos-claude/fm24_planos_empregos.xml: Olheiro 14, Treinador
# de Guarda-Redes 34 = Cassano / Antonioli in the FM17 save); only codes checked by name are written. Totti's
# save row has 6 while the FM17 editor (database) shows Jogador: the game changed it during the save
# every job of the FM24 menu (sample anexos-claude/fm24_planos_todos_empregos.xml, menu order): 1 Jogador,
# 16 Treinador, 20 Adjunto, 2 Preparador, 54, 26, 34 Treinador de GR, 48, 14 Olheiro, 12, 22 - codes of the FM17
# save outside this menu (4, 6, 8, 10, 24, 38, 64: Totti / Buffon / Palombo / Zanetti have 6) are skipped
FM17_PLAN_JOB = {c: c for c in (1, 16, 20, 2, 54, 26, 34, 48, 14, 12, 22)}   # FM17 job code -> FM24 PcPj
# 6 is not an FM24 job: the game's in-save change of a "player" plan (Totti: 6 in the save, Jogador in the FM17
# database/editor; the other 6s are Buffon, Palombo, Zanetti) → written as Jogador (user, 2026-12-05)
FM17_PLAN_JOB[6] = 1
FM17_PLAN_CONDITION = {1: 1}      # 1 = wants to be


def career_plans(r, p):
    """Career-plan rows before the birth date (see FM17_PLAN_JOB); raw FM17 codes kept for the unmapped."""
    for q in range(max(0, p - 300), p - 4):
        n = struct.unpack_from("<I", r, q)[0]
        if not 1 <= n <= 8 or q + 4 + 11 * n > p:
            continue
        rows = [struct.unpack_from("<BBBII", r, q + 4 + 11 * i) for i in range(n)]
        if all(c in (1, 2) and t == 3 and a == b_ and 0 < a < 10_000_000 for c, _, t, a, b_ in rows):
            return [{"condition_fm17": c, "job_fm17": j, "club": a} for c, j, _, a, _ in rows]
    return []


def staff_job(r, p, teams):
    """Current club job of a non-player: contract [end date][start date][u8 type] ... [u32 team index +34] ...
    [u8 job +42] (job codes as the career plans: 16 Treinador, 34 Treinador de GR, 14 Olheiro...). Checked on
    Ancelotti (Bayern 16), Sarri (Napoli 16), Bucci (34), Giuseppe Baresi (Inter 14), Davide Ancelotti (26).
    Other jobs (FM17 editor): 10 Director Desportivo (Petrachi), 64 Director do Futebol Jovem (Tarantino),
    44 Chefe dos Olheiros (Milanetto). National-team jobs are not decoded (Ventura, Shevchenko: job 0) - None."""
    for q in range(60, p - 46):
        d1, y1, d2, y2 = struct.unpack_from("<HHHH", r, q)
        if 1950 <= y2 <= 2016 <= y1 <= 2030 and 1 <= d1 <= 366 and 1 <= d2 <= 366 and r[q + 8] < 12:
            team = teams.get(struct.unpack_from("<I", r, q + 34)[0])
            if team and r[q + 42]:
                return {"job": r[q + 42], "team": team, "since": y2}
            return None
    return None


def walk_trailer_table(b, idx, pos, span=60000):
    """{index: id} of a table of variable-size records ending in [u32 index][u32 id][u32 id], walked both ways
    from a known entry at pos (records with id -1 kept, unlike fm21_save_reader.walk_index_table)."""
    out = {idx: struct.unpack_from("<I", b, pos + 4)[0]}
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
            out[i] = struct.unpack_from("<I", b, p + 4)[0]
    return out


def achievement_rows(ls, dt, block, teams, comps, kind_at=3, cutoff=ACH_CUTOFF, skipped=None, places=(1, 2)):
    """FM17 achievement rows of one block → FM24 rows. Row: [3 bytes][u16 kind][ff x4][00][u32 team][00]
    [u32 opponent][ff x4][u16 competition][u16 award][u16 day][u16 year][u8 a][u8 b]..[u8 placing at +35].
    kind 0x20 = awards (award id at +25: player of the year, top scorer...) - not achievements, skipped.
    Types (checked on Totti against the FM17 editor; FM24 codes from anexos-claude/fm24_feitos_tipos.xml):
    placing 1 winner → 1, placing 2 runner-up → 2, placing 0 with b 0x80 first senior goal → 53, placing 0
    otherwise senior debut → 51; other placings not mapped yet (skipped).
    FM19 save (2003/04 work): same row except the kind u16, at +51 (kind_at); skipped = Counter of the rows
    left out (by reason); places = placings written as they are (FM19: 1-6, plac 3 = third place checked on
    Maldini - Milan 1989 / 2000 / 2003, Italy World Cup 1990)."""
    nb = struct.unpack_from("<I", ls, 13)[0]
    if block >= nb:
        return []
    k = 17
    for _ in range(block):
        k += 4 + 4 * struct.unpack_from("<I", ls, k)[0]
    n = struct.unpack_from("<I", ls, k)[0]
    out = []
    for off in struct.unpack_from(f"<{n}I", ls, k + 4):
        _, team, opp, comp, award, day, year = struct.unpack_from("<H4xxIxI4xHHHH", dt, off + 3)
        kind = struct.unpack_from("<H", dt, off + kind_at)[0]
        a, bb, placing = dt[off + 31], dt[off + 32], dt[off + 35]
        if kind == 0x20 or not year:
            continue
        date = datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)
        if date >= cutoff:
            continue
        plac = (placing if placing in places else None) if placing else (None if a else (53 if bb & 0x80 else 51))
        team_id, comp_id = teams.get(team), comps.get(comp)
        if plac is None or team_id is None or comp_id in (None, 0xFFFFFFFF):
            if skipped is not None:
                skipped[f"placing {placing} a {a}" if plac is None else
                        "team not in table" if team_id is None else "competition not in table"] += 1
            continue
        row = {"team": team_id, "comp": comp_id, "plac": plac, "year": year}
        if plac in (51, 53) and teams.get(opp) not in (None, 0xFFFFFFFF):
            row["otea"] = teams[opp]
        out.append(row)
    return sorted(out, key=lambda r: r["year"])


def load_file(save_path, name):
    """One file of the save container (game_db.dat, person_record_history_ls.dat...), cached."""
    cache = os.path.join(BASE_DIR, "output", "2001", "src", "save_cache", os.path.basename(save_path) + "." + name)
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(save_path):
        return open(cache, "rb").read()
    d = open(save_path, "rb").read()
    if d[2:6] != b"fmf.":
        sys.exit("not an FM save container")
    trailer = d.rfind(b"\x02\x01fmf.")
    toc = zlib.decompress(d[d.find(b"\x78\x9c", trailer):])
    files = {}
    # container version d[6]: 06 = FM17 (toc entries u32 x 3 + 16 bytes, data from 0x12); 07 = FM19 (u64 x 3 +
    # 16 bytes, data from 0x1A - the FM19 2003/04 save, 2026-12-06)
    fmt, size, base = ("<QQQ", 40, 0x1A) if d[6] >= 7 else ("<III", 28, 18)

    def rs(i):
        n = struct.unpack_from("<I", toc, i)[0]
        return toc[i + 4:i + 4 + n].decode("latin1"), i + 4 + n

    def pdir(i, prefix):
        n = struct.unpack_from("<I", toc, i)[0]; i += 4
        for _ in range(n):
            name, i = rs(i); ext, i = rs(i)
            files[prefix + name + ext] = struct.unpack_from(fmt, toc, i); i += size
        m = struct.unpack_from("<I", toc, i)[0]; i += 4
        for _ in range(m):
            name, i = rs(i); i = pdir(i, prefix + name + "/")
        return i

    pdir(rs(0)[1], "")
    key = next(k for k in files if k == name or k.endswith("/" + name))
    off, stored, _ = files[key]
    b = zlib.decompress(d[base + off:base + off + stored])
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    open(cache, "wb").write(b)
    return b


def walk_persons(b, names):
    """{person id: (start, end, trailer index)}: trailers [u32 index][u32 id][u32 id] after each record,
    walked from the first record whose identity decodes (anchor: any name pair followed by a trailer)."""
    def step(idx, pos, fwd):
        pat, k = struct.pack("<I", idx), pos
        while True:
            k = b.find(pat, k + 1, pos + 30000) if fwd else b.rfind(pat, max(0, pos - 30000), k)
            if k < 0:
                return None
            lo, hi = struct.unpack_from("<II", b, k + 4)
            if lo == hi and 0 < lo < 0xFFFFFFFF:   # [i][-1][-1] occurs inside records (it hid Maldini)
                return k

    anchors = []
    for pid in (52, 12230, 45, 11133, 829216):   # stable SI person ids (Baresi, FM17 Totti, Maldini, Buffon...)
        anchor = None
        k = b.find(struct.pack("<II", pid, pid))
        while k >= 0 and not anchor:
            i = struct.unpack_from("<I", b, k - 4)[0]
            if 0 < i < 1_000_000 and step(i + 1, k - 4, True) is not None and step(i - 1, k - 4, False) is not None:
                prev = step(i - 1, k - 4, False)
                if R.locate_identity(b[prev + 12:k - 4], *names):
                    anchor = (i, k - 4)
            k = b.find(struct.pack("<II", pid, pid), k + 1)
        if anchor:
            anchors.append(anchor)
    if not anchors:
        sys.exit("no person trailer found")
    # each anchor gives a chain of trailers; anchors can sit in other tables with the same [index][id][id] shape
    # (Maldini 45 in 17.0.0 → "Fey"): the longest chain is the person table, the others only fill its gaps
    # when they share at least one trailer position with it
    chains = []
    for anchor in anchors:
        tr = {anchor[0]: anchor[1]}
        for fwd in (False, True):
            i, pos = anchor
            while fwd or i > 0:
                k = step(i + (1 if fwd else -1), pos, fwd)
                if k is None:
                    break
                i += 1 if fwd else -1
                tr[i] = pos = k
        chains.append(tr)
    chains.sort(key=len, reverse=True)
    main_tr = dict(chains[0])
    for tr in chains[1:]:
        if any(main_tr.get(i) == pos for i, pos in tr.items()):
            for i, pos in tr.items():
                main_tr.setdefault(i, pos)
    out = {}
    for i in sorted(main_tr):
        if i - 1 in main_tr:
            out[struct.unpack_from("<I", b, main_tr[i] + 4)[0]] = (main_tr[i - 1] + 12, main_tr[i], i)
    return out


def _table_candidates(b, entity_id, limit=60):
    """Positions of [index][id][id] entries for `entity_id` (index < 200,000)."""
    pat, out, k = struct.pack("<II", entity_id, entity_id), [], -1
    while len(out) < limit:
        k = b.find(pat, k + 1)
        if k < 0:
            break
        if k >= 4 and struct.unpack_from("<I", b, k - 4)[0] < 200_000:
            out.append(k - 4)
    return out


def reference_tables(b, recs, names, ls, dt, sizes):
    """Club, team and competition tables ({index: id}). The indices differ between saves (17.3.0: Roma club 777,
    team 954; 17.0.0 other values), so each table is the candidate that decodes Totti (FM17 id 12230) right:
    favourite club 100 = Roma 1100 (club table), senior debut row = Roma v Brescia 1113 (team table) in Serie A
    32 (competition table)."""
    s, e, _ = recs[12230]
    r = b[s:e]
    p = R.locate_identity(r, *names)[0]
    fav = [struct.unpack_from("<I", r, p + 25 + 12 * j)[0] for j in range(r[p + 24])
           if r[p + 25 + 12 * j + 6:p + 25 + 12 * j + 9] == bytes([1, 3, 100])]
    clubs = next((t for t in (R.walk_index_table(b, c) for c in _table_candidates(b, 1100))
                  if any(t.get(x) == 1100 for x in fav)), {})
    debut = None
    for m in ACH_BLOCK_RE.finditer(r, max(0, p - 450), p):
        v = struct.unpack("<I", m.group(1))[0]
        if 0 < v < len(sizes) and sizes[v]:
            k = 17
            for _ in range(v):
                k += 4 + 4 * struct.unpack_from("<I", ls, k)[0]
            for off in struct.unpack_from(f"<{sizes[v]}I", ls, k + 4):
                kind, team, opp, comp = struct.unpack_from("<H4xxIxI4xH", dt, off + 3)
                if kind == 0x7A and dt[off + 35] == 0 and opp != 0xFFFFFFFF:
                    debut = (team, opp, comp)
                    break
        if debut:
            break
    teams = next((t for t in (R.walk_index_table(b, c) for c in _table_candidates(b, 1100))
                  if debut and t.get(debut[0]) == 1100 and t.get(debut[1]) == 1113), {})
    comps = {}
    for c in _table_candidates(b, 32):
        t = walk_trailer_table(b, struct.unpack_from("<I", b, c)[0], c)
        if debut and t.get(debut[2]) == 32:
            comps = t
            break
    if not (clubs and teams and comps):
        print(f"  reference tables: clubs {len(clubs):,}, teams {len(teams):,}, competitions {len(comps):,} "
              f"(an empty one = Totti not decoded as expected: relations / achievements of this save skipped)")
    return clubs, teams, comps


def decode_all(b, ls, dt):
    names = R.find_name_tables(b)
    recs = walk_persons(b, names)
    index_to_id = {i: pid for pid, (_, _, i) in recs.items()}
    sizes, k = [], 17
    for _ in range(struct.unpack_from("<I", ls, 13)[0]):
        sizes.append(struct.unpack_from("<I", ls, k)[0])
        k += 4 + 4 * sizes[-1]
    clubs, teams, comps = reference_tables(b, recs, names, ls, dt, sizes)
    ach_cands = {}
    people = {}
    for pid, (s, e, _) in recs.items():
        r = b[s:e]
        ident = R.locate_identity(r, *names)
        if not ident:
            continue
        p, f, su, c, _ = ident
        day, year = struct.unpack_from("<HH", r, p)
        rel = []
        for j in range(r[p + 24]):
            q = p + 25 + 12 * j
            if q + 12 > len(r):
                break
            ref, reason, _x, kind, sub, level, extra = struct.unpack_from("<IBBBBBB", r, q)
            lst = RELATIONS.get((kind, sub))
            if not lst:
                continue
            target = index_to_id.get(ref) if kind == 3 else clubs.get(ref)
            if target is not None:
                rel.append({"list": lst, "target": target, "level": level, "reason": reason,
                            "perm": extra == 79})
        plans = []
        for x in career_plans(r, p):
            if x["job_fm17"] in FM17_PLAN_JOB and x["condition_fm17"] in FM17_PLAN_CONDITION:
                plans.append({"condition": FM17_PLAN_CONDITION[x["condition_fm17"]],
                              "job": FM17_PLAN_JOB[x["job_fm17"]], "club": x["club"]})
            else:
                plans.append(dict(x, unmapped=True))
        cands = []
        for m in ACH_BLOCK_RE.finditer(r, max(0, p - 450), p):
            v = struct.unpack("<I", m.group(1))[0]
            if 0 < v < len(sizes) and sizes[v]:
                cands.append(v)
        ach_cands[pid] = cands
        player = {}
        if r[0] == 1 and len(r) > 64:
            staff = {k: r[o] for k, o in FM17_STAFF_RAW.items()}
            staff.update({k: max(1, min(20, round(r[o] / 5))) for k, o in FM17_STAFF_X5.items()})
            if all(1 <= v <= 20 for v in staff.values()):
                player["staff"] = staff
                ca, pa = struct.unpack_from("<HH", r, 15)    # staff CA / PA (Ancelotti 179 / 180, editor)
                if 0 < ca <= 200 and 0 < pa <= 200:
                    player["staff_ca"] = {"Ncra": ca, "Npta": pa}
            job = staff_job(r, p, teams)
            if job:
                player["job"] = job
        if r[0] in (2, 3) and len(r) > 130:
            player["positions"] = {k: r[o] for k, o in FM17_POSITIONS.items()}
            player["Pgoa"] = r[FM17_GK]
            player["feet"] = {k: r[o] for k, o in FM17_FEET.items()}
            names_at = p - struct.unpack_from("<I", r, p - 4)[0] - 16
            if names_at >= 8:
                word = int.from_bytes(r[names_at - 8:names_at], "little")
                player["preferred_moves"] = [FM17_MOVES[k] for k in range(len(FM17_MOVES))
                                             if word >> k & 1 and FM17_MOVES[k]]
            end = p + 25 + 12 * r[p + 24]
            m = PREF_NUMBER_RE.search(r, end, end + 80)
            if m:
                player["Ppsq"] = m.group(1)[0]
        people[pid] = {"player": player, "f": names[0].get(f), "s": names[1].get(su), "c": names[2].get(c), "career_plans": plans, "achievements": [],
                       "dob": (datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)).isoformat(),
                       "personality": dict(zip(PERSONALITY, r[p + 11:p + 19])), "relations": rel}
    claims = {}
    for cands in ach_cands.values():
        for v in cands:
            claims[v] = claims.get(v, 0) + 1
    for pid, cands in ach_cands.items():
        own = [v for v in cands if claims[v] == 1] if len(cands) > 1 else cands
        if len(own) == 1:
            people[pid]["achievements"] = achievement_rows(ls, dt, own[0], teams, comps)
    return people


def real_dob(fm21_dob):
    d = datetime.date.fromisoformat(fm21_dob)
    try:
        return d.replace(year=d.year - AGE_SHIFT).isoformat()
    except ValueError:            # 29 February
        return d.replace(year=d.year - AGE_SHIFT, day=28).isoformat()


def matcher(people):
    by_key, by_year = {}, {}
    for pid, q in people.items():
        by_key.setdefault((q["s"], q["dob"]), []).append(pid)
        by_year.setdefault((q["s"], q["dob"][:4]), []).append(pid)

    def match(uid, p):
        """FM21 person → FM17 id or None."""
        if not p.get("Pdob") or not p.get("Psna"):
            return None
        dob = real_dob(p["Pdob"])
        eid = int(uid) & 0xFFFFFFFF
        q = people.get(eid)
        if q and q["s"] == p["Psna"] and q["dob"] == dob:
            return eid
        cands = [pid for pid in by_key.get((p["Psna"], dob), [])
                 if people[pid]["f"] == p.get("Pfna") or people[pid]["c"] == p.get("Pcna")]
        if len(cands) == 1:
            return cands[0]
        if cands:
            return None
        # same surname, first/common name and birth YEAR, other day (user, 2026-12-05: Pelizzoli 18/01/1980 in
        # the mod, 18/11/1980 in FM17 → FM17's date is taken, see main); unique on both sides only
        cands = [pid for pid in by_year.get((p["Psna"], dob[:4]), [])
                 if people[pid]["f"] == p.get("Pfna") or people[pid]["c"] == p.get("Pcna")]
        return cands[0] if len(cands) == 1 else None
    return match


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    # several saves, most recent version first (user, 2026-12-05: 17.3.0, then 17.0.0 for persons the 17.3
    # update removed - Di Natale): "save1.fm;save2.fm"
    save_paths, country = sys.argv[1].split(";"), sys.argv[2].lower()
    only = set(sys.argv[sys.argv.index("--uids") + 1].split(",")) if "--uids" in sys.argv else None
    persons = json.load(open(os.path.join(BASE_DIR, "output", "2001", "src", f"{country}_save_persons.json"),
                             encoding="utf-8"))
    print("reading the FM17 save...")
    people = {}
    for save_path in save_paths:
        got = decode_all(load_file(save_path, "game_db.dat"), load_file(save_path, "person_record_history_ls.dat"),
                         load_file(save_path, "person_record_history_dt.cmt"))
        new = {pid: q for pid, q in got.items() if pid not in people}
        people.update(new)
        print(f"FM17 persons decoded from {os.path.basename(save_path)}: {len(got):,} ({len(new):,} new)")
    match = matcher(people)
    # FM17 id → FM21 uid for every FM21 person we know (relation targets)
    fm21_of = {}
    for path in glob.glob(os.path.join(BASE_DIR, "output", "2001", "src", "*_save_persons.json")):
        for uid, p in json.load(open(path, encoding="utf-8")).items():
            pid = match(uid, p)
            if pid is not None:
                fm21_of.setdefault(pid, int(uid))
    out, dropped = {}, 0
    for uid, p in persons.items():
        if only and uid not in only:
            continue
        pid = match(uid, p)
        if pid is None:
            continue
        q = people[pid]
        rel = []
        for x in q["relations"]:
            if x["list"] in ("Pfvp", "Pdsp"):
                if x["target"] not in fm21_of:
                    dropped += 1
                    continue
                x = dict(x, target=fm21_of[x["target"]])
            rel.append(x)
        if q["dob"] != real_dob(p["Pdob"]):     # matched on the birth year: FM17's date (mod's age shift kept)
            d = datetime.date.fromisoformat(q["dob"])
            out_dob = d.replace(year=d.year + AGE_SHIFT).isoformat()
            print(f"  birth date from FM17: {p.get('Pfna')} {p['Psna']} {real_dob(p['Pdob'])} -> {q['dob']}")
        else:
            out_dob = None
        out[uid] = {"fm17_id": pid, **({"Pdob": out_dob} if out_dob else {}), "personality": q["personality"], "relations": rel,
                    "career_plans": q["career_plans"], "achievements": q["achievements"], **q["player"]}
    path = os.path.join(BASE_DIR, "output", "2001", "src", f"{country}_fm17.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"{len(out):,} of {len(persons):,} persons matched; {dropped:,} person relations dropped (target not "
          f"among the FM21 persons) → {path}")


if __name__ == "__main__":
    main()
