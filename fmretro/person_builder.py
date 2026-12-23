"""
person_builder.py
Re-create FM21-base persons under NEW ids from the data fm21_save_reader.py extracts from the save.

Why: the FM24 editor merge never changes names / DOB / nationality of a person that already exists
in FM24 (docs/log/retro2001_findings.md), so persons the mod ages must be new entities.

The records are written in FM21 patch format, exactly like the mod's own created persons (ADDR +
one record per property, list rows built with lsop 0 + lsop 1 column sets), so convert_to_fm24.py
converts them like any other patch record.

Usage (test file with a few persons):
    python -m fmretro.person_builder <country> --new-id-base N --uids uid1,uid2,...
        reads  output/2001/src/<country>_save_persons.json
        writes output/2001/src/<country>_rebuilt_test.xml  (FM21 format; convert with
               python -m retro2001.convert_to_fm24 <country>_rebuilt_test)
    New entity ids are N, N+1, ... with a random high word (like the mod's created persons).
    N must be a range confirmed free in the FM24 editor - never guessed.
"""

import json
import os
from fmretro import db_profile as DB
import random
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
                 "apps": 0, "gols": 0, "divi": None, "join": None, "leav": None,
                 "cash": None}

        def olvl():
            return (['<record id="olvl">', f'\t<integer id="year" value="{state["year"]}"/>',
                     f'\t<integer id="yror" value="{state["yror"]}"/>']
                    + (['\t<null id="column_id"/>'] if state["clid"] is None else
                       ['\t<record id="column_id">', f'\t\t<integer id="Ttea" value="{state["clid"]}"/>', '\t</record>'])
                    + [f'\t<boolean id="onln" value="{str(state["onln"]).lower()}"/>',
                       f'\t<boolean id="ytht" value="{str(state["ytht"]).lower()}"/>',
                       f'\t<unsigned id="apps" value="{state["apps"]}"/>',
                       f'\t<unsigned id="gols" value="{state["gols"]}"/>',
                       '\t<null id="cash"/>' if state["cash"] is None else
                       f'\t<integer id="cash" value="{state["cash"]}"/>']
                    + (['\t<null id="divi"/>'] if state["divi"] is None else
                       ['\t<record id="divi">', f'\t\t<integer id="competition" value="{state["divi"]}"/>', '\t</record>'])
                    + ['\t<null id="info"/>', '\t<integer id="hsfl" value="0"/>',
                       "\t" + (date_xml("join", state["join"]) if state["join"] else NULL_DATE.format("join")),
                       "\t" + (date_xml("leaving", state["leav"]) if state["leav"] else NULL_DATE.format("leaving")),
                       '</record>'])

        def set_col(col, value_lines, key, v):
            self.rec("Plhs", ['<record id="new_value">', f'\t<unsigned id="id" value="{fourcc(col)}"/>']
                     + ["\t" + x for x in value_lines] + ['\t<integer id="lsop" value="1"/>']
                     + ["\t" + x for x in olvl()] + ['</record>'])
            state[key] = v

        self.rec("Plhs", ['<record id="new_value">', '\t<integer id="lsop" value="0"/>', '</record>'])
        if yror:
            set_col("yror", [f'<integer id="value" value="{yror}"/>'], "yror", yror)
        set_col("year", [f'<integer id="value" value="{row["year"]}"/>'], "year", row["year"])
        if row["competition"] >= 0:
            set_col("divi", ['<record id="value">', f'\t<integer id="competition" value="{row["competition"]}"/>',
                             '</record>'], "divi", row["competition"])
        # 255 = no data in the save (youth rows, Kolousek 1995): a set of 255 failed in FM24 and every later
        # set of the row failed with it (year left at 1900)
        if row["apps"] and row["apps"] != 255:
            set_col("apps", [f'<integer id="value" value="{row["apps"]}"/>'], "apps", row["apps"])
        # transfer fee: column "cash", stored value as in the save (-1 = none), on the row of the club the
        # player left (FM24 editor sample dybala_valor_estimado_valor_transf.xml: 857,465 shown as €1,000,000)
        if row.get("cash", -1) > 0:
            set_col("cash", [f'<integer id="value" value="{row["cash"]}"/>'], "cash", row["cash"])
        if row["goals"] and row["goals"] != 255:
            set_col("gols", [f'<integer id="value" value="{row["goals"]}"/>'], "gols", row["goals"])
        if row["flag"] & 1:
            set_col("onln", ['<boolean id="value" value="true"/>'], "onln", True)
        if row["flag"] & 2:
            set_col("ytht", ['<boolean id="value" value="true"/>'], "ytht", True)
        # join / leaving dates: FM24 columns "join" / "leav", real dates like the season years, no +3 shift
        # (editor sample anexos-claude/dybala_segunda_pais_historial.xml); (1, 1900) in the save = none
        for col, key in (("join", "join"), ("leav", "leave")):
            d = row.get(key)
            if d and not d.startswith("1900"):
                set_col(col, [date_xml("value", d)], col, d)
        # club LAST (2026-12-04): a club absent in FM24 (Colasante: Nuova Avezzano 1109) fails its set, and
        # every later set of the row failed with it (olvl names the club) - row left at 1900, empty. Year (and
        # order) first: (year, yror) keeps the row unique while the other columns are set
        set_col("clid", ['<record id="value">', f'\t<integer id="Ttea" value="{row["Ttea"]}"/>', '</record>'],
                "clid", row["Ttea"])


    # list rows (relations, languages): add a blank row, then set each non-default column; every set
    # names the row by its full current state (olvl). Column schemas and blank-row defaults copied from
    # the mod's records (first set after an add): (column id, olvl tag, kind, default)
    LISTS = {
        "Pfvc": [("leve", "leve", "int", 100), ("club", "club", "Cclu", None), ("rrea", "rrea", "int", 1)],
        "Pdsc": [("leve", "leve", "int", 100), ("club", "club", "Cclu", None)],
        "Pfvp": [("leve", "leve", "int", 100), ("pers", "pers", "Pers", None), ("perm", "perm", "bool", False),
                 ("rrea", "rrea", "int", 1)],
        "Pdsp": [("leve", "leve", "int", 100), ("pers", "pers", "Pers", None), ("perm", "perm", "bool", False)],
        "Phgc": [("hgty", "hgty", "int", 1), ("club", "club", "Cclu", None)],
        "Phgn": [("hgty", "hgty", "int", 1), ("nati", "nation", "Nnat", None)],
        # second nations, written in the FM24 form (FM24 editor samples, Dybala): nationality info column
        # "ntin", blank row 80 ("Elegível"); FM21 called it "info" with blank 0 (convert_to_fm24.py renames
        # the mod's records)
        "PNRs": [("ntin", "ntin", "int", 80), ("nati", "nation", "Nnat", None)],
        "PElg": [("lang", "lang", "lang", None), ("prof", "prof", "int", 10), ("csln", "csln", "bool", False),
                 ("proe", "proe", "int", 2)],
        # achievements ("Feitos", FM24 editor samples anexos-claude/fm24_planos_feitos.xml / fm24_feitos_tipos.xml):
        # column ids = first 4 letters of the olvl tag ("comp" for competition); date / ajob left blank
        "Pacl": [("team", "team", "Ttea", None), ("comp", "competition", "competition", None),
                 ("plac", "plac", "int", 1), ("date", "date", "date", None), ("year", "year", "intn", None),
                 ("ajob", "ajob", "intn", None), ("prom", "prom", "bool", False), ("otea", "otea", "Ttea", None),
                 ("wgps", "wgps", "bool", False)],
    }

    # career plans (Pcpl), FM24 form (editor sample anexos-claude/fm24_planos_feitos.xml): PcPt / PcPo (dref)
    # are derived by the game from the reference column, so that column is set LAST and every olvl holds the
    # blank state (PcPt -1, dref -8388609)
    def career_plan(self, plan):
        state = {"PcPj": None, "PcPc": 1, "PcPs": 1}

        def olvl():
            j = '<null id="PcPj"/>' if state["PcPj"] is None else f'<unsigned id="PcPj" value="{state["PcPj"]}"/>'
            return (['<record id="olvl">', "\t" + j, f'\t<integer id="PcPc" value="{state["PcPc"]}"/>',
                     '\t<integer id="PcPt" value="-1"/>', '\t<record id="PcPo">', '\t\t<integer id="dref" value="-8388609"/>',
                     '\t</record>', f'\t<integer id="PcPs" value="{state["PcPs"]}"/>', '\t<null id="CPnt"/>',
                     '\t<null id="CPco"/>', '\t<null id="CPcm"/>', '\t<null id="CPcl"/>', '</record>'])

        self.rec("Pcpl", ['<record id="new_value">', '\t<integer id="lsop" value="0"/>', '</record>'])
        for col, key in (("PcPj", "job"), ("PcPc", "condition")):
            v = plan.get(key)
            if v is None or v == state[col]:
                continue
            self.rec("Pcpl", ['<record id="new_value">', f'\t<unsigned id="id" value="{fourcc(col)}"/>',
                              f'\t<integer id="value" value="{v}"/>', '\t<integer id="lsop" value="1"/>']
                     + ["\t" + x for x in olvl()] + ['</record>'])
            state[col] = v
        for col, field, key in (("CPcl", "Cclu", "club"), ("CPcm", "competition", "competition"),
                                ("CPnt", "Nnat", "nation")):
            if plan.get(key) is not None:
                self.rec("Pcpl", ['<record id="new_value">', f'\t<unsigned id="id" value="{fourcc(col)}"/>',
                                  '\t<record id="value">', f'\t\t<integer id="{field}" value="{plan[key]}"/>',
                                  '\t</record>', '\t<integer id="lsop" value="1"/>'] + ["\t" + x for x in olvl()]
                         + ['</record>'])
                break

    @staticmethod
    def _cell(tag, kind, v, value=False):
        """One column as XML lines: in olvl (tag = column name) or as the set value (tag 'value')."""
        if kind == "int" or (kind == "intn" and v is not None):
            return [f'<integer id="{tag}" value="{v}"/>']
        if kind == "bool":
            return [f'<boolean id="{tag}" value="{str(v).lower()}"/>']
        if v is None:
            return [f'<null id="{tag}"/>']
        if kind == "Pers" and v % MULT:  # created person: full uid, like the mod
            inner = f'<large id="Pers" value="{v}"/>'
        elif kind == "Pers":  # base person (uid = id x MULT): entity id
            inner = f'<integer id="Pers" value="{v // MULT}"/>'
        else:
            inner = f'<integer id="{kind}" value="{v}"/>'
        return [f'<record id="{tag}">', "	" + inner, "</record>"]

    def delete_row(self, prop, row):
        """Delete an existing row (lsop 2): olvl = the row exactly as stored."""
        schema = self.LISTS[prop]
        olvl = ['<record id="olvl">'] + ["\t" + x for c, t, k, d in schema for x in self._cell(t, k, row.get(c, d))] \
            + ['</record>']
        self.rec(prop, ['<record id="new_value">', '\t<integer id="lsop" value="2"/>'] + ["\t" + x for x in olvl]
                 + ['</record>'])

    def set_row(self, prop, current, new):
        """Change columns of an existing row: one set per changed column, olvl = the row as it stands."""
        schema = self.LISTS[prop]
        state = {col: current.get(col, default) for col, _, _, default in schema}
        for col, tag, kind, default in schema:
            v = new.get(col, default)
            if v == state[col]:
                continue
            olvl = ['<record id="olvl">'] + ["	" + x for c, t, k, _ in schema for x in self._cell(t, k, state[c])]                 + ['</record>']
            self.rec(prop, ['<record id="new_value">', f'	<unsigned id="id" value="{fourcc(col)}"/>']
                     + ["	" + x for x in self._cell("value", kind, v)] + ['	<integer id="lsop" value="1"/>']
                     + ["	" + x for x in olvl] + ['</record>'])
            state[col] = v

    def list_row(self, prop, values, last=()):
        schema = self.LISTS[prop]
        state = {col: default for col, _, _, default in schema}
        self.rec(prop, ['<record id="new_value">', '	<integer id="lsop" value="0"/>', '</record>'])
        # reference column first (as the mod does), then the other non-default columns
        order = [c for c in schema if c[2] not in ("int", "intn", "bool")] + \
            [c for c in schema if c[2] in ("int", "intn", "bool")]
        # columns named in `last` at the end: a reference FM24 lacks fails its set and every later set of the row
        order = [c for c in order if c[0] not in last] + [c for n in last for c in order if c[0] == n]
        for col, tag, kind, default in order:
            v = values.get(col, default)
            if v == default:
                continue
            olvl = ['<record id="olvl">'] + ["	" + x for c, t, k, _ in schema for x in self._cell(t, k, state[c])]                 + ['</record>']
            self.rec(prop, ['<record id="new_value">', f'	<unsigned id="id" value="{fourcc(col)}"/>']
                     + ["	" + x for x in self._cell("value", kind, v)] + ['	<integer id="lsop" value="1"/>']
                     + ["	" + x for x in olvl] + ['</record>'])
            state[col] = v


MULT = 2 ** 32 + 1
REL_COLUMN = {"Pfvc": "club", "Pdsc": "club", "Phgc": "club", "Phgn": "nati", "Pfvp": "pers", "Pdsp": "pers",
              "PNRs": "nati"}


# "trained in club/nation" rows the FM21 game generated at start (extra 255) were kept from 2026-11-30 to
# 2026-12-04 and are dropped again: the game derives them from the history years (real) and the birth date
# (shifted +19 by the mod), so they are wrong whenever the shift makes the player a youth at his club
# (Batistuta: Fiorentina / Italy "3 years before 21"; Montella: Sampdoria; Cafu: Roma / Italy). Totti's
# Roma rows were right only by coincidence. FM21 base / mod rows have extra 0 (Montella: Empoli, Italy).
TRAINED_IN_GENERATED = set()


def relation_rows(p):
    """Save relations as list rows. Entry layout (12 bytes): [u32 ref][u8 reason = rrea][u8 ?][u8 kind]
    [u8 subtype][u8 level = leve/hgty][u8 extra][u8 ?][ff]. Extra 255 = rows the game generated at start
    (trained-in levels 1-6), skipped except for trained-in lists; extra 79 on persons = 'permanent'.
    Checked on the 605 mod-created Italian persons: targets, leve, hgty, rrea and perm all as in the patch."""
    out = []
    for x in p.get("relations") or []:
        prop = x["list"]
        if prop not in REL_COLUMN or x["target"] is None:
            continue
        if x["extra"] == 255 and prop not in TRAINED_IN_GENERATED:
            continue
        row = {REL_COLUMN[prop]: x["target"]}
        if prop == "PNRs":
            row["ntin"] = x["extra"]  # nationality info: 80 eligible, 0 no info (the mod's rows), 85
        elif prop in ("Phgc", "Phgn"):
            row["hgty"] = x["level"]
        else:
            row["leve"] = x["level"]
        if prop in ("Pfvc", "Pfvp"):
            reason = int(x["raw"][8:10], 16)
            if reason:
                row["rrea"] = reason
        if prop in ("Pfvp", "Pdsp"):
            row["perm"] = x["extra"] == 79
        out.append((prop, row))
    return out


AGE_SHIFT = 19   # the mod's birth dates are the real ones + 19 years (Totti 1976 → 1995 in the FM21 save)


def trained_in_rows(p, nation_id, nation_clubs):
    """Trained-in rows (hgty 1 = "3 anos entre os 15 e os 21") computed from the career history with the
    REAL age (user, 2026-12-05), for rows the person does not have yet (database rows, extra 0).
    UEFA-style count: season Y/Y+1 counts when the player turns 15..21 during it (age on 30 June Y+1).
    Club: 3+ seasons with rows of that club (a loan counts for the club he was loaned to; several rows in
    one year count once per club), any country. Nation: 3+ seasons at clubs of `nation_id` (nation_clubs);
    trained-in rows for other nations are not computed (club nations of foreign clubs are not known here).
    → [(prop, row)]."""
    import datetime
    if not p.get("Pdob") or p.get("rtype") not in (2, 3):
        return []
    dob = datetime.date.fromisoformat(p["Pdob"])
    real_year = dob.year - AGE_SHIFT
    late = (dob.month, dob.day) > (6, 30)
    club_years, nation_years = {}, set()
    for r in (p.get("history") or {}).get("rows") or []:
        club = r.get("Ttea")
        if club in (None, -1) or not 15 <= (r["year"] + 1) - real_year - late <= 21:
            continue
        club_years.setdefault(club, set()).add(r["year"])
        if club in nation_clubs:
            nation_years.add(r["year"])
    have = {(x["list"], x["target"]) for x in p.get("relations") or []
            if x["list"] in ("Phgc", "Phgn") and x["extra"] != 255}
    out = [("Phgc", {"club": c, "hgty": 1}) for c, ys in sorted(club_years.items())
           if len(ys) >= 3 and ("Phgc", c) not in have]
    if len(nation_years) >= 3 and ("Phgn", nation_id) not in have:
        out.append(("Phgn", {"nati": nation_id, "hgty": 1}))
    return out


def fm17_rows(f17, current_club=None):
    """FM17 relations as list rows (fm17_save_reader.py): added to the FM21 rows (user, 2026-12-05). A disliked
    club that is the person's 2001 club is left out (user: Cassano dislikes Roma in FM17)."""
    out = []
    for x in f17.get("relations") or []:
        if x["list"] == "Pdsc" and current_club is not None and x["target"] == current_club:
            continue
        row = {REL_COLUMN[x["list"]]: x["target"], "leve": x["level"]}
        if x["list"] in ("Pfvc", "Pfvp") and x["reason"]:
            row["rrea"] = x["reason"]
        if x["list"] in ("Pfvp", "Pdsp"):
            row["perm"] = x["perm"]
        out.append((x["list"], row))
    return out


def own_club_disliked(p):
    """Disliked-club rows naming the person's 2001 club (user, 2026-12-05: removed for every person - FM21
    rows too, e.g. Vieri / Inter)."""
    club = (p.get("contract") or {}).get("Ttea")
    return [(prop, row) for prop, row in relation_rows(p) if prop == "Pdsc" and club and row["club"] == club]


def merge_rows(rows, extra):
    """Add `extra` rows to `rows`; a target listed in both takes the FM17 row (level, reason, permanent: the
    most recent game wins, user 2026-12-05 - Cassano / Inter 100 in FM21, 75 in FM17)."""
    index = {(prop, row[REL_COLUMN[prop]]): row for prop, row in rows if prop in REL_COLUMN}
    for prop, row in extra:
        key = (prop, row[REL_COLUMN[prop]])
        if key in index:
            index[key].clear()
            index[key].update(row)
        else:
            rows.append((prop, row))
            index[key] = row
    return rows


def to20(v):
    return max(1, min(20, round(v / 5)))


def build_staff(b, p):
    """Non-player data. Checked against the patch values of Italian staff (fm21_save_reader validation):
    reputations / CA / PA ~95%, raw 1-20 attributes ~95%, NDph exact; the CA-balanced attributes
    (NDde, NDja, NDjp, NDmm, NDmo, NDtk, NDth, NDfi, NDda) only ~50% exact (the game rescales them, often
    +-1) - the patch overlay restores the ones the mod sets. Coaching attacking/defending/mental/tactical
    (NDca/NDdf/NDmn/NDtc) and the tactical-style attributes are not located yet."""
    for prop in ("Nhmr", "Ncrr", "Nwrr", "Ncra", "Npta"):
        if p.get(prop) is not None:
            b.rec(prop, [f'<integer id="new_value" value="{round(p[prop])}"/>'])
    raw = p.get("staff_raw_1_20") or {}
    scale100 = any(v > 20 for v in raw.values())  # some records hold 1-100 values
    vals = {k: (to20(v) if scale100 else max(1, v)) for k, v in raw.items()}
    vals.update({k: to20(v) for k, v in (p.get("staff_ca_shifted_1_100") or {}).items()})
    vals.update({k: to20(v) for k, v in (p.get("staff_non_ca_1_100") or {}).items()})
    vals.update((p.get("fm17") or {}).get("staff") or {})     # FM17 replaces (user, 2026-12-05)
    for prop, v in vals.items():
        b.rec(prop, [f'<integer id="new_value" value="{v}"/>'])


# ── future coaches (user, 2026-12-05) ──────────────────────────────────────────────────────────────
# 2001 players who are non-players in FM17 with a club job (contract, fm17_save_reader.staff_job):
#   A coaching job, born up to 1971 → player + non-player (Ptyp 3) with FM17's staff attributes and CA/PA
#   B coaching job, born after 1971 → job preference only;  C other job → job preference of that job
# Job preference = 20 for the FM17 job (FM24 PP* codes: anexos-claude/fm24_preferencias_trabalho.xml); the
# other preferences are left as FM24 has them.
COACHING_JOBS = {16, 20, 2, 54, 26, 34, 48, 22}
JOB_PREFERENCE = {16: "PPmn", 20: "PPam", 2: "PPco", 54: "PPco", 48: "PPco", 26: "PPfc", 34: "PPgk", 22: "PPpc",
                  14: "PPsc", 44: "PPsc", 10: "PPdf", 64: "PPhy", 12: "PPph",
                  88: "PPtd", 86: "PPpd"}
# FM24 editor (user, 2026-12-05): PPtd = Director Técnico, PPda = Analista de Dados Chefe, PPpd = Gestor de
# Empréstimos. FM24 jobs without a preference: 58 Analista de Recrutamento, 62 Analista de Desempenho Profissional
FUTURE_COACH_CUT = 1971      # real birth year; the FM21 save dates are real + 19


def current_job(p):
    """Club job in the most recent FM that has one: FM24 save (fm24_save_reader.py), else FM17."""
    f24 = p.get("fm24") or {}
    if f24.get("job") in JOB_PREFERENCE:
        return f24
    j = (p.get("fm17") or {}).get("job")
    return j if j and (p.get("fm17") or {}).get("staff") else None


def future_coach(p):
    """(group, job preference property) for a 2001 person with a club job as a non-player in FM17 / FM24.
    Group A needs FM17's staff attributes; without them (job only in FM24: Pirlo) the person gets B / C."""
    f = p.get("fm17") or {}
    j = current_job(p)
    if not j or j["job"] not in JOB_PREFERENCE:
        return None, None
    if p.get("rtype") == 1:         # 2001 non-player: job preference of the FM17 job (user, 2026-12-05)
        return "S", JOB_PREFERENCE[j["job"]]
    if p.get("rtype") not in (2, 3):
        return None, None
    if j["job"] not in COACHING_JOBS:
        return "C", JOB_PREFERENCE[j["job"]]
    born = int(str(p.get("Pdob"))[:4]) - 19
    a = born <= FUTURE_COACH_CUT and f.get("staff")
    return ("A" if a else "B"), JOB_PREFERENCE[j["job"]]


def future_coach_records(b, p, already_staff_type=False):
    """Records of the future-coach rule for builder `b` (re-created and mod-created persons alike)."""
    group, pref = future_coach(p)
    if not group:
        return None
    f = p.get("fm17") or {}
    if group == "A":
        if not already_staff_type:
            b.integer("Ptyp", 3, 2)        # 2 player → 3 player / non-player (anexos-claude/jogador_nao_jogador.xml)
        for prop, v in (f.get("staff_ca") or {}).items():
            b.integer(prop, v, 0)
        for prop, v in f["staff"].items():
            b.integer(prop, v, 0)
    b.integer(pref, 20, 0)
    return group


def build_person(uid, p):
    """FM21-format records creating person `p` (one entry of <country>_save_persons.json) as `uid`."""
    b = Builder(uid)
    is_player = p.get("rtype") in (2, 3)  # 3 = player with a staff job too (Modica, Bonetti)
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
    f17 = p.get("fm17") or {}
    for prop, v in (f17.get("personality") or p.get("personality") or {}).items():   # FM17 replaces (user)
        b.integer(prop, v, 10)
    club = (p.get("contract") or {}).get("Ttea")
    rows = [(prop, row) for prop, row in relation_rows(p) if not (prop == "Pdsc" and club and row["club"] == club)]
    for prop, row in merge_rows(rows, fm17_rows(f17, club)):
        b.list_row(prop, row)
    for plan in f17.get("career_plans") or []:
        if not plan.get("unmapped"):
            b.career_plan(plan)
    for row in f17.get("achievements") or []:   # added to the mod's rows (FM17, seasons up to 2000/01)
        b.list_row("Pacl", row)
    for x in p.get("languages") or []:
        b.list_row("PElg", {"lang": x["lang"], "prof": x["proficiency"]})
    if not is_player:
        build_staff(b, p)
        future_coach_records(b, p)
        return b.out
    for prop in ("Phes", "Pwes", "PCAB", "PPAB", "PnrI"):  # PnrI = nationality info (83 = declared for nation)
        if p.get(prop) is not None and not (prop == "PnrI" and p[prop] == 0):
            b.integer(prop, p[prop])
    for prop in ("PCRP", "PHRP", "PWRP"):
        if p.get(prop) is not None:
            b.integer(prop, round(p[prop]))
    # FM17 (user, 2026-12-05): positions and feet replace the FM21 values, preferred moves are added,
    # preferred number (Ppsq) set
    src = f17 if f17.get("positions") else p
    positions = dict(src.get("positions") or {})
    if src.get("Pgoa") is not None:
        positions["Pgoa"] = src["Pgoa"]  # goalkeeper rating follows the same rule (user test 2026-11-30)
    for prop, v in positions.items():
        b.integer(prop, 0 if v == 1 else v)  # the save stores an empty rating (editor 0) as 1 (Totti, FM21 editor)
    for prop, v in (p.get("international") or {}).items():
        if v:
            # Piap/Pigl caps and goals, Puia/Puig U21; odvl is <unsigned> in the mod's records
            b.rec(prop, [f'<integer id="new_value" value="{v}"/>', '<unsigned id="odvl" value="0"/>'])
    for group in ("attributes_ca_shifted_1_100", "attributes_non_ca_1_100"):
        values = dict(p.get(group) or {})
        if group == "attributes_non_ca_1_100":
            values.update(f17.get("feet") or {})
        for prop, v in values.items():
            b.attribute(prop, to20(v))
    moves = [m for m in p.get("preferred_moves") or [] if not m.startswith("bit")]
    moves += [m for m in f17.get("preferred_moves") or [] if m not in moves]
    for prop in moves:
        b.boolean(prop)
    if f17.get("Ppsq"):
        b.integer("Ppsq", f17["Ppsq"], None)
    c = p.get("contract")
    if c and c.get("Ttea"):
        b.ref("Pcti", "Ttea", c["Ttea"])
        b.date("Pcex", c["Pcex"])
        b.date("Pcjd", c["Pcjd"])
        if c.get("Psnu"):
            b.integer("Psnu", c["Psnu"], None)
        # wage (Pcwg) not written: the save holds the wage the game generated at start when the database has
        # none (Totti: 0 in the FM21 editor, 42,170 in the save); the mod's own Pcwg records (75 in Italy) are
        # added by convert_to_fm24.py's patch overlay. Same stored value in both games: the euro amounts
        # differ only by each game's exchange rate (Batistuta 66,346 → €72,602 FM21 / €77,375 FM24).
    rows = (p.get("history") or {}).get("rows") or []
    for row in rows:  # save order; yror as stored (0 alone, 1, 2... for several rows in a year)
        b.history_row(row, row.get("order", 0))
    future_coach_records(b, p, already_staff_type=p.get("rtype") == 3)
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
    data = json.load(open(DB.src(f"{country}_save_persons.json"), encoding="utf-8"))
    f17_path = DB.src(f"{country}_fm17.json")   # fm17_save_reader.py
    if os.path.exists(f17_path):
        for uid, f17 in json.load(open(f17_path, encoding="utf-8")).items():
            if uid in data:
                data[uid]["fm17"] = f17
    path = DB.src(f"{country}_rebuilt_test.xml")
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
