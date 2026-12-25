"""Personal data of the installed FM24 database: what the merge takes away from a base person (user 2026-12-24).

The Empty Database deletes the base persons and the merge creates them again with the simple fields the file carries only:
full name, height, appearance, personality, preferred number are lost. This reads FM24's own values, which are data and
never drawn by the game:

    python -m retro2003.fm24_db_reader
    → output/2003/src/fm24_db_persons.json   {person id: {property: value}}, base persons of every country's file

fm24_layer.fill_lost_fields decides which of them are written. Layout: docs/formats/fm24_save.md (installed database).
"""
import collections
import glob
import io
import json
import os
import re
import struct

import numpy as np
import zstandard

from fmretro import db_profile as DB
from retro2003 import fm13_db_reader as X
from retro2003 import fm24_club_relations as F

MULT = 2 ** 32 + 1
BIRTH = re.compile(rb"(?s)(?=(.[\x00\x01][\x6d-\xdf]\x07))")
NO_DATE = b"\x01\0\x6c\x07"
PERSONALITY = ("Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy")
# after the relation rows: [squad number, ff in the database][01][preferred number, ff = none] (checked on six players the
# user read in the editor: Messi 10, Pedro 7, Navas 22, Ramos 15, Busquets 5, Aspas none)
NUMBER = re.compile(rb"(?s)[\x00-\x64]\0\xff\x01(.)[\0-\x3c](?=\x01|\0)")
# FM13's staff fields in the same order, from byte 22 of the block: against FM13's values of the same persons this offset has
# the best correlation for all but goalkeeping, which FM24 splits in three (28: left out)
STAFF_OFFSET = 22


def database():
    with open(os.path.join(F.C24.FM24_DB, "people_db.dat"), "rb") as f:
        raw = f.read()[8:]
    return zstandard.ZstdDecompressor().stream_reader(io.BytesIO(raw), read_across_frames=True).read()


def records(db, ids, wanted):
    """{person id: his bytes}. A record ends with [u32 position][u32 id][u32 id]."""
    pos = np.zeros(max(ids) + 1, dtype=np.uint32)
    for i, u in ids.items():
        pos[i] = u
    ends = []
    for s in range(4):
        a = np.frombuffer(db, "<u4", (len(db) - s) // 4, s)
        k = np.nonzero((a[1:-1] == a[2:]) & (a[1:-1] != 0) & (a[1:-1] != 0xFFFFFFFF) & (a[:-2] < len(pos)))[0]
        k = k[pos[a[k]] == a[k + 1]]
        ends += [(int(i) * 4 + s, int(a[i + 1])) for i in k]
    out, prev = {}, 0
    for o, u in sorted(ends):
        if u in wanted:
            out[u] = db[prev:o + 12]
        prev = o + 12
    return out


def identity(r):
    """(offset of the birth date, full name) or None: [u32 first][00][u32 surname][00][u32 common][00][u32 n][name][date]."""
    def index(o):
        return r[o + 4] == 0 and (r[o:o + 4] == b"\xff" * 4 or struct.unpack_from("<I", r, o)[0] < 3_000_000)
    for m in BIRTH.finditer(r):
        k = m.start()
        if NO_DATE in r[k + 4:k + 10]:
            continue
        for n in range(90):
            q = k - n
            if q < 19:
                break
            if struct.unpack_from("<I", r, q - 4)[0] != n or not (index(q - 19) and index(q - 14) and index(q - 9)) \
                    or r[q - 14:q - 10] in (b"\xff" * 4, bytes(4)):
                continue
            try:
                name = r[q:k].decode("utf-8")
            except UnicodeDecodeError:
                continue
            if not n or name.isprintable():
                return k, name
    return None


def person(r, position):
    v, start = {}, struct.pack("<I", position)
    q = r.find(start + b"\x02")
    m = r.find(b"\x10\x27\0\0\x10\x27", q, q + 200) if q >= 0 else -1
    if m > 0:
        w, h = struct.unpack_from("<HH", r, m + 15)
        v.update({p: x for p, x, a, b in (("Pwes", w, 40, 130), ("Phes", h, 140, 220)) if a <= x <= b})
    # staff block: [u32 position][01][u16 n][n x 3 bytes][u16 x5: reputation, reputation, world reputation, CA, PA][...]
    q = r.find(start + b"\x01")
    n = struct.unpack_from("<H", r, q + 5)[0] if q >= 0 and len(r) > q + 80 else 99
    if n < 10 and len(r) > q + 3 * n + 80:
        q += 3 * n
        s = {f: r[q + STAFF_OFFSET + j] for j, f in X.STAFF.items() if j != 28 and 1 <= r[q + STAFF_OFFSET + j] <= 20}
        ca, pa = struct.unpack_from("<HH", r, q + 13)
        if s:
            v["staff"] = dict(s, **({"Ncra": ca, "Npta": pa} if 0 < ca <= pa <= 200 else {}))
    hit = identity(r)
    if hit:
        k, name = hit
        if name:
            v["Pfln"] = name
        v.update({p: r[k + j] for p, j in (("Peth", 5), ("Phcl", 6), ("Pskt", 8)) if r[k + j] != 255})
        v["personality"] = {p: x for p, x in zip(PERSONALITY, r[k + 17:k + 25]) if 1 <= x <= 20}
        if r[k + 33] == 1:
            e = k + 35 + 16 * r[k + 34]
            found = {x[0] for x in NUMBER.findall(r[e:e + 140])}
            if len(found) == 1 and 1 <= min(found) <= 99:
                v["Ppsq"] = found.pop()
    return v


def main():
    ids = F.person_ids()
    where = {u: i for i, u in ids.items()}
    wanted = {int(k) for p in glob.glob(DB.src("*_fm24_identity.json")) for k in json.load(open(p, encoding="utf-8"))}
    wanted |= {u // MULT for p in glob.glob(DB.out("*_fm24_final.xml")) if os.path.basename(p).count("_") == 2
               for u in X.file_persons(os.path.basename(p).split("_")[0]) if u % MULT == 0}
    out = {u: person(r, where[u]) for u, r in records(database(), ids, wanted).items() if u in where}
    json.dump(out, open(DB.src("fm24_db_persons.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(f"{len(out):,} of {len(wanted):,} persons:", dict(collections.Counter(p for v in out.values() for p in v)))


if __name__ == "__main__":
    main()
