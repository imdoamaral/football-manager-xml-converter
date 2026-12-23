"""
calibration.py
The user's calibration rules written into a country file (user 2026-12-23: Spain and Italy, every player): the rule of thirds v4
and the CA / PA rules of docs/case-studies/2003-04/merge_rules.md, which hold the definitions. Called by fm24_layer (countries of
COUNTRIES) before the user's manual edits, on the file's own (original 2003/04) values.

Anchor of an attribute: FM13 (player record of people_db.dat, matched in <country>_fm13.json), else FM07-08
(<country>_fm0708.json; values cached in output/2003/src/fm0708_attributes.json).
    - no anchor → the original stays
    - an attribute no record names counts as 0 (→ the anchor), also for a base person: left alone, Piqué and Busquets
      came out with attributes the game had drawn (user 2026-12-23)
    - a PA no record names: for a base person (Messi) the one of the port's day-one save, and it is written; a created
      person's is a number the game drew (Onwuachi 187, FM13 115) → stays empty, no CA / PA rule
    - an original above 20 counts as 20 (the game cuts it: Messi's acceleration 22), 100 or more is a typing error of the
      port ('131', '1113') and counts as no value
    - goalkeeping attributes only for goalkeepers; hidden attributes and feet are the FM13 / FM07-08 passes' matter
Recommended CA (downward exception, ages 14-21): the editor computes it, the file does not hold it → estimated. In the
FM23 day-one saves the game has already fitted the attributes to the CA, so CA = f(attributes, position) is regressed
on them, one model per position group (hold-out: median error 1-3 CA, 90% within 4-7; stars more, up to 15-18, so half
of the player's own error in his save is taken out - Saviola 169 against the editor's 162). Not estimated when an attribute
is missing (most goalkeepers). A value read in the editor goes to RECOMMENDED_CA and wins.

Writes output/2003/fm24/<country>_calibration.csv (every changed value) and <country>_calibration.md (CA / PA changes).
Self-test on the players the user checked: python -m retro2003.calibration
"""
import collections
import csv
import glob
import json
import os
import re
import struct
import sys

import numpy as np

from fmretro import db_profile as DB
from retro2003 import fm13_db_reader as X

COUNTRIES = {"spain", "italy"}
MULT = 2 ** 32 + 1
# byte of FM13's 70-byte player record (docs/case-studies/2003-04/player_attributes.md)
FM13_BYTES = {
    "PDcr": 16, "PDdr": 17, "PDfn": 18, "PDhd": 19, "PDls": 20, "PDmr": 21, "PDmv": 22, "PDps": 23, "PDpn": 24,
    "PDtk": 25, "PDvs": 26, "PDan": 33, "PDdc": 34, "PDpt": 36, "PDft": 38, "PDtc": 39, "PDfl": 42, "PDcs": 43,
    "PDtm": 44, "PDwr": 45, "PDlt": 46, "PDac": 50, "PDfk": 51, "PDst": 52, "PDsm": 53, "PDpc": 54, "PDjm": 55,
    "PDld": 56, "PDbl": 58, "PDbr": 59, "PDag": 61, "PDal": 62, "PDnf": 66, "PDde": 67, "PDcp": 68, "PDcc": 69}
FM13_GK_BYTES = {"PDhn": 27, "PDae": 28, "PDca": 29, "PDcm": 30, "PDkc": 31, "PDth": 32, "PDoo": 35, "PDrf": 37,
                 "PDec": 47, "PDro": 48, "PDtp": 49}
ATTRIBUTES = [*FM13_BYTES, *FM13_GK_BYTES]
HIGHER = {"PDac", "PDpc", "PDal", "PDsm", "PDst", "PDjm", "PDbl", "PDnf",
          "PDwr", "PDmv", "PDbr", "PDag", "PDde", "PDfl", "PDtm", "PDdr"}
KEPT_ABOVE = {"PDac", "PDpc", "PDal", "PDsm", "PDde"}             # born up to 1983
GAP = {14: 100, 15: 80, 16: 60, 17: 50, 18: 40, 19: 35, 20: 30, 21: 25}
DRAW = {-10: (170, 200), -95: (160, 190), -9: (150, 180), -85: (140, 170), -8: (130, 160), -75: (120, 150),
        -7: (110, 140), -65: (100, 130), -6: (90, 120), -55: (80, 110), -5: (70, 100), -45: (60, 90), -4: (50, 80)}
# read in the editor (user 2026-12-23): Saviola, Fernando Torres, Joaquin
RECOMMENDED_CA = {3100367: 162, 821112: 150, 814555: 178}
ESTIMATE_MARGIN = 3       # an estimated recommended CA must be this much past the rule's 10; 10 +- 3 → listed, not written


def thirds(prop, orig, ref, born, source):
    """The calibrated value: orig = the 2003/04 value (0 = none), ref = the anchor's, source 'FM13' / 'FM07-08'."""
    if not orig:
        return ref
    if prop in HIGHER and orig < ref:
        return ref
    if orig > ref:
        if prop in KEPT_ABOVE and born <= 1983:
            return orig
        if prop == "PDrf" and born <= (1977 if source == "FM13" else 1972):
            return orig
        if prop == "PDfl" and born >= 1979:
            return ref
    diff, step = abs(ref - orig), 1 if ref > orig else -1
    v = orig + (step * -(-diff // 3) if diff > 1 else 0)
    if v < ref or v - ref > 1:
        v += step
    if abs(ref - v) >= 4:
        v = ref - 3 * step
    return v


def age_2003(dob):
    """Age when the season starts (1 July 2003)."""
    return 2003 - dob[0] - (dob[1] >= 7)


def ability(age, ca, pa, ca13, pa13, recommended, margin=0):
    """(CA, PA, reason) by the CA / PA rules. recommended: a function, called only when needed; None = not known."""
    why = []
    if pa in DRAW and pa13 >= 170 and DRAW[pa][0] <= pa13 <= DRAW[pa][1] and 14 <= age <= 23:
        why.append(f"PA {pa} → FM13's {pa13}")
        pa = pa13
    low = pa if pa > 0 else DRAW.get(pa, (0,))[0]
    if age in GAP:
        safe = low - GAP[age]
        if 0 < safe and ca < safe:
            why.append(f"CA {ca} → safe {safe}")
            ca = safe
        elif low and ca > safe:
            rec = recommended()
            if rec is not None and 10 - margin <= ca - rec < 10 + margin:
                why.append(f"CHECK IN THE EDITOR: CA {ca} kept, recommended about {rec} (safe {safe}); if the editor shows "
                           f"{ca - 10} or less, CA = the higher of it and {safe}")
            elif rec is not None and ca - rec >= 10:
                new = max(rec, safe)
                if new < ca:
                    why.append(f"CA {ca} → {new} (recommended {rec}, safe {safe})")
                    ca = new
    elif age in (22, 23) and pa > 0 and ca13 >= 170 and pa - 20 > ca:
        why.append(f"CA {ca} → PA - 20 = {pa - 20} (FM13 CA {ca13})")
        ca = pa - 20
    return ca, pa, "; ".join(why)


def fm13_values(fm13):
    """({file key: {attribute: value}}, {file key: (CA, PA)}) of the matched persons. CA / PA: the player block of
    heights_weights, +11 / +13 i16; the block is accepted when its weight and height are the person's."""
    pb = X.load(X.DEFAULT_DB, "people_db.dat")
    t = X.find_table(pb, 70)
    play = {struct.unpack_from("<I", pb, pos + 4)[0]: pb[t[i - 1] + 12:pos] for i, pos in t.items() if i - 1 in t}
    block = {}
    for m in re.finditer(rb"\x10\x27\x00\x00\x10\x27", pb):
        k = m.start() - 28
        if k >= 0 and pb[k + 4] == 2:
            block.setdefault(struct.unpack_from("<I", pb, k)[0],
                             struct.unpack_from("<hh", pb, k + 11) + struct.unpack_from("<HH", pb, k + 39))
    # person index of an id: a record ends with [u32 index][id][id]; one scan of the file for every id
    ids, index = {v.get("fm13_id") for v in fm13.values()} - {None}, collections.defaultdict(set)
    want = np.array(sorted(ids), "<u4")
    for o in range(4):
        z = np.frombuffer(pb, "<u4", (len(pb) - o) // 4, o)
        k = np.nonzero(z[1:-1] == z[2:])[0]
        k = k[np.isin(z[k + 1], want)]
        for i, pid in zip(z[k].tolist(), z[k + 1].tolist()):
            index[pid].add(i)
    attrs, able = {}, {}
    for key, v in fm13.items():
        pid = v.get("fm13_id")
        r = play.get(pid)
        if r and len(r) == 70 and any(r[16:]):
            attrs[key] = {a: r[j] for a, j in {**FM13_BYTES, **FM13_GK_BYTES}.items() if 1 <= r[j] <= 20}
        if not pid or not v.get("Phes"):
            continue
        found = {block[i][:2] for i in index[pid] if i in block and block[i][2:] == (v.get("Pwes"), v.get("Phes"))}
        if len(found) == 1:
            able[key] = found.pop()
    return attrs, able


def fm0708_values():
    """{FM07-08 uid: {attribute: value}}, cached."""
    from retro2003 import fm0708_reader as F
    path = DB.src("fm0708_attributes.json")
    if not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(F.SOURCE):
        F.GROUP_OF.update({a: "attributes" for a in ATTRIBUTES})
        d = {str(u): {a: x for a, x in p["vals"].items() if a in ATTRIBUTES and 1 <= x <= 20}
             for u, p in F.read(F.SOURCE).items()}
        json.dump({u: v for u, v in d.items() if v}, open(path, "w", encoding="utf-8"))
    return json.load(open(path, encoding="utf-8"))


POSITION_GROUPS = {"GK": ("Pgoa",), "DC": ("Pdce",), "FB": ("Pdls", "Pdrs", "Pwbl", "Pwbr"), "DM": ("Pdmc",),
                   "MC": ("Pmce",), "W": ("Pmls", "Pmrs", "Paml", "Pamr"), "AMC": ("Pamc",), "ST": ("Pace",)}
OUTFIELD = [a for a in FM13_BYTES if a not in ("PDag", "PDde", "PDfl", "PDnf")]          # these do not count for the CA
KEEPING = [a for a in FM13_GK_BYTES if a not in ("PDec", "PDro", "PDtp")]


class RecommendedCA:
    """Estimate of the editor's recommended CA (see the module docstring)."""

    def __init__(self):
        self.w, rows, seen = {}, collections.defaultdict(list), {}
        for p in glob.glob(DB.src("*_fm23_persons.json")) + glob.glob(DB.src("*_fm23_created_persons.json")):
            seen.update(json.load(open(p, encoding="utf-8")))
        for p in seen.values():
            if p.get("rtype") != 2 or not p.get("attributes_ca_shifted_1_100") or p.get("PCAB", 0) <= 40:
                continue
            a = {k: v / 5 for k, v in {**p["attributes_ca_shifted_1_100"], **p["attributes_non_ca_1_100"]}.items()}
            pos = dict(p.get("positions") or {}, Pgoa=p.get("Pgoa", 0))
            for g in self.groups(pos):
                rows[g].append((self.row(g, a, pos), p["PCAB"]))
        for g, r in rows.items():
            m, y = np.array([x for x, _ in r]), np.array([c for _, c in r], float)
            self.w[g] = np.linalg.solve(m.T @ m + 3 * np.eye(m.shape[1]), m.T @ y)
        self.persons = seen

    @staticmethod
    def groups(pos):
        r = {g: max(pos.get(x) or 0 for x in ps) for g, ps in POSITION_GROUPS.items()}
        if r["GK"] >= 18:
            return ["GK"]
        return [g for g, v in r.items() if v >= 18 and g != "GK"]

    def row(self, g, a, pos):
        x = [a.get(k) or 1 for k in OUTFIELD + (KEEPING if g == "GK" else [])] + [min(a.get("PDlf") or 1, a.get("PDri") or 1)]
        return x + [v * v / 20 for v in x] + [max(pos.get(p) or 0 for p in ps) / 20 for ps in POSITION_GROUPS.values()] + [1]

    def raw(self, a, pos):
        e = [float(np.array(self.row(g, a, pos)) @ self.w[g]) for g in self.groups(pos) if g in self.w]
        return sum(e) / len(e) if e else None

    def __call__(self, a, pos, person, ca):
        e, p = self.raw(a, pos), self.persons.get(person)
        if e is None:
            return None
        if p and p.get("PCAB") == ca and p.get("attributes_ca_shifted_1_100"):
            save = {k: v / 5 for k, v in {**p["attributes_ca_shifted_1_100"], **p["attributes_non_ca_1_100"]}.items()}
            own = self.raw(save, dict(p.get("positions") or {}, Pgoa=p.get("Pgoa", 0)))
            if own is not None:
                e += (ca - own) / 2
        return round(e)


def original(v):
    """The 2003/04 value as the game reads it (see the module docstring)."""
    return 0 if not v or v >= 100 or v < 0 else min(v, 20)


def calibrate(country, out, stats, prop_id, from_template, addr_id):
    """The file's records with the calibrated values: the old records of a changed property are dropped, one set
    record is written (as fm24_layer.manual_edits)."""
    fm13 = json.load(open(DB.src(f"{country}_fm13.json"), encoding="utf-8"))
    fm07 = json.load(open(DB.src(f"{country}_fm0708.json"), encoding="utf-8"))
    attrs13, able13 = fm13_values(fm13)
    attrs07 = fm0708_values()
    positions = [p for ps in POSITION_GROUPS.values() for p in ps]
    pid = {prop_id(p): p for p in [*ATTRIBUTES, *positions, "PCAB", "PPAB", "PDlf", "PDri", "Ptyp", "Pdob", "Pfna",
                                   "Psna", "Pcna", "DELE"]}
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    val = re.compile(r'<(?:integer|unsigned|string|boolean) id="new_value" value="([^"]*)"')
    day = re.compile(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"')
    who, created, tpl = collections.defaultdict(dict), set(), {}
    for r in out:
        if f'value="{addr_id}"' in r[:400]:
            created.add(int(re.findall(r'db_unique_id" value="(\d+)"', r)[-1]))
            continue
        m = key.search(r[:400])
        p = pid.get(m.group(2)) if m else None
        if not p:
            continue
        d = who[int(m.group(1))]
        if p == "Pdob":
            v = day.search(r)
            d[p] = (int(v.group(3)) - X.FILE_SHIFT, int(v.group(2)), int(v.group(1))) if v else None
            continue
        v = val.search(r)
        if not v or (not v.group(1) and p not in ("Pfna", "Psna", "Pcna")):
            d[p] = 0
        elif p in ("Pfna", "Psna", "Pcna", "DELE"):
            d[p] = v.group(1)
        else:
            d[p] = int(v.group(1))
            if re.search(r'<(?:integer|unsigned|string) id="odvl"', r) or p not in tpl:
                tpl[p] = r
    estimate, new, rows, notes = RecommendedCA(), collections.defaultdict(dict), [], []
    unknown = []
    for u, d in who.items():
        if d.get("DELE") or d.get("Ptyp") == 1 or not d.get("PCAB") or not d.get("Pdob"):
            continue
        k = str(u // MULT) if u % MULT == 0 else str(u)
        name = d.get("Pcna") or " ".join(x for x in (d.get("Pfna"), d.get("Psna")) if x)
        a13, a07 = attrs13.get(k) or {}, attrs07.get(str((fm07.get(k) or {}).get("fm0708_uid"))) or {}
        keeper, born = (d.get("Pgoa") or 0) >= 18, d["Pdob"][0]
        now = {a: original(d[a]) for a in (*ATTRIBUTES, "PDlf", "PDri") if a in d}
        stats["calibration: players"] += 1
        stats[f"calibration: players, anchor {'FM13' if a13 else 'FM07-08' if a07 else 'none (attributes unchanged)'}"] += 1
        for a in ATTRIBUTES:
            ref, source = (a13[a], "FM13") if a in a13 else (a07.get(a), "FM07-08")
            if not ref or (a in FM13_GK_BYTES and not keeper):
                continue
            if a not in d and u not in created:
                stats["calibration: base person's attribute the file does not name, from the anchor"] += 1
            x = thirds(a, original(d.get(a)), ref, born, source)
            now[a] = x
            if x != (d.get(a) or 0):
                new[u][a] = x
                rows.append((u, name, born, a, d.get(a) or 0, ref, source, x))
        age, ca, pa = age_2003(d["Pdob"]), d["PCAB"], d.get("PPAB") or 0
        if not pa and u % MULT == 0:
            pa = (estimate.persons.get(k) or {}).get("PPAB") or 0
            if pa:
                new[u]["PPAB"] = pa
                rows.append((u, name, born, "PPAB", 0, "", "port's save", pa))
                stats["calibration: PA missing in the file, from the port's save"] += 1
        ca13, pa13 = able13.get(k, (0, 0))
        pos = {p: d.get(p) or 0 for p in positions}
        read = u % MULT == 0 and u // MULT in RECOMMENDED_CA

        def recommended():
            if read:
                return RECOMMENDED_CA[u // MULT]
            if not (a13 or a07) or not all(now.get(a) for a in OUTFIELD + (KEEPING if keeper else [])):
                unknown.append((name, u, age, ca, pa))
                return None                       # not calibrated, or an attribute the game will draw
            return estimate(now, pos, k, ca)
        ca2, pa2, why = ability(age, ca, pa, ca13, pa13, recommended, 0 if read else ESTIMATE_MARGIN)
        for p, x, y in (("PCAB", ca, ca2), ("PPAB", pa, pa2)):
            if x != y:
                new[u][p] = y
                rows.append((u, name, born, p, x, "", "CA / PA rule", y))
                stats[f"calibration: {'CA' if p == 'PCAB' else 'PA'} {'raised' if y > x and p == 'PCAB' else 'lowered' if p == 'PCAB' else 'fixed from FM13'}"] += 1
        if why:
            notes.append((pa2 if pa2 > 0 else DRAW.get(pa2, (0,))[0], name, u, age, ca, pa, why))
    res = []
    for r in out:
        m = key.search(r[:400])
        if m and pid.get(m.group(2)) in new.get(int(m.group(1)), {}):
            continue
        res.append(r)
    for u, vals in new.items():
        for p, x in vals.items():
            res.append(from_template(tpl[p], u, x))
            stats["calibration: values written"] += 1
    with open(DB.out(f"{country}_calibration.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["uid", "name", "born", "property", "original", "reference", "source", "new"])
        w.writerows(sorted(rows, key=lambda r: (r[1], r[0])))
    lines = [f"# {country.title()}: CA / PA changed by the calibration rules", "",
             "Rules: docs/case-studies/2003-04/merge_rules.md. The recommended CA is an estimate (retro2003/calibration.py): check in the "
             "editor the players you care about. Attribute changes: the csv of the same name.", "",
             "| Player | Id | Age | CA | PA | Change |", "|---|---|---|---|---|---|"]
    lines += [f"| {n} | {u & 0xFFFFFFFF} | {g} | {c} | {p} | {y} |" for _, n, u, g, c, p, y in sorted(notes, key=lambda x: (-x[0], x[1]))]
    unknown = [x for x in unknown if x[3] - (x[4] if x[4] > 0 else DRAW.get(x[4], (0,))[0]) + GAP[x[2]] >= 10]
    lines += ["", "## Ages 14-21, CA 10 or more above the safe CA, recommended CA not estimated", "",
              "No anchor or attributes missing: the CA stays. Compare with the recommended CA in the editor if the player matters.",
              "", "| Player | Id | Age | CA | PA |", "|---|---|---|---|---|"]
    lines += [f"| {n} | {u & 0xFFFFFFFF} | {g} | {c} | {p} |" for n, u, g, c, p in sorted(unknown, key=lambda x: -x[3])]
    open(DB.out(f"{country}_calibration.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return res


def self_test():
    """Values the user and the rule text agreed on (docs/case-studies/2003-04/merge_rules.md)."""
    cases = [("PDac", 17, 14, 1978, 17), ("PDbl", 10, 17, 1978, 17), ("PDnf", 0, 16, 1978, 16), ("PDst", 18, 16, 1978, 17),
             ("PDag", 20, 17, 1978, 18), ("PDan", 18, 17, 1978, 18), ("PDcp", 18, 12, 1978, 15), ("PDcc", 17, 20, 1978, 19),
             ("PDdc", 8, 14, 1978, 11), ("PDld", 16, 19, 1978, 18), ("PDmv", 14, 8, 1978, 11), ("PDpt", 19, 15, 1978, 16),
             ("PDst", 14, 10, 1978, 11), ("PDnf", 14, 11, 1978, 12), ("PDbl", 11, 7, 1981, 8), ("PDcr", 13, 15, 1981, 15),
             ("PDpn", 15, 16, 1981, 16), ("PDde", 17, 14, 1980, 17), ("PDft", 18, 20, 1987, 20), ("PDps", 6, 15, 1985, 12),
             ("PDps", 20, 12, 1985, 15)]
    bad = [(c, thirds(*c[:4], "FM13")) for c in cases if thirds(*c[:4], "FM13") != c[4]]
    keeper = [("PDae", 15, 13, 14), ("PDca", 14, 13, 14), ("PDcm", 16, 13, 14), ("PDhn", 19, 15, 16), ("PDkc", 7, 7, 7),
              ("PDoo", 18, 17, 18), ("PDrf", 20, 17, 18), ("PDro", 16, 14, 15), ("PDth", 14, 12, 13)]      # Rüştü
    bad += [(c, thirds(*c[:3], 1973, "FM07-08")) for c in keeper if thirds(*c[:3], 1973, "FM07-08") != c[3]]
    for args, want in (((21, 180, 185, 145, 160, lambda: 162), (162, 185)), ((23, 150, 184, 182, 182, None), (164, 184)),
                       ((19, 124, -10, 185, 187, None), (152, 187)), ((18, 90, 145, 0, 0, None), (105, 145))):
        got = ability(*args)[:2]
        if got != want:
            bad.append((args, got, want))
    print("self-test:", "OK" if not bad else bad)
    return not bad


if __name__ == "__main__":
    sys.exit(0 if self_test() else 1)
