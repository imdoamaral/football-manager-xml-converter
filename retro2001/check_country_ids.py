"""
check_country_ids.py
Automated check of a country's competition / nation ids (the "minimum ID standard" of docs/rules/ids_confirmed.md)
before split_fm_xml.py runs: the ids come from the data, the user confirms only what this script flags.

Sources:
  - split_fm_xml.py COMP_NATION / NNAT_NATION (what is configured), read with ast (the module runs on import)
  - the MASTER: club division (Cdvi: new value = the mod's 2001/02 division, odvl = FM21 base 2020/21), club
    league history rows (Clhs, year <= 2002) and competition history (chst: the clubs in pla1-3 / plwn)
  - the FM21 save: competition table (an id absent there does not exist: the Serie C/A and Segunda B5 typos)
    and the club lists of the top competitions (rgman/comp_<id>.dat, tag ytCC)
  - reference/2001/comp_names.json: competition names (sortitoutsi page titles), cached, display only

The country's clubs = clubs that the data places in a configured competition (Cdvi, Clhs, rgman list). Every
competition those clubs use is listed with the number of distinct clubs; a configured id is checked against
the save table and the MASTER. Flags:
  MISSING     used by >= 3 of the country's clubs as a league (Cdvi / Clhs) or in >= 2 competition-history rows,
              not configured
  NOT IN SAVE configured, absent from the FM21 save's competition table (typo?)
  UNUSED      configured, never referenced in the MASTER nor listed in the save (harmless if real, check)
  INTERNATIONAL  competition history also naming clubs of other countries (European cups): info only
  OTHER COUNTRY  configured for another country: info only
  NATION ID   the id is also a nation id (competitions and nations share the integer namespace: fine as long
              as split_fm_xml.py captures competitions via rtype 25 only)

Usage: python -m retro2001.check_country_ids <country> ["<FM21 save.fm>"]
"""

import ast
import json
import os
from fmretro import db_profile as DB
import re
import struct
import sys
from collections import Counter, defaultdict

from fmretro import fm21_save_reader as R
from fmretro import fm21_club_history as H
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MULT = 2 ** 32 + 1
LOW32 = 0xFFFFFFFF
CDVI, CLHS, CHST = "1130657385", "1131178099", "1667789684"
NAMES_PATH = DB.ref("comp_names.json")
DEFAULT_SAVE = DB.SAVE


def split_config():
    tree = ast.parse(open(os.path.join(BASE_DIR, "fmretro", "split_fm_xml.py"), encoding="utf-8").read())
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in ("COMP_NATION", "NNAT_NATION"):
            out[node.targets[0].id] = ast.literal_eval(node.value)
    return out["COMP_NATION"], out["NNAT_NATION"]


def low(v):
    v = int(v)
    return v & LOW32 if v > LOW32 else v


def scan_master(master):
    """club → {"new": set, "odvl": set, "clhs": set}; competition → set of clubs in its history rows;
    competition ids referenced anywhere (Cdvi, Clhs, chst entity)."""
    club = defaultdict(lambda: {"new": set(), "odvl": set(), "clhs": set()})
    chst_clubs = defaultdict(Counter)
    referenced = Counter()
    for r in H.records(master):
        if f'property" value="{CDVI}"' in r:
            u = int(re.search(r'db_unique_id" value="(\d+)"', r).group(1))
            c = u & LOW32
            for tag, key in (("new_value", "new"), ("odvl", "odvl")):
                m = re.search(rf'<record id="{tag}">\s*(?:<unsigned id="id" value="\d+"/>\s*)?'
                              rf'<(?:integer|large) id="competition" value="(\d+)"', r)
                if m:
                    club[c][key].add(low(m.group(1)))
                    referenced[low(m.group(1))] += 1
        elif f'property" value="{CLHS}"' in r:
            u = int(re.search(r'db_unique_id" value="(\d+)"', r).group(1))
            y = re.search(r'id="year" value="(\d+)"', r)
            m = re.search(r'id="competition" value="(\d+)"', r)
            if m and y and int(y.group(1)) <= DB.SEASON_END_YEAR:
                club[u & LOW32]["clhs"].add(low(m.group(1)))
                referenced[low(m.group(1))] += 1
        elif f'property" value="{CHST}"' in r:
            comp = int(re.search(r'db_unique_id" value="(\d+)"', r).group(1)) & LOW32
            referenced[comp] += 1
            for t in re.findall(r'id="Ttea" value="(\d+)"', r):
                chst_clubs[comp][low(t)] += 1
    return club, chst_clubs, referenced


def save_data(save):
    files, d = R.read_container(save)
    lists = {}
    for k in files:
        if not k.startswith("rgman/comp_") or "history" in k:
            continue
        b = R.extract(d, files[k])
        i = b.find(b"ytCC")
        if i < 0 or b[i + 4:i + 6] != b"\x01\x0a":
            continue
        n = struct.unpack_from("<I", b, i + 6)[0]
        if n >= 8:
            lists[int(k[11:-4])] = [struct.unpack_from("<I", b, i + 10 + 7 * j)[0] for j in range(n)]
    g = R.load_game_db(save)
    return lists, g


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    save = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_SAVE
    comp_nation, nnat_nation = split_config()
    conf = {c for c, n in comp_nation.items() if n == country}
    nations = {n for n, c in nnat_nation.items() if c == country}
    names = json.load(open(NAMES_PATH, encoding="utf-8")) if os.path.exists(NAMES_PATH) else {}
    names.pop("_source", None)
    nm = lambda c: names.get(str(c), "")
    master = next(p for p in H.MASTER_CANDIDATES if os.path.exists(p))
    print(f"{country}: {len(conf)} competitions configured, nation id(s) {sorted(nations)}")
    print("reading the MASTER ...")
    club, chst_clubs, referenced = scan_master(master)
    print("reading the FM21 save ...")
    lists, g = save_data(save)
    anchors = [c for c, _ in referenced.most_common(60)]
    table = set(H.competition_table(g, sorted(conf) or anchors[:10], anchors).values())
    print(f"save competition table: {len(table)} ids, club lists: {len(lists)}")

    # the country's clubs: placed in a configured competition by any source
    mine = {c for c, x in club.items() if (x["new"] | x["odvl"] | x["clhs"]) & conf}
    mine |= {c for comp in conf for c in lists.get(comp, [])}
    used = defaultdict(lambda: {"mod": set(), "base": set(), "hist": set(), "chst": 0})
    for c in mine:
        for comp in club[c]["new"]:
            used[comp]["mod"].add(c)
        for comp in club[c]["odvl"]:
            used[comp]["base"].add(c)
        for comp in club[c]["clhs"]:
            used[comp]["hist"].add(c)
    for comp, cl in chst_clubs.items():
        k = sum(n for t, n in cl.items() if t in mine)
        if k:
            used[comp]["chst"] = k
    # clubs of other countries (placed in a competition configured for another country): a competition whose
    # history also names them is international (European cups...), not one of this country's
    other = {c for c, n in comp_nation.items() if n != country}
    foreign = {c for c, x in club.items() if (x["new"] | x["odvl"] | x["clhs"]) & other} - mine
    intl = {comp for comp, cl in chst_clubs.items() if any(t in foreign for t in cl)}
    print(f"country clubs found: {len(mine)}\n")

    flags = []
    print(f"{'id':>12}  {'mod':>4} {'base':>4} {'hist':>4} {'chst':>4}  save  conf  name / flags")
    order = sorted(used, key=lambda c: -(len(used[c]["mod"] | used[c]["base"] | used[c]["hist"]) + used[c]["chst"]))
    for comp in order + sorted(conf - set(used)):
        u = used.get(comp, {"mod": set(), "base": set(), "hist": set(), "chst": 0})
        league = len(u["mod"] | u["base"] | u["hist"])
        f = []
        if comp in other:
            f.append(f"OTHER COUNTRY ({comp_nation[comp]})")
        elif comp in intl and not league:
            f.append("INTERNATIONAL")
        elif comp not in conf and (league >= 3 or u["chst"] >= 2):
            f.append("MISSING")
        if comp in conf and comp not in table:
            f.append("NOT IN SAVE")
        if comp in conf and not referenced.get(comp) and comp not in lists:
            f.append("UNUSED")
        if comp in nnat_nation:
            f.append(f"NATION ID ({nnat_nation[comp]})")
        if not league and not u["chst"] and comp not in conf:
            continue
        if f and not set(f) <= {"INTERNATIONAL"} and not any(x.startswith("OTHER COUNTRY") for x in f):
            flags.append((comp, f))
        if league >= 2 or u["chst"] >= 2 or comp in conf:
            print(f"{comp:>12}  {len(u['mod']):>4} {len(u['base']):>4} {len(u['hist']):>4} {u['chst']:>4}  "
                  f"{'yes' if comp in table else 'NO':>4}  {'yes' if comp in conf else '-':>4}  "
                  f"{nm(comp)} {' '.join('[' + x + ']' for x in f)}")
    print(f"\nflags: {len(flags)}")
    for comp, f in flags:
        print(f"  {comp}: {', '.join(f)} {nm(comp)}")
    need = sorted({comp for comp, _ in flags} - {int(k) for k in names})
    if need:
        print(f"\nno name cached for: {need} (reference/2001/comp_names.json, sortitoutsi FM21 competition titles)")


if __name__ == "__main__":
    main()
