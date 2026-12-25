"""
common.py
The output format of the readers, the same for every game (docs/formats/extract.md). Each reader's extract() builds its
persons and save() puts them in this form and writes them.
"""
import collections
import json
import os

# every key a person can have, in the order written; a key a game does not give is left out
KEYS = ("Pfna", "Psna", "Pcna", "dob", "nation", "club", "team", "Pcjd", "Pcex", "Pcwg", "job", "Pcab", "Ppab", "PHRP",
        "PCRP", "PWRP", "Phes", "Pwes", "personality", "positions", "feet", "hidden", "attributes", "moves", "staff",
        "history", "relations", "achievements", "type", "release")
ALWAYS = ("Pfna", "Psna", "Pcna", "dob")                     # present even when empty (null)
NO_ZERO = ("personality", "feet", "hidden", "attributes")    # 0 = not set: the value is left out


def person(v):
    """v in the common form. A key that is not in KEYS is an error: add it there and to the format page."""
    unknown = set(v) - set(KEYS)
    if unknown:
        raise ValueError(f"keys outside the common format: {sorted(unknown)}")
    out = {}
    for k in KEYS:
        x = v.get(k)
        if k in NO_ZERO and x:
            x = {a: b for a, b in x.items() if b}
        elif k == "positions" and x:                         # 0 = cannot play there; the goalkeeper keeps 1
            x = {a: b if b > 1 or a == "Pgoa" else 0 for a, b in x.items()}
        elif k == "history" and x:
            x = [{a: b for a, b in r.items() if not (a == "competition" and b in (0, -1))} for r in x]
        if k in ALWAYS or (x is not None and x != {} and x != []):
            out[k] = x
    return out


def save(label, out_dir, persons, clubs, nations):
    """persons {id: values}, clubs and nations {id: (name, short name)} -> the three files of out_dir."""
    os.makedirs(out_dir, exist_ok=True)
    out = {pid: person(v) for pid, v in persons.items()}
    named = {f: {i: {"name": a, "short_name": b} for i, (a, b) in t.items()} for f, t in (("clubs", clubs), ("nations", nations))}
    for file, data in (*named.items(), ("persons", out)):
        with open(os.path.join(out_dir, f"{file}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=0)
    n = collections.Counter(k for v in out.values() for k in v)
    print(f"{label}: {len(out):,} persons, {len(clubs):,} clubs, {len(nations):,} nations; " + ", ".join(
        f"{k} {n[k]:,}" for k in ("Pcab", "positions", "attributes", "history", "nation", "club")), "->", out_dir)
