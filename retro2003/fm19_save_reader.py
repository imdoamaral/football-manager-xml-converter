"""
fm19_save_reader.py
Person data from the FM19 save of the original 2003/04 retro database (MadScientistFM; the save the FM19 editor
file corresponds to). Source for the 2003/04 work (docs/case-studies/2003-04/merge_rules.md): fields the later ports lost
(Totti's history, weight...), names / birth dates of the FM19 persons that are orphaned in the FM23 file, and
FM19 values of player / real-world fields.

Usage: python -m retro2003.fm19_save_reader [<FM19 save .fm>]      (default: the 2003 profile's validation_save)
    writes output/2003/src/fm19_save_persons.json   {FM19 person id: {...}}

Format (2026-12-06): zlib container version 07 (fm17_save_reader.load_file); game_db.dat holds the database WITH
the patch applied (Totti born 1991 = the mod's 1976 + 15, FM19 starts in 2018). Person trailers
[u32 index][u32 id][u32 id] as FM17 (fm17_save_reader.walk_persons: 120,475 persons). The person record is the
FM21 layout (fm21_save_reader.decode) except weight / height at +116 / +118 (FM21 +119 / +121). Checked against
the values the FM19 XML sets (MadScientist's edits, last value per property): CA 5054/5054, PA 4201/4202,
height 3254/3255, weight 3206/3208, personality (DOB + 13..20) ~99.6%, positions 97-99%, non-CA attributes
~99.9% except bravery PDbr 1972/2725 and leadership PDld 2061/3129 (open). CA-weighted attributes are stored
5 x editor + d as in FM21 (d constant for 2,383 of 3,051 checked persons). Lookup tables (nation, club,
person index → id) are not resolved yet: relations and nationality keep the save indexes.
Player history: read_history_blocks / align_history (rows with real team / competition ids).
Achievements: read_achievements (rows up to the end of the season before the retro season, FM24 form).
"""

import bisect
import json
import re
import struct
import sys
import datetime
from collections import Counter, defaultdict

from fmretro import db_profile as DB
from fmretro import fm17_save_reader as F
from fmretro import fm21_club_history as H
from fmretro import fm21_save_reader as R
FM19_WEIGHT, FM19_HEIGHT = 116, 118
MULT = 2 ** 32 + 1
PCTI, PDOB = "1348695145", "1348759394"
AGE_SHIFT = 15            # FM19 starts in 2018: the mod's birth dates are real + 15


class _NoTable(dict):
    def get(self, k, d=None):
        return None


# ── Player history (pl_hist_ls.dat / pl_hist_dt.cmt) ──────────────
# ls: 13-byte header, u32 block count, per block [u32 n][n u32 offsets into dt]; dt: 9-byte header, 28-byte rows
# [u16 year][u16 year][u8 flag (2 = first, non-senior row: Totti 1991)][u8 apps][u8 goals][i32 -1]
# [u32 team id][u32 team id][u32 competition id][u32 competition id][u8] - team / competition are IDS, not
# table indexes (Totti: Roma 1100, Serie A 32, 1992/93 2 apps ... 2002/03 24 apps 14 goals = his real career).
# year = season start. No pointer from the person: blocks follow the person-index order of the records flagged
# "has history" (byte -2 bit 3, as FM21), but flagged persons may have no block and there are 6,952 blocks for
# 5,041 flagged persons → aligned by anchors (align_history).
def read_history_blocks(save_path):
    ls = F.load_file(save_path, "pl_hist_ls.dat")
    dt = F.load_file(save_path, "pl_hist_dt.cmt")
    blocks, k = [], 17
    for _ in range(struct.unpack_from("<I", ls, 13)[0]):
        n = struct.unpack_from("<I", ls, k)[0]
        rows = []
        for o in struct.unpack_from(f"<{n}I", ls, k + 4):
            q = 9 + o
            rows.append({"year": struct.unpack_from("<H", dt, q)[0], "flag": dt[q + 4], "apps": dt[q + 5],
                         "goals": dt[q + 6], "Ttea": struct.unpack_from("<I", dt, q + 11)[0],
                         "competition": struct.unpack_from("<I", dt, q + 19)[0]})
        blocks.append(rows)
        k += 4 + 4 * n
    return blocks


# ── Achievements ("Feitos": person_record_history_ls.dat / _dt.cmt) ──────────────
# As FM17 (fm17_save_reader.achievement_rows; block pointer [u32 block][05] before the birth date, the block no
# other person claims when there are several) except the row kind, at +51. Team / competition indexes as the
# FM17 17.3.0 save (Roma 954, Brescia 967, Serie A 22); tables found by decoding Totti (12230) - senior debut
# Roma v Brescia 28/03/1993 in Serie A, first goal v Foggia 1994, Coppa Italia runner-up 1993, Serie A 2001,
# Supercoppa 2001, Serie A / Coppa runner-up 2002 / 2003, Euro 2000 runner-up (2026-12-07).
ACH_KIND_AT = 51
# placings 1-6 as they are (FM19 database codes, plac 3 = third place). Placing 255 = other kinds by the flag
# byte (64 relegated: Milan 1980 / 1982; 8, 32, 40 promotions in Serie B / C1) - FM24 codes not known (FM19 XML
# has 50 / 52 / 54): skipped until an FM24 editor sample
ACH_PLACES = (1, 2, 3, 4, 5, 6)


def ach_block_offsets(ls):
    starts, k = [], 17
    for _ in range(struct.unpack_from("<I", ls, 13)[0]):
        starts.append(k)
        k += 4 + 4 * struct.unpack_from("<I", ls, k)[0]
    return starts


def ach_tables(b, ls, dt, starts, totti_block):
    """(teams, competitions) {index: id}, anchored on Totti's senior debut row (Roma 1100 v Brescia 1113, Serie A
    32)."""
    k = starts[totti_block]
    debut = None
    for off in struct.unpack_from(f"<{struct.unpack_from('<I', ls, k)[0]}I", ls, k + 4):
        _, team, opp, comp = struct.unpack_from("<H4xxIxI4xH", dt, off + 3)
        if struct.unpack_from("<H", dt, off + ACH_KIND_AT)[0] == 0x7A and dt[off + 35] == 0 and not dt[off + 32] & 0x80:
            debut = (team, opp, comp)
            break
    if not debut:
        sys.exit("achievements: Totti's senior debut row not found")
    teams = next((t for t in (R.walk_index_table(b, c) for c in F._table_candidates(b, 1100))
                  if t.get(debut[0]) == 1100 and t.get(debut[1]) == 1113), {})
    comps = {}
    for c in F._table_candidates(b, 32):
        # some competition records exceed 60 KB (index 197: 64,473 bytes): wide span, 5,128 competitions
        t = F.walk_trailer_table(b, struct.unpack_from("<I", b, c)[0], c, span=600_000)
        if t.get(debut[2]) == 32:
            comps = t
            break
    if not (teams and comps):
        sys.exit(f"achievements: tables not found (teams {len(teams):,}, competitions {len(comps):,})")
    return teams, comps


def read_achievements(save_path, b, recs, names, cutoff):
    """{person id: FM24 achievement rows (team, comp, plac, year[, otea])} up to `cutoff` (date)."""
    ls = F.load_file(save_path, "person_record_history_ls.dat")
    dt = F.load_file(save_path, "person_record_history_dt.cmt")
    starts = ach_block_offsets(ls)
    sizes = [struct.unpack_from("<I", ls, k)[0] for k in starts]
    cands = {}
    for pid, (s, e, _) in recs.items():
        r = b[s:e]
        ident = R.locate_identity(r, *names)
        if not ident:
            continue
        p = ident[0]
        cands[pid] = [v for v in (struct.unpack("<I", m.group(1))[0]
                                  for m in F.ACH_BLOCK_RE.finditer(r, max(0, p - 450), p))
                      if 0 < v < len(sizes) and sizes[v]]
    claims = defaultdict(int)
    for c in cands.values():
        for v in c:
            claims[v] += 1
    own = {}
    for pid, c in cands.items():
        o = [v for v in c if claims[v] == 1] if len(c) > 1 else c
        if len(o) == 1:
            own[pid] = o[0]
    if 12230 not in own:
        sys.exit("achievements: no block for Totti (12230)")
    teams, comps = ach_tables(b, ls, dt, starts, own[12230])
    skipped = Counter()
    out = {pid: F.achievement_rows(ls, dt, v, teams, comps, kind_at=ACH_KIND_AT, cutoff=cutoff, skipped=skipped,
                                   places=ACH_PLACES)
           for pid, v in own.items()}
    print(f"achievements: {len(sizes):,} blocks, {len(own):,} persons with a block, "
          f"{sum(1 for x in out.values() if x):,} with rows up to {cutoff}, "
          f"{sum(len(x) for x in out.values()):,} rows; skipped {dict(skipped.most_common(8))}")
    return out


def fm19_xml_club_and_dob():
    """FM19 XML: base person id → last Pcti team (the 2003/04 club the MadScientist set), ids whose Pdob he set
    (their save birth year = real + 15)."""
    club, dob_set = {}, set()
    for r in H.records(DB.VALIDATION_XML):
        if '<integer id="database_table_type" value="1"/>' not in r[:120]:
            continue
        mu = re.search(r'db_unique_id" value="(\d+)"', r)
        if not mu or int(mu.group(1)) % MULT:
            continue
        pid = int(mu.group(1)) // MULT
        if f'value="{PCTI}"' in r:
            m = re.search(r'<record id="new_value">.*?id="Ttea" value="(\d+)"', r, re.S)
            club[pid] = int(m.group(1)) if m else None
        elif f'value="{PDOB}"' in r:
            dob_set.add(pid)
    return club, dob_set


def align_history(b, recs, birth, club, blocks):
    """{person id: block index}. Anchors: a block whose last three rows include the person's 2003/04 club and
    whose first season is 10-30 years after the real birth year; the longest chain of anchors increasing in both
    person order and block order (LIS) is kept, and between two anchors with the same number of persons and
    blocks the rest is assigned in order. Checked: Totti → Roma 1991-2002, Maldini → Milan, Buffon → Parma,
    Juventus (2026-12-06)."""
    order = sorted(recs, key=lambda u: recs[u][2])
    flagged = [u for u in order if b[recs[u][0]] in (1, 2, 3) and b[recs[u][1] - 2] >> 3 & 1]
    by_club = defaultdict(list)
    for j, rows in enumerate(blocks):
        for t in {x["Ttea"] for x in rows[-3:]}:
            by_club[t].append(j)
    cands = []
    for i, u in enumerate(flagged):
        y, c = birth.get(u), club.get(u)
        if y is None or not c:
            continue
        for j in by_club.get(c, ()):
            if 10 <= blocks[j][0]["year"] - y <= 30:
                cands.append((i, j))
    cands.sort(key=lambda x: (x[0], -x[1]))          # one block per person in a strictly increasing chain
    tails, tix, prev = [], [], {}
    for n, (i, j) in enumerate(cands):
        pos = bisect.bisect_left(tails, j)
        if pos == len(tails):
            tails.append(j); tix.append(n)
        else:
            tails[pos], tix[pos] = j, n
        prev[n] = tix[pos - 1] if pos else None
    chain, n = [], tix[-1] if tix else None
    while n is not None:
        chain.append(cands[n]); n = prev[n]
    anchors = sorted(dict(reversed(chain)).items())
    assign = dict(anchors)
    for (i1, j1), (i2, j2) in zip(anchors, anchors[1:]):
        if i2 - i1 == j2 - j1:
            for t in range(1, i2 - i1):
                assign[i1 + t] = j1 + t
    return {flagged[i]: j for i, j in assign.items()}, flagged, len(anchors)


def read(save_path):
    b = F.load_file(save_path, "game_db.dat")
    names = R.find_name_tables(b)
    recs = F.walk_persons(b, names)
    tables = defaultdict(_NoTable)
    out = {}
    for pid, (s, e, _) in recs.items():
        r = b[s:e]
        try:
            d = R.decode(r, names, tables)
        except Exception as ex:          # a record the FM21 layout does not fit: keep the id, flag it
            out[pid] = {"rtype": r[0], "error": type(ex).__name__}
            continue
        for k in ("Pnti", "Pcbi", "contract"):
            d.pop(k, None)
        if r[0] in (2, 3) and len(r) > 125:
            d["Pwes"], d["Phes"] = r[FM19_WEIGHT], r[FM19_HEIGHT]
            for k in ("PkCA", "PkPA", "PnrI"):     # FM21 offsets, not checked in FM19
                d.pop(k, None)
        out[pid] = d
    print("FM19 XML: clubs and edited birth dates...")
    club, dob_set = fm19_xml_club_and_dob()
    birth = {pid: int(d["Pdob"][:4]) - (AGE_SHIFT if pid in dob_set else 0)
             for pid, d in out.items() if d.get("Pdob")}
    blocks = read_history_blocks(save_path)
    hist, flagged, anchors = align_history(b, recs, birth, club, blocks)
    for pid, j in hist.items():
        out[pid]["history"] = blocks[j]
    ach = read_achievements(save_path, b, recs, names, datetime.date(DB.SEASON_END_YEAR - 1, 7, 1))
    for pid, rows in ach.items():
        if pid in out:
            out[pid]["achievements"] = rows
    # every block with the flagged-person order, for a country-level second alignment (fm24_layer.py: persons
    # whose port history deletes anchor a block - 2026-12-07)
    json.dump({"blocks": blocks, "flagged": flagged, "assigned": {str(k): v for k, v in hist.items()},
               "birth": {str(k): v for k, v in birth.items() if k in set(flagged)}},
              open(DB.src("fm19_history_blocks.json"), "w", encoding="utf-8"))
    print(f"history: {len(blocks):,} blocks, {len(flagged):,} persons flagged, {anchors:,} anchors, "
          f"{len(hist):,} persons with a block")
    return out


def main():
    save = sys.argv[1] if len(sys.argv) > 1 else DB.P.get("validation_save")
    if not save:
        sys.exit("no FM19 save: give its path or use FM_DB=2003")
    persons = read(save)
    path = DB.src("fm19_save_persons.json")
    json.dump(persons, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    named = sum(1 for p in persons.values() if p.get("Psna"))
    print(f"FM19 persons: {len(persons):,} ({named:,} with identity) → {path}")


if __name__ == "__main__":
    main()
