"""
fm19_lost_fields.py
What the original FM19 2003/04 database (MadScientistFM) gives a person that the FM23 port no longer does:
the report the user decides the FM24 layer's recoveries from (docs/case-studies/2003-04/merge_rules.md, "lost in the ports").

Usage: python -m retro2003.fm19_lost_fields <country>     (FM_DB=2003)
    reads  output/2003/src/<country>.xml (split), fm19_fm23_match.json (fm19_match.py),
           fm19_save_persons.json (fm19_save_reader.py), the FM19 XML
    writes output/2003/fm24/<country>_fm19_lost_fields.md and output/2003/src/<country>_fm19_compare.json

Per matched person and property:
  FM23 value = the last record of the property in the FM23 file (later port layers win; a null new value =
  back to the base). FM19 value = the last record in the FM19 XML, else (FM19-base persons) the FM19 save's
  decoded value for the properties fm19_save_reader reads (the database value the MadScientist kept).
  Dates are compared after +4 years (the porter's shift FM19 → FM23). List properties (history, relations...):
  rows each side adds. History of persons the FM19 base holds as stubs (revived by the MadScientist): the XML's
  rows replayed ("xml_history" in the compare json), not the FM19 save's block (shifted on them, 2026-12-18).
Classes: lost (FM19 has it, FM23 does not) / differs / equal. "FM23 kind" tells whether the FM23 person is
created by the file (nothing outside the patch: lost = empty in the game) or a person of the FM23 base (lost =
the FM23 base's own value, usually the modern one).
"""

import collections
import json
import re
import sys

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
MULT = 2 ** 32 + 1
ADDR = "1094992978"
DATE_SHIFT = 4
SAVE_PROPS = ("Pwes", "Phes", "PCAB", "PPAB", "Pgoa", "Phln", "Peth", "Phcl", "Pskt")
NOISE = {"DELE"}
EMPTY = {"0", "false", ""}
GK_TENDENCIES = {"PDec", "PDro", "PDtp"}     # empty position rating, no caps, flag off...


def fourcc(n):
    return int(n).to_bytes(4, "big").decode("latin1")


def value_of(rec):
    """Comparable form of a record's new value (None = null)."""
    i = rec.find('id="new_value"')
    if i < 0:
        return None
    line_start = rec.rfind("<", 0, i)
    head = rec[line_start:rec.find(">", i) + 1]
    if head.startswith("<null"):
        return None
    if head.startswith("<date"):
        d = re.search(r'day="(\d+)" month="(\d+)" year="(\d+)"', head)
        return ("date", int(d.group(3)), int(d.group(2)), int(d.group(1)))
    if head.endswith("/>"):
        m = re.search(r'value="(.*?)"', head)
        return m.group(1) if m else head
    end = rec.find("</record>", i)
    body = rec[i:end]
    body = re.sub(r'<unsigned id="id" value="\d+"/>|<integer id="DBID" value="\d+"/>', "", body)
    body = re.sub(r'<large id="(\w+)" value="(\d+)"/>',
                  lambda m: f'<integer id="{m.group(1)}" value="{int(m.group(2)) // MULT if int(m.group(2)) % MULT == 0 else m.group(2)}"/>',
                  body)
    return re.sub(r"\s+", "", body)


def collect(path, uids):
    """uid → {"scalar": {prop: value}, "list": {prop: n rows added}, "created": bool, "plhs": [Plhs records],
    "stub": bool (person type set from 5 = stub)} for the given uids."""
    out = collections.defaultdict(lambda: {"scalar": {}, "list": collections.Counter(), "created": False,
                                           "plhs": [], "stub": False})
    for r in H.records(path):
        mp = re.search(r'<unsigned id="property" value="(\d+)"', r)
        if not mp:
            continue
        if mp.group(1) == ADDR:
            u = re.findall(r'<large id="db_unique_id" value="(\d+)"', r)
            if u and int(u[-1]) in uids:
                out[int(u[-1])]["created"] = True
            continue
        if '<integer id="database_table_type" value="1"/>' not in r[:120]:
            continue
        mu = re.search(r'db_unique_id" value="(\d+)"', r)
        if not mu or int(mu.group(1)) not in uids:
            continue
        u, prop = int(mu.group(1)), fourcc(mp.group(1))
        if prop in NOISE:
            continue
        if prop == "Ptyp" and '<integer id="odvl" value="5"/>' in r:
            out[u]["stub"] = True
        op = re.search(r'<integer id="lsop" value="(\d+)"', r)
        if op and prop == "Plhs":
            out[u]["plhs"].append(r)
        if op:
            n = int(op.group(1))
            if n == 3:
                out[u]["list"][prop] = 0
            elif n in (0, 4):
                out[u]["list"][prop] += 1
            elif n == 2:
                out[u]["list"][prop] -= 1
            continue
        out[u]["scalar"][prop] = value_of(r)
    return out


def stub_history(b):
    """Career of a person the FM19 base holds as a stub (type 5: no history) and the MadScientist revives (Kaka,
    Pirlo, Del Piero, Baggio... 2026-12-18): the XML's Plhs operations replayed on an empty list are the whole
    career. The FM19 save's block for such a person is someone else's (the save alignment shifts on them: Kaka
    had Pirlo's career, Pirlo another player's). Rows in the FM19 save block form; None when nothing replays."""
    if not b["plhs"]:
        return None
    from retro2003 import fm24_layer as L
    rows = L.replay_history([L.to_fm24(r) for r in b["plhs"]])
    if not rows:
        return None
    out = []
    for x in rows:
        if not x.get("year") or int(x["year"]) == 1900 or not x.get("clid"):
            continue
        divi = int(x["divi"]) // MULT if x.get("divi") else -1
        out.append({"year": int(x["year"]), "Ttea": int(x["clid"]) // MULT, "competition": divi,
                    "apps": int(x.get("apps") or 0), "goals": int(x.get("gols") or 0),
                    "flag": (x.get("onln") == "true") | (x.get("ytht") == "true") << 1})
    return sorted(out, key=lambda r: r["year"]) or None


def shift(v):
    return ("date", v[1] + DATE_SHIFT, v[2], v[3]) if isinstance(v, tuple) and v[0] == "date" and v[1] > 1900 else v


def save_values(p):
    """FM19 save person → {prop: value} in the XML's comparable form (strings of integers)."""
    out = {}
    for k in SAVE_PROPS:
        if p.get(k) is not None:
            out[k] = str(p[k])
    for group in ("personality", "positions"):
        for k, v in (p.get(group) or {}).items():
            out[k] = str(0 if group == "positions" and v == 1 else v)
    if out.get("Pgoa") == "1":
        out["Pgoa"] = "0"                    # stored 1 = empty rating, as the positions
    keeper = int(out.get("Pgoa", "0")) >= 15
    for k, v in (p.get("attributes_non_ca_1_100") or {}).items():
        if k in GK_TENDENCIES and not keeper:
            continue                         # goalkeeper tendencies mean nothing for an outfield player
        out[k] = str(round(v / 5))
    for k, v in (p.get("international") or {}).items():
        out[k] = str(v)
    if p.get("Pdob"):
        y, m, d = map(int, p["Pdob"].split("-"))
        out["Pdob"] = ("date", y, m, d)
    for mv in p.get("preferred_moves") or []:
        if not mv.startswith("bit"):
            out[mv] = "true"
    return out


def main():
    if len(sys.argv) < 2 or DB.NAME != "2003":
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    match = json.load(open(DB.src("fm19_fm23_match.json")))
    country_xml = DB.src(f"{country}.xml")
    persons = set()
    for r in H.records(country_xml):
        if '<integer id="database_table_type" value="1"/>' in r[:120]:
            persons.add(re.search(r'db_unique_id" value="(\d+)"', r).group(1))
    pairs = {int(u): int(match[u]["fm19"]) for u in persons if u in match}
    print(f"{country}: {len(persons):,} persons, {len(pairs):,} with an FM19 counterpart")

    print("reading the country file (FM23 values)...")
    s23 = collect(country_xml, set(pairs))
    print("reading the FM19 XML...")
    s19 = collect(DB.VALIDATION_XML, set(pairs.values()))
    save19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))

    table = collections.defaultdict(collections.Counter)
    examples = collections.defaultdict(list)
    per_person = {}
    for u23, u19 in pairs.items():
        a, b = s23[u23], s19[u19]
        kind = "created" if a["created"] else "base"
        v19 = {}
        sp = save19.get(str(u19 // MULT)) if u19 % MULT == 0 else None
        xml_history = stub_history(b) if b["stub"] else None
        if sp:
            v19.update(save_values(sp))
            if xml_history is not None:
                b["list"]["Plhs"] = len(xml_history)
            elif sp.get("history"):   # the save's career (FM19 base rows the MadScientist kept) beats the XML
                b["list"]["Plhs"] = len(sp["history"])
        v19.update({k: v for k, v in b["scalar"].items() if v is not None})
        v19 = {k: shift(v) for k, v in v19.items()}
        nm = a["scalar"] if (a["scalar"].get("Psna") or a["scalar"].get("Pcna")) else             {"Pfna": (sp or {}).get("Pfna"), "Psna": (sp or {}).get("Psna"), "Pcna": (sp or {}).get("Pcna")}
        name = " ".join(x for x in (nm.get("Pfna"), nm.get("Psna") or nm.get("Pcna")) if x) or str(u23)
        rec = {"name": name, "kind": kind, "fm19": str(u19), "lost": {}, "differs": [], "lists": {},
               "from_xml": sorted(k for k, v in b["scalar"].items() if v is not None)}
        if xml_history is not None:
            rec["xml_history"] = xml_history
        for k, v in v19.items():
            w = a["scalar"].get(k)
            if w is None and v in EMPTY:
                continue                       # FM19 holds the empty/default value: nothing lost
            if w is None:
                table[k][f"lost ({kind})"] += 1
                rec["lost"][k] = list(v) if isinstance(v, tuple) else v
                if len(examples[k]) < 5:
                    examples[k].append(name)
            elif w == v:
                table[k]["equal"] += 1
            else:
                table[k]["differs"] += 1
                rec["differs"].append([k, str(v), str(w)])
        for k, n in b["list"].items():
            m = a["list"].get(k, 0)
            if n > 0:
                key = f"[list] {k}"
                if m <= 0:
                    table[key][f"lost ({kind})"] += 1
                    if len(examples[key]) < 5:
                        examples[key].append(f"{name} ({n})")
                elif m < n:
                    table[key]["fewer rows"] += 1
                else:
                    table[key]["equal or more rows"] += 1
                rec["lists"][k] = [n, m]
        per_person[str(u23)] = rec

    json.dump(per_person, open(DB.src(f"{country}_fm19_compare.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=0)
    cols = ["lost (created)", "lost (base)", "differs", "equal", "fewer rows", "equal or more rows"]
    L = [f"# {country.title()}: what FM19 (MadScientist) has that the FM23 port lost\n",
         f"Generated by `fm19_lost_fields.py`. Persons of the {country} file with an FM19 counterpart: "
         f"{len(pairs):,} of {len(persons):,}. *lost (created)* = the FM23 person is created by the file, so the "
         "field is empty in the game; *lost (base)* = an FM23-base person, so the FM23 base's own (usually "
         "modern) value applies. Dates compared after +4 years.\n",
         "| Property | " + " | ".join(cols) + " | examples (lost) |",
         "|---" * (len(cols) + 2) + "|"]
    order = sorted(table, key=lambda k: -(table[k]["lost (created)"] + table[k]["lost (base)"]))
    for k in order:
        t = table[k]
        L.append(f"| {k} | " + " | ".join(str(t[c] or "") for c in cols) + f" | {', '.join(examples[k])} |")
    totti = per_person.get("3965281820113271952")
    if totti:
        L += ["\n## Totti (check)\n", f"- lost: {', '.join(sorted(totti['lost']))}",
              f"- lists (FM19 rows, FM23 rows): {totti['lists']}",
              f"- differs: {totti['differs'][:20]}"]
    path = DB.out(f"{country}_fm19_lost_fields.md")
    open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"→ {path}")


if __name__ == "__main__":
    main()
