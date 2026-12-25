"""
fm24_club_relations.py
Favourite and disliked persons (Cfvp / Cdsp) and rival clubs of the roster clubs, read from FM24's installed database.
The rows name FM24's persons, whom the Empty Database deletes and the retro often replaces with a person of its own
(Iniesta 824041 → the created one): fm24_layer.club_relation_records links or deletes them.

Where (docs/formats/fm24_save.md):
  - table_3.dat (clubs), inside the club's record, rows of 16 bytes: [i32 person position][4 bytes][u8 reason][00][03]
    [u8 1 favourite, 2 disliked][u8 level][u8 0x4f permanent][u8 rnsp][ff]; -1 = a row the editor does not show;
    rival clubs: [u32 club position][4 x 00][2 bytes][01][05][u8 level][u8][u8][ff];
  - basic_people_db.dat (8 bytes + zstd): [u32 position][u32 id][u32 id];
  - pl_hist_*.dat / non_pl_hist_*.dat: the seasons of each player and the jobs of each person (installed_history), for
    the first season of a listed person at each club;
  - names and birth dates: a save of the default database, by person id.
Checked: 49 of 49 rows of the editor sample italy_fm24_favorite_person_deleted.xml, all fields; the user's screens of Barcelona.

Usage: python -m retro2003.fm24_club_relations "<FM24 save.fm>" <country> [<country> ...]
       python -m retro2003.fm24_club_relations --fm13 <country> [<country> ...]     (then: the same persons' careers in FM13)
    writes output/2003/src/<country>_fm24_club_relations.json {"rows": [...], "rivals": {club: {club: level}},
    "seasons": {person: {"player": {club: first season}, "job": {club: first season}}}}, the legends' persons included
    (<country>_fm24_legends.json, fm24_club_records.py, comes first)
"""

import io
import json
import os
import re
import struct
import sys

import zstandard

from fmretro import db_profile as DB
from fmretro import fm21_save_reader as R
from retro2003 import fm24_club_history as C24
from retro2003.fm24_identity import identity

MULT = 2 ** 32 + 1
ANCHORS = (12533, 824041, 1123)              # persons of the default database: the walk starts at one of them
ROW = re.compile(rb"(?s)(.{4}).{4}(.)\0\x03([\x01\x02])([\0-\x64])([\x4f\0])(.)\xff")
RIVAL = re.compile(rb"(?s)(.{4})\0{4}..\x01\x05([\x01-\x64])[\x4f\0].\xff")


def person_ids():
    """{position: person id} of the installed database."""
    with open(os.path.join(C24.FM24_DB, "basic_people_db.dat"), "rb") as f:
        x = zstandard.ZstdDecompressor().decompressobj().decompress(f.read()[8:])
    out, last = {}, -1
    for m in re.finditer(rb"(?s)(?=(.{4})(.{4})\2\x11)", x):
        i, u = struct.unpack("<I", m[1])[0], struct.unpack("<I", m[2])[0]
        if u and last < i < last + 50:
            out[i] = u
            last = i
    return out


def installed_history(persons):
    """{person id: {"player": {club: first season}, "job": {club: first season}}} from the installed player and staff history.
    A season is named by the year it starts in; a job that starts before 30 May counts for the season before."""
    def read(name):
        with open(os.path.join(C24.FM24_DB, name), "rb") as f:
            raw = f.read()[8:]
        if raw[:4] != b"\x28\xb5\x2f\xfd":
            return raw
        return zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw), read_across_frames=True).read()
    out = {u: {"player": {}, "job": {}} for u in persons}
    for kind, prefix, size in (("player", "pl", 44), ("job", "non_pl", 24)):
        index, span, rows = (read(f"{prefix}_hist_{x}.dat") for x in ("index", "id", "dt"))
        slots = [(u, s) for u, s in struct.iter_unpack("<II", index[4:4 + (len(index) - 4) // 8 * 8]) if u in out and s != 0xFFFFFFFF]
        for u, s in slots:                    # a person can have several blocks (Comotto: one per job)
            a, z = struct.unpack_from("<II", span, s * 8)
            for o in range(a, min(z, len(rows) - size) + 1, size):
                if kind == "player":
                    year, club = struct.unpack_from("<H", rows, o)[0], struct.unpack_from("<I", rows, o + 11)[0]
                else:
                    club, day, year = struct.unpack_from("<IHH", rows, o)
                    year -= day < 150
                if club and club != 0xFFFFFFFF and year > 1900:
                    out[u][kind][club] = min(year, out[u][kind].get(club, 9999))
    return out


def club_records(x):
    """{club id: bytes of its record}: a record goes from the previous club's closing [u32 position][u32 id][u32 id] to its own."""
    ends, last = [], None
    ids = C24.index_table(x)
    pos = 0
    for i, u in ids.items():
        o = x.find(struct.pack("<III", i, u, u), pos)
        if last is not None:
            ends.append((u, last, o))
        last = pos = o + 12
    return ids, {u: x[a:b] for u, a, b in ends}


def fm13_careers(country):
    """output/2003/src/<country>_fm13_careers.json: {person: {club: first season}} of the lists' persons in FM13's database (the ids are
    the same), for those whose career FM24 does not have."""
    from retro2003 import fm13_db_reader as X
    rows = json.load(open(DB.src(f"{country}_fm24_club_relations.json"), encoding="utf-8"))["rows"]
    wanted = {r["person"] for r in rows + json.load(open(DB.src(f"{country}_fm24_legends.json"), encoding="utf-8")) if r["person"] > 0}
    out, history = {}, X.player_history(X.DEFAULT_DB)
    for p in sorted(wanted & set(history)):
        out[p] = {}
        for r in history[p]:
            out[p][r["Ttea"]] = min(r["year"], out[p].get(r["Ttea"], 9999))
    json.dump({p: c for p, c in out.items() if c}, open(DB.src(f"{country}_fm13_careers.json"), "w", encoding="utf-8"), indent=0)
    print(f"{country}: FM13 career for {len(out)} of {len(wanted)} persons")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if sys.argv[1] == "--fm13":
        for country in sys.argv[2:]:
            fm13_careers(country)
        return
    ids, clubs = club_records(C24.server_tables(C24.FM24_DB, ["table_3.dat"])["table_3.dat"])
    persons = person_ids()
    b = R.load_game_db(sys.argv[1])
    first, surname, common = R.find_name_tables(b)
    recs = max((R.walk_person_records(b, a * MULT) for a in ANCHORS), key=len)
    print(f"{len(clubs):,} clubs, {len(persons):,} persons; {len(recs):,} persons in the save")
    for country in sys.argv[2:]:
        roster = json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8"))["target"]
        rows, rivals = [], {}
        for c in sorted({int(k) for l in roster.values() for k in l} & set(clubs)):
            rivals[c] = {ids[i]: lv for i, lv in ((struct.unpack("<I", m[1])[0], m[2][0]) for m in RIVAL.finditer(clubs[c])) if i in ids}
            for m in ROW.finditer(clubs[c]):
                u = persons.get(struct.unpack("<i", m[1])[0])
                if u is None:
                    continue
                row = {"club": c, "list": "Cfvp" if m[3] == b"\1" else "Cdsp", "person": u, "leve": m[4][0], "perm": m[5] != b"\0",
                       "rrea": m[2][0], "rnsp": m[6] != b"\0", "name": None, "common": None, "birth_year": None}
                if u * MULT in recs:
                    s, e = recs[u * MULT]
                    v = identity(b[s:e], first, surname, common)
                    if v:
                        row.update(name=" ".join(n for n in (first.get(v[1]), surname.get(v[2])) if n) or None,
                                   common=common.get(v[3]), birth_year=struct.unpack_from("<H", b, s + v[0] + 2)[0])
                rows.append(row)
        path = DB.src(f"{country}_fm24_club_relations.json")
        legends = DB.src(f"{country}_fm24_legends.json")
        listed = {r["person"] for r in rows + (json.load(open(legends, encoding="utf-8")) if os.path.exists(legends) else [])}
        seasons = {u: h for u, h in installed_history(listed).items() if h["player"] or h["job"]}
        json.dump({"rows": rows, "rivals": rivals, "seasons": seasons}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        n = sum(r["list"] == "Cfvp" for r in rows)
        print(f"{country}: {n} favourite and {len(rows) - n} disliked persons, {sum(map(bool, rivals.values()))} clubs with rivals, "
              f"history of {len(seasons)} of {len(listed)} persons → {path}")


if __name__ == "__main__":
    main()
