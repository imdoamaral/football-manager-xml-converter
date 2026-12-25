"""
balance.py
OPTIONAL: the player balancing rules written into a country file - the rule of thirds and the CA / PA rules of young players.
README.md of this folder holds the definitions. Off by default; on with

    python -m retro2003.fm24_layer <country> --balance-players

It runs after the attribute repairs (retro2003/attributes.py, always on), before the user's manual edits, on every player
that has an anchor (FM13, else FM 2008). FM 2008 changes attributes only: no recommended CA is estimated from it, but for ESTIMATE_FROM_08.

Recommended CA (downward exception, ages 14-21): the editor computes it, the file does not hold it → estimated. In the
FM23 day-one saves the game has already fitted the attributes to the CA, so CA = f(attributes, position) is regressed
on them, one model per position group (hold-out: median error 1-3 CA, 90% within 4-7; stars more, up to 15-18, so half
of the player's own error in his save is taken out - Saviola 169 against the editor's 162). Not estimated when an attribute
is missing (most goalkeepers). A value read in the editor goes to RECOMMENDED_CA and wins.

Writes output/2003/fm24/<country>_balancing.csv (every changed value) and <country>_balancing.md (CA / PA changes).
Self-test on players checked in the editor: python -m extras.player_balancing.balance
"""
import collections
import csv
import glob
import json
import os
import sys

import numpy as np

from fmretro import db_profile as DB
from retro2003 import attributes as A
from retro2003.attributes import ATTRIBUTES, FM13_BYTES, FM13_GK_BYTES, MULT

HIGHER = {"PDac", "PDpc", "PDal", "PDsm", "PDst", "PDjm", "PDbl", "PDnf",
          "PDwr", "PDmv", "PDbr", "PDag", "PDde", "PDfl", "PDtm", "PDdr"}
KEPT_ABOVE = {"PDac", "PDpc", "PDal", "PDsm", "PDde"}             # born up to 1983
GAP = {14: 100, 15: 80, 16: 60, 17: 50, 18: 40, 19: 35, 20: 30, 21: 25}
DRAW = {-10: (170, 200), -95: (160, 190), -9: (150, 180), -85: (140, 170), -8: (130, 160), -75: (120, 150),
        -7: (110, 140), -65: (100, 130), -6: (90, 120), -55: (80, 110), -5: (70, 100), -45: (60, 90), -4: (50, 80)}
# read in the editor (user 2026-12-23): Saviola, Fernando Torres, Joaquin
RECOMMENDED_CA = {3100367: 162, 821112: 150, 814555: 178}
# {file uid: (CA, PA, reason)} decided by the user for one player, outside the rules' ages
DECIDED = {383181612376557411: (72, 172, "decided by the user: 13, turns 14 in September; PA = FM13's, CA = PA - 100")}  # Pato
# file keys, aged 14-21, whose CA was already estimated when a 2007/08 retro XML (same values) stood between FM13 and FM 2008:
# kept (user 2026-12-24)
ESTIMATE_FROM_08 = {"2767818390795615914", "780805939428752531", "2147901043427152002", "956111862907960608", "4247331695461047910",
                    "3267681180303400244", "4107062495979938021", "3929526058460281957", "837276", "1306453603668098286",
                    "2949305249039817833", "2648778832491224192", "1957703094029827714", "6100769", "3425399045117085438",
                    "709770161060215840", "656428604274146574", "43906812632268466"}
# The CA / PA rules take the PA as true: they need a profile that supports it. Fewer attributes than this (of 50, hidden and
# goalkeeping ones included; a complete outfield player has about 39) → CA and PA stay (user 2026-12-24: Levi, PA 167 with 2)
MIN_ATTRIBUTES = 20
PROFILE = [a for a in A.ATTRIBUTES if a not in ("PDcp", "PDcc")] + list(A.HIDDEN)
ESTIMATE_MARGIN = 3       # an estimated recommended CA must be this much past the rule's 10; 10 +- 3 → listed, not written


def thirds(prop, orig, ref, born, source):
    """The balanced value: orig = the 2003/04 value (0 = none), ref = the anchor's, source 'FM13' / 'FM 2008'."""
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


def kept_players(country):
    """Uids of the players added from CM 03/04 (reference/2003/cm0304_players): they keep its CA and PA (user 2026-12-24)."""
    path = DB.ref("cm0304_players", f"{country}.csv")
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {int(r["cm_id"]) * MULT for r in csv.DictReader(f)}


def balance(country, out, stats, prop_id, from_template, addr_id):
    """The file's records with the balanced values."""
    anchor, able13, anchor_source = A.anchors(country)
    who, _, tpl, pid = A.players(out, prop_id, addr_id)
    estimate, new, rows, notes, unknown = RecommendedCA(), collections.defaultdict(dict), [], [], []
    kept, blank, raised = kept_players(country), [], []
    for u, d in who.items():
        k, name, born = A.file_key(u), A.display_name(d), d["Pdob"][0]
        keeper, source_of = (d.get("Pgoa") or 0) >= 18, anchor_source(k)
        now = {a: A.original(d[a]) for a in (*ATTRIBUTES, "PDlf", "PDri") if a in d}
        stats["balancing: players"] += 1
        stats[f"balancing: players, anchor {source_of or 'none (attributes unchanged)'}"] += 1
        for a in ATTRIBUTES:
            ref, source = anchor(k, a)
            if not ref or (a in FM13_GK_BYTES and not keeper):
                continue
            x = thirds(a, A.original(d.get(a)), ref, born, source)
            now[a] = x
            if x != (d.get(a) or 0):
                new[u][a] = x
                rows.append((u, name, born, a, d.get(a) or 0, ref, source, x))
        age, ca, pa = age_2003(d["Pdob"]), d["PCAB"], d.get("PPAB") or 0
        ca13, pa13 = able13.get(k, (0, 0))
        pos = {p: d.get(p) or 0 for p in A.POSITIONS}
        read = u % MULT == 0 and u // MULT in RECOMMENDED_CA

        def recommended():
            if read:
                return RECOMMENDED_CA[u // MULT]
            if source_of is None or source_of == "FM 2008" and k not in ESTIMATE_FROM_08 or not all(now.get(a) for a in OUTFIELD + (KEEPING if keeper else [])):
                unknown.append((name, u, age, ca, pa))
                return None                       # not balanced, FM 2008 (attributes only, user), or an attribute the game will draw
            return estimate(now, pos, k, ca)
        final = {**d, **new.get(u, {})}
        filled = sum(1 for a in PROFILE if final.get(a))
        if filled < MIN_ATTRIBUTES or u in kept:
            ca2, pa2, why = ca, pa, ""
            stats["balancing: CA / PA rule not applied (" + ("added from CM 03/04)" if u in kept else "profile almost empty)")] += 1
        else:
            ca2, pa2, why = ability(age, ca, pa, ca13, pa13, recommended, 0 if read else ESTIMATE_MARGIN)
        if u in DECIDED:
            ca2, pa2, why = DECIDED[u]
        for p, x, y in (("PCAB", ca, ca2), ("PPAB", pa, pa2)):
            if x != y:
                new[u][p] = y
                rows.append((u, name, born, p, x, "", "CA / PA rule", y))
                stats[f"balancing: {'CA' if p == 'PCAB' else 'PA'} {'raised' if y > x and p == 'PCAB' else 'lowered' if p == 'PCAB' else 'fixed from FM13'}"] += 1
        if filled < MIN_ATTRIBUTES and max(pa2, DRAW.get(pa2, (0,))[0]) >= 140:
            blank.append((name, u, age, ca2, pa2, filled))
        if ca2 - ca >= 20:
            raised.append((name, u, age, ca, ca2, pa2, filled))
        if why:
            notes.append((pa2 if pa2 > 0 else DRAW.get(pa2, (0,))[0], name, u, age, ca, pa, why))
    stats["balancing: values written"] += sum(map(len, new.values()))
    A.write_csv(DB.out(f"{country}_balancing.csv"), rows)
    lines = [f"# {country.title()}: CA / PA changed by the player balancing", "",
             "Rules: extras/player_balancing/README.md. The recommended CA is an estimate: check in the "
             "editor the players you care about. Attribute changes: the csv of the same name.", "",
             "| Player | Id | Age | CA | PA | Change |", "|---|---|---|---|---|---|"]
    lines += [f"| {n} | {u & 0xFFFFFFFF} | {g} | {c} | {p} | {y} |" for _, n, u, g, c, p, y in sorted(notes, key=lambda x: (-x[0], x[1]))]
    unknown = [x for x in unknown if x[3] - (x[4] if x[4] > 0 else DRAW.get(x[4], (0,))[0]) + GAP[x[2]] >= 10]
    lines += ["", "## Ages 14-21, CA 10 or more above the safe CA, recommended CA not estimated", "",
              "No anchor, FM 2008 only, or attributes missing: the CA stays. Compare with the recommended CA in the editor if the player matters.",
              "", "| Player | Id | Age | CA | PA |", "|---|---|---|---|---|"]
    lines += [f"| {n} | {u & 0xFFFFFFFF} | {g} | {c} | {p} |" for n, u, g, c, p in sorted(unknown, key=lambda x: -x[3])]
    lines += ["", "## Look at these before the file is delivered", "", "CA raised by 20 or more, highest first (attributes filled, of 50):", "",
              "| Player | Id | Age | CA | New CA | PA | Attributes |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {n} | {u & 0xFFFFFFFF} | {g} | {c} | {c2} | {p} | {k} |" for n, u, g, c, c2, p, k in sorted(raised, key=lambda x: -x[4])]
    lines += ["", f"PA 140 or more with fewer than {MIN_ATTRIBUTES} attributes (nothing changed):", "",
              "| Player | Id | Age | CA | PA | Attributes |", "|---|---|---|---|---|---|"]
    lines += [f"| {n} | {u & 0xFFFFFFFF} | {g} | {c} | {p} | {k} |" for n, u, g, c, p, k in sorted(blank, key=lambda x: -x[3])]
    open(DB.out(f"{country}_balancing.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return A.replace_values(out, new, tpl, pid, from_template)


def self_test():
    """Values the user and the rule text agreed on (README.md of this folder)."""
    cases = [("PDac", 17, 14, 1978, 17), ("PDbl", 10, 17, 1978, 17), ("PDnf", 0, 16, 1978, 16), ("PDst", 18, 16, 1978, 17),
             ("PDag", 20, 17, 1978, 18), ("PDan", 18, 17, 1978, 18), ("PDcp", 18, 12, 1978, 15), ("PDcc", 17, 20, 1978, 19),
             ("PDdc", 8, 14, 1978, 11), ("PDld", 16, 19, 1978, 18), ("PDmv", 14, 8, 1978, 11), ("PDpt", 19, 15, 1978, 16),
             ("PDst", 14, 10, 1978, 11), ("PDnf", 14, 11, 1978, 12), ("PDbl", 11, 7, 1981, 8), ("PDcr", 13, 15, 1981, 15),
             ("PDpn", 15, 16, 1981, 16), ("PDde", 17, 14, 1980, 17), ("PDft", 18, 20, 1987, 20), ("PDps", 6, 15, 1985, 12),
             ("PDps", 20, 12, 1985, 15)]
    bad = [(c, thirds(*c[:4], "FM13")) for c in cases if thirds(*c[:4], "FM13") != c[4]]
    keeper = [("PDae", 15, 13, 14), ("PDca", 14, 13, 14), ("PDcm", 16, 13, 14), ("PDhn", 19, 15, 16), ("PDkc", 7, 7, 7),
              ("PDoo", 18, 17, 18), ("PDrf", 20, 17, 18), ("PDro", 16, 14, 15), ("PDth", 14, 12, 13)]      # Rüştü
    bad += [(c, thirds(*c[:3], 1973, "FM 2008")) for c in keeper if thirds(*c[:3], 1973, "FM 2008") != c[3]]
    for args, want in (((21, 180, 185, 145, 160, lambda: 162), (162, 185)), ((23, 150, 184, 182, 182, None), (164, 184)),
                       ((19, 124, -10, 185, 187, None), (152, 187)), ((18, 90, 145, 0, 0, None), (105, 145))):
        got = ability(*args)[:2]
        if got != want:
            bad.append((args, got, want))
    print("self-test:", "OK" if not bad else bad)
    return not bad


if __name__ == "__main__":
    sys.exit(0 if self_test() else 1)
