"""
person_builder.py
Re-create FM21-base persons under NEW ids from the data fm21_save_reader.py extracts from the save.

Why: the FM24 editor merge never changes names / DOB / nationality of a person that already exists
in FM24 (reference/findings_2026-11.md), so persons the mod ages must be new entities.

The records are written in FM21 patch format, exactly like the mod's own created persons (ADDR +
one record per property, list rows built with lsop 0 + lsop 1 column sets), so convert_to_fm24.py
converts them like any other patch record.

Usage (test file with a few persons):
    python person_builder.py <country> --new-id-base N --uids uid1,uid2,...
        reads  output/fm21/<country>_save_persons.json
        writes output/fm21/<country>_rebuilt_test.xml  (FM21 format; convert with
               python convert_to_fm24.py <country>_rebuilt_test)
    New entity ids are N, N+1, ... with a random high word (like the mod's created persons).
    N must be a range confirmed free in the FM24 editor - never guessed.
"""

import json
import os
import random
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VERSION = "2961"


def fourcc(s):
    return str(int.from_bytes(s.encode("latin1"), "big"))


def esc(s):
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def date_xml(tag, iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return f'<date id="{tag}" day="{d}" month="{m}" year="{y}" time="0"/>'


NULL_DATE = '<date id="{}" day="1" month="1" year="1900" time="0"/>'


class Builder:
    def __init__(self, uid):
        self.uid = uid
        self.out = []

    def rec(self, prop, lines):
        self.out.append("\n".join(
            ["\t\t<record>", '\t\t\t<integer id="database_table_type" value="1"/>',
             f'\t\t\t<large id="db_unique_id" value="{self.uid}"/>',
             f'\t\t\t<unsigned id="property" value="{fourcc(prop)}"/>']
            + ["\t\t\t" + x for x in lines]
            + [f'\t\t\t<integer id="version" value="{VERSION}"/>',
               f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"]))

    # scalar properties, odvl as in the mod's created persons
    def string(self, prop, v):
        self.rec(prop, [f'<string id="new_value" value="{esc(v)}"/>', '<string id="odvl" value=""/>',
                        '<boolean id="is_language_field" value="true"/>'])

    def integer(self, prop, v, odvl="0"):
        old = '<null id="odvl"/>' if odvl is None else f'<integer id="odvl" value="{odvl}"/>'
        self.rec(prop, [f'<integer id="new_value" value="{int(v)}"/>', old])

    def attribute(self, prop, v):
        self.rec(prop, [f'<string id="new_value" value="{int(v)}"/>', '<integer id="odvl" value="0"/>'])

    def boolean(self, prop):
        self.rec(prop, ['<boolean id="new_value" value="true"/>', '<boolean id="odvl" value="false"/>'])

    def date(self, prop, iso):
        self.rec(prop, [date_xml("new_value", iso), NULL_DATE.format("odvl")])

    def ref(self, prop, field, v, odvl=None):
        old = ['<null id="odvl"/>'] if odvl is None else \
            ['<record id="odvl">', f'\t<integer id="{field}" value="{odvl}"/>', '</record>']
        self.rec(prop, ['<record id="new_value">', f'\t<integer id="{field}" value="{v}"/>', '</record>'] + old)

    # player history: one row at a time - add a blank row, then set each column; every set names the
    # row by its full current state (olvl), like the mod does
    def history_row(self, row, yror):
        state = {"year": 1900, "yror": 0, "clid": None, "onln": False, "ytht": False,
                 "apps": 0, "gols": 0, "divi": None}

        def olvl():
            return (['<record id="olvl">', f'\t<integer id="year" value="{state["year"]}"/>',
                     f'\t<integer id="yror" value="{state["yror"]}"/>']
                    + (['\t<null id="column_id"/>'] if state["clid"] is None else
                       ['\t<record id="column_id">', f'\t\t<integer id="Ttea" value="{state["clid"]}"/>', '\t</record>'])
                    + [f'\t<boolean id="onln" value="{str(state["onln"]).lower()}"/>',
                       f'\t<boolean id="ytht" value="{str(state["ytht"]).lower()}"/>',
                       f'\t<unsigned id="apps" value="{state["apps"]}"/>',
                       f'\t<unsigned id="gols" value="{state["gols"]}"/>', '\t<null id="cash"/>']
                    + (['\t<null id="divi"/>'] if state["divi"] is None else
                       ['\t<record id="divi">', f'\t\t<integer id="competition" value="{state["divi"]}"/>', '\t</record>'])
                    + ['\t<null id="info"/>', '\t<integer id="hsfl" value="0"/>',
                       "\t" + NULL_DATE.format("join"), "\t" + NULL_DATE.format("leaving"), '</record>'])

        def set_col(col, value_lines, key, v):
            self.rec("Plhs", ['<record id="new_value">', f'\t<unsigned id="id" value="{fourcc(col)}"/>']
                     + ["\t" + x for x in value_lines] + ['\t<integer id="lsop" value="1"/>']
                     + ["\t" + x for x in olvl()] + ['</record>'])
            state[key] = v

        self.rec("Plhs", ['<record id="new_value">', '\t<integer id="lsop" value="0"/>', '</record>'])
        set_col("clid", ['<record id="value">', f'\t<integer id="Ttea" value="{row["Ttea"]}"/>', '</record>'],
                "clid", row["Ttea"])
        if row["competition"] >= 0:
            set_col("divi", ['<record id="value">', f'\t<integer id="competition" value="{row["competition"]}"/>',
                             '</record>'], "divi", row["competition"])
        if row["apps"]:
            set_col("apps", [f'<integer id="value" value="{row["apps"]}"/>'], "apps", row["apps"])
        if row["goals"]:
            set_col("gols", [f'<integer id="value" value="{row["goals"]}"/>'], "gols", row["goals"])
        if row["flag"] & 1:
            set_col("onln", ['<boolean id="value" value="true"/>'], "onln", True)
        if row["flag"] & 2:
            set_col("ytht", ['<boolean id="value" value="true"/>'], "ytht", True)
        if yror:
            set_col("yror", [f'<integer id="value" value="{yror}"/>'], "yror", yror)
        set_col("year", [f'<integer id="value" value="{row["year"]}"/>'], "year", row["year"])  # last: the
        # year is what makes the row unique while the next blank row is added


def to20(v):
    return max(1, min(20, round(v / 5)))


def build_person(uid, p):
    """FM21-format records creating person `p` (one entry of <country>_save_persons.json) as `uid`."""
    b = Builder(uid)
    is_player = p.get("rtype") == 2
    b.out.append("\n".join([
        "\t\t<record>", '\t\t\t<integer id="database_table_type" value="55"/>',
        '\t\t\t<large id="db_unique_id" value="4294967297"/>', f'\t\t\t<unsigned id="property" value="{fourcc("ADDR")}"/>',
        '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="database_table_type" value="1"/>',
        f'\t\t\t\t<unsigned id="dcty" value="{2 if is_player else 1}"/>',
        f'\t\t\t\t<large id="db_unique_id" value="{uid}"/>', "\t\t\t</record>",
        f'\t\t\t<integer id="version" value="{VERSION}"/>',
        f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
        '\t\t\t<boolean id="is_client_field" value="true"/>', "\t\t</record>"]))
    for prop, key in (("Pfna", "Pfna"), ("Psna", "Psna"), ("Pcna", "Pcna"), ("Pfln", "Pfln")):
        if p.get(key):
            b.string(prop, p[key])
    if p.get("Pdob"):
        b.date("Pdob", p["Pdob"])
    if p.get("Pnti"):
        b.ref("Pnti", "Nnat", p["Pnti"], odvl=765)
    if p.get("Pcbi"):
        b.ref("Pcbi", "city", p["Pcbi"])
    # no Phln (hair length): left "unknown" for everyone, see DROP_PROPS in convert_to_fm24.py
    for prop, odvl in (("Peth", -1), ("Phcl", 0), ("Pskt", -1)):
        if p.get(prop) is not None:
            b.integer(prop, p[prop], odvl)
    for prop, v in (p.get("personality") or {}).items():
        b.integer(prop, v, 10)
    if not is_player:
        return b.out
    for prop in ("Phes", "Pwes", "PCAB", "PPAB", "Pgoa"):
        if p.get(prop) is not None:
            b.integer(prop, p[prop])
    for prop in ("PCRP", "PHRP", "PWRP"):
        if p.get(prop) is not None:
            b.integer(prop, round(p[prop]))
    for prop, v in (p.get("positions") or {}).items():
        b.integer(prop, 0 if v == 1 else v)  # the save stores an empty rating (editor 0) as 1 (Totti, FM21 editor)
    for prop, v in (p.get("international") or {}).items():
        if v:
            # Piap/Pigl caps and goals, Puia/Puig U21; odvl is <unsigned> in the mod's records
            b.rec(prop, [f'<integer id="new_value" value="{v}"/>', '<unsigned id="odvl" value="0"/>'])
    for group in ("attributes_ca_shifted_1_100", "attributes_non_ca_1_100"):
        for prop, v in (p.get(group) or {}).items():
            b.attribute(prop, to20(v))
    for prop in p.get("preferred_moves") or []:
        if not prop.startswith("bit"):
            b.boolean(prop)
    c = p.get("contract")
    if c and c.get("Ttea"):
        b.ref("Pcti", "Ttea", c["Ttea"])
        b.date("Pcex", c["Pcex"])
        b.date("Pcjd", c["Pcjd"])
        if c.get("Psnu"):
            b.integer("Psnu", c["Psnu"], None)
        if c.get("Pcwg"):
            b.integer("Pcwg", c["Pcwg"])
    rows = (p.get("history") or {}).get("rows") or []
    seen = {}
    for row in sorted(rows, key=lambda r: r["year"]):
        yror = seen.get(row["year"], 0)
        seen[row["year"]] = yror + 1
        b.history_row(row, yror)
    return b.out


HEADER = '<record>\n\t<list id="verf"/>\n\t<list id="db_changes">\n'
FOOTER = '\t</list>\n</record>\n'


def main():
    args = sys.argv[1:]
    if not args or "--new-id-base" not in args or "--uids" not in args:
        sys.exit(__doc__)
    country = args[0]
    base = int(args[args.index("--new-id-base") + 1])
    uids = args[args.index("--uids") + 1].split(",")
    data = json.load(open(os.path.join(BASE_DIR, "output", "fm21", f"{country}_save_persons.json"), encoding="utf-8"))
    path = os.path.join(BASE_DIR, "output", "fm21", f"{country}_rebuilt_test.xml")
    with open(path, "w", encoding="utf-8") as f:
        f.write(HEADER)
        for n, old in enumerate(uids):
            new_uid = (random.randint(1, 0x7FFFFFFF) << 32) | (base + n)
            recs = build_person(new_uid, data[old])
            f.write("\n".join(recs) + "\n")
            print(f"{data[old].get('Pfna')} {data[old].get('Psna')}: {old} -> {new_uid} (id {base + n}), "
                  f"{len(recs)} records")
        f.write(FOOTER)
    print("written", path)


if __name__ == "__main__":
    main()
