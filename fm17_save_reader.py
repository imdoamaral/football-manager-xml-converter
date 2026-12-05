"""
fm17_save_reader.py
Person data from an FM17 save (user's choice, 2026-12-05: FM17 holds most retro players in their mature,
definitive state) for the persons of a country file: personality, favourite / disliked persons and clubs.
Format notes: reference/findings_2026-11.md, "FM17 save format".

Usage: python fm17_save_reader.py "<FM17 save .fm>" <country> [--uids uid1,uid2,...]
    reads  output/fm21/<country>_save_persons.json (FM21 persons: identity used for the match)
    writes output/fm21/<country>_fm17.json  {FM21 uid: {"fm17_id", "personality", "relations"}}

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

import fm21_save_reader as R

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MULT = 2 ** 32 + 1
AGE_SHIFT = 19
PERSONALITY = ["Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"]   # DOB + 11..18
RELATIONS = {(1, 3): "Pfvc", (1, 4): "Pdsc", (3, 1): "Pfvp", (3, 2): "Pdsp"}
# career plans: only the layout seen on Totti / Buffon / Palombo ("Quer ser / Jogador / <club>", FM17 editor):
# [count 1][06][03 = club][u32 club id][u32 club id][01] - other plans (nation, competition, several rows) are not
# decoded yet (2026-12-05: FM17 editor samples needed)
PLAN_RE = re.compile(rb"\x01\x06\x03(....)\1\x01", re.S)
# achievements ("Feitos"): person_record_history_ls.dat = header 13 bytes, u32 block count, per block
# [u32 n][n u32 offsets into person_record_history_dt.cmt]; the person record points at its block with
# [0a 00][u32 block][05 00 01] before the birth date (unique for 14,839 persons; Totti 1578, Buffon 1991)
ACH_BLOCK_RE = re.compile(rb"\x0a\x00(....)\x05\x00\x01", re.S)
ACH_CUTOFF = datetime.date(2001, 7, 1)
# player block: FM21 offsets - 1 (checked: Buffon GK 20 at 25, feet 35/100 at 64/65 = FM21 save; Pirlo DM/MC 20)
FM17_POSITIONS = {k: o - 1 for k, o in R.POSITIONS.items()}
FM17_GK, FM17_FEET = 25, {"PDlf": 64, "PDri": 65}
# preferred number: after the relations, [00 00 00 02][?][00][n][01][n][?][01] (Totti 10, Buffon 1, Eto'o 9;
# 338 persons); 85 more have two different numbers there (Smeltz 99 / 9) - not used, which one is the
# preferred number is not known
PREF_NUMBER_RE = re.compile(rb"\x00\x00\x00\x02.\x00([\x01-\x63])\x01\1.\x01", re.S)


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


def achievement_rows(ls, dt, block, teams, comps):
    """FM17 achievement rows of one block → FM24 rows. Row: [3 bytes][u16 kind][ff x4][00][u32 team][00]
    [u32 opponent][ff x4][u16 competition][u16 award][u16 day][u16 year][u8 a][u8 b]..[u8 placing at +35].
    kind 0x20 = awards (award id at +25: player of the year, top scorer...) - not achievements, skipped.
    Types (checked on Totti against the FM17 editor; FM24 codes from anexos-claude/fm24_feitos_tipos.xml):
    placing 1 winner → 1, placing 2 runner-up → 2, placing 0 with b 0x80 first senior goal → 53, placing 0
    otherwise senior debut → 51; other placings not mapped yet (skipped)."""
    nb = struct.unpack_from("<I", ls, 13)[0]
    if block >= nb:
        return []
    k = 17
    for _ in range(block):
        k += 4 + 4 * struct.unpack_from("<I", ls, k)[0]
    n = struct.unpack_from("<I", ls, k)[0]
    out = []
    for off in struct.unpack_from(f"<{n}I", ls, k + 4):
        kind, team, opp, comp, award, day, year = struct.unpack_from("<H4xxIxI4xHHHH", dt, off + 3)
        a, bb, placing = dt[off + 31], dt[off + 32], dt[off + 35]
        if kind == 0x20 or not year:
            continue
        date = datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)
        if date >= ACH_CUTOFF:
            continue
        plac = {1: 1, 2: 2}.get(placing) if placing else (None if a else (53 if bb & 0x80 else 51))
        team_id, comp_id = teams.get(team), comps.get(comp)
        if plac is None or team_id is None or comp_id in (None, 0xFFFFFFFF):
            continue
        row = {"team": team_id, "comp": comp_id, "plac": plac, "year": year}
        if plac in (51, 53) and teams.get(opp) not in (None, 0xFFFFFFFF):
            row["otea"] = teams[opp]
        out.append(row)
    return sorted(out, key=lambda r: r["year"])


def load_file(save_path, name):
    """One file of the save container (game_db.dat, person_record_history_ls.dat...), cached."""
    cache = os.path.join(BASE_DIR, "output", "fm21", "save_cache", os.path.basename(save_path) + "." + name)
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(save_path):
        return open(cache, "rb").read()
    d = open(save_path, "rb").read()
    if d[2:6] != b"fmf.":
        sys.exit("not an FM save container")
    trailer = d.rfind(b"\x02\x01fmf.")
    toc = zlib.decompress(d[d.find(b"\x78\x9c", trailer):])
    files = {}

    def rs(i):
        n = struct.unpack_from("<I", toc, i)[0]
        return toc[i + 4:i + 4 + n].decode("latin1"), i + 4 + n

    def pdir(i, prefix):
        n = struct.unpack_from("<I", toc, i)[0]; i += 4
        for _ in range(n):
            name, i = rs(i); ext, i = rs(i)
            files[prefix + name + ext] = struct.unpack_from("<III", toc, i); i += 28
        m = struct.unpack_from("<I", toc, i)[0]; i += 4
        for _ in range(m):
            name, i = rs(i); i = pdir(i, prefix + name + "/")
        return i

    pdir(rs(0)[1], "")
    key = next(k for k in files if k == name or k.endswith("/" + name))
    off, stored, _ = files[key]
    b = zlib.decompress(d[18 + off:18 + off + stored])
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
            if lo == hi:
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
    # a walk can take a false trailer (bytes [i][x][x] inside a record) and give a few records wrong bounds:
    # walk from several anchors and keep, per person, bounds whose identity decodes (Panucci was lost)
    out = {}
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
        for i in sorted(tr):
            if i - 1 in tr:
                pid = struct.unpack_from("<I", b, tr[i] + 4)[0]
                cand = (tr[i - 1] + 12, tr[i], i)
                if pid not in out or (not R.locate_identity(b[out[pid][0]:out[pid][1]], *names)
                                      and R.locate_identity(b[cand[0]:cand[1]], *names)):
                    out[pid] = cand
    return out


def decode_all(b, ls, dt):
    names = R.find_name_tables(b)
    recs = walk_persons(b, names)
    index_to_id = {i: pid for pid, (_, _, i) in recs.items()}
    roma = b.find(struct.pack("<II", 1100, 1100))   # club table entry [777][1100][1100] (first one)
    clubs = R.walk_index_table(b, roma - 4)
    # team table (Ttea): anchored on Roma's team entry [954][1100][1100]; competitions on Serie A [22][32][32]
    teams = R.walk_index_table(b, b.find(struct.pack("<III", 954, 1100, 1100)))
    serie_a = b.find(struct.pack("<III", 22, 32, 32))
    comps = walk_trailer_table(b, 22, serie_a)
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
        plans = [{"condition": 1, "job": 1, "club": struct.unpack("<I", m.group(1))[0]}
                 for m in PLAN_RE.finditer(r, max(0, p - 200), p)]
        blocks = [struct.unpack("<I", m.group(1))[0] for m in ACH_BLOCK_RE.finditer(r, max(0, p - 400), p)]
        ach = achievement_rows(ls, dt, blocks[0], teams, comps) if len(blocks) == 1 else []
        player = {}
        if r[0] in (2, 3) and len(r) > 130:
            player["positions"] = {k: r[o] for k, o in FM17_POSITIONS.items()}
            player["Pgoa"] = r[FM17_GK]
            player["feet"] = {k: r[o] for k, o in FM17_FEET.items()}
            names_at = p - struct.unpack_from("<I", r, p - 4)[0] - 16
            if names_at >= 8:
                word = int.from_bytes(r[names_at - 8:names_at], "little")
                player["preferred_moves"] = [R.PREFERRED_MOVES[k] for k in range(len(R.PREFERRED_MOVES))
                                             if word >> k & 1 and R.PREFERRED_MOVES[k]]
            end = p + 25 + 12 * r[p + 24]
            m = PREF_NUMBER_RE.search(r, end, end + 80)
            if m:
                player["Ppsq"] = m.group(1)[0]
        people[pid] = {"player": player, "f": names[0].get(f), "s": names[1].get(su), "c": names[2].get(c), "career_plans": plans, "achievements": ach,
                       "dob": (datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)).isoformat(),
                       "personality": dict(zip(PERSONALITY, r[p + 11:p + 19])), "relations": rel}
    return people


def real_dob(fm21_dob):
    d = datetime.date.fromisoformat(fm21_dob)
    try:
        return d.replace(year=d.year - AGE_SHIFT).isoformat()
    except ValueError:            # 29 February
        return d.replace(year=d.year - AGE_SHIFT, day=28).isoformat()


def matcher(people):
    by_key = {}
    for pid, q in people.items():
        by_key.setdefault((q["s"], q["dob"]), []).append(pid)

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
        return cands[0] if len(cands) == 1 else None
    return match


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save_path, country = sys.argv[1], sys.argv[2].lower()
    only = set(sys.argv[sys.argv.index("--uids") + 1].split(",")) if "--uids" in sys.argv else None
    persons = json.load(open(os.path.join(BASE_DIR, "output", "fm21", f"{country}_save_persons.json"),
                             encoding="utf-8"))
    print("reading the FM17 save...")
    people = decode_all(load_file(save_path, "game_db.dat"), load_file(save_path, "person_record_history_ls.dat"),
                        load_file(save_path, "person_record_history_dt.cmt"))
    print(f"FM17 persons decoded: {len(people):,}")
    match = matcher(people)
    # FM17 id → FM21 uid for every FM21 person we know (relation targets)
    fm21_of = {}
    for path in glob.glob(os.path.join(BASE_DIR, "output", "fm21", "*_save_persons.json")):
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
        out[uid] = {"fm17_id": pid, "personality": q["personality"], "relations": rel,
                    "career_plans": q["career_plans"], "achievements": q["achievements"], **q["player"]}
    path = os.path.join(BASE_DIR, "output", "fm21", f"{country}_fm17.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"{len(out):,} of {len(persons):,} persons matched; {dropped:,} person relations dropped (target not "
          f"among the FM21 persons) → {path}")


if __name__ == "__main__":
    main()
