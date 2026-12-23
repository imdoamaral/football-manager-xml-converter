"""
fm23_save_reader.py
Person data from the port's own FM23 save (the 2003/04 world as the port's game has it), for:
  - the base persons absent from FM24 that the file creates (fm24_layer.absent_person_fill): identity,
    height / weight, reputations, CA / PA, positions, attributes, personality, caps;
  - the squad check: persons under contract at a club of the country in the port's game that the file never
    names (the Empty Database deletes everyone the file does not name, so they would be missing).

Usage:
    python -m retro2003.fm23_save_reader <country>
        reads DB.SAVE (FM23 day-one save) and output/2003/src/<country>.xml
        writes output/2003/src/<country>_fm23_persons.json   {id: decoded person}   (base persons of the file)
               output/2003/src/<country>_fm23_created_persons.json {file uid: decoded person} (port-created
               persons, matched by surname + birth date; only fm24_layer.attribute_reset reads it)
               output/2003/src/<country>_fm23_squad_check.json (contracted persons the file does not name)

FM23 person layout (2026-12-12, voted on 1,255 players present in both the FM19 and the FM23 save):
  - header (reputations 1/3/5, CA 7, PA 9) as FM19 / FM21; the fixed block after it 4 bytes later
    (positions 28 → 32, goalkeeper 26 → 30, attributes 41 → 45, weight / height 119 / 121 → 123 / 125) -
    read with fm21_save_reader.decode on the record without bytes 11-14;
  - identity as FM24 (fm24_identity.identity): birth date p, ethnicity p+5, skin p+8, nation index p+9,
    personality p+17..p+24, birth city index p+25. Hair colour does not match FM19's numbering: not read.
  - port-created persons are RE-KEYED in the save (no record under the file's uid): matched by name + DOB.
"""

import collections
import json
import re
import struct
import sys

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from fmretro import fm21_save_reader as R
from retro2003 import fm24_identity as I
MULT = R.MULT
COUNTRY = None
PERSONALITY = ["Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"]


def load(country):
    b = R.load_game_db(DB.SAVE)
    names = R.find_name_tables(b)
    vals, created = R.read_patch_persons(DB.src(f"{country}.xml"))
    base = [u for u in vals if u % MULT == 0]
    recs = {}
    for anchor in [u for u in base if b.find(struct.pack("<Q", u)) >= 0][::max(1, len(base) // 6)][:6]:
        w = R.walk_person_records(b, anchor)
        if len(w) > len(recs):
            recs = w
    return b, names, vals, created, recs


def contract(r):
    """FM23 contract block: [end date][start date] ... 38 bytes on: [01 00 6c 07] (or a date), team index 9
    bytes after it (checked: 669 / 669 port Pcti values match the save's team table [index][id][id])."""
    def isdate(k):
        d, y = struct.unpack_from("<HH", r, k)
        return 1 <= d <= 366 and 2000 <= y <= 2050
    for k in range(0, len(r) - 52):
        if isdate(k) and isdate(k + 4) and (r[k + 38:k + 42] == b"\x01\x00\x6c\x07" or isdate(k + 38)):
            return {"Pcex": R.to_date(*struct.unpack_from("<HH", r, k)),
                    "Pcjd": R.to_date(*struct.unpack_from("<HH", r, k + 4)),
                    "team_index": struct.unpack_from("<I", r, k + 47)[0]}
    return None


def voted(pairs):
    votes = collections.defaultdict(collections.Counter)
    for i, x in pairs:
        votes[i][x] += 1
    return [(i, c.most_common(1)[0][0]) for i, c in votes.items()
            if c.most_common(1)[0][1] >= 0.8 * sum(c.values())]


def tables_from_port(b, names, vals, recs):
    """Index → id tables, read from the save's own entity tables ([index][id][id]) once anchored: teams by
    the port's Pcti values, nations / cities by the FM24 identity of the same persons (majority per index)."""
    F, SU, C = names
    ident = json.load(open(DB.src(f"{COUNTRY}_fm24_identity.json"), encoding="utf-8"))
    nat, city, team = [], [], []
    for u, (s, e) in recs.items():
        if u % MULT:
            continue
        r = b[s:e]
        v = vals.get(u, {})
        if isinstance(v.get("Pcti"), int) and r[0] in (2, 3):
            c = contract(r)
            if c:
                team.append((c["team_index"], v["Pcti"]))
        i24 = ident.get(str(u // MULT))
        if i24:
            x = I.identity(r, F, SU, C)
            if x:
                p = x[0]
                if i24.get("Pnti"):
                    nat.append((struct.unpack_from("<I", r, p + 9)[0], i24["Pnti"]))
                if i24.get("Pcbi"):
                    city.append((struct.unpack_from("<I", r, p + 25)[0], i24["Pcbi"]))
    return {"nation": R.table_from_pairs(b, voted(nat)), "city": R.table_from_pairs(b, voted(city)),
            "team": R.table_from_pairs(b, voted(team)), "language": {}, "club": {}, "person": {}}


def decode(r, names, tables):
    F, SU, C = names
    out = {"rtype": r[0]}
    x = I.identity(r, F, SU, C)
    if x:
        p, f, s, c = x
        day, year = struct.unpack_from("<HH", r, p)
        out.update(Pfna=F.get(f), Psna=SU.get(s), Pcna=C.get(c), Pdob=R.to_date(day, year),
                   Peth=r[p + 5], Pskt=r[p + 8],
                   Pnti=tables["nation"].get(struct.unpack_from("<I", r, p + 9)[0]),
                   Pcbi=tables["city"].get(struct.unpack_from("<I", r, p + 25)[0]),
                   personality=dict(zip(PERSONALITY, r[p + 17:p + 25])))
    if r[0] in (2, 3) and len(r) > 130:
        d = R.decode(r[:11] + r[15:], names, tables)        # FM19 / FM21 fixed layout
        for k in ("PHRP", "PCRP", "PWRP", "PCAB", "PPAB", "Pwes", "Phes", "Pgoa", "PnrI", "positions",
                  "attributes_ca_shifted_1_100", "attributes_non_ca_1_100", "international"):
            if k in d:
                out[k] = d[k]
    c = contract(r) if r[0] in (1, 2, 3) else None
    if c:
        c["Ttea"] = tables["team"].get(c["team_index"])
        out["contract"] = c
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    global COUNTRY
    country = COUNTRY = sys.argv[1].lower()
    b, names, vals, created, recs = load(country)
    tables = tables_from_port(b, names, vals, recs)
    print(f"{country}: save person records {len(recs):,}; tables", {k: len(v) for k, v in tables.items() if v})
    out = {str(u // MULT): decode(b[s:e], names, tables) for u, (s, e) in recs.items() if u in vals and u % MULT == 0}
    # port-created persons (re-keyed in the save): by surname + birth date, one candidate on each side
    # (2026-12-16, for fm24_layer.attribute_reset - Zotti, De Rossi, Aquilani...); key = the file's uid
    want = collections.defaultdict(list)
    for u, v in vals.items():
        if u % MULT and v.get("Pdob") and (v.get("Psna") or v.get("Pcna")):
            want[(I_norm(v.get("Psna") or v.get("Pcna")), str(v["Pdob"])[:10])].append(u)
    F, SU, C = names
    hits = collections.defaultdict(list)
    for u, (s, e) in recs.items():
        r = b[s:e]
        if u in vals or r[0] not in (1, 2, 3):
            continue
        x = I.identity(r, F, SU, C)
        if not x:
            continue
        sur = SU.get(x[2]) or C.get(x[3]) or ""
        k = (I_norm(sur), R.to_date(*struct.unpack_from("<HH", r, x[0])))
        if k in want:
            hits[k].append((s, e))
    created_out = {}
    for k, us in want.items():
        if len(us) == 1 and len(hits.get(k, [])) == 1:
            s_, e_ = hits[k][0]
            created_out[str(us[0])] = dict(decode(b[s_:e_], names, tables), matched="surname + birth date")
    json.dump(created_out, open(DB.src(f"{country}_fm23_created_persons.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    print(f"port-created persons of the file decoded (surname + birth date): {len(created_out)} of {len(want)}")
    json.dump(out, open(DB.src(f"{country}_fm23_persons.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"base persons of the file decoded: {len(out)}")

    # validation against the FM19 save (same persons, 2003 values in both)
    f19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))
    ok = collections.Counter()
    for k, o in out.items():
        p = f19.get(k)
        if not p or o["rtype"] not in (2, 3) or p.get("rtype") not in (2, 3):
            continue
        ok["players"] += 1
        for f in ("Phes", "Pwes", "PPAB", "Psna"):
            ok[f] += o.get(f) == p.get(f)
        ok["positions"] += o.get("positions") == p.get("positions")
    print("agreement with the FM19 save:", dict(ok))

    # squad check: contracted persons at the country's teams the file does not name
    teams = set(json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8"))["names"])
    file_keys = set()
    for u, v in vals.items():
        if v.get("Pdob"):
            file_keys.add((I_norm(v.get("Psna") or v.get("Pcna") or ""), str(v["Pdob"])[:10]))
    # base persons only: port-created persons are re-keyed in the save (new entity id, SAME high 32 bits of the
    # uid), so creating them from it would duplicate the port's own record - in this file (Spain 2026-12-22:
    # Campano under another surname, Luis Enrique = base 1123, seven whose identity does not decode, "born 1864")
    # or in another country's (Garaycochea, Cociancich, Arias, Delgado: at Spanish clubs, owned by nationality)
    miss = []
    for u, (s, e) in recs.items():
        r = b[s:e]
        if r[0] not in (2, 3) or u in vals or u % MULT:
            continue
        c = contract(r)
        t = c and tables["team"].get(c["team_index"])
        if not t or str(t) not in teams:
            continue
        o = decode(r, names, tables)
        if (I_norm(o.get("Psna") or o.get("Pcna") or ""), o.get("Pdob")) in file_keys:
            continue
        miss.append({"uid": u, "id": u & 0xFFFFFFFF, "team": t, "Pfna": o.get("Pfna"), "Psna": o.get("Psna"),
                     "Pcna": o.get("Pcna"), "Pdob": o.get("Pdob"), "PCAB": o.get("PCAB"), "person": o})
    json.dump(miss, open(DB.src(f"{country}_fm23_squad_check.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"contracted at the country's teams, not named by the file: {len(miss)}")


def I_norm(s):
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch)).lower()


if __name__ == "__main__":
    main()
