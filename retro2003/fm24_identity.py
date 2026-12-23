"""
fm24_identity.py
Identity of the FM24-base persons the country file changes, read from an FM24 save (new game on the default
database, every league: the user's "Sem Título - Football Manager 24.3 (todas as ligas).fm").

Why (user's tests 2026-12-10): the Empty Database 24.3.0 deletes ~674,000 FM24 persons; when the merge meets a
country file that changes one of them it CREATES the person anew with only the fields the file carries
("Removido", "Removido", "Criado" in the merged editor) - names gone (Montella) or nationality Italian (Samuel,
Dellas, Tomic, Chivu), birth city wrong. Written explicitly, with odvl = the same value, the fields survive
(names test OK). So fm24_layer writes them for every base person of the file, unless a port record sets it.

FM24 person record (save game_db, 2026-12-11; FM21 layout with one u32 more):
  [u32 first name id][00][u32 surname id][00][u32 common name id][00][u32 len][full name][u16 day][u16 year]
  then from the birth date p: p+9 u32 nation INDEX, p+17..24 personality, p+25 u32 birth city INDEX.
  Name ids: the save's three name tables (fm21_save_reader.find_name_tables); nation / city tables: [u32
  index][u32 id][u32 id] records (nation anchored on Italy 150 → 776, city on the port's Pcbi pairs).
Checked against the FM21 save's values of 754 Italian persons (same uids): nationality 752, birth city 741,
names 733 (the rest: FM24 corrections - accents, other cities).
Second nationalities (PNRs): the relation list after the birth city (other_nations). Read but not written: the
merge keeps FM24's rows of the persons it re-creates (user's Roma test 2026-12-12: Samuel got Spain twice).
Not read yet: ethnicity / hair / skin (their FM24 offsets do not match the FM21 ones).

Usage (FM23 names): python -m retro2003.fm24_identity --fm23-names <country>
Usage: python -m retro2003.fm24_identity "<FM24 save.fm>" <country>
    writes output/2003/src/<country>_fm24_identity.json
           {person id: {Pfna, Psna, Pcna, Pnti, Pcbi, PNRs: [{nation, ntin}], empty_db_deleted}}
"""

import glob
import itertools
import json
import os
import re
import struct
import sys
from collections import Counter

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from fmretro import fm21_save_reader as R
MULT = 2 ** 32 + 1
NONE32 = 0xFFFFFFFF
PCBI, PNTI = "1348690537", "1349416041"


def identity(r, F, SU, C):
    """(birth date position, first, surname, common name ids) of an FM24 person record."""
    for p in range(len(r) - 40, 18, -1):
        day, year = struct.unpack_from("<HH", r, p)
        if not (1 <= day <= 366 and 1850 <= year <= 2015):
            continue
        for L in range(0, 160):
            q = p - L
            if q - 19 < 0:
                break
            if struct.unpack_from("<I", r, q - 4)[0] != L:
                continue
            f, s, c = (struct.unpack_from("<I", r, q - o)[0] for o in (19, 14, 9))
            if (f in F or f == NONE32) and s in SU and (c in C or c == NONE32):
                return p, f, s, c
    return None


def other_nations(r, p, nations):
    """Second nationalities: the relation list after the birth city - [01][u8 n] at p+33, then n entries of 16
    bytes [u32 ref][6 bytes][u8 kind][u8 sub][u8 level][u8 extra][00][ff]. Kind 8 = nation (FM21: 2); sub 9 =
    other nationality (PNRs; 70 heritage nation, 14 not identified), extra = the row's ntin (80 "Elegível",
    0 "Sem informação"...). Checked: Thiago Motta / Éder Brazil, Retegui Argentina."""
    out = []
    if p + 35 > len(r) or r[p + 33] != 1:
        return out
    for j in range(r[p + 34]):
        q = p + 35 + 16 * j
        if q + 16 > len(r):
            break
        if r[q + 10] == 8 and r[q + 11] == 9:
            n = nations.get(struct.unpack_from("<I", r, q)[0])
            if n:
                out.append({"nation": n, "ntin": r[q + 13]})
    return out


def empty_db_deleted(path=None):
    """Person ids the Empty Database 24.3.0 deletes (the user's XML export; cached as a json)."""
    cache = DB.src("empty_db_deleted.json")
    if os.path.exists(cache):
        return set(json.load(open(cache)))
    path = path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "anexos-claude",
                                "Empty Database 24.3.0.xml")
    ids = set()
    rx = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="1145392197"/>')
    with open(path, encoding="utf-8") as f:
        buf = ""
        for line in f:
            buf = buf[-300:] + line
            if 'value="1145392197"' in line:
                m = rx.search(buf)
                if m and int(m.group(1)) % MULT == 0:
                    ids.add(int(m.group(1)) // MULT)
    json.dump(sorted(ids), open(cache, "w"))
    return ids


def fm23_names(country):
    """Names of the file's base persons from the port's own day-one FM23 save (DB.SAVE): the FM23 base holds
    the persons the port did not rename (Ekong 831081, Villa 43021442 - absent from FM24 and the FM19 save).
    → <country>_fm23_names.json {id: [first, surname, common]}. Same person layout reader as FM24 (names)."""
    b = R.load_game_db(DB.SAVE)
    F, SU, C = R.find_name_tables(b)
    rx = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"')
    base = {int(m.group(1)) for rec in H.records(DB.src(f"{country}.xml")) for m in [rx.search(rec, 0, 400)]
            if m and int(m.group(1)) % MULT == 0}
    recs = {}
    for anchor in [u for u in sorted(base) if b.find(struct.pack("<Q", u)) >= 0][::max(1, len(base) // 6)][:6]:
        w = R.walk_person_records(b, anchor)
        if len(w) > len(recs):
            recs = w
    out = {}
    for u in base & set(recs):
        s, e = recs[u]
        x = identity(b[s:e], F, SU, C)
        if x and (F.get(x[1]) or SU.get(x[2]) or C.get(x[3])):
            out[str(u // MULT)] = [F.get(x[1]), SU.get(x[2]), C.get(x[3])]
    path = DB.src(f"{country}_fm23_names.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"{country}: FM23 save person records {len(recs):,}; names of {len(out)} of {len(base)} base persons → {path}")


def other_city_pairs(path, b, recs, tables, rx):
    """(city index, city id) pairs from the birth cities another country file sets on its base persons."""
    pairs = []
    for rec in H.records(path):
        m = rx.search(rec, 0, 400)
        if not m or m.group(2) != PCBI or int(m.group(1)) not in recs:
            continue
        v = re.search(r'id="city" value="(\d+)"', rec)
        s, e = recs[int(m.group(1))]
        x = identity(b[s:e], *tables) if v else None
        if x:
            c = int(v.group(1))
            pairs.append((struct.unpack_from("<I", b, s + x[0] + 25)[0], c // MULT if c > 2 ** 32 else c))
    return pairs


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--fm23-names":
        return fm23_names(sys.argv[2].lower())
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    save, country = sys.argv[1], sys.argv[2].lower()
    b = R.load_game_db(save)
    F, SU, C = R.find_name_tables(b)
    base, city_pairs = set(), []
    rx = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                    r'<unsigned id="property" value="(\d+)"')
    port_city = {}
    for rec in H.records(DB.src(f"{country}.xml")):
        m = rx.search(rec, 0, 400)
        if not m or int(m.group(1)) % MULT:
            continue
        base.add(int(m.group(1)))
        if m.group(2) == PCBI:
            v = re.search(r'id="city" value="(\d+)"', rec)
            if v:
                port_city[int(m.group(1))] = int(v.group(1)) // MULT if int(v.group(1)) > 2 ** 32 else int(v.group(1))
    # the person walk from one anchor can stop at an odd record: several anchors, the longest walk wins
    # (from Montella 12533: 389,641 records)
    recs = {}
    ordered = sorted(base)                    # evenly spaced candidates first; stop at six found (each find reads the save)
    step = max(1, len(ordered) // 40)
    spread = [u for k in range(step) for u in ordered[k::step]]
    for anchor in itertools.islice((u for u in spread if b.find(struct.pack("<Q", u)) >= 0), 6):
        w = R.walk_person_records(b, anchor)
        if len(w) > len(recs):
            recs = w
    print(f"{country}: {len(base)} base persons in the file; FM24 save person records {len(recs):,}")
    found = {}
    for u in base:
        if u in recs:
            s, e = recs[u]
            x = identity(b[s:e], F, SU, C)
            if x:
                found[u] = (s, x)
    for u, c in port_city.items():
        if u in found:
            s, (p, *_) = found[u]
            city_pairs.append((struct.unpack_from("<I", b, s + p + 25)[0], c))
    nations = R.walk_index_table(b, b.find(struct.pack("<III", 150, 776, 776)))
    cities = R.table_from_pairs(b, city_pairs)
    for path in sorted(glob.glob(DB.src("*.xml"))):
        # this file's pairs do not find it (Spain: the port changed 8 of its 9 cities): the table is the save's,
        # so another country file's pairs do
        if not cities and os.path.basename(path) != f"{country}.xml":
            cities = R.table_from_pairs(b, other_city_pairs(path, b, recs, (F, SU, C), rx))
    print(f"nation table {len(nations)} (150 → {nations.get(150)}), city table {len(cities)}")
    out, stat = {}, Counter()
    for u, (s, (p, f, sn, c)) in sorted(found.items()):
        r = b[s:s + p + 40]
        out[str(u // MULT)] = {"Pfna": F.get(f), "Psna": SU.get(sn), "Pcna": C.get(c),
                               "Pnti": nations.get(struct.unpack_from("<I", r, p + 9)[0]),
                               "Pcbi": cities.get(struct.unpack_from("<I", r, p + 25)[0]),
                               "PNRs": other_nations(b[s:s + p + 40 + 16 * 64], p, nations)}
        stat["with other nations"] += bool(out[str(u // MULT)]["PNRs"])
        stat["read"] += 1
    stat["not in the FM24 save"] = len(base - set(recs))
    stat["no identity found"] = len(set(recs) & base) - len(found)
    gone = empty_db_deleted()
    for k, v in out.items():
        v["empty_db_deleted"] = int(k) in gone
    stat["deleted by the Empty Database"] = sum(v["empty_db_deleted"] for v in out.values())
    path = DB.src(f"{country}_fm24_identity.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(dict(stat), "→", path)


if __name__ == "__main__":
    main()
