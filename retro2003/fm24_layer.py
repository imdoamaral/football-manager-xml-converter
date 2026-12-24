"""
fm24_layer.py
The FM24 layer of the 2003/04 retro database: what the "port 5" adds on top of the FM23 editor file opened in
the FM24 editor (the base: its records load unchanged, 2026-12-06). One XML per country, loaded AFTER the base
file (last record wins).

Usage: python -m retro2003.fm24_layer <country> [--club <team id> | --uids <id or uid,...>] [--no-manual-edits]
                                        [--balance-players]  (FM_DB=2003)
    --no-manual-edits: the user's edits made in the FM24 editor are not applied (user 2026-12-22: original database
    values); rows of the csv that did not come from an editor XML (weights checked by hand) still are.
    --balance-players: with the OPTIONAL balancing of extras/player_balancing (rule of thirds, CA / PA of young
    players); without it the players keep the retro database's values
    --club: a small TEST file instead (e.g. 1100 Roma): the country file's records of the persons whose
    current club (last Pcti) is that team, their creation (ADDR) records, then their layer records - one XML
    to open over the default FM24 database (the layer alone fails there: the port's created persons do not
    exist without the port's records, user 2026-12-06), small enough to read the "Sucesso" column
    reads  output/2003/src/<country>.xml (split), <country>_fm19_compare.json (fm19_lost_fields.py),
           fm19_save_persons.json (fm19_save_reader.py), the FM19 XML
    writes output/2003/fm24/<country>_fm24_final.xml: the country file's port records (history in the FM24
           row form) + the layer, one XML to open over the default FM24 database; --layer-only: the layer alone

Contents (user, 2026-12-06):
  1. dates +1 year: FM23 starts in 2022, FM24 in 2023; every person date the port sets (last record of each
     date property, not 1900) is written again one year later - the record itself is copied, only the year
     changes, so the format is one FM24 already reads. History join / leaving dates are real dates: untouched.
  2. fields the port lost, from the FM19 database (MadScientistFM), only where the FM23 port has no value
     (docs/case-studies/2003-04/merge_rules.md; report fm19_lost_fields.py): career history up to 2002/03, weight, contract
     end, squad / preferred number, caps (senior, U21), hidden attributes (consistency, dirtiness, important
     matches, injury proneness, versatility), wage; personality only for persons the port created (no FM24
     person behind them).
     - value set in the FM19 XML → the MadScientist's record copied (uid → the FM23 person, dates + 5 years:
       FM19 starts in 2018); FM24 reads FM19-version records (the FM19 file opens in the FM24 editor)
     - value only in the FM19 save → a record of the same property from the FM23 file used as the template
     - history: rows of the FM19 save (person_builder rows, converted with the FM24 rules verified in the
       2001/02 imports); FM23-base persons get a clear first (their FM24 base history runs to 2023); persons
       without an FM19 block: the FM23 day-one save's block (fm23_history.py → <country>_fm23_history.json)
  3. achievements up to the season before the retro season from the FM19 save (see main: FM23-base persons
     whose achievements the port edits are cleared and rebuilt; port-created persons get rows added)
  4. divisions: Cdvi records to the 2003/04 rosters of reference/2003/rosters/<country>.json (division_records)
  5. records of base persons absent from the FM23 base that the port re-created are dropped (fm23_history.py →
     <country>_orphans.json; they revived FM24's base person next to the re-creation: duplicates)
  7. identity of the FM24-base persons (names, nationality, birth city) the merge would lose (fm24_identity.py)
  6. club league history: FM24's rows of seasons >= 2003/04 deleted (fm24_club_history.py → <country>_fm24_club_history.json)
Not yet: deletes of FM24-only persons (competition history: comp_history_records).
"""

import collections
import json
import os
import random
from xml.sax.saxutils import quoteattr
import re
import unicodedata
import sys

from fmretro import db_profile as DB
from fmretro import fm21_club_history as H
from fmretro.person_builder import Builder
from retro2003 import attributes

MULT = 2 ** 32 + 1
FM24_VERSION = "3569"
RECOVER = {"Pwes", "Pcex", "Psnu", "Ppsq", "Piap", "Pigl", "Puia", "Puig",
           "PDcy", "PDdt", "PDim", "PDij", "PDvt", "Pcwg"}
PERSONALITY = {"Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"}
FM19_TO_FM24_YEARS = 5
FM23_TO_FM24_YEARS = DB.DATE_SHIFT_YEARS
REF_FIELDS = ("Ttea", "Nnat", "competition", "city", "Cclu", "Pers")

# header / footer of files saved by the user's FM24 editor (as the 2001/02 converter)
HEADER = "<record>\n\t<list id=\"verf\"/>\n\t<list id=\"db_changes\">\n"
FOOTER = ("\t</list>\n\t<integer id=\"EDvb\" value=\"1\"/>\n\t<string id=\"EDfb\" value=\"\"/>\n"
          f"\t<integer id=\"version\" value=\"{FM24_VERSION}\"/>\n\t<integer id=\"rule_group_version\" value=\"1536\"/>\n"
          "\t<boolean id=\"beta\" value=\"false\"/>\n\t<string id=\"orvs\" value=\"2430\"/>\n"
          "\t<string id=\"svvs\" value=\"2430\"/>\n\t<list id=\"files\"/>\n\t<string id=\"description\" value=\"\"/>\n"
          "\t<string id=\"author\" value=\"\"/>\n</record>\n")


def fourcc(n):
    return int(n).to_bytes(4, "big").decode("latin1")


def prop_id(name):
    return str(int.from_bytes(name.encode("latin1"), "big"))


def new_random(rec):
    return re.sub(r'(db_random_id" value=")\d+', lambda m: m.group(1) + str(random.randint(1, 999_999_999)), rec)


def set_uid(rec, uid):
    return re.sub(r'(\t\t\t<large id="db_unique_id" value=")\d+', lambda m: m.group(1) + str(uid), rec, count=1)


def shift_new_value_date(rec, years):
    """+years on the new value's date (top-level <date id="new_value">); odvl and 1900 untouched."""
    def f(m):
        y = int(m.group(2))
        return m.group(0) if y == 1900 else f"{m.group(1)}{y + years}{m.group(3)}"
    return re.sub(r'(<date id="new_value" day="\d+" month="\d+" year=")(\d+)(")', f, rec)


def from_template(tpl, uid, value):
    """A record of the same property (FM23 file) with another person's uid and value; odvl neutralised."""
    rec = set_uid(new_random(tpl), uid)
    if isinstance(value, list):                                   # date ["date", y, m, d]
        _, y, mo, d = value
        rec = re.sub(r'<date id="new_value"[^>]*/>', f'<date id="new_value" day="{d}" month="{mo}" year="{y}" time="0"/>', rec)
    else:
        rec = re.sub(r'(<(?:integer|string|unsigned) id="new_value" value=")[^"]*', lambda m: m.group(1) + str(value), rec)
    rec = re.sub(r'(<(?:integer|unsigned) id="odvl" value=")[^"]*', r"\g<1>0", rec)
    rec = re.sub(r'<date id="odvl"[^>]*/>', '<date id="odvl" day="1" month="1" year="1900" time="0"/>', rec)
    return rec


def to_fm24(rec):
    """Person record (person_builder output, or a port layer's record) → FM24 form: version, entity refs
    (<large> + DBID in the new value, <large> alone inside olvl / odvl), history olvl in the FM24 row form."""
    out, inside_old = [], 0
    hist = 'id="onln"' in rec
    for line in rec.split("\n"):
        s = line.strip()
        if s in ('<record id="olvl">', '<record id="odvl">'):
            inside_old = 1
        elif inside_old and s.startswith("<record"):
            inside_old += 1
        elif inside_old and s == "</record>":
            inside_old -= 1
            if inside_old == 0 and hist and not any('id="join"' in x for x in out[-16:]):
                ind = re.match(r"(\t*)", line).group(1) + "\t"
                out.append(f'{ind}<date id="join" day="1" month="1" year="1900" time="0"/>')
                out.append(f'{ind}<date id="leaving" day="1" month="1" year="1900" time="0"/>')
        if inside_old and s.startswith('<unsigned id="id"'):
            continue                     # FM23-editor column ids inside the old value: not in the FM24 form
        if inside_old and s.startswith('<string id="hsfl"'):
            line = re.match(r"(\t*)", line).group(1) + '<integer id="hsfl" value="0"/>'
        m = re.match(r'(\t*)<integer id="(' + "|".join(REF_FIELDS) + r')" value="(\d+)"/>$', line)
        if m:
            ind, field, v = m.group(1), m.group(2), int(m.group(3))
            out.append(f'{ind}<large id="{field}" value="{v * MULT}"/>')
            if not inside_old:
                out.append(f'{ind}<integer id="DBID" value="{v}"/>')
            continue
        out.append(line)
        if inside_old and s.startswith('<boolean id="onln"') and 'id="trib"' not in rec:
            out.append(re.match(r"(\t*)", line).group(1) + '<boolean id="trib" value="false"/>')
    return re.sub(r'(<integer id="version" value=")\d+', r"\g<1>" + FM24_VERSION, "\n".join(out))


PLHS_ID, CLHS_ID, PACL_ID = "1349281907", "1131178099", "1348559724"


def port_history_to_fm24(rec):
    """A port history record (Plhs, FM19-FM23 layers) → the FM24 row form. The FM24 row has columns the old
    layers lack (FM19: no trib / join / leaving; FM20-FM23: no trib, hsfl a string), so an old olvl names no
    row and the set fails (Emerson 2002042204, Roma test 2026-12-06: every "Entrada editada" Não, rows left at
    1900). Rebuilt in the form verified in the 2001/02 imports (to_fm24)."""
    m = re.search(r'<unsigned id="property" value="(\d+)"/>', rec)
    if not m or m.group(1) not in (PLHS_ID, CLHS_ID, PACL_ID):
        return rec
    if m.group(1) != PLHS_ID:
        # FM24 club league history / achievements: year <integer> (FM19-FM23 <unsigned>, rule of the
        # 2001/02 imports); achievement place <integer> (FM24 editor samples; FM19 wrote a string)
        rec = re.sub(r'<unsigned id="year" value="', '<integer id="year" value="', rec)
        rec = re.sub(r'<string id="plac" value="(\d+)"/>', r'<integer id="plac" value="\1"/>', rec)
    return to_fm24(rec)


PNRS_ID, NATI_COL, NTIN_COL = "1347310195", "1851880553", "1853122926"
PNRS_BLANK_RE = re.compile(r'<integer id="info" value="0"/>(\s*)<null id="nation"/>')


def port_pnrs_to_fm24(rec, stats):
    """Second nations (PNRs) of the FM21 / FM22 port layers → FM24 (rule of the 2001/02 converter,
    the 2001/02 converter): the column "info" is "ntin" in FM24 and a blank FM24 row starts at ntin 80 ("Elegível
    para país"; FM21 blank = 0). A set on a blank row is preceded by a set ntin 80 → 0, so the port's set then
    names the row. Without it the add worked and the set failed: Lassissi (3776994877757627585, FM21 port)
    kept an empty second-nation row instead of France - no EU passport (Roma test 2026-12-07)."""
    if 'id="info"' not in rec:
        return rec
    extra = ""
    if 'lsop" value="1"' in rec and PNRS_BLANK_RE.search(rec):
        head, tail = rec.split('\t\t\t\t<integer id="lsop"', 1)
        head = head[:head.index('<record id="new_value">') + len('<record id="new_value">')]
        ntin = (head + f'\n\t\t\t\t<unsigned id="id" value="{NTIN_COL}"/>\n\t\t\t\t<integer id="value" value="0"/>\n'
                '\t\t\t\t<integer id="lsop"' + tail)
        ntin = PNRS_BLANK_RE.sub(r'<integer id="ntin" value="80"/>\1<null id="nation"/>', ntin, count=1)
        extra = new_random(ntin) + '\n'
        stats["port second nations: ntin 80 → 0 set added"] += 1
    stats["port second nations: info → ntin"] += 1
    return extra + rec.replace('<integer id="info"', '<integer id="ntin"')


RID_RE = re.compile(r'db_random_id" value="(\d+)"')
UID_RE = re.compile(r'<large id="db_unique_id" value="(\d+)"')
PROP_RE = re.compile(r'<unsigned id="property" value="(\d+)"')
OLVL_END = "\n\t\t\t\t</record>"


def olvl_block(rec):
    i = rec.index('<record id="olvl">')
    return rec[i:rec.index(OLVL_END, i) + len(OLVL_END)]


DELE_ID, ADDR_ID, PBNL_ID, COPY_ID = "1145392197", "1094992978", "1348628076", "1129271385"


# base persons the port deletes after duplicating them (property 'COPY' → a created uid): the copy is the player in the
# port's game, but its data are the base person's records, which the delete would drop. Kept alive under the base id
# instead (Spain 2026-12-22). Casillas 6700151 has a COPY too, but the port creates him again with full data
COPIED_PERSONS = {1123}             # Luis Enrique (Barcelona) → copy 3104255797705221695


def port_file(path):
    """Records of the country file (split), without the deletes of COPIED_PERSONS and without the port's 'duplicate
    person' operations (COPY): the FM24 editor runs them on import and makes a second person under a new id, from FM24's
    data (Luis Enrique 2002043015, user 2026-12-23). The persons they were for have their own records in the file."""
    for r in H.records(path):
        if f'value="{COPY_ID}"' in r[:400]:
            continue
        if DELE_ID in r[:400] and any(f'value="{p * MULT}"' in r[:300] for p in COPIED_PERSONS):
            continue
        yield r


def port_record(rec, olvl19, layer_cleared, stats, ach_cleared=frozenset(), deleted=frozenset()):
    """A port record for the single file (None = dropped).
    - list rows the port deletes / edits by their dates (achievements, contracts, loans...): the porter shifted
      every date in the XML text, olvl included, so the old value names no FM24 row (Walter Samuel's Inter
      titles: 22/05/2010 in the MadScientist's file, 2012 in the FM23 file; FM24 stores the real date -
      "Entrada apagada" Não, 2026-12-06). The record keeps its db_random_id through the ports: the FM19
      original's olvl is put back.
    - history records of persons whose history the layer clears and rebuilds: dropped (their deletes failed
      on FM24 rows that differ - Samuel - and the clear wipes those rows anyway); same for the achievements
      of persons whose achievements the layer clears and rebuilds (ach_cleared).
    - every other change of a person the file deletes (rule of the 2001/02 converter, where the deletes
      worked): Italy 204 deleted persons carried 12,750 changes of earlier port layers and their deletes
      failed ("Criado" Não - Marco Turati 830819, 2026-12-07); a person the port created and deletes loses
      the creation and the delete too."""
    rec = rec.rstrip("\n")
    uids = [int(x) for x in UID_RE.findall(rec)]
    if uids and uids[-1] in deleted and ('<integer id="database_table_type" value="1"/>' in rec[:120]
                                         or f'value="{ADDR_ID}"' in rec):
        if f'<unsigned id="property" value="{DELE_ID}"/>' not in rec or uids[-1] % MULT:
            stats["port changes of deleted persons dropped"] += 1
            return None
    m = RID_RE.search(rec)
    if m and m.group(1) in olvl19:
        rec = rec.replace(olvl_block(rec), olvl19[m.group(1)], 1)
        stats["port olvl dates restored from FM19"] += 1
    mp = PROP_RE.search(rec)
    if mp and mp.group(1) == PLHS_ID and int(UID_RE.search(rec).group(1)) in layer_cleared:
        stats["port history records dropped (layer clears)"] += 1
        return None
    if mp and mp.group(1) == PACL_ID and int(UID_RE.search(rec).group(1)) in ach_cleared:
        stats["port achievement records dropped (layer clears)"] += 1
        return None
    if mp and mp.group(1) == PBNL_ID and 'lsop" value="3"' in rec:
        # suspensions cleared by the FM19 / FM20 layers: "Lista limpa" Não in FM24 (Comotto 829632, Narciso
        # 3800030, Burzigotti 1408522 - 2026-12-07), most likely because the list is empty (no 2023 bans for
        # persons of the 2003 database): dropped
        stats["port suspension clears dropped"] += 1
        return None
    if mp and mp.group(1) == PWES_ID and '<integer id="new_value" value="0"/>' in rec:
        # weight 0 written by the port (236 Italy records, odvl 55 / 120 / 0): the editor shows no weight
        # (Kallon, Martins, Biabiany - user 2026-12-20); dropped, FM24's value stays
        stats["port weight 0 dropped"] += 1
        return None
    if mp and mp.group(1) == PNRS_ID:
        return port_pnrs_to_fm24(rec, stats)
    return port_history_to_fm24(rec)


def dele_record(uid):
    """Person delete in the FM24 editor's form (anexos-claude/fm24_apagar_pessoa.xml)."""
    return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="1"/>',
                      f'\t\t\t<large id="db_unique_id" value="{uid}"/>', f'\t\t\t<unsigned id="property" value="{DELE_ID}"/>',
                      '\t\t\t<boolean id="new_value" value="true"/>', f'\t\t\t<integer id="version" value="{FM24_VERSION}"/>',
                      f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                      '\t\t\t<boolean id="is_client_field" value="true"/>', "\t\t</record>"])


PTYP_ID = "1349810544"
PLAYER_PROPS = {"PCAB", "PPAB"}       # + every PD* attribute


# fields FM24 refuses on a NON-player (Davide Cei, editor 2002044091, Italy import 2026-12-07: 56 "Não", all of
# them these; names, personality, height, club, job, N* staff fields, PP* job preferences, caps were accepted)
NONPLAYER_REFUSED = {"PCAB", "PPAB", "PCRP", "PHRP", "PWRP", "Pamr", "Pmrs", "Paml", "Pmls", "Pace", "Pamc",
                     "Pdfn"}          # Pdfn "Criado": Nao on non-players Comotto (2026-12-07), Costanzi 703901 (12-08)
PNPH_ID = "1349415016"
PWES_ID = str(int.from_bytes(b"Pwes", "big"))   # weight
PCTI_ID = "1348695145"
PTAJ_ID = prop_id("Ptaj")
CLEAR_INSTEAD = {PNPH_ID, prop_id("Phgc"), prop_id("Phgn")}
HIST_COLS = {"year": "year", "yror": "yror", "column_id": "clid", "onln": "onln", "trib": "trib", "ytht": "ytht",
             "apps": "apps", "gols": "gols", "cash": "cash", "divi": "divi", "hsfl": "hsfl", "join": "join",
             "leaving": "leav"}
VALUE_RE = re.compile(r'<(integer|unsigned|boolean) id="value" value="([^"]+)"/>|<date id="value" day="(\d+)" '
                      r'month="(\d+)" year="(\d+)"|<large id="(?:Ttea|competition)" value="(\d+)"')


def history_state(olvl):
    """A Plhs olvl (FM24 form) → {column: value}."""
    row = {}
    for name, key in HIST_COLS.items():
        m = re.search(r'<(integer|unsigned|boolean) id="' + name + r'" value="([^"]+)"/>', olvl)
        if m:
            row[key] = m.group(2)
            continue
        m = re.search(r'<date id="' + name + r'" day="(\d+)" month="(\d+)" year="(\d+)"', olvl)
        if m:
            row[key] = (int(m.group(3)), int(m.group(2)), int(m.group(1)))
            continue
        m = re.search(r'<record id="' + name + r'">\s*<large id="\w+" value="(\d+)"', olvl)
        row[key] = m.group(1) if m else None
    return row


def replay_history(recs):
    """Plhs records of a created person (empty list in FM24) → the final rows; operations that name no
    row are skipped (as the editor does); None if a value is not understood."""
    rows = []
    for r in recs:
        op = int(re.search(r'lsop" value="(\d)"', r).group(1))
        if op == 0:
            rows.append(None)                    # blank row: its form is read from the next set's olvl
            continue
        if op == 3:
            rows = []
            continue
        olvl = history_state(olvl_block(r))
        idx = next((i for i, x in enumerate(rows) if x == olvl), None)
        if idx is None:
            idx = next((i for i, x in enumerate(rows) if x is None), None)
            if idx is None:
                # the operation names no row: the editor skips it too (Marchegiani 784962509993573680: the port
                # sets more rows than its duplicates made - 4 "Entrada editada" Não, Italy import 2026-12-08)
                continue
            rows[idx] = olvl
        if op == 2:
            rows.pop(idx)
        elif op == 4:
            rows.append(dict(rows[idx]))
        elif op == 1:
            col = fourcc(re.search(r'<record id="new_value">\s*<unsigned id="id" value="(\d+)"', r).group(1))
            m = VALUE_RE.search(r.split('<record id="new_value">', 1)[1].split('<record id="olvl">', 1)[0])
            if not m and '<null id="value"/>' in r:
                rows[idx] = dict(rows[idx], **{col: None})
                continue
            if not m:
                return None
            v = m.group(2) if m.group(2) else ((int(m.group(5)), int(m.group(4)), int(m.group(3))) if m.group(3)
                                              else m.group(6))
            rows[idx] = dict(rows[idx], **{col: v})
    return [x for x in rows if x is not None]


def history_records(uid, rows, stats):
    """Final Plhs rows → records written the way the FM19 rows are (person_builder), or None if a row has a
    column that writer does not set."""
    b = Builder(uid)
    for x in rows:
        clid, divi = x["clid"], x["divi"]
        if (clid is None or int(clid) % MULT or (divi and int(divi) % MULT) or x["trib"] != "false"
                or x["hsfl"] != "0" or x["join"][0] != 1900 or x["leav"][0] != 1900 or x["cash"] is not None):
            return None
        b.history_row({"year": int(x["year"]), "Ttea": int(clid) // MULT,
                       "competition": int(divi) // MULT if divi else -1, "apps": int(x["apps"]),
                       "goals": int(x["gols"]), "flag": (x["onln"] == "true") | (x["ytht"] == "true") << 1,
                       "cash": -1}, int(x["yror"]))
    return [to_fm24(r) for r in b.out]


def _row_fields(text):
    """The cells of a list row (an olvl, or the value of a set) as {field: plain value}."""
    d = {}
    for m in re.finditer(r'<record id="(\w+)">(.*?)</record>|<(\w+) id="(\w+)"([^>]*?)/>', text, re.S):
        if m.group(1):
            v = re.findall(r'<(\w+) id="(?!id"|DBID")\w+" value="(-?\d+)"', m.group(2))
            v = int(v[0][1]) if v else None
            d[m.group(1)] = v // MULT if v and v % MULT == 0 else v
        elif m.group(4) != "id":
            a = m.group(5).strip()
            d[m.group(4)] = None if m.group(3) == "null" else a
    return d


def _set_cell(rec):
    """(column fourcc, new value) of a list set (lsop 1), the value in _row_fields' form."""
    head = rec.split('<record id="olvl">')[0]
    col = fourcc(re.search(r'<record id="new_value">\s*<unsigned id="id" value="(\d+)"', head).group(1))
    body = head.split('<record id="new_value">', 1)[1]
    m = re.search(r'<record id="value">.*?</record>|<\w+ id="value"[^>]*/>', body, re.S)
    return col, _row_fields(m.group(0)).get("value") if m else None


def _list_effect(rows, rec, column=None):
    """Applies one list record to rows (the rows the file itself added); False when it names no such row."""
    lsop = re.search(r'id="lsop" value="(\d)"', rec).group(1)
    if lsop == "0":
        rows.append(None)                               # blank row: its form is the first set's / delete's olvl
        return True
    if '<record id="olvl">' not in rec:
        return False
    old = _row_fields(rec.split('<record id="olvl">', 1)[1].rsplit("</record>", 3)[0])
    i = next((k for k, x in enumerate(rows) if x == old), None)
    if i is None and old.get("year") in (None, 'value="1900"'):       # a history row still without its season
        i = next((k for k, x in enumerate(rows) if x is None), None)
    if i is None:
        return False
    if lsop == "2":
        rows.pop(i)
        return True
    if lsop == "4":                                     # duplicate row
        rows.append(rows[i])
        return True
    col, val = _set_cell(rec)
    field = (column or {}).get(col) or next((f for f in old if f[:4] == col), col)
    rows[i] = {**old, field: val}
    return True


def clears_before_adds(records, stats):
    """A CLEAR_INSTEAD list the port both adds rows to and deletes rows of: the clear that replaces the deletes
    came after the adds and wiped them (Alex Lopes 4225110659868294850: his home-grown club, user's Brazil import
    2026-12-22). Now the clear goes before the person's first record of the list (persons under an FM24 id only: a
    created person's list is empty), a delete of a row the file added stays, one of a base row is dropped. Sets of
    base rows in a list that gets a clear are dropped too (Levir Culpi 302361, Pnph)."""
    lists = collections.defaultdict(list)
    for n, r in enumerate(records):
        if '<integer id="database_table_type" value="1"/>' not in r[:120] or 'id="lsop"' not in r:
            continue
        mp, mu = PROP_RE.search(r), UID_RE.search(r)
        if mp and mu and mp.group(1) in CLEAR_INSTEAD:
            lists[int(mu.group(1)), mp.group(1)].append(n)
    drop, before = set(), {}
    keep = set()
    for (u, prop), idx in lists.items():
        ops = [re.search(r'id="lsop" value="(\d)"', records[n]).group(1) for n in idx]
        if "2" not in ops or not ({"0", "1"} & set(ops)) or "3" in ops or "4" in ops:
            continue
        rows = []
        for n, op in zip(idx, ops):
            if _list_effect(rows, records[n]):
                if op == "2":
                    keep.add(n)
            else:
                drop.add(n)
                stats[f"{fourcc(prop)}: edit / delete of a base row dropped (the list is cleared)"] += 1
        if u % MULT == 0:
            before[idx[0]] = clear_record(u, prop)
            stats[f"{fourcc(prop)}: clear written before the port's own rows"] += 1
    out, kept = [], set()
    for n, r in enumerate(records):
        if n in before:
            out.append(before[n])
        if n not in drop:
            if n in keep:
                kept.add(id(r))
            out.append(r)
    return out, kept


def repeated_history_sets(out, stats):
    """Player history of the created persons: the same set written again for a row that no longer has the old value
    fails (Allan Delon, Tiba: three club sets for one row - user's Brazil import 2026-12-22): dropped. Only for
    persons whose other records all find their row, so a list the simulation does not follow is left alone."""
    plhs = prop_id("Plhs")
    rows, seen = collections.defaultdict(list), collections.defaultdict(set)
    drop, unsure = collections.defaultdict(set), set()
    for n, r in enumerate(out):
        m = re.search(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                      r'<unsigned id="property" value="(\d+)"', r[:400])
        if not m or m.group(2) != plhs or int(m.group(1)) % MULT == 0 or 'id="lsop"' not in r:
            continue
        u = m.group(1)
        k = re.sub(r'id="db_random_id" value="\d+"', "", r)
        if 'id="lsop" value="3"' in r:
            rows[u], seen[u] = [], set()
            continue
        if not _list_effect(rows[u], r, {"clid": "column_id"}):
            if 'id="lsop" value="1"' in r and k in seen[u]:
                drop[u].add(n)
            else:
                unsure.add(u)
        seen[u].add(k)
    gone = {n for u, ns in drop.items() if u not in unsure for n in ns}
    stats["created persons' history: repeated set without a row dropped"] += len(gone)
    return [r for n, r in enumerate(out) if n not in gone]


KIT_LISTS = {str(int.from_bytes(x, "big")) for x in (b"Tko1", b"Tko2")}      # club home / away kit
KIT_COLOURS = ("ksfg", "ksbg", "ksou", "nmcl", "nmoc")
KIT_PARTS = ["1", "2", "3", "4", "5"]


def rebuild_kits(country, out, stats):
    """Club kits (Tko1 home, Tko2 away): the port edits single cells of FM23's kit rows, FM24's rows differ and
    every edit fails (user's Brazil import 2026-12-22: ~740 failures). Each edit's olvl holds the whole row, so the
    chain of edits gives the final rows: a kit whose five parts are all known, once each, is written whole (clear +
    row list, the form Spain's import accepted); the edits of the others are dropped, FM24's kit stays (user
    2026-12-22). Kits the port clears or adds rows to are left as they are."""
    lists = collections.defaultdict(list)
    for n, r in enumerate(out):
        mp = PROP_RE.search(r[:400])
        if mp and mp.group(1) in KIT_LISTS and '<integer id="database_table_type" value="3"/>' in r[:120]:
            lists[int(UID_RE.search(r).group(1)), mp.group(1)].append(n)
    drop, put = set(), {}
    for (u, prop), idx in lists.items():
        if any('id="lsop" value="1"' not in out[n] for n in idx):
            continue
        rows = []
        for n in idx:
            head, old = out[n].split('<record id="olvl">', 1)
            row = {}
            for t, f, a in re.findall(r'<(\w+) id="(\w+)"([^>]*?)/>', old.split("</record>")[0]):
                if f != "id":
                    row[f] = tuple(int(x) for x in re.findall(r'(?:red|green|blue)="(\d+)"', a)) if t == "colour" \
                        else None if t == "null" else re.search(r'value="(-?\d+)"', a).group(1)
            col = fourcc(re.search(r'<record id="new_value">\s*<unsigned id="id" value="(\d+)"', head).group(1))
            assert col in row, col
            v = re.search(r'<integer id="value" value="(-?\d+)"', head).group(1)
            if col in KIT_COLOURS:                       # a colour set is a signed ARGB integer
                v = tuple(int(v) >> k & 255 for k in (16, 8, 0))
            if row in rows:
                rows[rows.index(row)] = {**row, col: v}
            else:
                rows.append({**row, col: v})
        drop.update(idx)
        name = fourcc(prop)
        if sorted(x["kit_part"] for x in rows) != KIT_PARTS:
            stats[f"kits {name}: parts missing or repeated, FM24's kit kept"] += 1
            stats["kits: edits dropped"] += len(idx)
            continue
        cells = []
        for x in sorted(rows, key=lambda x: x["kit_part"]):
            cells.append("\t\t\t\t<record>")
            for f, v in x.items():
                cells.append(f'\t\t\t\t\t<null id="{f}"/>' if v is None else
                             f'\t\t\t\t\t<colour id="{f}" red="{v[0]}" green="{v[1]}" blue="{v[2]}" alpha="255"/>'
                             if isinstance(v, tuple) else f'\t\t\t\t\t<integer id="{f}" value="{v}"/>')
            cells.append("\t\t\t\t</record>")

        def rec(value):
            return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                              f'\t\t\t<large id="db_unique_id" value="{u}"/>',
                              f'\t\t\t<unsigned id="property" value="{prop}"/>', *value,
                              f'\t\t\t<integer id="version" value="{FM24_VERSION}"/>',
                              f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                              '\t\t\t<boolean id="is_client_field" value="true"/>', "\t\t</record>"])
        put[idx[0]] = [rec(['\t\t\t<record id="new_value">', '\t\t\t\t<unsigned id="id" value="1853322860"/>',
                            '\t\t\t\t<integer id="lsop" value="3"/>', "\t\t\t</record>"]),
                       rec(['\t\t\t<list id="new_value">', *cells, "\t\t\t</list>"])]
        stats[f"kits {name}: written whole"] += 1
    res = []
    for n, r in enumerate(out):
        res.extend(put.get(n, ()))
        if n not in drop:
            res.append(r)
    return res


# career-plan (Pcpl) row deletes FM24 has no row for (user's Brazil import 2026-12-22): Rogerio Ceni
CAREER_PLAN_DELETES_DROPPED = {3300977}


def career_plan_deletes(out, stats):
    pcpl, res = prop_id("Pcpl"), []
    for r in out:
        if f'<unsigned id="property" value="{pcpl}"/>' in r[:400] and 'id="lsop" value="2"' in r and \
                int(UID_RE.search(r).group(1)) in {k * MULT for k in CAREER_PLAN_DELETES_DROPPED}:
            stats["career-plan row deletes dropped"] += 1
            continue
        res.append(r)
    return res


def fix_person_lists(records, stats):
    """Changes FM24 refuses, found in the full Italy import (2026-12-07, 80 persons with failed changes):
    - player fields of persons whose last person type is 1 (non-player): dropped (NONPLAYER_REFUSED, PD*,
      PM*). The FM21 port creates a slot as a player, turns it into a coach and leaves the player data (Cei).
    - non-player history row deletes (Pnph lsop 2, FM21 port, 33 persons): "Entrada apagada" Não, FM24's rows
      differ (Pellegrino 705882, Sannino 3803733: 16 of 16). The port clears this list for 1,358 other persons
      and never adds a row: the deletes of a person become one clear (unless one precedes them).
    - player history of created persons with row duplicates (Plhs lsop 4): the sets after the duplicates
      failed (Caccavale, editor 2002042625: 11 "Entrada editada" Não). The list starts empty, so the
      operations are replayed here and the final rows written the way the FM19 rows are, with no duplicates."""
    records, own_deletes = clears_before_adds(records, stats)
    info, final_type, plhs, dup = [], {}, collections.defaultdict(list), set()
    first, scalar = {}, collections.defaultdict(list)
    for n, r in enumerate(records):
        uids = UID_RE.findall(r)
        mp = PROP_RE.search(r)
        if not uids or not mp or '<integer id="database_table_type" value="1"/>' not in r[:120]:
            info.append(None)
            continue
        u, prop = int(uids[-1]), mp.group(1)
        info.append((u, prop))
        if prop == PTYP_ID:
            m = re.search(r'<integer id="new_value" value="(\d+)"', r)
            final_type[u] = m.group(1) if m else None
        elif prop == PLHS_ID and u % MULT:
            plhs[u].append(n)
            if 'lsop" value="4"' in r:
                dup.add(u)
        if prop != DELE_ID:
            first.setdefault(u, n)
        if prop not in (PTYP_ID, DELE_ID) and 'id="lsop"' not in r:
            scalar[(u, prop)].append(n)
    # scalars: the last record of each property wins anyway, the earlier ones only fail where FM24 refuses the
    # value at that point (salary / contract end before the person has a club - Zahalka 3802675, Milanese
    # 10277) and a boolean switched on and back off is no change at all (Godeas 705375, provisional contract:
    # both Nao) - Italy import 2026-12-08
    drop, club_first = set(), {}
    for (u, prop), ns in scalar.items():
        drop.update(ns[:-1])
        if len(ns) > 1:
            m_new = re.search(r'<boolean id="new_value" value="(\w+)"', records[ns[-1]])
            m_old = re.search(r'<boolean id="odvl" value="(\w+)"', records[ns[0]])
            if m_new and m_old and m_new.group(1) == m_old.group(1):
                drop.add(ns[-1])
                stats["switched-back booleans dropped"] += 1
        if prop == PCTI_ID and '<null id="new_value"/>' not in records[ns[-1]] and ns[-1] not in drop:
            club_first[first[u]] = ns[-1]
    stats["repeated scalar values dropped (last kept)"] = sum(len(ns) - 1 for ns in scalar.values())
    nonplayer = {u for u, t in final_type.items() if t == "1"}
    replaced = {}
    for u in sorted(dup):
        rows = replay_history([records[n] for n in plhs[u]])
        new = history_records(u, rows, stats) if rows is not None else None
        if new is None:
            stats["created persons' history with duplicates: kept (not replayed)"] += 1
            continue
        replaced[u] = new
        stats["created persons' history with duplicates: replayed"] += 1
        stats["created persons' history with duplicates: rows"] += len(rows)
    out, cleared = [], set()
    for n, r in enumerate(records):
        i = info[n]
        if i is None:
            out.append(r)
            continue
        u, prop = i
        name = fourcc(prop)
        if n in club_first:
            # the club before the contract, job and dates of the person (Costanzi 703901: job, contract end
            # and signing date set before his club - Nao)
            out.append(records[club_first[n]])
            stats["club written first"] += 1
        if n in drop or n in club_first.values():
            continue
        if prop == PTAJ_ID and '<large id="Ttea" value="-1"/>' in r:
            # FM19 layer, team -1: the FM24 editor shows it as Clube ">" - the club is removed and the job /
            # contract changes after it fail (Baggi 3800847, Toma 7990062, Frara 3804605 - 2026-12-08)
            stats["Ptaj team -1 dropped"] += 1
            continue
        if u in nonplayer and (name in NONPLAYER_REFUSED or name.startswith("PD") or name.startswith("PM")):
            stats["player fields of non-players dropped"] += 1
            continue
        if prop in CLEAR_INSTEAD:
            # row deletes FM24 refuses (its rows differ): one clear per person and list - Ranocchia 7988517:
            # trained-in-club rows, 2 "Entrada apagada" Nao
            if 'lsop" value="3"' in r:
                cleared.add((u, prop))
            elif 'lsop" value="2"' in r and id(r) not in own_deletes:
                stats[f"{name} row deletes dropped"] += 1
                if (u, prop) not in cleared:
                    cleared.add((u, prop))
                    out.append(clear_record(u, prop))
                    stats[f"{name} row deletes → clear"] += 1
                continue
        if u in replaced and prop == PLHS_ID:
            if n == plhs[u][0]:
                out.extend(replaced[u])
            continue
        out.append(r)
    return out


def ptyp_first(records, ptyp_template, stats):
    """Person type before every other change of the person (Comotto 829632 / Burzigotti 1408522, uids test
    2026-12-07: NON-players in the FM24 base, so every player field of the file failed - Burzigotti's Ptyp 2 was
    his last change, Comotto had none). Per person the last Ptyp record moves right before his first record
    (after his creation record, ADDR, for created persons); FM23-base persons with player data and no Ptyp get
    a Ptyp 2 (a no-op where FM24 already has a player). Records = port records, in file order."""
    info = []
    first, last_ptyp, player, nonplayer, has_addr = {}, {}, set(), set(), set()
    for n, r in enumerate(records):
        uids = UID_RE.findall(r)
        if not uids:
            info.append(None)
            continue
        u = int(uids[-1])
        mp = PROP_RE.search(r)
        prop = mp.group(1) if mp else None
        is_addr = prop == ADDR_ID
        if not is_addr and '<integer id="database_table_type" value="1"/>' not in r[:120]:
            info.append(None)
            continue
        info.append((u, prop))
        first.setdefault(u, n)
        if is_addr:
            has_addr.add(u)
        elif prop == PTYP_ID:
            last_ptyp[u] = r
        elif prop:
            name = fourcc(prop)
            if name in PLAYER_PROPS or name.startswith("PD"):
                player.add(u)
            elif name.startswith("ND") or name in NONPLAYER_PROPS:
                nonplayer.add(u)
    # also the Empty Database's deletes the file only changes a contract or a name for (Ballardini, Cellino:
    # coaches / presidents of 2003 - the person check's list): their type in the port's game (FM23 save, else FM19
    # save) - 1 non-player, 2 player; deleted / stub there (16, 5) = left out, the merge drops them as the port did
    gone = {int(x) * MULT for x in json.load(open(DB.src("empty_db_deleted.json")))}
    for u in first:
        if u in gone and u not in player and u not in last_ptyp:
            t = save_type(u // MULT)
            if t == 1:
                nonplayer.add(u)
            elif t == 2:
                player.add(u)
    for u in player - set(last_ptyp):
        if u % MULT == 0 and ptyp_template:
            last_ptyp[u] = from_template(ptyp_template, u, 2)
            stats["Ptyp 2 added (base person with player data, no person type)"] += 1
    # non-players the Empty Database deletes are not re-created by the merge without a person type (user's merged
    # editor 2026-12-15: Ancelotti 20178, Galliani 703420 absent; Baldini / Battisti came back with a Ptyp first)
    for u in nonplayer - player - set(last_ptyp):
        if u % MULT == 0 and ptyp_template:
            last_ptyp[u] = from_template(ptyp_template, u, 1)
            stats["Ptyp 1 added (base person with non-player data, no person type)"] += 1
    out, moved = [], 0
    for n, r in enumerate(records):
        i = info[n]
        if i and first.get(i[0]) == n and i[0] in last_ptyp:
            # the person's first record (it can be a Ptyp itself: Accardi 828431 - an earlier version skipped
            # it before this check and lost the type of 229 persons, Italy import 2026-12-07)
            ptyp = last_ptyp[i[0]]
            if i[1] == ADDR_ID:
                out.extend([r, ptyp])
            elif i[1] == PTYP_ID:
                out.append(ptyp)
            else:
                out.extend([ptyp, r])
            moved += 1
            continue
        if i and i[1] == PTYP_ID:
            continue                                 # written at the person's first record
        out.append(r)
    stats["person type written first"] = moved
    return out


def clear_record(uid, prop):
    return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="1"/>',
                      f'\t\t\t<large id="db_unique_id" value="{uid}"/>', f'\t\t\t<unsigned id="property" value="{prop}"/>',
                      '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="lsop" value="3"/>', "\t\t\t</record>",
                      f'\t\t\t<integer id="version" value="{FM24_VERSION}"/>',
                      f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"])


def history_rows(rows, season_end_year):
    """FM19 save rows → person_builder rows (seasons up to the retro season; yror 1, 2... when a year has
    several rows, 0 when alone)."""
    rows = [r for r in rows if r["year"] < season_end_year]
    per_year = collections.Counter(r["year"] for r in rows)
    seen, out = collections.Counter(), []
    for r in rows:
        seen[r["year"]] += 1
        comp = r["competition"]
        out.append(({"year": r["year"], "Ttea": r["Ttea"], "competition": -1 if comp in (0xFFFFFFFF, 0) else comp,
                     "apps": r["apps"], "goals": r["goals"], "flag": r["flag"], "cash": -1},
                    seen[r["year"]] if per_year[r["year"]] > 1 else 0))
    return out


def fm19_history_block(pid, deleted_rows, hb):
    """(FM19 history block index, how) of an FM19 person (same id as the FM23-base person), or (None, why).
    - "same id": the block fm19_save_reader aligned to him (club anchors; Musacco 826261: Cosenza 1999-2000,
      Thiene 2001, Frosinone 2002 = the FM24 rows)
    - "port anchor": a free block between the blocks of the nearest aligned flagged persons (block order = person
      order), with the person's port deletes as anchor - at least two (year, team) rows in common (the FM19
      base block still holds rows the FM21 layer deletes), or continuity (last row before 2003 at the club of the
      first deleted season, the season after); first season 10-30 years after the birth year; unique best."""
    flagged, blocks = hb["flagged"], hb["blocks"]
    if "_pos" not in hb:
        hb["_pos"] = {p: i for i, p in enumerate(flagged)}
        hb["_assigned"] = {int(k): v for k, v in hb["assigned"].items()}
        hb["_idx"] = sorted((hb["_pos"][p], j) for p, j in hb["_assigned"].items())
        hb["_used"] = set(hb["_assigned"].values())
    if pid in hb["_assigned"]:
        return hb["_assigned"][pid], "same id"
    if pid not in hb["_pos"]:
        return None, "not flagged in the FM19 save"
    i, idx = hb["_pos"][pid], hb["_idx"]
    k = next((n for n, (a, _) in enumerate(idx) if a > i), len(idx))
    lo = idx[k - 1][1] if k else -1
    hi = idx[k][1] if k < len(idx) else len(blocks)
    by = hb["birth"].get(str(pid))
    first = min((y for y, _ in deleted_rows if y), default=None)
    scored = []
    for j in range(lo + 1, hi):
        rows = blocks[j]
        if j in hb["_used"] or not rows or (by is not None and not 10 <= rows[0]["year"] - by <= 30):
            continue
        overlap = len({(r["year"], r["Ttea"]) for r in rows} & deleted_rows)
        early = [r for r in rows if r["year"] < 2003]
        last = max(early, key=lambda r: r["year"]) if early else None
        cont = int(bool(last and first and last["year"] >= first - 1 and (first, last["Ttea"]) in deleted_rows))
        if overlap >= 2 or cont:
            scored.append((overlap >= 2, overlap, cont, j))
    if not scored:
        return None, "no anchor" if hi - lo > 1 else "no free block"
    scored.sort(reverse=True)
    if len(scored) > 1 and scored[0][:3] == scored[1][:3]:
        return None, "tie"
    hb["_used"].add(scored[0][3])
    return scored[0][3], "port anchor"


CDVI_ID = "1130657385"
CNDI_ID = str(int.from_bytes(b"Cndi", "big"))       # next division
NONPLAYER_PROPS = {"PCJO", "Ncra", "Ncrr", "Nhmr", "Npta", "Nwrr"}   # non-player job / reputations (with ND* staff attributes)
PCWG_ID = "1348695911"   # Pcwg, current wage
C2DV_ID = "1127375990"   # club: division of its B team


def division_records(country, country_xml, stats):
    """Cdvi records that give FM24's tracked divisions the 2003/04 rosters of reference/2003/rosters/<country>.json
    (user 2026-12-08). The state after the port = FM24's division (json "fm24"), then the port's last Cdvi of the
    club; a record is written for every club whose 2003/04 division ("target", null for "dropped") differs from
    it, after the port's records (last record wins). B teams ("fixed": FM24 ignores their Cdvi; their division is the parent's C2dv, "b_team_division") and clubs absent
    from FM24 ("absent_fm24") get none. Returns (records, expected size per division)."""
    rpath = DB.ref("rosters", f"{country}.json")
    try:
        R = json.load(open(rpath, encoding="utf-8"))
    except FileNotFoundError:
        print(f"(no {rpath}: divisions not reconciled)")
        return [], {}
    state = {c: comp for comp, clubs in R["fm24"].items() for c in clubs}
    following = dict(state)          # next division (Cndi): FM24's own is taken as equal to the division
    for r in port_file(country_xml):
        if f'property" value="{CNDI_ID}"' in r[:400] and 'database_table_type" value="3"' in r[:120]:
            m = re.search(r'<record id="new_value">.*?id="competition" value="(\d+)"', r.split('id="odvl"')[0], re.S)
            following[int(UID_RE.search(r).group(1)) & 0xFFFFFFFF] = str(int(m.group(1)) & 0xFFFFFFFF) if m else None
        if f'property" value="{CDVI_ID}"' not in r or 'database_table_type" value="3"' not in r[:120]:
            continue
        c = int(re.search(r'db_unique_id" value="(\d+)"', r).group(1)) & 0xFFFFFFFF
        nv = r.split('id="odvl"')[0]
        m = re.search(r'<record id="new_value">.*?<(?:integer|large) id="competition" value="(\d+)"', nv, re.S)
        state[c] = None if m is None else str(int(m.group(1)) & 0xFFFFFFFF)
    target = {c: comp for comp, clubs in R["target"].items() for c in clubs}
    target.update({c: None for c in R["dropped"]})
    skip = set(R.get("fixed", [])) | set(R.get("absent_fm24", []))

    def comp_xml(tag, comp):
        if comp is None:
            return [f'\t\t\t<null id="{tag}"/>']
        dbid = [f'\t\t\t\t<integer id="DBID" value="{comp}"/>'] if tag == "new_value" else []
        return ['\t\t\t<record id="%s">' % tag, f'\t\t\t\t<large id="competition" value="{int(comp) * MULT}"/>',
                *dbid, '\t\t\t</record>']

    def club_record(eid, prop, new, old):
        return "\n".join([
            "\t\t<record>",
            '\t\t\t<integer id="database_table_type" value="3"/>',
            f'\t\t\t<large id="db_unique_id" value="{eid * MULT}"/>',
            f'\t\t\t<unsigned id="property" value="{prop}"/>',
            *comp_xml("new_value", new),
            f'\t\t\t<integer id="version" value="{FM24_VERSION}"/>',
            f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
            *comp_xml("odvl", old),
            "\t\t</record>"])

    out = []
    for c in sorted(target):
        t, now = target[c], state.get(c)
        if c in skip or t == now:
            continue
        odvl = next((k for k, v in R["fm24"].items() if c in v), None)
        out.append(club_record(c, CDVI_ID, t, odvl))
        stats["divisions: Cdvi to " + ("null (out of Serie D)" if t is None else "a tracked division")] += 1
    # calendar-year countries (Brazil): the port sets the next division with the division; the clubs the json moves
    # and those the port moves without it need it too, or they would leave the 2003 division at the first change
    if R.get("next_division"):
        final = {**state, **target}
        for c in sorted(final):
            if c not in skip and following.get(c) != final[c]:
                odvl = next((k for k, v in R["fm24"].items() if c in v), None)
                out.append(club_record(c, CNDI_ID, final[c], odvl))
                stats["divisions: next division (Cndi) = the division"] += 1
    # B teams: their division is the PARENT club's C2dv (editor export 2026-12-08, Atalanta U23 → Atalanta 1106)
    final_b = {}
    for parent, b in R.get("b_team_division", {}).items():
        parent, t = int(parent), b["target"]
        out.append(club_record(parent, C2DV_ID, t, b["fm24"]))
        final_b[b["team"]] = t
        stats["divisions: B team division (parent C2dv)"] += 1
    final = {**state, **{c: t for c, t in target.items() if c not in skip}, **final_b}
    absent = set(R.get("absent_fm24", []))
    sizes = {k: sum(1 for c, v in final.items() if v == k and c not in absent) for k in R["fm24"]}
    return out, sizes


CHST_ID = str(int.from_bytes(b"chst", "big"))


IDENT_PROPS = {"Pfna": "1348890209", "Psna": "1349742177", "Pcna": str(int.from_bytes(b"Pcna", "big")),
               "Pnti": "1349416041", "Pcbi": "1348690537"}


def drop_foreign_refs(out, stats):
    """Rows pointing at a person created in ANOTHER country's file (port-created: random hi, no ADDR here) cannot
    be written - each country is imported on its own (user's import 2026-12-12: Seedorf's favourite person
    = Jurgen Seedorf, Netherlands). Every record of that (entity, property) list is dropped."""
    created = set()
    for r in out:
        if 'value="1094992978"' in r[:400]:
            created.add(int(re.findall(r'db_unique_id" value="(\d+)"', r)[-1]))
    bad = set()
    for r in out:
        for v in re.findall(r'<large id="Pers" value="(\d+)"/>', r):
            if int(v) % MULT and int(v) not in created:
                m = re.search(r'db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"', r)
                bad.add((m.group(1), m.group(2)))
    if not bad:
        return out
    keep = []
    for r in out:
        m = re.search(r'db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"', r[:400])
        if m and (m.group(1), m.group(2)) in bad:
            stats["records pointing at a person of another country's file dropped"] += 1
            continue
        keep.append(r)
    return keep


# port typos in surnames FM13 has right (user 2026-12-22); before the merge of duplicates: Abruzzesse hid a second
# Giuseppe Abruzzese (3801814: same birth date, club, CA / PA)
SURNAME_FIX = {
    606092558227635673: ("Abruzzesse", "Abruzzese"),
    650727365985868883: ("Cacciagla", "Cacciaglia"),
    1762077852069960811: ("Gentillini", "Gentilini"),
}
# low id of a person FM24 does not have, named in relation lists → the file's person, None = row dropped (user's
# Italy import 2026-12-22)
PERSON_REF_FIX = {
    1915386331: 1270587255283826674,      # Roberto Baggio, FM19's id → the re-created person (Eddy's favourite)
    2000190: None,                        # Diego Maradona (his son's favourite)
}


def fix_surnames(out, stats):
    res = []
    for r in out:
        if 'property" value="1349742177"' in r[:400]:
            old, new = SURNAME_FIX.get(int(UID_RE.search(r).group(1)), (None, None))
            if old and f'id="new_value" value="{old}"' in r:
                r = r.replace(f'id="new_value" value="{old}"', f'id="new_value" value="{new}"')
                stats["surname typos of the port fixed"] += 1
        res.append(r)
    return res


def fix_person_refs(out, stats):
    ref = re.compile(r'<(?:integer|large) id="Pers" value="(\d+)"/>')
    low = {str(v): i for i in PERSON_REF_FIX for v in (i, i * MULT)}

    def entity_list(r):
        m = re.search(r'db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"', r[:400])
        return m.groups() if m else None
    drop = {entity_list(r) for r in out for v in ref.findall(r) if v in low and PERSON_REF_FIX[low[v]] is None}
    res = []
    for r in out:
        if drop and entity_list(r) in drop:
            stats["lists naming a person FM24 lacks dropped"] += 1
            continue
        if any(v in low for v in ref.findall(r)):
            r = ref.sub(lambda m: f'<large id="Pers" value="{PERSON_REF_FIX[low[m.group(1)]]}"/>'
                        if m.group(1) in low else m.group(0), r)
            stats["person references → the file's person"] += 1
        res.append(r)
    return res


def late_person_refs_last(out, stats):
    """Person lists naming a person the file creates further down go to the end of the file: the editor refuses the
    row (Eddy Baggio's favourite, Roberto, created 68,000 records later: 2 failures; Roberto's row naming Eddy,
    created before, passes - user's import 2026-12-23)."""
    ref = re.compile(r'<large id="Pers" value="(\d+)"/>')
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    born = {UID_RE.findall(r)[-1]: i for i, r in enumerate(out) if f'"property" value="{ADDR_ID}"' in r[:400]}
    late = set()
    for i, r in enumerate(out):
        if 'id="Pers"' in r and 'id="lsop"' in r and any(born.get(v, -1) > i for v in ref.findall(r)):
            m = key.search(r[:400])
            if m:
                late.add(m.groups())
    if not late:
        return out
    first, last = [], []
    for r in out:
        m = key.search(r[:400])
        (last if m and m.groups() in late else first).append(r)
    stats["person lists naming a person created later → end of the file"] = len(late)
    return first + last


CLEAR_WHEN_EMPTIED = {str(int.from_bytes(x, "big")): x.decode() for x in (b"Cafl", b"Coin", b"CSrs")}


def deletes_only_lists_to_clear(out, stats):
    """Club lists the mod ONLY deletes from (no add, no set): the FM19 original deletes every row of its base's
    other income (Coin: Lecce 57, Benevento 30) and affiliations (Cafl: Milan / Inter 26) of 71 Italian lists
    and adds none - the author wants them EMPTY in 2003; the port copied those FM19 records unchanged
    (versions 2636 / 2640), so in FM24 (and in the port's own FM23 game) they name rows that do not exist and
    fail, FM24's modern rows staying (user's import 2026-12-12: Lecce 57 failures). The faithful FM24 form is
    one clear (lsop 3) per such list (user 2026-12-12: the FM19 original prevails over the port). Mixed lists
    (Sassuolo reserve teams: deletes + 2003 adds) are left as they are."""
    key = re.compile(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    ops = collections.defaultdict(list)
    for n, r in enumerate(out):
        m = key.search(r[:400])
        if m and m.group(2) in CLEAR_WHEN_EMPTIED:
            op = re.search(r'<integer id="lsop" value="(\d)"', r)
            ops[m.groups()].append(op.group(1) if op else "?")
    only = {k for k, v in ops.items() if v and all(x == "2" for x in v)}
    # mixed lists with deletes (Napoli / Juventus income: 5 deletes + 1 edit of an FM19 base row; Como / Torino
    # reserve teams: FM19 adds + deletes of base rows - user's import 2026-12-12): one clear first, deletes
    # dropped, edits of base rows (before any add) → an add of the edited row (FM19-world dates +5 years),
    # the mod's adds and their edits kept
    def base_edit(v):           # an edit before the list's first add = an edit of a row the mod keeps
        first = next((i for i, x in enumerate(v) if x in ("0", "3")), len(v))
        return "1" in v[:first]
    # reserve teams with a kept, edited base row (1124, 43058693...: a clear would remove the club's youth
    # team) are left as they are; income edits become adds
    # income lists with an edit of a base row and no deletes too (Treviso 1176: the FM19 edit failed - user's
    # import 2026-12-12 #4)
    mixed = {k for k, v in ops.items() if k not in only and
             (("2" in v and (CLEAR_WHEN_EMPTIED[k[1]] == "Coin" or not base_edit(v)))
              or (CLEAR_WHEN_EMPTIED[k[1]] == "Coin" and base_edit(v)))}
    out = mixed_lists(out, mixed, key, stats)
    res, done = [], set()
    for r in out:
        m = key.search(r[:400])
        if m and m.groups() in only:
            name = CLEAR_WHEN_EMPTIED[m.group(2)]
            if m.groups() not in done:
                done.add(m.groups())
                res.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                                       f'\t\t\t<large id="db_unique_id" value="{m.group(1)}"/>',
                                       f'\t\t\t<unsigned id="property" value="{m.group(2)}"/>',
                                       '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="lsop" value="3"/>',
                                       "\t\t\t</record>", '\t\t\t<integer id="version" value="3569"/>',
                                       f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                                       "\t\t</record>"]))
                stats[f"club {name}: deletes-only list → one clear (FM19 intent)"] += 1
            stats[f"club {name}: row deletes replaced by the clear"] += 1
            continue
        res.append(r)
    return res


FM19_TO_FM24_YEARS = 5     # FM19 world 2018/19 = 2003/04 = FM24 world 2023/24


def mixed_lists(out, mixed, key, stats):
    def clear(u, prop):
        return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                          f'\t\t\t<large id="db_unique_id" value="{u}"/>', f'\t\t\t<unsigned id="property" value="{prop}"/>',
                          '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="lsop" value="3"/>', "\t\t\t</record>",
                          '\t\t\t<integer id="version" value="3569"/>',
                          f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"])
    started, added, res = set(), set(), []
    pending = {}            # (club, prop) → [(olvl text, row dict)] edited base rows, emitted as adds at the end
    for r in out:
        m = key.search(r[:400])
        if not m or m.groups() not in mixed:
            res.append(r)
            continue
        k, name = m.groups(), CLEAR_WHEN_EMPTIED[m.group(2)]
        if k not in started:
            started.add(k)
            res.append(clear(*k))
            stats[f"club {name}: mixed list → clear first"] += 1
        op = re.search(r'<integer id="lsop" value="(\d)"', r)
        op = op.group(1) if op else "?"
        if op == "2":
            stats[f"club {name}: mixed list, row delete dropped"] += 1
            continue
        if op == "0":
            added.add(k)
        elif op == "1" and k not in added:
            # edit of a base row: the row as edited becomes an add (Coin columns; other lists: dropped)
            col = re.search(r'<record id="new_value">\s*<unsigned id="id" value="(\d+)"/>\s*<(\w+) id="value" value="([^"]*)"', r)
            olvl = r[r.index('<record id="olvl">'):]
            row = dict(re.findall(r'<(?:integer|boolean) id="(\w+)" value="([^"]*)"', olvl))
            for d in ("start_date", "end_date"):
                dm = re.search(rf'<date id="{d}" day="(\d+)" month="(\d+)" year="(\d+)"', olvl)
                row[d] = dm.groups() if dm else None
            if name != "Coin" or not col:
                stats[f"club {name}: mixed list, edit of a base row dropped"] += 1
                continue
            row[int(col.group(1)).to_bytes(4, "big").decode("latin1")] = col.group(3)
            pending.setdefault(k, []).append(row)
            continue
        res.append(r)
    for (u, prop), rows in pending.items():
        for row in rows:
            res.extend(coin_add(u, prop, row))
            stats["club Coin: edited base row → added (FM19 value, dates +5)"] += 1
    return res


def coin_add(u, prop, row):
    """lsop 0 + column sets on the default row (port form: cash 0, dates 1900, type 6, rnin / fxin false)."""
    state = {"cash": ("integer", "0"), "start_date": ("date", ("1", "1", "1900")),
             "end_date": ("date", ("1", "1", "1900")), "type": ("integer", "6"),
             "rnin": ("boolean", "false"), "fxin": ("boolean", "false")}
    want = {"cash": ("integer", row.get("cash", "0")), "type": ("integer", row.get("type", "6")),
            "rnin": ("boolean", row.get("rnin", "false")), "fxin": ("boolean", row.get("fxin", "false"))}
    for d in ("start_date", "end_date"):
        if row.get(d) and row[d][2] != "1900":
            want[d] = ("date", (row[d][0], row[d][1], str(int(row[d][2]) + FM19_TO_FM24_YEARS)))
    cols = {"cash": "cash", "start_date": "stdt", "end_date": "endt", "type": "type", "rnin": "rnin", "fxin": "fxin"}
    def cell(tag, name, v):
        if tag == "date":
            return f'<date id="{name}" day="{v[0]}" month="{v[1]}" year="{v[2]}" time="0"/>'
        return f'<{tag} id="{name}" value="{v}"/>'
    def rec(body):
        return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                          f'\t\t\t<large id="db_unique_id" value="{u}"/>', f'\t\t\t<unsigned id="property" value="{prop}"/>',
                          '\t\t\t<record id="new_value">', *["\t\t\t\t" + x for x in body], "\t\t\t</record>",
                          '\t\t\t<integer id="version" value="3569"/>',
                          f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"])
    out = [rec(['<unsigned id="id" value="1853322860"/>', '<integer id="lsop" value="0"/>'])]
    for c, (tag, v) in want.items():
        if state[c][1] == v:
            continue
        olvl = ['<record id="olvl">', '\t<unsigned id="id" value="1869379180"/>'] + \
               ["\t" + cell(t, n, x) for n, (t, x) in state.items()] + ["</record>"]
        out.append(rec([f'<unsigned id="id" value="{int.from_bytes(cols[c].encode(), "big")}"/>',
                        cell(tag, "value", v), '<integer id="lsop" value="1"/>'] + olvl))
        state[c] = (tag, v)
    return out


def clear_emptied_lists(out, stats):
    """Club affiliations (Cafl), other income (Coin), reserve teams to create (CSrs): the port DELETES (and
    sometimes edits) their FM23-era rows and FM24's rows differ - the deletes fail (user's imports 2026-12-12:
    Inter affiliations / income, Juventus income 2015-2021, Sassuolo reserve teams). The port's records of a
    club list before its first add (deletes and sets of old rows) become one clear (lsop 3) at that place;
    adds and what follows them are kept. A list with deletes after an add is left as it is."""
    key = re.compile(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    ops = collections.defaultdict(list)
    for n, r in enumerate(out):
        m = key.search(r[:400])
        if m and m.group(2) in CLEAR_WHEN_EMPTIED:
            op = re.search(r'<integer id="lsop" value="(\d)"', r)
            ops[m.groups()].append((n, op.group(1) if op else "?"))
    replace = {}
    for k, v in ops.items():
        first_add = next((i for i, (n, op) in enumerate(v) if op in ("0", "3")), len(v))
        head = v[:first_add]
        if any(op == "2" for n, op in head) and all(op != "2" for n, op in v[first_add:]):
            replace[k] = {n for n, op in head}
    res, done = [], set()
    for n, r in enumerate(out):
        m = key.search(r[:400])
        if m and m.groups() in replace and n in replace[m.groups()]:
            name = CLEAR_WHEN_EMPTIED[m.group(2)]
            if m.groups() not in done:
                done.add(m.groups())
                res.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                                       f'\t\t\t<large id="db_unique_id" value="{m.group(1)}"/>',
                                       f'\t\t\t<unsigned id="property" value="{m.group(2)}"/>',
                                       '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="lsop" value="3"/>',
                                       "\t\t\t</record>", '\t\t\t<integer id="version" value="3569"/>',
                                       f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                                       "\t\t</record>"]))
                stats[f"club {name}: deletes → one clear (lists)"] += 1
            stats[f"club {name}: deletes / old-row sets replaced"] += 1
            continue
        res.append(r)
    return res


# club finance lists FM24 fills with 2023 data (user's import 2026-12-12: Milan's debt from 2022 left, Inter's
# installments for Casadei / Onana): cleared for every club of the country's divisions (FM24 and 2003/04 sides)
# the five finance lists the editor clears on Inter (sample anexos-claude/italy_fm24_finances_contract_role.xml):
# Coin other income, Cdbt debts, Csoc / Camc (sell-on / sale clauses), Cmti installments (Inter keeps
# Casadei / Onana after the port's Csoc + Camc clears: Cmti is the one the port does not clear there)
# + Cbbl sell-on clauses (sample anexos-claude/italy_roma_finances_numbers_records.xml: Roma, Tammy Abraham)
FINANCE_CLEAR = {x: str(int.from_bytes(x.encode(), "big")) for x in ("Coin", "Cdbt", "Csoc", "Camc", "Cmti", "Cbbl")}


def roster_clubs(country):
    try:
        ros = json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8"))
    except FileNotFoundError:
        return set()
    clubs = {int(c) for side in ("fm24", "target") for cl in ros[side].values() for c in cl}
    return clubs - set(ros.get("absent_fm24", []))


def null_record(uid, prop):
    """Scalar set to null without an odvl (user's Roma test 2026-12-12: Tvcp and CHRp accepted)."""
    return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                      f'\t\t\t<large id="db_unique_id" value="{uid}"/>', f'\t\t\t<unsigned id="property" value="{prop}"/>',
                      '\t\t\t<null id="new_value"/>', '\t\t\t<integer id="version" value="3569"/>',
                      f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"])


def club_nulls(country, out, stats):
    """Captain and vice-captain (Tcap / Tvcp: the port nulls them for some clubs only - Roma kept Pellegrini /
    Mancini) nulled for every roster club the port does not set them for; the game picks them at the start.
    Club records whose NAME the port blanks (C??n = "") also lose their player (C??p): the port leaves FM24's
    player there (Roma's transfer record: Alisson; 66 records)."""
    clubs = roster_clubs(country)
    seen, blank = set(), set()
    for r in out:
        m = re.search(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                      r'<unsigned id="property" value="(\d+)"', r[:400])
        if not m:
            continue
        u, name = int(m.group(1)), int(m.group(2)).to_bytes(4, "big").decode("latin1")
        seen.add((u, name))
        # record families only: Csxn is the six-letter name (user's Brazil import: Csxp, 14 clubs with a failure)
        if name[:3] in RECORD_FIELDS and name[3] == "n" and '<string id="new_value" value=""/>' in r:
            blank.add((u, name[:3]))
    cap = {}
    cp = os.path.join(DB.REF_DIR, f"captains_{country}.json")
    if os.path.exists(cp):           # 2003/04 captains researched (user 2026-12-12)
        names, first = file_persons(out)
        for c, v in json.load(open(cp, encoding="utf-8")).items():
            if c.startswith("_"):
                continue
            for name, key in (("Tcap", "captain"), ("Tvcp", "vice")):
                if key in v:
                    u = person_by_name(names, first, v[key], int(c))
                    if u is None:
                        print(f"  captain not in the file: {c} {v[key]}")
                    else:
                        cap[(int(c), name)] = u
    new = []
    for c in sorted(clubs):
        for name in ("Tcap", "Tvcp"):
            if (c, name) in cap:
                u = cap[(c, name)]
                new.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                    f'\t\t\t<large id="db_unique_id" value="{c * MULT}"/>',
                    f'\t\t\t<unsigned id="property" value="{int.from_bytes(name.encode(), "big")}"/>',
                    '\t\t\t<record id="new_value">', f'\t\t\t\t<large id="Pers" value="{u}"/>',
                    f'\t\t\t\t<integer id="DBID" value="{u & 0xFFFFFFFF}"/>', "\t\t\t</record>",
                    '\t\t\t<integer id="version" value="3569"/>',
                    f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"]))
                stats[f"club {name} set (2003/04, researched)"] += 1
            elif (c * MULT, name) not in seen:
                new.append(null_record(c * MULT, int.from_bytes(name.encode(), "big")))
                stats[f"club {name} nulled"] += 1
    for u, g in sorted(blank):
        if (u, g + "p") not in seen:
            new.append(null_record(u, int.from_bytes((g + "p").encode(), "big")))
            stats["club record: player nulled where the port blanks the name"] += 1
    return new


# fields of each club record family (FM23 port's records): n name (""), integers set to 0, the rest null
RECORD_FIELDS = {"CMA": "npa", "CMG": "npg", "CMO": "npg", "CHG": "npgc", "CGL": "npgcod", "CGM": "npgcod",
                 "CHF": "npfsd", "CHR": "npfbd", "COP": "npcomd", "COS": "npcomd", "CYP": "npcomd",
                 "CYS": "npcomd", "CFG": "npsomd", "CMC": "npsd",
                 "CWR": "gse", "CLR": "gse", "CWL": "gse", "CWW": "gse", "CWC": "gse", "CWS": "gse",
                 "CBW": "ofadc", "CBD": "ofadc", "CHS": "ofadc", "CHL": "ofadc", "CHA": "aodc", "CLA": "aodc",
                 "CAA": "ad"}
RECORD_INTS = {"CMA": "a", "CMG": "g", "CMO": "g", "CHG": "g", "CGL": "g", "CGM": "g", "CHF": "f", "CHR": "f",
               "CFG": "s", "CMC": "s", "CWR": "g", "CLR": "g", "CWL": "g", "CWW": "g", "CWC": "g", "CWS": "g"}


def club_record_nulls(country, out, stats):
    """Club records of FM24 dated from the retro season on (fm24_club_records.py → <country>_fm24_club_records
    .json: Roma Dzeko 2016/17, De Sanctis 2013/14, Totti 2009...) blanked, unless the port writes that record."""
    path = DB.src(f"{country}_fm24_club_records.json")
    if not os.path.exists(path):
        return []
    touched = set()
    for r in out:
        m = re.search(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                      r'<unsigned id="property" value="(\d+)"', r[:400])
        if m:
            touched.add((int(m.group(1)), int(m.group(2)).to_bytes(4, "big").decode("latin1")[:3]))
    new, done = [], set()
    for e in json.load(open(path, encoding="utf-8")):
        u, fam = e["club"] * MULT, e["family"]
        if (u, fam) in touched or (u, fam) in done:
            stats["club record: kept, the port writes it"] += (u, fam) in touched
            continue
        done.add((u, fam))
        for f in RECORD_FIELDS[fam]:
            prop = int.from_bytes((fam + f).encode(), "big")
            if f == "n":
                rec = null_record(u, prop).replace('<null id="new_value"/>', '<string id="new_value" value=""/>')
            elif f in RECORD_INTS.get(fam, ""):
                rec = null_record(u, prop).replace('<null id="new_value"/>', '<integer id="new_value" value="0"/>')
            else:
                rec = null_record(u, prop)
            new.append(rec)
        stats[f"club record {fam} blanked (FM24, dated from the retro season on)"] += 1
    return new


LEGEND_PROP = {"legend": "1131177836", "icon": "1128883052"}       # Clgl / CIcl
LEGEND_SINCE = 2000      # user 2026-12-12: not a legend / icon yet in 2003 when the person joined the club from 2000/01 on


ORPHAN_ABSENT = set()          # filled by main from <country>_orphans.json ("absent")


OLVL_REF_RE = re.compile(r'<integer id="(competition|stad|Ttea|Nnat|city|Cclu|Pers|lang)" value="(\d+)"/>')


def olvl_large_refs(out, stats):
    """Entity refs inside olvl as <large> (the FM24 rule; FM19-era rows the port copied keep FM19's <integer>
    form: the 2026-12-12 import failed every reserve-team edit with it - Juve Stabia, Cosenza... - and passed
    every one with <large>). uid = the one the file uses for that id elsewhere, else id x MULT."""
    seen = {}
    for r in out:
        for k, v in re.findall(r'<large id="(\w+)" value="(\d+)"/>', r):
            seen.setdefault((k, int(v) & 0xFFFFFFFF), int(v))
    res = []
    for r in out:
        i = r.find('<record id="olvl">')
        if i >= 0 and OLVL_REF_RE.search(r, i):
            def big(m):
                stats[f"olvl refs: <integer {m.group(1)}> → <large>"] += 1
                return f'<large id="{m.group(1)}" value="{seen.get((m.group(1), int(m.group(2))), int(m.group(2)) * MULT)}"/>'
            r = r[:i] + OLVL_REF_RE.sub(big, r[i:])      # after the olvl: only version / db_random_id
        res.append(r)
    return res


CSRS_PROP = int.from_bytes(b"CSrs", "big")


def csrs_fm19_base_ops(out, stats):
    """Reserve teams to create (CSrs): the FM19 copies (version <= 2961) of edits / deletes of base rows (before
    the list's first add or clear) name FM19's rows - 2026-12-12 import: Union Brescia, Giana, Imolese, Olbia,
    Pisa... all failed (with <large> refs too). Structure follows FM23 / FM24 (merge_rules.md) → dropped; FM24's
    reserve teams stay. The port's own ops (3029 / 3507) are kept."""
    started, res = set(), []
    for r in out:
        if f'<unsigned id="property" value="{CSRS_PROP}"/>' in r[:400]:
            u = UID_RE.search(r).group(1)
            op = re.search(r'<integer id="lsop" value="(\d)"', r)
            op = op.group(1) if op else "?"
            if op in ("0", "3"):
                started.add(u)
            elif op in ("1", "2") and u not in started and int(re.search(r'id="version" value="(\d+)"', r).group(1)) <= 2961:
                stats["club CSrs: FM19 copy of a base-row edit / delete dropped"] += 1
                continue
        res.append(r)
    return res


def successor_refs(country, out, stats):
    """References to clubs absent from FM24 → the FM24 successor (rosters json "successor"); the absent club's
    own records are left (they name nothing in FM24)."""
    try:
        succ = json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8")).get("successor") or {}
    except FileNotFoundError:
        return out
    if not succ:
        return out
    res = []
    for r in out:
        r2 = r
        for old, new in succ.items():
            old, new = int(old), int(new)
            if str(old) not in r2 and str(old * MULT) not in r2:
                continue
            head = re.search(r'<large id="db_unique_id" value="(\d+)"', r2)
            if head and int(head.group(1)) == old * MULT:
                continue
            r2 = re.sub(rf'(<large id="(?:Ttea|Cclu|team|club)" value="){old * MULT}("/>(\s*<integer id="DBID" value="){old}")?',
                        lambda m: f'{m.group(1)}{new * MULT}"/>' + (f'{m.group(3)}{new}"' if m.group(2) else ""), r2)
            r2 = re.sub(rf'(<integer id="(?:Ttea|Cclu|team|club)" value="){old}"', rf'\g<1>{new}"', r2)
        if r2 != r:
            stats["references to clubs absent from FM24 → successor"] += 1
        res.append(r2)
    return res


def nation_table_records(country, stats):
    """Nation transfer values (NTRv) / weekly wages (NWGv) by reputation band: the FM19 original sets them for
    2003 (Italy 19 sets: 191-200 transfer 85,000,000 → 55,000,000, wage 245,000 → 100,000), the FM23 port
    lost them (user 2026-12-12: "detalhes que só o mod original trata"). Written in FM24 form (table type 10;
    olvl = FM24's stored value, from reference/2003/nation_tables/<country>.json - the 2001/02 project's
    editor readings; ambiguous FM24 values sent once per candidate, as the 2001/02 converter did).
    The FM19 records are cached in <country>_fm19_nation_tables.json."""
    path = DB.ref("nation_tables", f"{country}.json")
    if not os.path.exists(path):
        stats["nation tables: no FM24 values for the country (reference/2003/nation_tables) - skipped"] += 1
        return []
    d = json.load(open(path, encoding="utf-8"))
    nation_uid = d["nation"] * MULT
    props = {int.from_bytes(x, "big"): x.decode() for x in (b"NTRv", b"NWGv")}
    cache = DB.src(f"{country}_fm19_nation_tables.json")
    if os.path.exists(cache):
        rows = json.load(open(cache, encoding="utf-8"))
    else:
        rx = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"/>')
        rows = []
        for r in H.records(DB.VALIDATION_XML):
            m = rx.search(r, 0, 400)
            if m and int(m.group(1)) == nation_uid and int(m.group(2)) in props:
                v = re.search(r'<integer id="value" value="(\d+)"/>\s*<integer id="lsop" value="1"/>\s*'
                              r'<record id="olvl">\s*<integer id="value" value="(\d+)"/>\s*<integer id="repu" '
                              r'value="(\d+)"', r)
                if v:
                    rows.append([props[int(m.group(2))], int(v.group(3)), int(v.group(1))])
        json.dump(rows, open(cache, "w"))
    num, den = d["rate_euro_per_stored"]
    rates = ((num - 0.5) / den, num / den, (num + 0.5) / den)
    over = d.get("stored_overrides") or {}
    state, out = {}, []
    for name, repu, value in rows:
        if (name, repu) in state:
            cands = [state[(name, repu)]]
        elif f"{name}:{repu}" in over:
            cands = [over[f"{name}:{repu}"]]
        else:
            euro = d[name][repu]
            mid = euro * den / num
            cands = [x for x in range(int(mid) - 3, int(mid) + 4) if any(round(x * r) == euro for r in rates)]
        for c in cands:
            out.append("\n".join([
                "\t\t<record>", '\t\t\t<integer id="database_table_type" value="10"/>',
                f'\t\t\t<large id="db_unique_id" value="{nation_uid}"/>',
                f'\t\t\t<unsigned id="property" value="{int.from_bytes(name.encode(), "big")}"/>',
                '\t\t\t<record id="new_value">', '\t\t\t\t<unsigned id="id" value="1986096245"/>',
                f'\t\t\t\t<integer id="value" value="{value}"/>', '\t\t\t\t<integer id="lsop" value="1"/>',
                '\t\t\t\t<record id="olvl">', f'\t\t\t\t\t<integer id="value" value="{c}"/>',
                f'\t\t\t\t\t<integer id="repu" value="{repu}"/>', "\t\t\t\t</record>", "\t\t\t</record>",
                '\t\t\t<integer id="version" value="3569"/>',
                f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"]))
        state[(name, repu)] = value
        stats[f"nation tables (FM19 original): {name} sets"] += 1
        stats["nation tables: ambiguous FM24 value, extra copies (expected failures)"] += len(cands) - 1
    return out


def drop_ops_on_empty_lists(out, stats):
    """Persons the file CREATES (an ADDR: port creations, create_absent_persons, the squad persons) start with
    every list empty: a row delete, a clear or a column set before the first add of that list names a row
    that does not exist and always fails (user's import 2026-12-12: Couto languages, Berlusconi non-player
    history set + career plan clear, Buffon / Ekong language deletes - FM19 / FM23 base rows) → dropped."""
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    created = set()
    for r in out:
        if 'value="1094992978"' in r[:400]:
            m = re.findall(r'<large id="db_unique_id" value="(\d+)"', r)
            if len(m) > 1:
                created.add(int(m[-1]))
    added, res = set(), []
    for r in out:
        m = key.search(r[:400])
        if m and int(m.group(1)) in created:
            k = (int(m.group(1)), m.group(2))
            op = re.search(r'<record id="new_value">\s*(?:<unsigned id="id" value="\d+"/>\s*)?(?:.*?)'
                           r'<integer id="lsop" value="(\d)"/>', r, re.S)
            lsop = op.group(1) if op else None
            if lsop == "0":
                added.add(k)
            elif lsop in ("1", "2", "3") and k not in added:
                stats[f"created persons: list op {lsop} on an empty list dropped"] += 1
                continue
        res.append(r)
    return res


def create_absent_persons(country, out, stats):
    """Base persons of the file FM24 does not have (not in the FM24 save, not among the Empty Database's
    deletes - Buffon 11133: user's import 2026-12-12, the editor made him on his first change, a nameless
    retired person under a new id): a creation record (ADDR, dcty 2 with player data, else 1) right before
    the person's first record, as the 2001/02 project's promoted persons (Assunção). An ADDR on a person that
    exists does nothing."""
    sq = DB.src(f"{country}_fm23_squad_check.json")
    SQUAD_MISSING.update({x["uid"]: x["person"] for x in json.load(open(sq, encoding="utf-8"))
                          if x.get("person")} if os.path.exists(sq) else {})
    ident = DB.src(f"{country}_fm24_identity.json")
    ident24 = set(json.load(open(ident, encoding="utf-8"))) if os.path.exists(ident) else set()
    gone = {int(x) for x in json.load(open(DB.src("empty_db_deleted.json")))}
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    first, player, dele = {}, set(), set()
    pdata = {str(int.from_bytes(x, "big")) for x in (b"Plhs", b"PCAB", b"PPAB")}
    for n, r in enumerate(out):
        m = key.search(r[:400])
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        if u % MULT:
            continue
        first.setdefault(u, n)
        if prop == "1145392197":
            dele.add(u)
        if prop in pdata or int(prop).to_bytes(4, "big")[:2] == b"PD":
            player.add(u)
    # the Empty Database's deletes too (user's merged editor 2026-12-15: Chiellini 831079, Quagliarella 6100739,
    # Nedved 8440 absent - FM24 retired them under new ids, Nedved = retired person 2002041317, so their old ids
    # are not re-created by the merge); an ADDR on a person that exists does nothing
    absent = {u for u in first if u not in dele and str(u // MULT) not in ident24}
    # absent orphans (records that applied to nobody in the port's game) with no name in any source: the port
    # re-created them under other ids (41 of Italy's 47 have a port creation with the same birth date -
    # Chiumento 837115) → dropped, never created (user 2026-12-12: list of created persons)
    f19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))
    p23 = DB.src(f"{country}_fm23_names.json")
    f23 = json.load(open(p23, encoding="utf-8")) if os.path.exists(p23) else {}
    named = {int(m.group(1)) for r in out for m in [key.search(r[:400])]
             if m and m.group(2) in (IDENT_PROPS["Pfna"], IDENT_PROPS["Psna"], IDENT_PROPS["Pcna"])}
    ghost = {u for u in absent if u // MULT in ORPHAN_ABSENT and u not in named and str(u // MULT) not in f23
             and not ((f19.get(str(u // MULT)) or {}).get("Psna") or (f19.get(str(u // MULT)) or {}).get("Pcna"))}
    if ghost:
        out = [r for r in out if not ((m := key.search(r[:400])) and int(m.group(1)) in ghost)]
        stats["absent orphans without a name anywhere: persons dropped"] = len(ghost)
        first = {}
        for n, r in enumerate(out):
            m = key.search(r[:400])
            if m:
                first.setdefault(int(m.group(1)), n)
    want = {first[u]: u for u in absent - ghost}
    res = []
    for n, r in enumerate(out):
        if n in want:
            u = want[n]
            res.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="55"/>',
                '\t\t\t<large id="db_unique_id" value="4294967297"/>', f'\t\t\t<unsigned id="property" value="{ADDR_ID}"/>',
                '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="database_table_type" value="1"/>',
                f'\t\t\t\t<unsigned id="dcty" value="{2 if u in player else 1}"/>',
                f'\t\t\t\t<large id="db_unique_id" value="{u}"/>', "\t\t\t</record>",
                '\t\t\t<integer id="version" value="3569"/>',
                f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                '\t\t\t<boolean id="is_client_field" value="true"/>', "\t\t</record>"]))
            stats["base persons absent from FM24: creation record (ADDR) added"] += 1
            ABSENT_CREATED.add(u)
        res.append(r)
    return absent_person_fill(country, res, stats)


ABSENT_CREATED = set()
SQUAD_MISSING = {}      # uid → FM23-save person: under contract in the port's game, never named by the file


def absent_person_fill(country, out, stats):
    """The persons create_absent_persons creates start EMPTY in FM24 (Buffon, user's import 2026-12-12: no
    height, no birth city, not declared for his nation): every field the file does not write comes from the
    FM19 save (2003 values, same id) - ethnicity / hair / skin, personality, height / weight, reputations,
    positions, international caps (+ declared for the nation, PnrI 83), attributes, heritage nation; birth
    city / nationality where the FM19 index maps (identity_fm19). Records go after the person's last one."""
    from fmretro import person_builder as PB
    f19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    have, last = collections.defaultdict(set), {}
    for n, r in enumerate(out):
        m = key.search(r[:400])
        if m and int(m.group(1)) in ABSENT_CREATED:
            have[int(m.group(1))].add(int(m.group(2)).to_bytes(4, "big").decode("latin1"))
            last[int(m.group(1))] = n
    nat_map = IDENT_MAPS.get("Pnti", {})
    add = {}
    p23 = DB.src(f"{country}_fm23_names.json")
    f23 = json.load(open(p23, encoding="utf-8")) if os.path.exists(p23) else {}
    p23p = DB.src(f"{country}_fm23_persons.json")
    fm23 = json.load(open(p23p, encoding="utf-8")) if os.path.exists(p23p) else {}
    squad = SQUAD_MISSING
    for u in ABSENT_CREATED | set(squad):
        pid = str(u // MULT)
        p19 = dict(f19.get(pid) or {})
        for k, ik in (("Pnti", "Pnti_index"), ("Pcbi", "Pcbi_index")):
            p19[k] = IDENT_MAPS.get(k, {}).get(p19.get(ik))
        # the port's own game first (FM23 save, fm23_save_reader.py: the 2003 world as the port has it), the
        # FM19 save for what it lacks (orphans of group B are only there; hair colour only there)
        p23 = squad.get(u) or fm23.get(pid) or {}
        p = dict(p19)
        for k, v in p23.items():
            if v not in (None, {}, "") and not (k in ("Pfna", "Psna", "Pcna") and (p19.get("Psna") or p19.get("Pcna"))):
                p[k] = v
        if not (p.get("Psna") or p.get("Pcna")) and pid in f23:
            p.update(dict(zip(("Pfna", "Psna", "Pcna"), f23[pid])))   # names: FM23 save (Filipe da Costa)
        if not p:
            continue
        b, h = PB.Builder(u), have[u]
        if u in squad:      # never named by the file: creation + identity + contract (Sora: Baldini, Battisti)
            b.out.append(addr_record(u, 2))
            # they EXIST in FM24's default database (Empty Database deletes them), there as non-players: the
            # ADDR does nothing and every player field failed (Baldini: 73 of 94, user 2026-12-12) - person type
            # 2 first, as the port writes it for Buffon
            if p.get("rtype") in (2, 3) and "Ptyp" not in h:
                b.integer("Ptyp", 2, 0)
            if p.get("Pdob"):
                b.date("Pdob", p["Pdob"])
            c = p.get("contract") or {}
            if c.get("Ttea"):
                b.ref("Pcti", "Ttea", c["Ttea"])
                b.date("Pcex", c["Pcex"])
                b.date("Pcjd", c["Pcjd"])
        for prop in ("Pfna", "Psna", "Pcna"):          # absent orphans (identity_fm19 skips them): Fernando Couto
            if p.get(prop) and prop not in h:
                b.string(prop, p[prop])
        for prop, f in (("Pnti", "Nnat"), ("Pcbi", "city")):
            if p.get(prop) and prop not in h:
                b.ref(prop, f, p[prop])
        for prop, odvl in (("Peth", -1), ("Phcl", 0), ("Pskt", -1)):
            if p.get(prop) is not None and prop not in h:
                b.integer(prop, p[prop], odvl)
        for prop, v in (p.get("personality") or {}).items():
            if prop not in h:
                b.integer(prop, v, 10)
        for prop in ("Phes", "Pwes", "PCAB", "PPAB"):
            # 0 = not set (FM23: 555 of 1,062 players have no weight - the game generates it; Filipe da Costa)
            if p.get(prop) and prop not in h:
                b.integer(prop, p[prop])
        for prop in ("PCRP", "PHRP", "PWRP"):
            if p.get(prop) is not None and prop not in h:
                b.integer(prop, round(p[prop]))
        pos = dict(p.get("positions") or {})
        if p.get("Pgoa") is not None:
            pos["Pgoa"] = p["Pgoa"]
        for prop, v in pos.items():
            if prop not in h:
                b.integer(prop, 0 if v == 1 else v)
        intl = p.get("international") or {}
        for prop, v in intl.items():
            if v and prop not in h:
                b.rec(prop, [f'<integer id="new_value" value="{v}"/>', '<unsigned id="odvl" value="0"/>'])
        if (intl.get("Piap") or intl.get("Puia")) and "PnrI" not in h:
            b.integer("PnrI", 83)                       # declared for his nation (person_builder: 83)
        for group in ("attributes_ca_shifted_1_100", "attributes_non_ca_1_100"):
            for prop, v in (p.get(group) or {}).items():
                if prop not in h:
                    b.attribute(prop, PB.to20(v))
        if "Phgn" not in h:
            for x in p.get("relations") or []:
                if x["list"] == "Phgn" and x["extra"] != 255 or x["list"] != "Phgn":
                    continue
                idx = int(x["raw"][:8], 16).to_bytes(4, "big")[::-1]
                nat = nat_map.get(int.from_bytes(idx, "big"))
                if nat:
                    b.list_row("Phgn", {"nati": nat, "hgty": 1})
        if b.out:
            add[u] = [shift_new_value_date(to_fm24(r), FM23_TO_FM24_YEARS) if u in squad else to_fm24(r)
                      for r in b.out]
            stats["absent persons: fields filled (FM23 save, then FM19 save)"] += len(b.out)
            if u in squad:
                stats["persons of the port's squads the file never names: created (FM23 save)"] += 1
    res = []
    at = {last[u]: u for u in add if u in last}
    for n, r in enumerate(out):
        res.append(r)
        if n in at:
            res.extend(add[at[n]])
    for u in add:
        if u not in last:
            res.extend(add[u])
    return res


def addr_record(u, dcty):
    return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="55"/>',
        '\t\t\t<large id="db_unique_id" value="4294967297"/>', f'\t\t\t<unsigned id="property" value="{ADDR_ID}"/>',
        '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="database_table_type" value="1"/>',
        f'\t\t\t\t<unsigned id="dcty" value="{dcty}"/>', f'\t\t\t\t<large id="db_unique_id" value="{u}"/>',
        "\t\t\t</record>", '\t\t\t<integer id="version" value="3569"/>',
        f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
        '\t\t\t<boolean id="is_client_field" value="true"/>', "\t\t</record>"])


def persons_without_creation(country, out, stats):
    """Port-created persons (random uid) the file changes but no layer creates (user 2026-12-22). With a name in the
    file and alive in the port's FM23 save (Graziano, Canella): creation record before the first change, plus the
    nationality of the save when the file has none. The others (1-13 records, no name: leftovers of persons no
    version creates) are dropped."""
    d23 = json.load(open(DB.src(f"{country}_fm23_created_persons.json"), encoding="utf-8"))
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    created, props = set(), collections.defaultdict(set)
    for r in out:
        if f'value="{ADDR_ID}"' in r[:400]:
            created.add(int(UID_RE.findall(r)[-1]))
        elif m := key.search(r[:400]):
            props[int(m.group(1))].add(m.group(2))
    lost = {u for u in props if u % MULT and u not in created and DELE_ID not in props[u]}
    make = {u for u in lost if IDENT_PROPS["Psna"] in props[u] and (d23.get(str(u)) or {}).get("Psna")}
    res, done = [], set()
    for r in out:
        m = key.search(r[:400])
        u = int(m.group(1)) if m else None
        if u in lost and u not in make:
            stats["persons no layer creates: record dropped"] += 1
            continue
        if u in make and u not in done:
            done.add(u)
            sp = d23[str(u)]
            res.append(addr_record(u, 2 if sp.get("rtype") == 2 else 1))
            print(f"  created (the port has no creation record): {u} {sp.get('Pfna')} {sp['Psna']}")
            if IDENT_PROPS["Pnti"] not in props[u] and sp.get("Pnti"):
                res.append(to_fm24("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="1"/>',
                    f'\t\t\t<large id="db_unique_id" value="{u}"/>',
                    f'\t\t\t<unsigned id="property" value="{IDENT_PROPS["Pnti"]}"/>', '\t\t\t<record id="new_value">',
                    '\t\t\t\t<unsigned id="id" value="1853322860"/>',
                    f'\t\t\t\t<integer id="Nnat" value="{sp["Pnti"]}"/>', "\t\t\t</record>",
                    '\t\t\t<integer id="version" value="3569"/>',
                    f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"])))
        res.append(r)
    stats["persons no layer creates: created"] = len(make)
    stats["persons no layer creates: persons dropped"] = len(lost) - len(make)
    return res


def unit_weights(country, out, stats):
    """The port's 2640 layer writes weight 1 kg for ~275 players (Martins, Messi, L. Vitiello). Real value by the
    height / weight order (user 2026-12-22): FM19 save, FM07-08, FM13; none → record dropped. Review list:
    output/2003/fm24/<country>_weights.md (differences of 10 kg or more between FM19 and FM13 marked)."""
    def load(name):
        path = DB.src(name)
        return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    f19, match = load("fm19_save_persons.json"), load("fm19_fm23_match.json")
    f07, f13 = load(f"{country}_fm0708.json"), load(f"{country}_fm13.json")
    names, _ = file_persons(out)
    res, rows = [], []
    for r in out:
        if f'property" value="{PWES_ID}"' not in r[:400]:
            res.append(r)
            continue
        v = re.search(r'id="new_value" value="(-?\d+)"', r)
        if not v or not 0 <= int(v.group(1)) < MIN_WEIGHT:
            res.append(r)
            continue
        u = int(UID_RE.search(r).group(1))
        k = str(u // MULT) if u % MULT == 0 else str(u)
        a = (f19.get((match.get(k) or {}).get("fm19") or k) or {}).get("Pwes")
        x07, d = f07.get(k) or {}, (f13.get(k) or {}).get("Pwes")
        b = x07.get("Pwes") or (x07.get("body") or {}).get("Pwes")
        order = [("FM19", a), ("FM07-08", b), ("FM13", d)]
        if u % MULT == 0 and u // MULT in WEIGHT_FROM_FM13:
            order.reverse()
        src, new = next(((n, w) for n, w in order if w and w >= MIN_WEIGHT),
                        ("none", None))
        stats[f"weight under {MIN_WEIGHT} kg: value from {src}" if new else
              f"weight under {MIN_WEIGHT} kg, no source: dropped"] += 1
        rows.append((" / ".join(sorted(names.get(u) or [])), k, v.group(1), new, src, a, b, d))
        if new:
            res.append(r.replace(v.group(0), f'id="new_value" value="{new}"', 1))
    with open(os.path.join(os.path.dirname(DB.src("x")), "..", "fm24", f"{country}_weights.md"), "w",
              encoding="utf-8") as f:
        f.write(f"# {country}: weights under {MIN_WEIGHT} kg in the port, replaced\n\n`!` = FM19 and FM13 differ by 10 kg "
                "or more\n\n| Player | id | port | written | source | FM19 | FM07-08 | FM13 | |\n|---|---|---|---|---|---|---|---|---|\n")
        for n, k, old, new, src, a, b, d in sorted(rows):
            f.write(f"| {n} | {k} | {old} | {new or '-'} | {src} | {a or ''} | {b or ''} | {d or ''} | "
                    f"{'!' if a and d and abs(a - d) >= 10 else ''} |\n")
    return res


MIN_WEIGHT = 40
# teenagers in 2003 with 100+ kg in the FM19 save: FM13's weight instead (user 2026-12-22)
WEIGHT_FROM_FM13 = {7989973, 7981225, 1408717, 1401008}      # De Falco, Piovaccari, Salviato, Gerardi


def national_history_deletes(country, stats):
    """National team results after 2003 (Tchl): the FM19 original deletes FM24-era rows (2004-2018, complete old
    values), the port lost them; same records in FM24 form (user 2026-12-22). Later tournaments: not covered."""
    path = DB.ref("nation_tables", f"{country}.json")
    if not os.path.exists(path):
        return []
    uid = json.load(open(path, encoding="utf-8"))["nation"] * MULT
    cache = DB.src(f"{country}_fm19_national_history.json")
    if os.path.exists(cache):
        rows = json.load(open(cache, encoding="utf-8"))
    else:
        rows = [r for r in H.records(DB.VALIDATION_XML)
                if f'property" value="{TCHL_ID}"' in r[:400] and f'db_unique_id" value="{uid}"' in r[:300]]
        json.dump(rows, open(cache, "w", encoding="utf-8"))
    stats["national team results after 2003 deleted (FM19 original)"] = len(rows)
    return [to_fm24(r) for r in rows]


TCHL_ID = str(int.from_bytes(b"Tchl", "big"))

# Amantino Mancini's Venezia loan: FM19 has 2001/02 Serie A, really 2002/03 Serie B (user 2026-12-22); the row is
# number 2 of 2001 (Coritiba number 1) and becomes number 1 of 2002 (Atletico Mineiro number 0)
MANCINI = 1869285690301906018


def mancini_venezia(out, stats):
    res = []
    for r in out:
        if f'db_unique_id" value="{MANCINI}"' in r[:300] and f'property" value="{PLHS_ID}"' in r[:400]:
            new, _, old = r.partition('<record id="olvl">')
            if '<integer id="yror" value="2"/>' in old:
                new = new.replace('<integer id="value" value="2001"/>', '<integer id="value" value="2002"/>')
                new = new.replace(f'value="{32 * MULT}"/>', f'value="{33 * MULT}"/>')
                new = new.replace('<integer id="DBID" value="32"/>', '<integer id="DBID" value="33"/>')
                old = (old.replace('<integer id="yror" value="2"/>', '<integer id="yror" value="1"/>')
                       .replace('<integer id="year" value="2001"/>', '<integer id="year" value="2002"/>')
                       .replace(f'value="{32 * MULT}"/>', f'value="{33 * MULT}"/>'))
                stats["Mancini, Venezia 2001 Serie A → 2002 Serie B: records"] += 1
            elif '<unsigned id="id" value="2037542770"/>' in new and '<integer id="value" value="2"/>' in new:
                new = new.replace('<integer id="value" value="2"/>', '<integer id="value" value="1"/>')
                stats["Mancini, Venezia 2001 Serie A → 2002 Serie B: records"] += 1
            r = new + _ + old
        res.append(r)
    return res


def merge_orphan_duplicates(out, stats):
    """Base persons absent from FM23 / FM24 (ORPHAN_ABSENT: FM19-era ids, no FM19 save name - Aldair
    2000066648, Cafu 2000066637) whose port re-creation (FM22 layer) has the same name and birth date: the
    base records apply to nobody in game, the re-creation is the player (editor: Aldair 2002043867, no history,
    no weight - user 2026-12-12). The base person's records of every property the re-creation lacks move to
    the re-creation (uid rewritten; row deletes dropped - they named FM19 rows); the rest is dropped."""
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    info, props, dele = collections.defaultdict(dict), collections.defaultdict(set), set()
    for r in out:
        m = key.search(r[:400])
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        props[u].add(prop)
        if prop == "1145392197":
            dele.add(u)
        elif prop in ("1348890209", "1349742177", "1348693601"):
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v:
                info[u][prop] = norm(v.group(1))
        elif prop == str(int.from_bytes(b"Pdob", "big")):
            v = re.search(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"', r)
            if v:
                info[u]["dob"] = v.groups()
    # absent orphans get their FM19-save names only later (absent_person_fill): read them here, or they never
    # match (Fernando Couto 1108 created next to the port's re-creation - user's game 2026-12-14)
    f19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))
    for u in info:
        sp = f19.get(str(u // MULT)) if u % MULT == 0 and u // MULT in ORPHAN_ABSENT else None
        if sp and not str(sp.get("Pdob") or "1900").startswith("1900"):
            for prop, k in (("1348890209", "Pfna"), ("1349742177", "Psna"), ("1348693601", "Pcna")):
                if sp.get(k) and prop not in info[u]:
                    info[u][prop] = norm(sp[k])
    # 1st: first name, surname, birth date; 2nd: first name, common name, birth year (Cafu: base "Moraes"
    # 19/6, re-creation "Morais" 7/6)
    sigs = (lambda u: (info[u].get("1348890209"), info[u].get("1349742177"), info[u].get("dob")),
            lambda u: (info[u].get("1348890209"), info[u].get("1348693601"), info[u]["dob"][2])
            if info[u].get("1348693601") else None,
            # 3rd (user's list 2026-12-12): surname + birth year, one candidate only (Thuram 2000066836
            # "Lilian" / port's "Lillian"; Redondo 2000066583 6/7 / port's 6/6)
            lambda u: (norm(info[u]["1349742177"]), info[u]["dob"][2]) if info[u].get("1349742177") else None,
            # 4th: shown name (common name, else first + surname) + birth date (Fernando Couto: FM19 "Fernando"
            # "Couto" / port "Fernando Manuel" "Silva Couto", common name "Fernando Couto")
            lambda u: (info[u].get("1348693601") or f'{info[u].get("1348890209", "")} {info[u].get("1349742177", "")}'.strip(),
                       info[u]["dob"]) if (info[u].get("1348693601") or info[u].get("1349742177")) else None)
    move = {}
    for sig in sigs:
        created = collections.defaultdict(list)
        for u in info:          # targets: port creations, or base persons present in FM24 (Pirlo 703963 for
            # the absent 1915386318 - the editor CREATES a person whose id it lacks: Buffon 11133, user 2026-12-12)
            if (u % MULT or u // MULT not in ORPHAN_ABSENT) and u not in dele and info[u].get("dob") and sig(u):
                created[sig(u)].append(u)
        for u in info:
            if (u % MULT == 0 and u // MULT in ORPHAN_ABSENT and info[u].get("dob") and u not in dele
                    and u not in move and sig(u)):
                c = [x for x in created.get(sig(u), []) if x != u]
                if len(c) == 1 and c[0] not in move.values():
                    move[u] = c[0]
    out = move_records(out, move, props, stats, "orphan duplicates")
    stats["orphan duplicates: persons merged into the re-creation"] = len(move)
    return out


# dropped copies whose personality is all 0: not moved to the kept person (Pere Marti, user 2026-12-23)
EMPTY_PERSONALITY = {912091656549211339}
PERSONALITY_IDS = {str(int.from_bytes(p, "big"))
                   for p in (b"Pada", b"Pamb", b"Pcvy", b"Ploy", b"Ppre", b"Ppro", b"Pspo", b"Ptem")}


def move_records(out, move, props, stats, label):
    """Records of each person u of move go to move[u]: properties the target lacks are moved (uid rewritten;
    row deletes and the creation record dropped), the rest dropped.
    Moved records go after the target's last record (its ADDR comes late in the file: records before it
    name a person that does not exist yet and FM24 skips them silently - user 2026-12-12, Aldair / Cafu)."""
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    kept, moved = [], collections.defaultdict(list)
    for r in out:
        m = key.search(r[:400])
        if not m or int(m.group(1)) not in move:
            kept.append(r)
            continue
        u, prop = int(m.group(1)), m.group(2)
        if (prop in props[move[u]] or 'lsop" value="2"' in r or prop == "1094992978"
                or u in EMPTY_PERSONALITY and prop in PERSONALITY_IDS):
            stats[f"{label}: record dropped (the kept person has it)"] += 1
            continue
        moved[move[u]].append(r.replace(f'<large id="db_unique_id" value="{u}"/>',
                                        f'<large id="db_unique_id" value="{move[u]}"/>', 1))
        stats[f"{label}: record moved to the kept person"] += 1
    last = {}
    for i, r in enumerate(kept):
        for t in re.findall(r'<large id="db_unique_id" value="(\d+)"', r):
            if int(t) in moved:
                last[int(t)] = i
    new = []
    for i, r in enumerate(kept):
        new.append(r)
        for t in [t for t, j in last.items() if j == i]:
            new.extend(moved[t])
    return new


# the same person twice at the same club, same birth date, that the name rules of merge_orphan_duplicates /
# merge_port_duplicates miss (Spain 2026-12-22): file key dropped → file key kept
SAME_PERSON = {
    2000066997: 3791969521755275232,      # Figo: absent orphan "Madeira Caeiro Figo", no name in the FM19 save
    1915386507: 11958,                    # Canizares: absent orphan, no name in the FM19 save
    1121: 3446904045239057814,            # Angel Cuellar: absent orphan "Cuellar" / re-creation "Cuellar Llanos"
    11993: 88559251146570895,             # Alberto Lopez: "Lopez" / "Lopez Fernandez", same CA / PA
    2110168175268503564: 3390287558707944648,   # Miguel de las Cuevas, created twice by the port (user 2026-12-22)
    3377796011315068225: 1423738882665121517,   # Jonatas Domingo(s), Flamengo: kept = the FM19 original (user 2026-12-23)
    912091656549211339: 7453257,          # Pere Marti Castello, Villarreal: kept = the one with a career history (user 2026-12-23)
    7985169: 3271151483813797090,         # Alessandro Servi: Perugia copy → the Pizzighettone one (2003/04 club; user 2026-12-23)
}


def merge_port_duplicates(out, stats):
    """Persons the port itself has twice (both alive in the port's FM23 game - merged Italy save 2026-12-15:
    Baiocco 705928 + 2946580882479807739, Masiello, Iori... 9 pairs): same first name, surname and birth date,
    neither deleted. User 2026-12-15: MERGE - the person with more records is kept, the other's records of
    properties the kept one lacks move to it, the rest is dropped (a created copy is then never created; a base
    copy is the Empty Database's delete, or FM24's own person when absent from that list - reported)."""
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    info, props, dele, count = collections.defaultdict(dict), collections.defaultdict(set), set(), collections.Counter()
    for r in out:
        m = key.search(r[:400])
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        props[u].add(prop)
        count[u] += 1
        if prop == DELE_ID:
            dele.add(u)
        elif prop in ("1348890209", "1349742177"):
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v and v.group(1):
                info[u][prop] = norm(v.group(1))
        elif prop == "1348759394":
            v = re.search(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"', r)
            if v:
                info[u]["dob"] = v.groups()
    groups = collections.defaultdict(list)
    for u, d in info.items():
        if u not in dele and d.get("1349742177") and d.get("dob"):
            groups[(d.get("1348890209"), d["1349742177"], d["dob"])].append(u)
    gone = {int(x) for x in json.load(open(DB.src("empty_db_deleted.json")))}
    move = {}
    for g in groups.values():
        if len(g) < 2:
            continue
        keep = max(g, key=lambda u: count[u])
        for u in g:
            if u != keep:
                move[u] = keep
                print(f"  port duplicate: {u // MULT if u % MULT == 0 else u} → {keep // MULT if keep % MULT == 0 else keep}"
                      f" ({info[u].get('1348890209')} {info[u]['1349742177']} {'-'.join(info[u]['dob'][::-1])})")
                if u % MULT == 0 and u // MULT not in gone:
                    print(f"  port duplicate: base person {u // MULT} dropped but not deleted by the Empty Database")
    for d, k in SAME_PERSON.items():
        d, k = (x * MULT if x < 2 ** 32 else x for x in (d, k))
        if d in props and k in props and d not in dele and k not in dele and d not in move:
            move[d] = k
            print(f"  port duplicate (SAME_PERSON): {d // MULT} → {k // MULT if k % MULT == 0 else k}")
    out = move_records(out, move, props, stats, "port duplicates")
    # the dropped copy's creation record goes; every other record naming it (history, club lists...) names
    # the kept person
    res = []
    for r in out:
        if f'value="{ADDR_ID}"' in r[:400] and int(UID_RE.findall(r)[-1]) in move:
            stats["port duplicates: creation record dropped"] += 1
            continue
        if any(f'value="{u}"' in r for u in move):
            for u, k in move.items():
                if f'value="{u}"' in r:
                    r = r.replace(f'value="{u}"', f'value="{k}"')
                    if u % MULT == 0:
                        r = re.sub(rf'(<integer id="DBID" value="){u // MULT}"', rf'\g<1>{k & 0xFFFFFFFF}"', r)
            stats["port duplicates: references to the dropped copy → kept person"] += 1
        res.append(r)
    out = res
    stats["port duplicates: persons merged"] = len(move)
    return out


def norm(n):                                             # "Cafu" (FM24 legend) = "Cafú" (the file)
    return "".join(c for c in unicodedata.normalize("NFKD", n) if not unicodedata.combining(c)).lower()


def person_by_name(names, first, name, club):
    """The file's person of that name; namesakes (Aldair twice): the one with a spell at the club."""
    cand = {u for u, ns in names.items() if norm(name) in {norm(n) for n in ns}}
    if len(cand) > 1:                # base persons absent from FM24 with no creation (Del Piero 1915386321)
        cand = {u for u in cand if not (u % MULT == 0 and u // MULT in ORPHAN_ABSENT)} or cand
    if len(cand) > 1:
        cand = {u for u in cand if (u, club) in first} or cand
    return next(iter(cand)) if len(cand) == 1 else None


def file_persons(out):
    """{uid: set of names} and {(uid, club): first history year} of the persons of the file (not deleted)."""
    names, first, dele = {}, {}, set()
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    parts = {}
    for r in out:
        m = key.search(r[:400])
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        if prop == "1145392197":
            dele.add(u)
        elif prop in ("1348890209", "1349742177", "1348693601"):          # Pfna Psna Pcna
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v and v.group(1):
                parts.setdefault(u, {})[prop] = v.group(1)
        elif prop == "1349281907":           # Plhs: the clubs a record names and the years it states
            ys = [int(y) for y in re.findall(r'<integer id="year" value="(\d+)"', r) if y != "1900"]
            if '<unsigned id="id" value="2036687218"/>' in r:          # the year column of a row being built
                ys += [int(v) for v in re.findall(r'<integer id="value" value="(\d+)"', r)]
            if not ys:
                continue
            for form, v in re.findall(r'<(large|integer) id="Ttea" value="(\d+)"', r):
                k = (u, int(v) // MULT if form == "large" else int(v))   # FM19/FM20 port rows keep <integer>
                first[k] = min(first.get(k, 9999), min(ys))
    for u, d in parts.items():
        if u in dele:
            continue
        n = set()
        if "1348693601" in d:
            n.add(d["1348693601"])
        if "1348890209" in d or "1349742177" in d:
            n.add(" ".join(x for x in (d.get("1348890209"), d.get("1349742177")) if x))
        names[u] = n
    return names, first


def legend_records(country, out, stats):
    """FM24's club legends / icons (fm24_club_records.py → <country>_fm24_legends.json) point at FM24 persons the
    retro world does not have ("NENHUM REGISTO": Totti, Cafu, Aldair - the game would create a second one from
    the name) or at none. A row whose name is one person of the file is linked to it (column stid); a row of a
    person who joined the club from 2000/01 on is deleted (De Rossi, Batistuta). user 2026-12-12."""
    path = DB.src(f"{country}_fm24_legends.json")
    if not os.path.exists(path):
        return []
    names, first = file_persons(out)
    by_name = {}
    for u, ns in names.items():
        for n in ns:
            by_name.setdefault(norm(n), set()).add(u)

    def olvl(row):
        stid = row["person"] * MULT if row["person"] > 0 else -1
        return ['\t\t\t\t<record id="olvl">', f'\t\t\t\t\t<string id="stage_name" value={quoteattr(row["stage_name"])}/>',
                f'\t\t\t\t\t<integer id="ratio" value="{row["ratio"]}"/>', f'\t\t\t\t\t<integer id="rrea" value="{row["rrea"]}"/>',
                f'\t\t\t\t\t<boolean id="cnst" value="{"true" if row["cnst"] else "false"}"/>',
                f'\t\t\t\t\t<large id="stid" value="{stid}"/>', "\t\t\t\t</record>"]

    def rec(row, body):
        return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                          f'\t\t\t<large id="db_unique_id" value="{row["club"] * MULT}"/>',
                          f'\t\t\t<unsigned id="property" value="{LEGEND_PROP[row["list"]]}"/>',
                          '\t\t\t<record id="new_value">', *body, "\t\t\t</record>",
                          '\t\t\t<integer id="version" value="3569"/>',
                          f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                          '\t\t\t<boolean id="is_client_field" value="true"/>', "\t\t</record>"])
    new, seen = [], set()
    rows = sorted(json.load(open(path, encoding="utf-8")), key=lambda r: -r["ratio"])
    for row in rows:
        own = row["person"] * MULT if row["person"] > 0 else None
        t = (person_by_name(names, first, row["stage_name"], row["club"]) if norm(row["stage_name"]) in by_name
             else None) or (own if own in names else None)
        if t is None:
            continue
        fy = first.get((t, row["club"]))
        if (row["club"], row["list"], t) in seen:          # same person twice (Candela, Roma icons 70 and 60)
            new.append(rec(row, ['\t\t\t\t<integer id="lsop" value="2"/>', *olvl(row)]))
            stats[f"club {row['list']}s: deleted (same person twice, lower ratio)"] += 1
            continue
        seen.add((row["club"], row["list"], t))
        if fy is not None and fy >= LEGEND_SINCE:
            new.append(rec(row, ['\t\t\t\t<integer id="lsop" value="2"/>', *olvl(row)]))
            stats[f"club {row['list']}s: deleted (joined the club from {LEGEND_SINCE}/{LEGEND_SINCE % 100 + 1:02d} on)"] += 1
        elif t != own:
            new.append(rec(row, ['\t\t\t\t<unsigned id="id" value="1937008996"/>', '\t\t\t\t<record id="value">',
                                 f'\t\t\t\t\t<large id="Pers" value="{t}"/>', f'\t\t\t\t\t<integer id="DBID" value="{t & 0xFFFFFFFF}"/>',
                                 "\t\t\t\t</record>", '\t\t\t\t<integer id="lsop" value="1"/>', *olvl(row)]))
            stats[f"club {row['list']}s: linked to the file's person"] += 1
    return new


RELATION_LISTS = {"Cfvp": False, "Cdsp": True}     # list → is_client_field (editor sample italy_fm24_favorite_person_deleted)


def relation_clears(country, out, stats):
    """Club favourite / disliked persons (Cfvp / Cdsp): FM24's rows are mostly post-2003 persons (Mourinho,
    Zaniolo, Donnarumma - some absent from the retro world; user 2026-12-12), no internal 2003 source (FM19 /
    FM23 bases are recent too) and FM24's rows are not located in server_db → cleared for every roster club
    the port does not rebuild them for (the port writes none for Italy)."""
    clubs = roster_clubs(country)
    touched = set()
    for r in out:
        m = re.search(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                      r'<unsigned id="property" value="(\d+)"', r[:400])
        if m and 'lsop" value="2"' not in r:
            touched.add((int(m.group(1)), int(m.group(2))))
    new = []
    for c in sorted(clubs):
        for name, client in RELATION_LISTS.items():
            prop = int.from_bytes(name.encode(), "big")
            if (c * MULT, prop) in touched:
                continue
            new.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                f'\t\t\t<large id="db_unique_id" value="{c * MULT}"/>', f'\t\t\t<unsigned id="property" value="{prop}"/>',
                '\t\t\t<record id="new_value">', '\t\t\t\t<unsigned id="id" value="1853322860"/>',
                '\t\t\t\t<integer id="lsop" value="3"/>', "\t\t\t</record>", '\t\t\t<integer id="version" value="3569"/>',
                f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                *(['\t\t\t<boolean id="is_client_field" value="true"/>'] if client else []), "\t\t</record>"]))
            stats[f"club {name} cleared"] += 1
    return new


def retired_number_deletes(country, stats):
    """FM24 retired numbers not retired in 2003/04 (Cren rows, exact olvl from editor samples →
    reference/2003/retired_numbers_<country>.json; Roma 6 / 10 / 16, Milan 3 / 9 / 21 - user 2026-12-12)."""
    path = os.path.join(DB.REF_DIR, f"retired_numbers_{country}.json")
    if not os.path.exists(path):
        return []
    new = []
    for c, rows in json.load(open(path, encoding="utf-8")).items():
        if c.startswith("_"):
            continue
        for row in rows:
            rsnp = ('\t\t\t\t\t<null id="rsnp"/>' if row["rsnp"] is None else
                    f'\t\t\t\t\t<record id="rsnp">\n\t\t\t\t\t\t<large id="Pers" value="{row["rsnp"]}"/>\n\t\t\t\t\t</record>')
            new.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                f'\t\t\t<large id="db_unique_id" value="{int(c) * MULT}"/>', '\t\t\t<unsigned id="property" value="1131570542"/>',
                '\t\t\t<record id="new_value">', '\t\t\t\t<integer id="lsop" value="2"/>', '\t\t\t\t<record id="olvl">', rsnp,
                f'\t\t\t\t\t<integer id="rsnn" value="{row["rsnn"]}"/>', f'\t\t\t\t\t<integer id="rsnr" value="{row["rsnr"]}"/>',
                "\t\t\t\t</record>", "\t\t\t</record>", '\t\t\t<integer id="version" value="3569"/>',
                f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', "\t\t</record>"]))
            stats["club retired numbers deleted (editor samples)"] += 1
    return new


def clear_finance_lists(country, out, stats):
    clubs = roster_clubs(country)
    have = set()
    for r in out:
        m = re.search(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                      r'<unsigned id="property" value="(\d+)"', r[:400])
        # a list the port already clears, or keeps / edits a row of (lsop 0/1: Coin of 3 clubs), is left as is
        if m and 'lsop" value="2"' not in r:
            have.add((int(m.group(1)), m.group(2)))
    new = []
    for c in sorted(clubs):
        for name, prop in FINANCE_CLEAR.items():
            if (c * MULT, prop) in have:
                continue
            new.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                                   f'\t\t\t<large id="db_unique_id" value="{c * MULT}"/>',
                                   f'\t\t\t<unsigned id="property" value="{prop}"/>', '\t\t\t<record id="new_value">',
                                   '\t\t\t\t<integer id="lsop" value="3"/>', "\t\t\t</record>",
                                   '\t\t\t<integer id="version" value="3569"/>',
                                   f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                                   "\t\t</record>"]))
            stats[f"club finance list {name} cleared (FM24 2023 rows)"] += 1
    return new


PCEX_ID = str(int.from_bytes(b"Pcex", "big"))
NRCJ_ID = str(int.from_bytes(b"NRCJ", "big"))


def contract_expiry_odvl(r, stats):
    """Contract expiry (Pcex) without an odvl fails on an FM24 person without a club contract (user's import
    2026-12-12: Leonardo, Giraldi - port directors); the editor writes odvl 1 Jan 1900 (sample above)."""
    if f'property" value="{PCEX_ID}"' in r[:400] and 'id="odvl"' not in r:
        stats["contract expiry: odvl 1900 added"] += 1
        return r.replace("\n\t\t</record>",
                         '\n\t\t\t<date id="odvl" day="1" month="1" year="1900" time="0"/>\n\t\t</record>')
    return r


WRITE_PNRS = False


def identity_records(country, out, stats):
    """Identity of the FM24-base persons of the file (fm24_identity.py → <country>_fm24_identity.json): the
    merge with the Empty Database creates the persons it deletes anew with only the fields the file carries
    (user's tests 2026-12-10: Montella without a name, Samuel / Dellas / Tomic / Chivu Italian, birth city
    wrong). Every field no record of the file sets is written with odvl = the same value (names test OK)."""
    path = DB.src(f"{country}_fm24_identity.json")
    if not os.path.exists(path):
        return []
    have, uids = set(), set()
    for r in out:
        m = re.search(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"', r[:400])
        if m and '"database_table_type" value="1"' in r[:120]:
            have.add((int(m.group(1)), m.group(2)))
            uids.add(int(m.group(1)))
    new = []
    # persons the file deletes (DELE): identity changes on them fail (user's import 2026-12-12: Rincón,
    # Berisha... 4 failed changes each)
    deleted = {u for u, prop in have if prop == "1145392197"}
    for pid, v in json.load(open(path, encoding="utf-8")).items():
        u = int(pid) * MULT
        if u not in uids or u in deleted:
            stats["identity: skipped, person deleted by the file"] += u in deleted
            continue
        for k, prop in IDENT_PROPS.items():
            if v.get(k) is None or (u, prop) in have:
                continue
            if k in ("Pnti", "Pcbi"):
                f = "Nnat" if k == "Pnti" else "city"
                val = (f'\t\t\t<record id="new_value">\n\t\t\t\t<unsigned id="id" value="1853322860"/>\n'
                       f'\t\t\t\t<integer id="{f}" value="{v[k]}"/>\n\t\t\t</record>')
                odvl = (f'\t\t\t<record id="odvl">\n\t\t\t\t<unsigned id="id" value="1868854892"/>\n'
                        f'\t\t\t\t<integer id="{f}" value="{v[k]}"/>\n\t\t\t</record>')
            else:
                val = f'\t\t\t<string id="new_value" value={quoteattr(v[k])}/>'
                odvl = f'\t\t\t<string id="odvl" value={quoteattr(v[k])}/>'
            rec = "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="1"/>',
                              f'\t\t\t<large id="db_unique_id" value="{u}"/>',
                              f'\t\t\t<unsigned id="property" value="{prop}"/>', val,
                              '\t\t\t<integer id="version" value="3569"/>',
                              f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                              odvl, "\t\t</record>"])
            new.append(to_fm24(rec))
            stats[f"identity (FM24 save): {k} written"] += 1
        # (FM19 fallback below)
        # second nationalities: NOT written. The merge keeps FM24's rows of the persons it re-creates (user's
        # Roma test 2026-12-12: Samuel got Spain twice, no failed change) - pnrs_row kept for a case that needs it
        if WRITE_PNRS and v.get("empty_db_deleted") and (u, PNRS_ID) not in have:
            for row in v.get("PNRs") or []:
                new += pnrs_row(u, row["nation"], row["ntin"])
                stats["identity (FM24 save): second nationalities added"] += 1
    new += identity_fm19(json.load(open(path, encoding="utf-8")), have, uids, deleted, stats)
    return new


IDENT_MAPS = {}


def identity_fm19(ident24, have, uids, deleted, stats):
    """Base persons of the file with no identity in the FM24 save (not in FM24 at all - Buffon 11133: the editor
    creates him on the first change, nameless "Registo não encontrado" - or not loaded in the save: Martins
    831776; user 2026-12-12): names from the FM19 save (same id); nationality / birth city from its indexes,
    mapped to ids by the persons both saves have (majority)."""
    f19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))
    maps = {}
    for k, ik in (("Pnti", "Pnti_index"), ("Pcbi", "Pcbi_index")):
        votes = collections.defaultdict(collections.Counter)
        for pid, v in ident24.items():
            x = f19.get(pid)
            if x and x.get(ik) is not None and v.get(k) is not None:
                votes[x[ik]][v[k]] += 1
        maps[k] = {i: c.most_common(1)[0][0] for i, c in votes.items()
                   if c.most_common(1)[0][1] >= 2 and c.most_common(1)[0][1] >= 0.8 * sum(c.values())}
    new = []
    for u in sorted(uids):
        pid = str(u // MULT)
        if u % MULT or pid in ident24 or u in deleted or u // MULT in ORPHAN_ABSENT or not (f19.get(pid) or {}).get("Psna"):
            continue
        x = f19[pid]
        vals = {"Pfna": x.get("Pfna"), "Psna": x.get("Psna"), "Pcna": x.get("Pcna"),
                "Pnti": maps["Pnti"].get(x.get("Pnti_index")), "Pcbi": maps["Pcbi"].get(x.get("Pcbi_index"))}
        for k, prop in IDENT_PROPS.items():
            if vals.get(k) in (None, "") or (u, prop) in have:
                continue
            if k in ("Pnti", "Pcbi"):
                f = "Nnat" if k == "Pnti" else "city"
                val = (f'\t\t\t<record id="new_value">\n\t\t\t\t<unsigned id="id" value="1853322860"/>\n'
                       f'\t\t\t\t<integer id="{f}" value="{vals[k]}"/>\n\t\t\t</record>')
                odvl = (f'\t\t\t<record id="odvl">\n\t\t\t\t<unsigned id="id" value="1868854892"/>\n'
                        f'\t\t\t\t<integer id="{f}" value="{vals[k]}"/>\n\t\t\t</record>')
            else:
                val = f'\t\t\t<string id="new_value" value={quoteattr(vals[k])}/>'
                odvl = f'\t\t\t<string id="odvl" value={quoteattr(vals[k])}/>'
            new.append(to_fm24("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="1"/>',
                f'\t\t\t<large id="db_unique_id" value="{u}"/>', f'\t\t\t<unsigned id="property" value="{prop}"/>', val,
                '\t\t\t<integer id="version" value="3569"/>',
                f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>', odvl, "\t\t</record>"])))
            stats[f"identity (FM19 save, not in the FM24 save): {k} written"] += 1
    stats["identity: FM19 nation / city index maps"] = len(maps["Pnti"]) * 10000 + len(maps["Pcbi"])
    IDENT_MAPS.update(maps)
    return new


def pnrs_row(u, nation, ntin):
    def rec(body):
        return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="1"/>',
                          f'\t\t\t<large id="db_unique_id" value="{u}"/>',
                          f'\t\t\t<unsigned id="property" value="{PNRS_ID}"/>', '\t\t\t<record id="new_value">',
                          *["\t\t\t\t" + x for x in body], "\t\t\t</record>",
                          '\t\t\t<integer id="version" value="3569"/>',
                          f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                          "\t\t</record>"])

    def olvl(n):
        return ['<record id="olvl">', f'\t<integer id="ntin" value="{n}"/>', '\t<null id="nation"/>', "</record>"]
    out = [rec(['<integer id="lsop" value="0"/>'])]
    if ntin != 80:
        out.append(rec([f'<unsigned id="id" value="{NTIN_COL}"/>', f'<integer id="value" value="{ntin}"/>',
                        '<integer id="lsop" value="1"/>', *olvl(80)]))
    out.append(rec([f'<unsigned id="id" value="{NATI_COL}"/>', '<record id="value">',
                    f'\t<large id="Nnat" value="{nation * MULT}"/>', f'\t<integer id="DBID" value="{nation}"/>',
                    "</record>", '<integer id="lsop" value="1"/>', *olvl(ntin)]))
    return out


BLANK = {"posi": 255, "play": 255, "wins": 255, "draw": 255, "lost": 255, "poin": 65535, "gfor": 65535, "gaga": 65535}


def club_history_records(country, base, stats):
    """Club league history (Clhs) of the seasons not played yet (year = season end >= 2004): FM24's rows of the
    division clubs and the clubs of the upper competitions, read from FM24's installed database (fm24_club_history.py → <country>_fm24_club_history.json).
    For those clubs the port's deletes of later seasons are kept only where they name an FM24 row (their olvl
    has the row's orde, the save does not); the others are dropped (they name FM19-FM23 rows FM24 lacks) and
    every FM24 row left gets a delete. Returns (port records filtered, new deletes)."""
    path = DB.src(f"{country}_fm24_club_history.json")
    if not os.path.exists(path):
        return base, []
    js = json.load(open(path))
    rebuild = {int(c) * MULT: e["keep"] for c, e in js.items() if "keep" in e}
    want = {int(c) * MULT: {H.row_key(r): r for r in e["delete"]} for c, e in js.items() if "keep" not in e}
    covered, kept = collections.defaultdict(set), []
    for r in base:
        if f'<unsigned id="property" value="{CLHS_ID}"/>' in r[:400] and int(UID_RE.search(r).group(1)) in rebuild:
            stats["club history: port records of rebuilt clubs dropped"] += 1
            continue
        if f'<unsigned id="property" value="{CLHS_ID}"/>' in r[:400] and 'lsop" value="2"' in r:
            u = int(UID_RE.search(r).group(1))
            y = re.search(r'id="year" value="(\d+)"', r)
            if y and int(y.group(1)) < DB.SEASON_END_YEAR:
                # the port deletes 5 played seasons (2002/03: Roma 8th, 49 pts - real; user's test 2026-12-10:
                # Roma's history ended in 2002) → kept in FM24
                stats["club history: port deletes of played seasons (2002/03) dropped"] += 1
                continue
            o = r[r.index('<record id="olvl">'):]
            v = {k: int(x) for k, x in re.findall(r'id="(\w+)" value="(-?\d+)"', o)}
            if u in want and v.get("year", 0) >= DB.SEASON_END_YEAR:
                k = tuple(v.get(c) for c in H.ROW_KEY)
                # two rows in one season (Acireale 2009 / 2010): the port's delete failed, ours (orde null) works
                # (user's imports 2026-12-12: orde null Sim, orde 1 / 2 Não) → ours
                two = sum(1 for r2 in want[u].values() if r2["year"] == v.get("year")) > 1
                # the stored row's team count too (Paternò 2010, Pizzighettone 2014: port 16, FM24 15 / 13 -
                # user's import 2026-12-12) - else ours, from FM24's row
                same = k in want[u] and want[u][k].get("teams") == v.get("maximum_number_teams")
                if same and k not in covered[u] and not two:
                    covered[u].add(k)
                    stats["club history: port deletes of FM24 rows kept"] += 1
                else:
                    stats["club history: port deletes of rows FM24 lacks dropped"] += 1
                    continue
        kept.append(r)
    # a club whose list the port clears (Cisco Roma 43460739: lsop 3, then our 5 deletes failed - user's import
    # 2026-12-12) needs no deletes
    cleared = {int(UID_RE.search(r).group(1)) for r in kept
               if f'<unsigned id="property" value="{CLHS_ID}"/>' in r[:400] and 'lsop" value="3"' in r}
    new = []
    for u, rows in want.items():
        if u in cleared:
            stats["club history: list cleared by the port, deletes skipped"] += len(rows)
            continue
        for k, row in rows.items():
            if k not in covered[u]:
                rec = port_history_to_fm24(H.delete_record(u // MULT, row))
                # blank columns (database: u8 255 / u16 65535) are null in the stored row (FM23 XML; Castel
                # di Sangro 2021 Eccellenza row, test 2026-12-11: the delete with 255 failed)
                rec = re.sub(r'<integer id="(posi|poin|play|wins|draw|lost|gfor|gaga)" value="(255|65535)"/>',
                             lambda m: f'<null id="{m.group(1)}"/>' if int(m.group(2)) == BLANK[m.group(1)]
                             else m.group(0), rec)
                if row.get("orde"):
                    # the database's own orde (fm24_club_history: u8 before teams); before 2026-12-12 the 2004/05
                    # and 2005/06 rows were sent in both forms, one failing (Reggina / Ancona, user's import)
                    rec = rec.replace('<null id="orde"/>', f'<integer id="orde" value="{row["orde"]}"/>')
                elif "orde" not in row and row["year"] in (2005, 2006):
                    new.append(new_random(rec.replace('<null id="orde"/>', '<integer id="orde" value="1"/>')))
                new.append(rec)
    stats["club history: FM24 rows deleted (FM24 database)"] = len(new)
    for u, rows in rebuild.items():
        new += [port_history_to_fm24(r) for r in H.build_records(u // MULT, rows)]
        stats["club history: cleared and rebuilt (played seasons of the club FM24 keeps them under)"] += 1
    return kept, new


def comp_history_records(country, stats):
    """Competition history (chst): deletes of the FM24 rows after the 2002/03 season, read from the FM24 save
    (fmretro.fm21_club_history → output/2003/src/<country>_save_comp_history.json: every FM24 row
    from 2001/02 on; 2022/23 rebuilt from the league history where the top three are known). The port's own
    deletes are FM19 rows (chsy = chey = year, chtf 0) and miss FM24's (season start = year - 1, chtf 4):
    Juventus 2004/05, 2011/12, 2014/15, 2015/16 and Napoli 2022/23 survived the Italy import (2026-12-08).
    Returns (records, competition uids whose port deletes are replaced, rows left to the user)."""
    path = DB.src(f"{country}_save_comp_history.json")
    if not os.path.exists(path):
        return [], set(), []
    out, comps, manual = [], set(), []
    data = json.load(open(path, encoding="utf-8"))
    # FM24 save rows of competitions the port's history never touches (Spain: Primera / Segunda Federacion)
    more = DB.ref("comp_history", f"{country}_save_rows.json")
    if os.path.exists(more):
        data.update(json.load(open(more, encoding="utf-8")))
    for c, e in data.items():
        comps.add(int(c) * MULT)
        # kept: seasons that started before the game's (2003/04 → season start 2003). FM24's year = season END
        # (Serie A 2004 = Milan, 2003/04) and the Supercoppa's season starts with the August match (2003 row,
        # chsy 2003, played after the game starts) → the season start chsy decides (user 2026-12-10: Serie A
        # showed a 2004 champion)
        first = DB.SEASON_END_YEAR - 1
        for r in e["delete"]:
            if r["chsy"] < first:
                continue
            rec = H.chst_delete_record(int(c), r)
            rec = re.sub(r'<integer id="stad" value="(\d+)"/>',
                         lambda m: f'<large id="stad" value="{int(m.group(1)) * MULT}"/>', rec)
            out.append(to_fm24(rec))
            stats["competition history: FM24 rows deleted"] += 1
        manual += [(int(c), r) for r in e["manual"] if r["chsy"] >= first]
    # the latest season (2022/23), absent from the save: the user's editor export (FM24 default database, the
    # rows deleted in the editor - exact FM24 rows: Serie B's play-off winner plwn, cup final venue and date)
    ed = DB.ref("comp_history", f"{country}_2022-23.xml")
    if os.path.exists(ed):
        done = {int(UID_RE.search(rec).group(1)) // MULT for rec in H.records(ed)}
        # a row rebuilt from the league history gives way to the editor's (Primera Division: the same row twice)
        out = [r for r in out if not (int(UID_RE.search(r).group(1)) // MULT in done
                                      and '<integer id="year" value="2023"/>' in r)]
        for rec in H.records(ed):
            out.append(re.sub(r'(<integer id="db_random_id" value=")\d+', lambda m: m.group(1) + str(
                random.randint(1, 999_999_999)), rec.rstrip("\n")))
            stats["competition history: FM24 rows deleted (editor export, 2022/23)"] += 1
        manual = [(c, r) for c, r in manual if not (c in done and r["year"] == 2023)]
    return out, comps, manual


COUNTRY = None
_TYPES = {}


def save_type(pid):
    """A person's record type in the port's game (FM23 save), else in the FM19 save: 1 non-player, 2 player,
    5 stub, 16 deleted; None when in neither."""
    if not _TYPES:
        for path in (DB.src("fm19_save_persons.json"), DB.src(f"{COUNTRY}_fm23_persons.json")):
            if os.path.exists(path):
                _TYPES.update({int(k): v.get("rtype") for k, v in json.load(open(path, encoding="utf-8")).items()})
        _TYPES.update({p: 2 for p in COPIED_PERSONS if p in _TYPES})
    return _TYPES.get(pid)


FM13_SHIFT = 20                                   # file birth dates = real + 20 years


PDCN_ID = 1348756334      # 'Pdcn' days in club / nation (list)


def days_in_nation_clears(out, stats):
    """'Dias no Clube/País' emptied for every 2003/04 person of the file (game type 1 / 2) the FM19 original
    does not already clear (user 2026-12-15: FM24 keeps the real career up to 2023 - Pirlo: United States 1,091,
    Juventus Next Gen 335, Fatih Karagümrük 353). Persons with any Pdcn record of their own are left as they are."""
    rx = re.compile(r'<integer id="database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                    r'<unsigned id="property" value="(\d+)"')
    persons, has = set(), set()
    for r in out:
        m = rx.search(r[:400])
        if m:
            persons.add(int(m.group(1)))
            if int(m.group(2)) == PDCN_ID:
                has.add(int(m.group(1)))
    res = []
    for u in sorted(persons - has):
        k = u // MULT if u % MULT == 0 else u
        if save_type(k) in (1, 2):
            res.append(clear_record(u, PDCN_ID))
    stats["days in club / nation emptied (FM24's post-2003 values)"] = len(res)
    return res


# (person uid, team, competition) → year of an achievement FM19 holds without one (user 2026-12-22)
ACHIEVEMENT_YEARS = {
    (4200618 * MULT, 796, 150783): 1998,    # Salgado: under-21 title with Spain, year of his team-mates' rows
}                                           # (Casillas's cup final with Porto, after 2003, is dropped)

ATTRIBUTE_RESET_CLUBS = {1100}      # Roma (user 2026-12-16)


def attribute_reset(country, out, stats):
    """Every attribute (technical / mental / physical, hidden, feet) of the players of ATTRIBUTE_RESET_CLUBS written
    explicitly (user 2026-12-16): manual edits saved into the user's editor database became its default, and an
    attribute the file does not name keeps the edited value on import. Attributes the file already writes are left
    as they are; the others get the FM23 save's value (<country>_fm23_persons.json and, for the port-created
    persons, <country>_fm23_created_persons.json; 1-100 → 1-20, the port's
    ability scale - merge_rules: attributes from FM23). Runs before fm13_records, whose REPLACE fields (hidden
    attributes, feet) then win. The save's shift (save_attributes) is taken out of the CA-weighted ones where the
    file's own values give it, i.e. most of them agree (2026-12-22: 15 youngsters came out 1-4 points low - Cerci,
    Scurto, De Martino)."""
    from fmretro import person_builder as PB
    p23 = json.load(open(DB.src(f"{country}_fm23_persons.json"), encoding="utf-8"))
    pc = DB.src(f"{country}_fm23_created_persons.json")             # port-created persons (file uid keys)
    if os.path.exists(pc):
        p23.update(json.load(open(pc, encoding="utf-8")))
    key = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
    club, has = {}, {}
    for r in out:
        m = key.search(r[:400])
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        if prop == PCTI_ID:
            nv = r.split('<record id="new_value">', 1)[-1].split("</record>", 1)[0]
            t = re.search(r'<integer id="(?:DBID|Ttea)" value="(\d+)"', nv)
            club[u] = int(t.group(1)) if t and '<null id="new_value"/>' not in r else None
        elif fourcc(prop).startswith("PD"):
            v = re.search(r'id="new_value" value="(\d+)"', r)
            has[u, fourcc(prop)] = int(v.group(1)) if v else None
    res = []
    for u, c in club.items():
        if c not in ATTRIBUTE_RESET_CLUBS:
            continue
        k = str(u // MULT) if u % MULT == 0 else str(u)
        p = p23.get(k) or {}
        if p.get("rtype") != 2:
            continue
        b = PB.Builder(u)
        shifted = p.get("attributes_ca_shifted_1_100") or {}
        ds = collections.Counter(v - 5 * min(has[u, a], 20) for a, v in shifted.items()
                                 if v > 2 and a not in GK_ATTRIBUTES and has.get((u, a)))
        d, n = ds.most_common(1)[0] if ds else (0, 0)
        if n * 3 < sum(ds.values()) * 2:
            d = 0
        keeper = p.get("Pgoa") == 20
        for prop, v in shifted.items():
            if (u, prop) not in has:
                x = editor_value(prop, v, d, keeper) if d else None
                b.attribute(prop, x or PB.to20(v if prop in (KEEPER_LOW if keeper else GK_ATTRIBUTES) else v - d))
        for prop, v in (p.get("attributes_non_ca_1_100") or {}).items():
            if (u, prop) not in has:
                b.attribute(prop, PB.to20(v))
        if b.out and d:
            stats["attribute reset (Roma): players with the save's shift taken out"] += 1
        if b.out:
            stats["attribute reset (Roma): players"] += 1
            stats["attribute reset (Roma): attributes written (FM23 save)"] += len(b.out)
        res += [to_fm24(r) for r in b.out]
    return res


# port players who get the attributes the file does not name from the FM23 save (user 2026-12-22): Messi, Spain's list
# (output/2003/fm24/spain_save_attributes.md) less the 9 whose values nothing confirms, Italy's list
# (italy_save_attributes.md)
ATTRIBUTES_FROM_SAVE = {
    "spain": (
        7458500, 950349, 4209813, 7458272, 7458277, 1501170, 67010608, 7456688, 1501655, 7456721, 67011232,
        1504803, 67011213, 1510305, 1510602, 67006173, 7458309, 8051189, 67006488, 1512305, 1509231, 67018266,
        8085570,
    ),
    "italy": (
        827054, 3801503, 829683, 836980, 915688, 829890, 7982744, 7990880, 7989257, 7990132, 7990138, 7990442,
        1401013, 128834, 834420, 7988458, 1410956, 7990128, 43006356, 7988366, 7986987, 43000095, 1400814,
        43008540, 1408492, 43006340, 1414195, 1405268, 43002297, 1401054, 1400424, 1408691, 7991221, 1400634,
        1405604, 7983989, 1408602, 1411758, 7990034, 1400563, 1400830, 1400894, 1405155, 1400815, 43000153,
        1401450, 7988368, 7990240, 7990059, 1401008, 7990244, 1401377, 1412047, 1400836, 1408812, 1405060,
        1409791, 1414241, 1400488, 7990165, 1414504, 1410438, 1400937, 43006885, 1401069, 43006548, 1401363,
        43001205, 1400763, 43000080, 1400413, 1411024, 43006782, 43002866,
    ),
}
GK_ATTRIBUTES = {"PDhn", "PDae", "PDca", "PDcm", "PDkc", "PDth", "PDoo", "PDrf"}
KEEPER_LOW = {"PDcr", "PDdr", "PDfn", "PDls", "PDmr", "PDmv", "PDtk", "PDlt"}      # a goalkeeper's outfield skills


def editor_value(a, v, d, keeper):
    """Editor value of a CA-weighted attribute the save stores as v (shift d); None = off the grid or ambiguous."""
    if a in (KEEPER_LOW if keeper else GK_ATTRIBUTES):
        return max(1, v // 5) if v % 5 == 0 else None
    if v <= 2:
        return max(1, (2 - d) // 5)
    if keeper and d % 5 == 0 and a in ("PDcs", "PDfk", "PDpn"):
        return None                                     # shifted or not: both readings fit
    if (v - d) % 5 == 0:
        return max(1, min(20, (v - d) // 5))
    return v // 5 if keeper and v % 5 == 0 else None


def save_attributes(country, out, stats):
    """Visible attributes no record names, from the FM23 save, for ATTRIBUTES_FROM_SAVE. The save stores the
    CA-weighted ones as 5 x editor + d, d = one shift per player that fits them to his CA (Messi, CA 115: -22,
    the same on pace, agility, stamina, strength, against the port's own values) → d is read from the attributes
    the file names (all must agree) and taken out. Save values of 1-2 are cut off (editor value unknown, at most
    (2 - d) // 5): that maximum is written. Outfield players' goalkeeping attributes are stored without the
    shift; a goalkeeper's have it, but not his LOW ones. save - d must be a multiple of 5: a value off that grid
    was generated by the game and is not written. Hidden attributes and feet are left to the FM13 / FM07-08
    overlays, which run after this."""
    from fmretro import person_builder as PB
    p23 = json.load(open(DB.src(f"{country}_fm23_persons.json"), encoding="utf-8"))
    hidden = {"PDlf", "PDri", "PDcy", "PDdt", "PDim", "PDij", "PDvt"}
    key = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
    uids = {p * MULT for p in ATTRIBUTES_FROM_SAVE.get(country, ())}
    has = collections.defaultdict(dict)
    for r in out:
        m = key.search(r[:400])
        if m and int(m.group(1)) in uids and fourcc(m.group(2)).startswith("PD"):
            v = re.search(r'id="new_value" value="(\d+)"', r)
            has[int(m.group(1))][fourcc(m.group(2))] = int(v.group(1)) if v else None
    res = []
    for u, named in has.items():
        p = p23.get(str(u // MULT)) or {}
        shifted = p.get("attributes_ca_shifted_1_100") or {}
        d = {shifted[a] - 5 * min(v, 20) for a, v in named.items() if v and a not in GK_ATTRIBUTES
             and shifted.get(a, 0) > 2}
        if len(d) != 1:
            print(f"  attributes from the FM23 save: {u // MULT} skipped, no single shift ({sorted(d)})")
            continue
        d = d.pop()
        b = PB.Builder(u)
        keeper = p.get("Pgoa") == 20
        # the other role's skills are random in each game (Italy's list leaves them out; Spain's had them)
        skip = set() if country == "spain" else KEEPER_LOW if keeper else GK_ATTRIBUTES | {"PDec", "PDro", "PDtp"}
        for a, v in shifted.items():
            x = editor_value(a, v, d, keeper) if a not in named and a not in skip else None
            if x:
                b.attribute(a, x)
        for a, v in (p.get("attributes_non_ca_1_100") or {}).items():
            if a not in named and a not in hidden and a not in skip:
                b.attribute(a, PB.to20(v))
        stats["attributes from the FM23 save (ATTRIBUTES_FROM_SAVE): values"] += len(b.out)
        print(f"  attributes from the FM23 save: {u // MULT}, shift {d}, {len(b.out)} values")
        res += [to_fm24(r) for r in b.out]
    return res


POSITIONS = ("Pgoa", "Pdls", "Pdce", "Pdrs", "Pwbl", "Pwbr", "Pdmc", "Pmls", "Pmce", "Pmrs", "Paml", "Pamc", "Pamr",
             "Pace")


def positions_complete(out, stats):
    """Every player the file gives positions gets all 14 (user 2026-12-18): a position no source names is
    written 0 - otherwise it keeps FM24's value (Rui Costa, FM24 base: centre back from his 2023 record) or the
    editor's default for a created person (Emerson, Nakamura: a centre-back value). The last record of each
    position wins, so only missing ones are added. Non-players (last person type 1, else the game type) left
    out - FM24 refuses positions on them."""
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    pid = {prop_id(f): f for f in POSITIONS}
    has, tpl, ptyp = collections.defaultdict(set), {}, {}
    for r in out:
        m = key.search(r[:400])
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        if prop in pid:
            has[u].add(pid[prop])
            if '<integer id="new_value"' in r:
                tpl.setdefault(pid[prop], r)
        elif prop == PTYP_ID:
            t = re.search(r'<integer id="new_value" value="(\d+)"', r)
            if t:
                ptyp[u] = int(t.group(1))
    res = []
    for u, got in has.items():
        t = ptyp.get(u)
        if t is None:
            t = save_type(u // MULT if u % MULT == 0 else u)
        if t == 1:
            continue
        miss = [f for f in POSITIONS if f not in got and f in tpl]
        for f in miss:
            res.append(from_template(tpl[f], u, 0))
        if miss:
            stats["positions completed with 0: players"] += 1
            stats["positions completed with 0: values"] += len(miss)
    return out + res


# persons whose positions stay the port's 2003/04 ones - no FM13 / FM07-08 positions (user 2026-12-18): file keys
POSITIONS_FROM_PORT = {
    "1869285690301906018",      # Mancini (Roma): right winger in 2003/04; FM13 made him a striker
}


def fm0708_fill(country, data, stats):
    """FM07-08 overlay (user 2026-12-16, merge_rules.md): for each 2003/04 person, the field groups FM13 gives no
    value for (positions / feet / hidden all 0 or absent, no personality, no staff, no moves) take FM07-08's
    (<country>_fm0708.json, fm0708_reader.py) - only the fields FM07-08 names (a partial personality = those
    fields only); FM13's groups are kept as they are (Maldini: FM13 personality). Hidden attributes taken as
    FM07-08 has them, aged 4 years (user: Maldini's injury proneness 17). Exception: injury proneness from FM07-08
    also over FM13's (user 2026-12-18), but for persons born 1984 or later (user 2026-12-23). Positions of POSITIONS_FROM_PORT: neither source. Players, coaches and
    directors alike; staff attributes still only for 2003/04 non-players (fm13_records)."""
    path = DB.src(f"{country}_fm0708.json")
    if not os.path.exists(path):
        print(f"  FM07-08: {path} missing - run python -m retro2003.fm0708_reader {country}")
        return data
    f07 = json.load(open(path, encoding="utf-8"))
    merged = {k: dict(v) for k, v in data.items()}
    for k in POSITIONS_FROM_PORT:
        if (merged.get(k) or {}).pop("positions", None) is not None:
            stats["positions kept from the port (exception list)"] += 1
    for k, g in f07.items():
        if k in POSITIONS_FROM_PORT:
            g = {x: y for x, y in g.items() if x != "positions"}
        v = merged.setdefault(k, {})
        used = False
        pdij = (g.get("hidden") or {}).get("PDij")
        if pdij and (v.get("hidden") or {}).get("PDij") and (v.get("dob") or "") >= "1984":
            # born 1984 or later: FM13's (user 2026-12-23: Messi 14 in FM07-08, 5 in FM13 and the retro DB)
            stats["FM07-08: injury proneness left at FM13's (born 1984+)"] += v["hidden"]["PDij"] != pdij
            pdij = None
        if pdij and any(x for x in (v.get("hidden") or {}).values() if x) and v["hidden"].get("PDij") != pdij:
            # injury proneness: FM07-08 over FM13 (user 2026-12-18 - FM13 is 2012, veterans' values inflated:
            # Buffon 17 → 10, Nesta 19 → 9); the other hidden attributes stay FM13's
            v["hidden"] = dict(v["hidden"], PDij=pdij)
            stats["FM07-08: injury proneness over FM13"] += 1
        for grp in ("personality", "positions", "feet", "hidden", "staff"):
            mine = v.get(grp) or {}
            if g.get(grp) and not any(x for x in mine.values() if x) and not (grp == "personality" and mine):
                v[grp] = g[grp]
                stats[f"FM07-08: {grp} (persons)"] += 1
                used = True
        if g.get("moves") and not v.get("moves"):
            v["moves"] = g["moves"]
            stats["FM07-08: moves (persons)"] += 1
            used = True
        for f, x in (g.get("body") or {}).items():       # height / weight: FM07-08 over FM13 (user 2026-12-20:
            if x and v.get(f) != x:                       # 2007/08 is closer to 2003/04 than FM13's 2012)
                stats[f"FM07-08: {f} ({'over FM13' if v.get(f) else 'FM13 has none'})"] += 1
                v[f] = x
                v.setdefault("_body07", []).append(f)
                used = True
        stats["FM07-08: persons"] += used
    return merged


def fm0708_body_review(country, used, stats):
    """FM07-08 pairs matched by name + birth date whose height / weight the build writes (user 2026-12-20: list
    only what reaches the XML) - a section appended to fm0708_reader's review list; REJECTED marks there are
    read back by the reader like its own rows (the pair then stays listed as REJECTED by the reader)."""
    md = DB.out(f"{country}_fm0708_matches.md")
    if not os.path.exists(md):
        return
    head = "## Height / weight written from FM07-08 (name + birth date pairs)"
    text = open(md, encoding="utf-8").read().split("\n" + head)[0].rstrip("\n")
    listed = {c[1].strip() for c in (l.split("|") for l in text.splitlines()) if len(c) > 2}
    f07 = json.load(open(DB.src(f"{country}_fm0708.json"), encoding="utf-8"))
    from retro2003 import fm13_db_reader as X
    fp = {str(u // MULT) if u % MULT == 0 else str(u): d for u, d in X.file_persons(country).items()}
    rows = []
    for k, vals in used.items():
        g = f07.get(k) or {}
        if g.get("match", "id") == "id" or k in listed:
            continue
        f, s, c, dob = fp.get(k, (None, None, None, None))
        what = ", ".join(f"{'height' if p == 'Phes' else 'weight'} {x}" for p, x in sorted(vals.items()))
        rows.append(f"| {k} | {' '.join(x for x in (f, s or c) if x)} | {g.get('fm0708_uid')} | {dob} | | {what} |")
    stats["FM07-08 review: height / weight pairs listed"] = len(rows)
    if rows:
        text += "\n\n" + head + "\n\n| File key | Name | FM07-08 uid | Birth date | Review | Value written |\n" \
                "|---|---|---|---|---|---|\n" + "\n".join(sorted(rows, key=lambda r: r.split("|")[2])) + "\n"
    open(md, "w", encoding="utf-8").write(text + "\n")


def fm13_records(country, out, stats):
    """FM13 late overlay (user 2026-12-13, merge_rules.md): REPLACE fields - personality, positions, feet,
    staff attributes and staff CA / PA (non-players in 2003/04: the port's / FM19's game type 1), preferred
    moves ADDED (a true set per FM13 move; FM24's / the port's moves stay),
    hidden attributes (consistency, dirtiness, important matches, injury proneness, versatility) and the birth
    day where FM13 differs on a first name + surname + year match - from <country>_fm13.json
    (fm13_db_reader.py, FM13 database 13.3). The file's records of those properties for the person are dropped,
    one set record with the FM13 value is written (template = any record of the property). Scales: all 1-20
    in the file; FM13 personality / position 0 written as 0 (user 2026-12-15: the game draws the personality value
    at start; a position 0 shows 0)."""
    path = DB.src(f"{country}_fm13.json")
    if not os.path.exists(path):
        print(f"  FM13: {path} missing - run fm13_db_reader.py {country}")
        return out
    data = fm0708_fill(country, json.load(open(path, encoding="utf-8")), stats)
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    # birth date as the file has it before this pass (the reader matches against the built file, so its
    # own "day differs" flag is empty once a build has applied FM13's dates)
    dob_now, ptyp_last = {}, {}
    # height / weight (user 2026-12-20): FM07-08's (else FM13's) only for persons the file creates and writes
    # no value for - FM19 / FM23 / FM24 values are never replaced
    created, has_body, body07 = set(), set(), {}
    for r in out:
        m = key.search(r[:400])
        if m and m.group(2) in (prop_id("Phes"), prop_id("Pwes")):
            has_body.add((int(m.group(1)), fourcc(m.group(2))))
        elif f'<unsigned id="property" value="{ADDR_ID}"' in r:
            created.add(int(re.findall(r'id="db_unique_id" value="(\d+)"', r)[-1]))
    for r in out:
        if f'"property" value="{prop_id("Ptyp")}"' in r[:400]:
            m = re.search(r'<large id="db_unique_id" value="(\d+)"', r)
            t = re.search(r'<integer id="new_value" value="(\d+)"', r)
            if m and t:
                ptyp_last[int(m.group(1))] = int(t.group(1))
        if f'"property" value="{prop_id("Pdob")}"' in r[:400]:
            m = re.search(r'<large id="db_unique_id" value="(\d+)"', r)
            dm = re.search(r'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"', r)
            if m and dm:
                dob_now[int(m.group(1))] = (int(dm.group(3)), int(dm.group(2)), int(dm.group(1)))
    new = {}
    for k, v in data.items():
        u = int(k) * MULT if int(k) < 2 ** 32 else int(k)
        vals = {}
        # 0 written as 0 (user 2026-12-15): personality 0 = the game draws a value at start (Totti's adaptability);
        # position 0 = none, shown 0 in the game (1 showed as 1 in the editor)
        for f, x in (v.get("personality") or {}).items():
            vals[f] = x
        if v.get("positions") and any(v["positions"].values()):
            vals.update(v["positions"])
        if v.get("feet") and any(v["feet"].values()):
            vals.update({f: max(1, x) for f, x in v["feet"].items()})
        if v.get("hidden") and any(v["hidden"].values()):
            vals.update({f: max(1, x) for f, x in v["hidden"].items()})
        if v.get("staff") and save_type(int(k)) == 1:      # staff attributes: non-players in 2003/04 only
            if ptyp_last.get(u) == 2:
                # the file makes him a player (its last Ptyp wins in the editor): staff values fail on a pure
                # player (user's import 2026-12-16: Aladino Valoti, staff attributes / CA / PA "Não")
                stats["FM13: staff left out, the file's person type is player"] += 1
            else:
                vals.update(v["staff"])
                stats["FM13: staff (non-players)"] += 1
        for f in v.get("moves") or []:                    # preferred moves: ADD (union) - a true set per move
            vals[f] = True
        if v.get("dob") and u in dob_now:              # matched on name + year: a different day is FM13's fix
            y, mo, d = map(int, v["dob"].split("-"))
            if dob_now[u] != (y + FM13_SHIFT, mo, d):
                vals["Pdob"] = ["date", y + FM13_SHIFT, mo, d]
        if u in created:
            for f in ("Phes", "Pwes"):
                if v.get(f) and (u, f) not in has_body:
                    vals[f] = v[f]
                    stats[f"FM07-08 / FM13: {f} filled (created persons)"] += 1
                    if f in v.get("_body07", ()):
                        body07.setdefault(k, {})[f] = v[f]
        if vals:
            new[u] = vals
    names = {f for vals in new.values() for f in vals}
    pid = {prop_id(f): f for f in names}
    tpl, kept = {}, []
    for r in out:
        m = key.search(r[:400])
        if m and m.group(2) in pid:
            tpl.setdefault(pid[m.group(2)], r)
            if int(m.group(1)) in new and pid[m.group(2)] in new[int(m.group(1))]:
                stats["FM13: replaced record dropped"] += 1
                continue
        kept.append(r)
    # a property with no record in the file: a record of its family (PM* boolean, ND* integer) with the
    # property id swapped
    for f in names - set(tpl):
        fam = next((tpl[g] for g in sorted(tpl) if g[:2] == f[:2]
                    and ('<boolean id="new_value" value="true"' in tpl[g] or f[:2] != "PM")), None)
        if fam:
            tpl[f] = re.sub(r'(<unsigned id="property" value=")\d+', lambda m: m.group(1) + prop_id(f), fam, count=1)
    for u, vals in new.items():
        for f, x in vals.items():
            if f not in tpl:
                stats[f"FM13: no template for {f}"] += 1
                continue
            rec = from_template(tpl[f], u, x)                # templates are final (FM24) records
            if x is True:
                rec = re.sub(r'<boolean id="new_value" value="\w+"', '<boolean id="new_value" value="true"', rec)
                rec = re.sub(r'<boolean id="odvl" value="\w+"', '<boolean id="odvl" value="false"', rec)
            kept.append(rec)
            stats["FM13: values written"] += 1
        stats["FM13: persons"] += 1
    stats["FM13: birth days fixed"] = sum("Pdob" in v for v in new.values())
    # the dates before the fix, for the readers: a wrong pair once wrote its own birth date into the file and was
    # "exact" in the next reading (75 persons, 2026-12-23)
    json.dump({str(u): "%04d-%02d-%02d" % (dob_now[u][0] - FM13_SHIFT, *dob_now[u][1:]) for u, v in new.items() if "Pdob" in v},
              open(DB.src(f"{country}_original_dob.json"), "w", encoding="utf-8"), indent=0)
    fm0708_body_review(country, body07, stats)
    kept += fm13_club_relations(country, data, kept, stats)
    return kept


FUTURE_COACH_CUT_2003 = 1973      # real birth year: 30+ in 2003/04 (user 2026-12-15; 2001/02 work: 1971)


def future_coaches(country, out, stats):
    """Future coaches / directors (user 2026-12-15, the 2001/02 rule on FM13 + FM24): persons who are players in
    2003/04 (the port's / FM19's game type 2) with a club job other than player
      - in FM13 (2012, fm13_db_reader 'job'): coaching job and born <= 1973 → group A: player AND non-player
        (Ptyp 3) with FM13's staff attributes and staff CA / PA, + job preference 20 - only when FM13 has the staff
        CA / PA (user 2026-12-16: Davids had 3 attributes and no CA / PA; without it → B); younger → B: job
        preference 20 only; other job (director, scout, youth director) → C: job preference 20
      - no job in FM13 (player or none in 2012): the FM24 job (2023, fm24_save_relations.py) → B / C, job
        preference only (Pirlo, Nesta, Gattuso)
    and 2003/04 non-players (type 1) with an FM13 job → S: that job's preference 20. Job codes 21 and 5 (unknown;
    Rizzo / Lang, Kallon) left out; 17 (Davids, player-manager at Barnet in 2012) = manager. FM13 players with a
    staff record but no club in 2012 left out (job unknown)."""
    from fmretro import person_builder as PB
    pref = {**PB.JOB_PREFERENCE, 17: "PPmn"}
    coaching = PB.COACHING_JOBS | {17}
    p13 = DB.src(f"{country}_fm13.json")
    if not os.path.exists(p13):        # a new country's first build: fm13_db_reader matches against its output
        return []
    data = json.load(open(p13, encoding="utf-8"))
    jp = DB.src(f"{country}_fm24_jobs.json")
    jobs24 = json.load(open(jp, encoding="utf-8")) if os.path.exists(jp) else {}
    res = []
    for k, v in data.items():
        u = int(k) * MULT if int(k) < 2 ** 32 else int(k)
        t = save_type(int(k))
        j13 = v.get("job") if v.get("job") not in (None, 1) else None
        b = PB.Builder(u)
        if t == 1:
            if j13 in pref:
                b.integer(pref[j13], 20, 0)
                stats["future coaches: S (2003/04 non-player, FM13 job preference)"] += 1
        elif t == 2:
            if j13 in coaching:
                born = int(v["dob"][:4]) if v.get("dob") else 9999
                if born <= FUTURE_COACH_CUT_2003 and "Ncra" in (v.get("staff") or {}):   # CA / PA required (user 2026-12-16)
                    b.integer("Ptyp", 3, 2)
                    for prop, x in v["staff"].items():
                        b.integer(prop, x, 0)
                    group = "A"
                else:
                    group = "B"
                b.integer(pref[j13], 20, 0)
            elif j13 in pref:
                b.integer(pref[j13], 20, 0)
                group = "C"
            elif j13 is None and jobs24.get(k, {}).get("job") in pref:
                j = jobs24[k]["job"]
                b.integer(pref[j], 20, 0)
                group = "B" if j in coaching else "C"
                stats["future coaches: job from FM24 (2023)"] += 1
            else:
                group = None
            if group:
                stats[f"future coaches: group {group}"] += 1
        res += [to_fm24(r) for r in b.out]
    return res


def fm13_club_relations(country, data, out, stats):
    """FM13 favourite / disliked clubs (Pfvc / Pdsc) ADDED (user 2026-12-15: person relations NOT taken from
    FM13 - they describe 2012: Totti dislikes Cassano and Capello, his 2003 team-mate and coach). A club FM24
    already holds for the person (<country>_fm24_relations.json, fm24_save_relations.py) keeps FM24's row and level
    (the level sets failed in the editor, 2026-12-16); a club the file already adds (port /
    FM19) is left as the file has it; a disliked club that is the person's 2003/04 club is left out."""
    from fmretro import person_builder as PB
    path = DB.src(f"{country}_fm24_relations.json")
    if not os.path.exists(path):
        print(f"  FM13 clubs: {path} missing - run fm24_save_relations.py <FM24 save> {country}")
        return []
    fm24 = json.load(open(path, encoding="utf-8"))
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    lists = {prop_id("Pfvc"): "Pfvc", prop_id("Pdsc"): "Pdsc"}
    pcti = prop_id("Pcti")
    in_file, deleted, club = set(), set(), {}
    for r in out:
        m = key.search(r[:400])
        if not m:
            continue
        u = int(m.group(1))
        if m.group(2) in lists:
            for c in re.findall(r'<(?:integer|large) id="Cclu" value="(\d+)"', r):
                c = int(c) // MULT if int(c) >= 2 ** 32 else int(c)
                (deleted if 'lsop" value="2"' in r else in_file).add((u, lists[m.group(2)], c))
        elif m.group(2) == pcti:
            d = re.search(r'<integer id="DBID" value="(\d+)"', r) or re.search(r'<large id="Ttea" value="(\d+)"', r)
            if d:
                club[u] = int(d.group(1)) // MULT if int(d.group(1)) >= 2 ** 32 else int(d.group(1))
    res = []
    for k, v in data.items():
        rows = [x for x in v.get("relations") or [] if x["list"] in ("Pfvc", "Pdsc")]
        if not rows:
            continue
        u = int(k) * MULT if int(k) < 2 ** 32 else int(k)
        have = {(x["list"], x["club"]): x for x in fm24.get(k, []) if (u, x["list"], x["club"]) not in deleted}
        b = PB.Builder(u)
        for x in rows:
            if x["list"] == "Pdsc" and club.get(u) == x["club"]:
                stats["FM13 clubs: disliked = own 2003/04 club, left out"] += 1
                continue
            if (u, x["list"], x["club"]) in in_file:
                stats["FM13 clubs: already added by the file, left"] += 1
                continue
            old = have.get((x["list"], x["club"]))
            if old:
                # no level set on FM24's row (user's import 2026-12-16: Sicignano's 5 sets "Não" - the rows read
                # from the FM24 save do not match the database rows exactly); FM24's level stays
                stats["FM13 clubs: club FM24 already holds, FM24's level kept" if old["leve"] != x["leve"]
                      else "FM13 clubs: same as FM24"] += 1
                continue
            b.list_row(x["list"], {"club": x["club"], "leve": x["leve"]}, last=("club",))
            stats[f"FM13 clubs: {x['list']} added"] += 1
        res += [to_fm24(r) for r in b.out]
    return res


def manual_edits(country, out, stats):
    """The user's manual edits in the FM24 editor (editor_edits.py → reference/2003/manual_edits/<country>.csv),
    applied LAST: the user's value wins over the port, FM19 and FM13 (2026-12-16). Replace, as fm13_records: the
    file's records of the property for the person are dropped, one set record with the value is written."""
    import csv
    path = DB.ref("manual_edits", f"{country}.csv")
    if not os.path.exists(path):
        return out
    new = collections.defaultdict(dict)
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if "--no-manual-edits" in sys.argv and ".xml" in row["edited_file"]:
                stats["manual edits: not applied (--no-manual-edits)"] += 1
                continue
            new[int(row["uid"])][row["property"]] = (row["value"], row["type"])
    pid = {prop_id(p): p for vals in new.values() for p in vals}
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    tpl, kept, present = {}, [], set()
    for r in out:
        m = key.search(r[:400])
        if m:
            present.add(int(m.group(1)))
            if m.group(2) in pid:
                tpl.setdefault(pid[m.group(2)], r)
                if pid[m.group(2)] in new.get(int(m.group(1)), {}):
                    stats["manual edits: replaced record dropped"] += 1
                    continue
        kept.append(r)
    for u, vals in new.items():
        if u not in present:
            stats["manual edits: person not in the file (skipped)"] += 1
            continue
        for p, (x, typ) in vals.items():
            if p not in tpl:
                stats[f"manual edits: no template for {p}"] += 1
                continue
            if typ == "boolean":
                rec = from_template(tpl[p], u, 0)
                rec = re.sub(r'<boolean id="new_value" value="\w+"', f'<boolean id="new_value" value="{x}"', rec)
                rec = re.sub(r'<boolean id="odvl" value="\w+"', '<boolean id="odvl" value="false"', rec)
            else:
                rec = from_template(tpl[p], u, x)
            kept.append(rec)
            stats["manual edits: values written"] += 1
        stats["manual edits: persons"] += 1
    return kept


CONTRACT_PROPS = {prop_id(x) for x in ("Pcti", "PCJO", "Pcjd", "Pcex", "Pcsd", "Pcwg", "Psnu", "Ppsq", "PCNj", "Pces")}


def absent_club_persons(out):
    """{person uid: club id} of the persons whose last club (Pcti) is a club the FM24 database lacks and the file
    does not create; club ids of FM24 from output/2003/src/fm24_club_ids.json (retro2003.fm24_save_relations).
    None when that json is missing."""
    path = DB.src("fm24_club_ids.json")
    if not os.path.exists(path):
        return None
    fm24 = set(json.load(open(path, encoding="utf-8")))
    created = {int(u) & 0xFFFFFFFF for r in out if f'value="{ADDR_ID}"' in r[:400] for u in UID_RE.findall(r)[-1:]}
    key = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
    last = {}
    for r in out:
        m = key.search(r[:400])
        if m and m.group(2) == PCTI_ID:
            nv = r.split('<record id="new_value">', 1)[-1].split("</record>", 1)[0]
            t = re.search(r'<integer id="(?:DBID|Ttea)" value="(\d+)"', nv)
            last[int(m.group(1))] = int(t.group(1)) if t and '<null id="new_value"/>' not in r else None
    return {u: c for u, c in last.items() if c and c not in fm24 and c not in created}


def existing_created_clears(out, stats):
    """Persons the port creates (ADDR) under a base id FM24 already holds (retired in FM23's base, alive in
    FM24's: the Empty Database deletes them - empty_db_deleted.json; Italy 277, Obafemi Martins 831776). The
    creation does nothing: FM24's player history (to 2020), non-player history and achievements stay under the
    port's rows (user 2026-12-20). Their three lists are cleared right after the ADDR, as for the other persons
    FM24 holds; the port's own clears / row deletes of those lists are dropped (the clear already emptied them)."""
    gone = {int(x) for x in json.load(open(DB.src("empty_db_deleted.json")))}
    lists = (PLHS_ID, PNPH_ID, PACL_ID)
    who = set()
    for r in out:
        if f'value="{ADDR_ID}"' in r[:400]:
            u = int(UID_RE.findall(r)[-1])
            if u % MULT == 0 and u // MULT in gone:
                who.add(u)
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    # the clears go right after the person's type (Ptyp), which must stay his first change (person_check: the
    # merge drops a person the Empty Database deletes whose first change is not his type); after the ADDR when
    # he has no type record
    has_type = set()
    for r in out:
        m = key.search(r[:400])
        if m and m.group(2) == PTYP_ID:
            has_type.add(int(m.group(1)))
    res, done = [], set()
    for r in out:
        m = key.search(r[:400])
        if m and int(m.group(1)) in who and m.group(2) in lists and re.search(r'lsop" value="[23]"', r):
            stats["port-created persons FM24 holds: port clears / deletes dropped"] += 1
            continue
        res.append(r)
        is_addr = f'value="{ADDR_ID}"' in r[:400]
        u = int(UID_RE.findall(r)[-1]) if is_addr else (int(m.group(1)) if m else None)
        if u in who and u not in done and ((m and m.group(2) == PTYP_ID) or (is_addr and u not in has_type)):
            done.add(u)
            res.extend(clear_record(u, p) for p in lists)
            stats["port-created persons FM24 holds: lists cleared"] += 1
    return res


def fm24_club_rows(country, out, persons, cleared, stats):
    """{person: records}: FM24's favourite / disliked clubs (<country>_fm24_relations.json) of the persons the Empty
    Database deletes, written into the file behind a clear of the list. The editor shows FM24's rows, but the merge
    keeps only what the file writes (Ronaldo and Messi without their clubs in game; merged Italy save: 0 of 1,495
    rows only FM24 had, user 2026-12-23). They go in front of the file's own rows of the list, whose sets and
    deletes then find the same list as in FM24. A disliked club that is the person's 2003/04 club is left out."""
    from fmretro import person_builder as PB
    path = DB.src(f"{country}_fm24_relations.json")
    if not os.path.exists(path):
        return {}
    pcti, club, deleted = prop_id("Pcti"), {}, set()
    for r in out:
        if f'"property" value="{DELE_ID}"' in r[:400]:
            deleted.add(int(UID_RE.search(r).group(1)))
        elif f'"property" value="{pcti}"' in r[:400]:
            u = int(UID_RE.search(r).group(1))
            d = re.search(r'<integer id="DBID" value="(\d+)"', r) or re.search(r'<(?:large|integer) id="Ttea" value="(\d+)"', r)
            if u in persons and d:
                club[u] = int(d.group(1)) // MULT if int(d.group(1)) >= 2 ** 32 else int(d.group(1))
    res = {}
    for k, rows in json.load(open(path, encoding="utf-8")).items():
        u = int(k) * MULT if int(k) < 2 ** 32 else int(k)
        if u not in persons or u in deleted:
            continue
        recs = []
        for lst in ("Pfvc", "Pdsc"):
            mine = [x for x in rows if x["list"] == lst]
            if not mine or (u, prop_id(lst)) in cleared:
                continue
            b = PB.Builder(u)
            for x in mine:
                if lst == "Pdsc" and club.get(u) == x["club"]:
                    stats["FM24 clubs: disliked = own 2003/04 club, left out"] += 1
                    continue
                row = {"club": x["club"], "leve": x["leve"]}
                if lst == "Pfvc" and x["rrea"]:
                    row["rrea"] = x["rrea"]
                b.list_row(lst, row, last=("club",))
                stats[f"FM24 clubs: {lst} row written (the merge loses FM24's)"] += 1
            recs += [clear_record(u, prop_id(lst))] + [to_fm24(r) for r in b.out]
        if recs:
            res[u] = recs
            stats["FM24 clubs: persons"] += 1
    return res


def fm24_list_clears(country, out, stats):
    """Lists the merge brings back from FM24 for the persons kept under an FM24 id (the Empty Database deletes them,
    the merge re-creates them with FM24's list rows - a career up to 2023), cleared where the port does not clear
    them; right after the person's type (Ptyp), else after his ADDR, else after his first record. An empty FM24
    list gives a 'Lista limpa' failure at import (noise).
    - retirements (PErt, editor 'Reformas': type, date): FM24's rows are real dates before the game start, so the
      game retires them - Obafemi Martins (player retirement 30/6/2023) missing in game; Inzaghi / Legrottaglie
      (FM24 coaches) players in 2003/04 (user 2026-12-21). Every such person.
    - languages (PElg): Martins' Chinese / German / Russian / Spanish (user 2026-12-21, A). Every such person; the
      port's / FM19's rows written after the clear stay.
    - favourite / disliked clubs (Pfvc / Pdsc) of the persons absent from the FM24 save (retired in FM24, their
      rows unknown to favourite_club_duplicates - Martins had Inter twice; user 2026-12-21, B)."""
    gone = {int(x) for x in json.load(open(DB.src("empty_db_deleted.json")))}
    idp = DB.src(f"{country}_fm24_identity.json")
    in_save = set(json.load(open(idp, encoding="utf-8"))) if os.path.exists(idp) else None
    lists_all = [prop_id("PErt"), prop_id("PElg")]
    lists_absent = [prop_id("Pfvc"), prop_id("Pdsc")]
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    persons, cleared, has_type, created = set(), set(), set(), set()
    for r in out:
        if f'value="{ADDR_ID}"' in r[:400]:
            created.add(int(UID_RE.findall(r)[-1]))
            continue
        m = key.search(r[:400])
        if not m:
            continue
        u = int(m.group(1))
        if u % MULT == 0 and u // MULT in gone:
            persons.add(u)
            if re.search(r'lsop" value="3"', r):
                cleared.add((u, m.group(2)))
            if m.group(2) == PTYP_ID:
                has_type.add(u)
    todo, clubs = {}, fm24_club_rows(country, out, persons, cleared, stats)
    for u in persons:
        props = lists_all + (lists_absent if in_save is not None and str(u // MULT) not in in_save else [])
        props = [p for p in props if (u, p) not in cleared]
        if props or u in clubs:
            todo[u] = props
    res, done = [], set()
    for r in out:
        is_addr = f'value="{ADDR_ID}"' in r[:400]
        m = None if is_addr else key.search(r[:400])
        u = int(UID_RE.findall(r)[-1]) if is_addr else (int(m.group(1)) if m else None)
        before = m is not None and u in todo and u not in done and u not in has_type and u not in created
        if not before:
            res.append(r)
        if u in todo and u not in done and ((m and m.group(2) == PTYP_ID) or (is_addr and u not in has_type)
                                            or before):
            done.add(u)
            for p in todo[u]:
                res.append(clear_record(u, p))
                stats[f"FM24 lists cleared ({fourcc(p)}): persons under an FM24 id"] += 1
            res.extend(clubs.get(u, ()))
        if before:
            res.append(r)          # no type / creation record: the clears go before his first record
    return res


def language_ops_after_clear(out, stats):
    """The port's language (PElg) row deletes and proficiency edits name rows of the base list; after the list's
    clear they always fail (user's Spain import 2026-12-22: Roberto Carlos 3, Beckham 2...). A delete is dropped; an
    edit becomes an add of that language with the edited proficiency (Ronaldo, Roberto Carlos: language 15), else
    the player loses it. Same for club league history (Clhs) deletes after a clear: dropped."""
    elg = prop_id("PElg")
    key = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
    lang = re.compile(r'<record id="lang">\s*<unsigned id="id" value="\d+"/>\s*<(?:large|integer) id="lang" '
                      r'value="(\d+)"/>')
    adds = {}
    for r in out:                                            # the add form of the port's own rows
        if f'"property" value="{elg}"' in r[:400]:
            if 'lsop" value="0"' in r:
                adds.setdefault("row", r)
            elif '<null id="lang"/>' in r and '<integer id="prof" value="10"/>' in r:
                adds.setdefault("lang", r)
            elif f'<unsigned id="id" value="{int.from_bytes(b"prof", "big")}"/>' in r and \
                    '<integer id="prof" value="10"/>' in r and '<integer id="proe" value="2"/>' in r:
                adds.setdefault("prof", r)

    def new(tpl, u, subs=()):
        r = re.sub(r'(<large id="db_unique_id" value=")\d+', rf'\g<1>{u}', adds[tpl], count=1)
        for pat, val in subs:
            r, n = re.subn(pat, rf'\g<1>{val}', r, count=1)
            assert n == 1
        return re.sub(r'(<integer id="db_random_id" value=")\d+', rf'\g<1>{random.randint(1, 999_999_999)}', r)

    clear, rows, res = set(), collections.defaultdict(set), []
    for r in out:
        m = key.search(r[:400])
        if not m or m.group(2) not in (elg, CLHS_ID):
            res.append(r)
            continue
        k, u = (m.group(1), m.group(2)), m.group(1)
        op = re.search(r'<integer id="lsop" value="(\d)"/>', r)
        op = op.group(1) if op else None
        if op == "3":
            clear.add(k)
            rows[k].clear()
        elif k in clear and m.group(2) == CLHS_ID:
            if op == "0":
                rows[k].add(0)
            elif op == "2" and not rows[k]:
                stats["list ops after the list's clear: club history deletes dropped"] += 1
                continue
        elif k in clear and op in ("1", "2"):
            old = lang.search(r.split('<record id="olvl">', 1)[-1])
            if old is None:                                  # the language of a row just added
                x = re.search(r'<record id="value">.*?<integer id="lang" value="(\d+)"', r, re.S)
                if x:
                    rows[k].add(int(x.group(1)))
            else:
                g = int(old.group(1))
                g = g // MULT if g > MULT else g
                if g not in rows[k]:
                    v = re.search(r'<unsigned id="id" value="(\d+)"/>\s*<integer id="value" value="(\d+)"/>', r)
                    if op == "1" and v and int(v.group(1)) == int.from_bytes(b"prof", "big") and len(adds) == 3:
                        rows[k].add(g)
                        res.append(new("row", u))
                        res.append(new("lang", u, [(r'(<integer id="lang" value=")\d+', g)]))
                        if v.group(2) != "10":
                            res.append(new("prof", u, [(r'(<integer id="value" value=")\d+', v.group(2)),
                                                       (r'(<large id="lang" value=")\d+', g * MULT)]))
                        stats["list ops after the list's clear: language edits written as adds"] += 1
                    else:
                        stats[f"list ops after the list's clear: language op {op} dropped"] += 1
                    continue
        res.append(r)
    return res


def free_absent_club_persons(out, stats):
    """Persons at a club FM24 lacks become free agents (user 2026-12-16: Valenzana 6100166, 17 persons, nobody of
    high potential): their contract records (club, job, dates, wage, squad number...) and the relation rows naming
    that club are dropped - for a created person nothing then gives him a club; Buglio (FM24 base) has none in
    FM24 either."""
    bad = absent_club_persons(out)
    if not bad:
        return out
    key = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
    rel = {prop_id("Pfvc"), prop_id("Pdsc")}
    res = []
    for r in out:
        m = key.search(r[:400])
        if m and int(m.group(1)) in bad:
            prop = m.group(2)
            club = bad[int(m.group(1))]
            if int(prop) in CONTRACT_PROPS or prop in CONTRACT_PROPS:
                stats["free agents (club absent from FM24): contract records dropped"] += 1
                continue
            if (int(prop) in rel or prop in rel) and re.search(rf'<(?:integer|large) id="(?:DBID|Ttea)" value="{club}"', r):
                stats["free agents (club absent from FM24): relation rows dropped"] += 1
                continue
        res.append(r)
    stats["free agents (club absent from FM24): persons"] = len(bad)
    return res


def favourite_club_duplicates(country, out, stats):
    """A favourite / disliked club row the file adds (port / FM19: an add + its sets) for a club FM24 already holds
    for the person (<country>_fm24_relations.json) is dropped (user 2026-12-18: Del Piero had Juventus twice, as a
    player and as a fan) - the rule the FM13 rows already follow."""
    path = DB.src(f"{country}_fm24_relations.json")
    if not os.path.exists(path):
        return out
    fm24 = json.load(open(path, encoding="utf-8"))
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    lists = {prop_id("Pfvc"): "Pfvc", prop_id("Pdsc"): "Pdsc"}
    groups, open_g = [], {}
    for n, r in enumerate(out):
        m = key.search(r[:400])
        if not m or m.group(2) not in lists:
            continue
        u, lst = int(m.group(1)), lists[m.group(2)]
        op = re.search(r'lsop" value="(\d)"', r)
        op = int(op.group(1)) if op else None
        if op == 0:
            open_g[(u, lst)] = [n]
            groups.append((u, lst, open_g[(u, lst)]))
        elif op == 1 and (u, lst) in open_g:
            open_g[(u, lst)].append(n)
        else:
            open_g.pop((u, lst), None)
    drop = set()
    for u, lst, idx in groups:
        k = str(u // MULT) if u % MULT == 0 else str(u)
        have = {x["club"] for x in fm24.get(k, []) if x["list"] == lst}
        clubs = set()
        for n in idx:
            nv = out[n].split('<record id="new_value">', 1)[-1].split('<record id="olvl">', 1)[0]
            for c in re.findall(r'<(?:integer|large) id="Cclu" value="(\d+)"', nv):
                clubs.add(int(c) // MULT if int(c) >= 2 ** 32 else int(c))
        if clubs & have:
            drop.update(idx)
            stats[f"favourite clubs: {lst} row FM24 already holds, dropped"] += 1
    return [r for n, r in enumerate(out) if n not in drop]


def club_check(country, out):
    """Persons the file still puts at a club the FM24 database lacks (user 2026-12-16, HIGH PRIORITY manual work:
    the club cell stays empty and the job / contract changes fail). free_absent_club_persons runs first, so the
    list is empty unless a source is missing. Writes output/2003/fm24/<country>_absent_clubs.md."""
    bad = absent_club_persons(out)
    if bad is None:
        print("CLUB CHECK - skipped: run retro2003.fm24_save_relations first")
        return
    key = re.compile(r'<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
    names = {}
    for r in out:
        m = key.search(r[:400])
        if m and m.group(2) in ("1348890209", "1349742177", "1348693601"):
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v and v.group(1):
                names.setdefault(int(m.group(1)), []).append(v.group(1))
    rows = sorted((c, u) for u, c in bad.items())
    print(f"CLUB CHECK - persons at a club FM24 lacks (pick the club by hand in the editor): {len(rows)}")
    lines = [f"# {country.title()}: persons at a club the FM24 database lacks", "",
             "HIGH PRIORITY, manual (user 2026-12-16): the file cannot set these clubs; in the FM24 editor pick the "
             "person's club (Contrato > Clube) - the job / contract changes fail until then.", "",
             "| Club id (FM23) | Person (file key) | Name |", "|---|---|---|"]
    for c, u in rows:
        k = u // MULT if u % MULT == 0 else u
        lines.append(f"| {c} | {k} | {' '.join(names.get(u, ['?']))} |")
        print(f"    club {c}  {k}  {' '.join(names.get(u, ['?']))}")
    open(DB.out(f"{country}_absent_clubs.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")


def person_check(country, out):
    """Persons the merge would not have (user 2026-12-15: ~123 created persons missed, then Chiellini / Nedved /
    Ancelotti - absent after the merge). Every person the file changes, not deleted, must
    (1) exist in FM24 under that id (the FM24 save's identity json) or have a creation record (ADDR) before his
        first change;
    (2) when the Empty Database deletes him (the merge re-creates him), carry a person type (Ptyp) as his first
        change - the merge drops a deleted person without one (Ancelotti, Galliani). Persons the port creates get
        their type from the ADDR (dcty).
    Prints the persons that fail; both lists must be empty before an import."""
    ident = DB.src(f"{country}_fm24_identity.json")
    ident24 = set(json.load(open(ident, encoding="utf-8"))) if os.path.exists(ident) else None
    gone = {int(x) for x in json.load(open(DB.src("empty_db_deleted.json")))}
    key = re.compile(r'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*'
                     r'<unsigned id="property" value="(\d+)"')
    first, addr, dele, names = {}, set(), set(), {}
    for r in out:
        if f'value="{ADDR_ID}"' in r[:400]:
            addr.add(int(UID_RE.findall(r)[-1]))
            continue
        m = key.search(r[:400])
        if not m:
            continue
        u, prop = int(m.group(1)), m.group(2)
        if prop == DELE_ID:
            dele.add(u)
        if prop in ("1349742177", "1348693601"):
            v = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if v and v.group(1):
                names[u] = v.group(1)
        if u not in first:
            first[u] = (prop, u in addr)
    no_addr = [u for u in first if u not in dele and not first[u][1] and
               (u % MULT or (ident24 is not None and str(u // MULT) not in ident24))]
    no_type = [u for u in first if u not in dele and u % MULT == 0 and u // MULT in gone and first[u][0] != PTYP_ID
               and save_type(u // MULT) in (1, 2)]
    for title, us in (("not in FM24 and no creation record (ADDR)", no_addr),
                      ("deleted by the Empty Database, first change is not the person type", no_type)):
        print(f"PERSON CHECK - {title}: {len(us)}")
        for u in us[:30]:
            print(f"    {u // MULT if u % MULT == 0 else u}  {names.get(u, '?')}  first change {fourcc(first[u][0])}")


def main():
    if len(sys.argv) < 2 or DB.NAME != "2003":
        sys.exit(__doc__)
    global COUNTRY
    country = COUNTRY = sys.argv[1].lower()
    country_xml = DB.src(f"{country}.xml")
    compare = json.load(open(DB.src(f"{country}_fm19_compare.json"), encoding="utf-8"))
    save19 = json.load(open(DB.src("fm19_save_persons.json"), encoding="utf-8"))

    print("reading the country file...")
    last = {}                         # (uid, prop name) → last record (person scalars)
    templates = {}                    # prop name → a record with a non-null new value (highest version)
    deleted = set()
    port_pacl = set()                 # persons with achievement records in the port (the MadScientist's edits)
    port_plhs_del = collections.defaultdict(set)   # person → (year, team id) of the history rows the port deletes
    dated_olvl = {}                   # db_random_id → (uid, property) of list records with a date in the olvl
    for r in port_file(country_xml):
        if 'id="olvl"' in r and "<date " in r.split('id="olvl"', 1)[1]:
            m = RID_RE.search(r)
            if m:
                dated_olvl[m.group(1)] = (UID_RE.search(r).group(1), PROP_RE.search(r).group(1))
        if f'value="{PACL_ID}"' in r and '<integer id="database_table_type" value="1"/>' in r[:120]:
            port_pacl.add(int(UID_RE.search(r).group(1)))
        if f'value="{PLHS_ID}"' in r and 'lsop" value="2"' in r and '<integer id="database_table_type" value="1"/>' in r[:120]:
            o = r.split('<record id="olvl">', 1)[1]
            y, t = re.search(r'id="year" value="(\d+)"', o), re.search(r'id="Ttea" value="(\d+)"', o)
            port_plhs_del[int(UID_RE.search(r).group(1))].add(
                (int(y.group(1)) if y else None, int(t.group(1)) & 0xFFFFFFFF if t else None))
        if '<integer id="database_table_type" value="1"/>' not in r[:120] or 'id="lsop"' in r:
            continue
        mu = re.search(r'\t\t\t<large id="db_unique_id" value="(\d+)"', r)
        mp = re.search(r'<unsigned id="property" value="(\d+)"', r)
        if not mu or not mp:
            continue
        u, prop = int(mu.group(1)), fourcc(mp.group(1))
        if prop == "DELE":
            if '<boolean id="new_value" value="true"/>' in r:
                deleted.add(u)
            continue
        last[(u, prop)] = r
        if '<null id="new_value"/>' not in r:
            v = int(re.search(r'id="version" value="(\d+)"', r).group(1))
            if prop not in templates or v >= templates[prop][0]:
                templates[prop] = (v, r)

    out, stats = [], collections.Counter()
    # person type 5 (FM19 layer, the MadScientist's way of removing persons: they are type-5 stubs without data
    # in the FM19 save) is refused by FM24 ("Criado" Não - Tomei 7980298, 2026-12-07): written as a delete
    # instead, so all their other changes are dropped like those of the deleted persons
    for (u, prop), r in last.items():
        if prop == "Ptyp" and '<integer id="new_value" value="5"/>' in r and u not in deleted:
            sp = save19.get(str(u // MULT), {}) if u % MULT == 0 else {}
            # a real birth date too: 956682 decoded as "Kishan Raj" with DOB 1900 and three persons' names - a
            # misaligned save record; kept, FM24 refused all 88 changes (user's import 2026-12-14)
            if sp.get("rtype") in (1, 2, 3) and sp.get("Psna") and not str(sp.get("Pdob", "1900")).startswith("1900"):
                stats["person type 5 kept (alive in the FM19 save)"] += 1
                continue
            deleted.add(u)
            out.append(dele_record(u))
            stats["person type 5 → delete"] += 1
    # 1. dates +1
    for (u, prop), r in last.items():
        if u in deleted or '<date id="new_value"' not in r or 'year="1900"' in r.split('id="new_value"')[1][:60]:
            continue
        out.append(new_random(shift_new_value_date(r, FM23_TO_FM24_YEARS)))
        stats[f"date +{FM23_TO_FM24_YEARS} {prop}"] += 1

    # 2. lost fields from FM19
    wanted19 = collections.defaultdict(set)       # FM19 uid → props to copy from the FM19 XML
    plan = []
    for u23, c in compare.items():
        u23 = int(u23)
        if u23 in deleted:
            continue
        props = RECOVER | (PERSONALITY if c["kind"] == "created" else set())
        for k, v in c["lost"].items():
            if k in props:
                plan.append((u23, int(c["fm19"]), k, v, k in c["from_xml"]))
                if k in c["from_xml"]:
                    wanted19[int(c["fm19"])].add(k)
    print("reading the FM19 XML...")
    rec19 = {}
    olvl19 = {}                       # db_random_id → the MadScientist's original olvl (real dates)
    wage19 = {}                       # FM19 uid → the MadScientist's last current wage (Pcwg)
    for r in H.records(DB.VALIDATION_XML):
        if f'property" value="{PCWG_ID}"' in r[:400] and '<integer id="database_table_type" value="1"/>' in r[:120]:
            mw = re.search(r'<integer id="new_value" value="(\d+)"', r)
            if mw:
                wage19[int(UID_RE.search(r).group(1))] = int(mw.group(1))
        m = RID_RE.search(r)
        if m and m.group(1) in dated_olvl and 'id="olvl"' in r and \
                (UID_RE.search(r).group(1), PROP_RE.search(r).group(1)) == dated_olvl[m.group(1)]:
            olvl19[m.group(1)] = olvl_block(r)
        mu =re.search(r'\t\t\t<large id="db_unique_id" value="(\d+)"', r)
        if not mu or int(mu.group(1)) not in wanted19 or 'id="lsop"' in r:
            continue
        mp = re.search(r'<unsigned id="property" value="(\d+)"', r)
        k = fourcc(mp.group(1)) if mp else None
        if k in wanted19[int(mu.group(1))]:
            rec19[(int(mu.group(1)), k)] = r
    for u23, u19, k, v, in_xml in plan:
        if in_xml and (u19, k) in rec19:
            r = set_uid(new_random(rec19[(u19, k)]), u23)
            out.append(shift_new_value_date(r, FM19_TO_FM24_YEARS))
            stats[f"FM19 xml {k}"] += 1
        elif k in templates:
            if isinstance(v, list):
                v = ["date", v[1] + FM23_TO_FM24_YEARS, v[2], v[3]]   # compare json dates are in FM23 terms
            out.append(from_template(templates[k][1], u23, v))
            stats[f"FM19 save {k}"] += 1
        else:
            stats[f"skipped (no template) {k}"] += 1
    # wages: the FM19 original's (user 2026-12-15) - a port layer (version 2961, also 3029 / 3035) raised them x2.5
    # median (Montella 49,500 → 175,000); the port's value stays only where FM19 has none
    u19_of = {int(u23): int(c["fm19"]) for u23, c in compare.items()}
    for (u, prop), r in last.items():
        if prop != "Pcwg" or u in deleted:
            continue
        w19 = wage19.get(u19_of.get(u, u))
        mw = re.search(r'<integer id="new_value" value="(\d+)"', r)
        if w19 and mw and int(mw.group(1)) != w19:
            out.append(re.sub(r'(<integer id="odvl" value=")\d+', rf"\g<1>{mw.group(1)}",
                              from_template(r, u, w19)))
            stats["wage: FM19 original value restored"] += 1

    # history
    plhs = prop_id("Plhs")
    p13 = DB.src(f"{country}_fm13.json")
    fm13_hist = {k: v["history"] for k, v in json.load(open(p13, encoding="utf-8")).items()
                 if v.get("history")} if os.path.exists(p13) else {}

    def fm13_rows(v13):
        """FM13's rows before the retro season (its 2003 row holds the 2003/04 season's games: Handanovic 7 apps;
        the FM19 blocks end in 2002)."""
        return [r for r in v13 if r["year"] < DB.SEASON_END_YEAR - 1]

    def checked_block(u, block, how):
        """An FM19 / FM23 block (aligned by anchors, no pointer from the person) checked against FM13's player
        history (pl_hist, the person's own id): when fewer than half of its (season, club) rows before the retro
        season match FM13's in the seasons both have, it is another person's career - Cannavaro had Crespo's
        (River, Parma, Lazio, Inter; user 2026-12-21) - and FM13's rows are written instead."""
        v13 = fm13_hist.get(str(u)) or fm13_hist.get(str(u // MULT))
        if not v13 or not block:
            return block, how
        ref = {(r["year"], r["Ttea"]) for r in v13 if r["year"] < DB.SEASON_END_YEAR - 1}
        best = 0
        for shift in (0, 1, -1):          # FM13 often one season later than FM19 (Handanovic's Domzale 2002 / 2003)
            sref = {(y - shift, t) for y, t in ref}
            years = {y for y, _ in sref}
            mine = {(r["year"], r["Ttea"]) for r in block if r["year"] in years}
            if mine:
                best = max(best, len(mine & sref) / len(mine))
            else:
                best = max(best, 1)
        if best < 0.5:
            stats["history: block contradicted by FM13, FM13 rows written"] += 1
            return fm13_rows(v13), "FM13 (block contradicted)"
        return block, how
    layer_cleared = set()             # FM23-base persons whose history the layer clears and rebuilds
    # FM19 blocks the FM23 save contradicts, the port facts supporting the FM23 block (fm23_history.py; Nesta
    # had Chamot's career - a shifted FM19 alignment): the FM23 rows replace them
    pc = DB.src(f"{country}_fm19_check.json")
    fm19_check = json.load(open(pc, encoding="utf-8")) if os.path.exists(pc) else {}
    for u23, c in compare.items():
        n19, n23 = c["lists"].get("Plhs", [0, 0])
        if not n19 or n23 > 0 or int(u23) in deleted:
            continue
        sp = save19.get(str(int(c["fm19"]) // MULT)) if int(c["fm19"]) % MULT == 0 else None
        hist = (sp or {}).get("history") or []
        if c.get("xml_history"):
            # FM19 base stub revived by the MadScientist: the XML's rows are the whole career; the save's block
            # is another person's (Kaka had Pirlo's career - fm19_lost_fields.stub_history, 2026-12-18)
            hist = c["xml_history"]
            stats["history: FM19 XML career (revived stub)"] += 1
        elif int(u23) % MULT == 0 and str(int(u23) // MULT) in fm19_check:
            hist = fm19_check[str(int(u23) // MULT)]["rows"]
            stats["history: FM19 block replaced by the FM23 block (check)"] += 1
        hist, _ = checked_block(int(u23), hist, "") if not c.get("xml_history") else (hist, "")
        rows = history_rows(hist, DB.SEASON_END_YEAR)
        if not rows:
            continue
        if c["kind"] == "base":
            layer_cleared.add(int(u23))
            out.append(clear_record(u23, plhs))
            stats["history clear (base person)"] += 1
        b = Builder(int(u23))
        for row, yror in rows:
            b.history_row(row, yror)
        out.extend(to_fm24(x) for x in b.out)
        stats["history persons"] += 1
        stats["history rows"] += len(rows)
    # FM23-base persons whose history the port edits with row deletes but who get no FM19 rows above (user
    # 2026-12-07, option A): the deletes are the post-2003 career (Italy 9,876 of 9,881 rows >= 2003), and they
    # fail where FM24's row has a join date (FM19 rows have no join / leaving: written as 1900 - Musacco 826261,
    # Roma test: 17 of 20 "Entrada apagada" Não). Cleared instead, all their port history records dropped (the
    # few sets edit rows the clear removes); then their rows before the retro season are written back from the
    # FM19 save when a block is found (fm19_history_block): the block minus the rows the port deletes.
    hb = json.load(open(DB.src("fm19_history_blocks.json"), encoding="utf-8"))
    no_history = {}                   # person id → why no FM19 block (part 2: the FM23 save's pl_hist)
    # part 2 (2026-12-10): blocks of the FM23 day-one save for persons without an FM19 block (fm23_history.py,
    # which reads the no_history list written below - run it after a first fm24_layer run)
    p23 = DB.src(f"{country}_fm23_history.json")
    fm23 = json.load(open(p23, encoding="utf-8")) if os.path.exists(p23) else {}
    for u in sorted(port_plhs_del):
        if u % MULT or u in deleted or u in layer_cleared:
            continue
        layer_cleared.add(u)
        out.append(clear_record(u, plhs))
        stats["history clear (base person, port deletes only)"] += 1
        j, how = fm19_history_block(u // MULT, port_plhs_del[u], hb)
        if j is None:
            stats[f"history clear: no FM19 block ({how})"] += 1
            no_history[u // MULT] = how
            if str(u // MULT) in fm23:
                block, how = fm23[str(u // MULT)]["rows"], "FM23 save"
            else:
                # neither save holds his career (retired in FM19 / FM23's base: Helveg, Kily Gonzalez, Okan -
                # user 2026-12-20): FM13's player history (fm13_db_reader.player_history), FM ids, real years
                v13 = fm13_hist.get(str(u)) or fm13_hist.get(str(u // MULT))
                if not v13:
                    stats["history clear: no FM19 / FM23 / FM13 rows"] += 1
                    continue
                block, how = fm13_rows(v13), "FM13"
        elif how == "same id" and str(u // MULT) in fm19_check:
            block, how = fm19_check[str(u // MULT)]["rows"], "FM23 save, FM19 block contradicted"
        else:
            block = hb["blocks"][j]
        if how != "FM13":
            block, how = checked_block(u, block, how)
        kept = [r for r in block if (r["year"], r["Ttea"]) not in port_plhs_del[u]]
        rows = history_rows(kept, DB.SEASON_END_YEAR)
        if not rows:
            stats["history clear: block without rows to keep"] += 1
            continue
        b = Builder(u)
        for row, yror in rows:
            b.history_row(row, yror)
        out.extend(to_fm24(x) for x in b.out)
        stats[f"history clear: rows written back ({how})"] += 1
        stats["history clear: rows written back"] += len(rows)
    with open(DB.src(f"{country}_history_missing.json"), "w", encoding="utf-8") as f:
        json.dump(no_history, f, indent=0)

    # achievements (user 2026-12-06, option 2): rebuilt up to the season before the retro season from the FM19
    # save (the database WITH the MadScientist's patch: his deletes of later titles already applied)
    #  - FM23-base persons whose achievements the port edits (deletes / clears): Pacl cleared - FM24-only rows
    #    (titles after 2018, rows the deletes miss) go - then the FM19 rows; their port Pacl records dropped
    #  - persons the port created (no FM24 person behind) matched to an FM19 person, without port Pacl: rows
    #    added (Totti 3965281820113271952 = FM19 12230; the port re-created him without achievements)
    #  persons without an FM19 achievement block (none, or not decoded) keep the port's records
    pacl = prop_id("Pacl")
    ach_cleared = set()
    f13path = DB.src(f"{country}_fm13.json")
    fm13 = json.load(open(f13path, encoding="utf-8")) if os.path.exists(f13path) else {}
    ach_cutoff = f"{DB.SEASON_END_YEAR - 1}-07-01"          # as fm19_save_reader (season before the retro one)
    for u23, c in compare.items():
        u23 = int(u23)
        if u23 in deleted or int(c["fm19"]) % MULT:
            continue
        sp = save19.get(str(int(c["fm19"]) // MULT)) or {}
        if "achievements" not in sp:
            stats["achievements: no FM19 block (port records kept)"] += u23 in port_pacl
            continue
        rows = list(sp["achievements"])
        # FM13 rows up to the same cutoff ADDED where FM19 lacks the (team, competition, year) (merge_rules:
        # achievements ADD; FM13 pass, user 2026-12-15)
        f13 = fm13.get(str(u23 // MULT) if u23 % MULT == 0 else str(u23), {}).get("achievements") or []
        have = {(r["team"], r["comp"], r["year"]) for r in rows}
        for r in f13:
            if r.get("date", f"{r['year']}-01-01") >= ach_cutoff or (r["team"], r["comp"], r["year"]) in have:
                continue
            rows.append({"team": r["team"], "comp": r["comp"], "plac": r["plac"], "year": r["year"]})
            have.add((r["team"], r["comp"], r["year"]))
            stats["achievements rows added from FM13"] += 1
        # rows without a year (FM19: 1900): the editor stores no year, then the competition / team sets that name
        # it fail (user's Spain import 2026-12-22) → the known year, else the row is left out
        for row in [r for r in rows if r["year"] == 1900]:
            year = ACHIEVEMENT_YEARS.get((u23, row["team"], row["comp"]))
            if year:
                row["year"] = year
                stats["achievements without a year: year filled in"] += 1
            else:
                rows.remove(row)
                stats["achievements without a year: dropped"] += 1
        # FM19 and FM13 both credit Real Madrid's Champions League (1301394) to team 1738 = Real Madrid C in FM24
        # (Panucci 1998, user print 2026-12-16) → Real Madrid 1736 (user 2026-12-16)
        for row in rows:
            if row["team"] == 1738 and row["comp"] == 1301394:
                row["team"] = 1736
                stats["achievements: Champions League of Real Madrid C → Real Madrid"] += 1
        if c["kind"] == "base":
            if u23 not in port_pacl:
                continue
            ach_cleared.add(u23)
            out.append(clear_record(u23, pacl))
            stats["achievements clear (base person)"] += 1
        elif u23 in port_pacl or not rows:
            continue
        b = Builder(u23)
        for row in rows:
            b.list_row("Pacl", row, last=("comp", "team"))
        # Baiocco 705928 (team 2232, absent in FM24): the team set "passed" with a blank team and every later set
        # of the row failed (olvl names the team) - references last, the team the very last
        out.extend(to_fm24(x) for x in b.out)
        stats[f"achievements persons ({c['kind']})"] += 1
        stats[f"achievements rows ({c['kind']})"] += len(rows)

    path = DB.out(f"{country}_fm24_final.xml")
    if "--layer-only" in sys.argv:
        path = DB.out(f"{country}_layer_fm24.xml")
    elif "--club" not in sys.argv and "--uids" not in sys.argv:
        # the single file (user 2026-12-06: XMLs are opened over the default FM24 database, no .fmf first):
        # the country file's port records, history in the FM24 row form, then the layer (last record wins)
        base = [port_record(r, olvl19, layer_cleared, stats, ach_cleared, deleted) for r in port_file(country_xml)]
        base = [r for r in base if r]
        chst, chst_comps, chst_manual = comp_history_records(country, stats)
        n = len(base)
        base = [r for r in base if not (f'<unsigned id="property" value="{CHST_ID}"/>' in r
                                        and int(UID_RE.search(r).group(1)) in chst_comps)]
        stats["competition history: port deletes replaced"] = n - len(base)
        base, clhs = club_history_records(country, base, stats)
        stats["port records"] = len(base)
        stats["port history records → FM24 form"] = sum(1 for r in base if PLHS_ID in r[:300])
        out = ptyp_first(fix_person_lists(base + out, stats), templates.get("Ptyp", (0, None))[1], stats)
        divs, sizes = division_records(country, country_xml, stats)
        out += divs + chst + clhs
        for c, r in chst_manual:
            print(f"competition history, delete by hand: competition {c} {r['chsy']}/{r['chey']} "
                  f"(FM24 row not fully known: places {r['pla']})")
        print("expected clubs per division (B teams counted where FM24 has them):",
              ", ".join(f"{k} {n}" for k, n in sizes.items()))
    if "--club" in sys.argv or "--uids" in sys.argv:
        club = int(sys.argv[sys.argv.index("--club") + 1]) if "--club" in sys.argv else None
        squad = set()
        if "--uids" in sys.argv:          # person ids or uids (id x MULT for base persons)
            for x in sys.argv[sys.argv.index("--uids") + 1].split(","):
                squad.add(int(x) * MULT if int(x) < 2 ** 32 else int(x))
        for (u, prop), r in last.items():
            if club is not None and prop == "Pcti" and u not in deleted:
                m = re.search(r'<record id="new_value">.*?<(integer|large) id="Ttea" value="(\d+)"', r, re.S)
                if m and (int(m.group(2)) if m.group(1) == "integer" else int(m.group(2)) // MULT) == club:
                    squad.add(u)
        base = []
        for r in port_file(country_xml):
            uids = [int(x) for x in re.findall(r'<large id="db_unique_id" value="(\d+)"', r)]
            if uids and uids[-1] in squad and ('<integer id="database_table_type" value="1"/>' in r[:120]
                                                or 'value="1094992978"' in r):
                r = port_record(r, olvl19, layer_cleared, stats, ach_cleared, deleted)
                if r:
                    base.append(r)
        layer = [r for r in out if int(re.search(r'db_unique_id" value="(\d+)"', r).group(1)) in squad]
        out = ptyp_first(fix_person_lists(base + layer, stats), templates.get("Ptyp", (0, None))[1], stats)
        path = DB.out(f"{country}_{club}_test_fm24.xml" if club is not None else f"{country}_uids_test_fm24.xml")
        print(f"test file: {len(squad)} persons ({'club ' + str(club) if club is not None else '--uids'}), {len(base):,} port records + "
              f"{len(layer):,} layer records")
    # base persons absent from the FM23 base that the port re-created (fm23_history.py → <country>_orphans.json):
    # their records revived FM24's base person next to the port's re-creation (duplicates: Roque Junior,
    # Pelizzoli - user 2026-12-10) → every record of theirs dropped
    po = DB.src(f"{country}_orphans.json")
    if os.path.exists(po):
        gone = {int(k) * MULT for k in json.load(open(po, encoding="utf-8"))["replaced"]}
        n = len(out)
        # person records only: entity ids are shared across tables (orphan person 1157 = club Perugia 1157,
        # whose Serie A Cdvi was dropped - Serie A 19 / Serie C Girone B 21, user's merge 2026-12-14)
        out = [r for r in out if not (int(UID_RE.search(r).group(1)) in gone
                                      and '<integer id="database_table_type" value="1"/>' in r[:120])]
        stats["records of base persons the port re-created (orphans) dropped"] = n - len(out)
    po_ = DB.src(f"{country}_orphans.json")
    if os.path.exists(po_):
        ORPHAN_ABSENT.update(int(k) for k in json.load(open(po_, encoding="utf-8")).get("absent", {}))
    out = [contract_expiry_odvl(r, stats) for r in out]
    # recommended-CA job (NRCJ) on port-created persons: rejected by FM24 in the editor's own form (Lippi,
    # Sonzogni; same record works on Zanetti, sample above) - an editor helper field, the value stays: dropped
    n = len(out)
    out = [r for r in out if not (f'property" value="{NRCJ_ID}"' in r[:400]
                                  and int(UID_RE.search(r).group(1)) % MULT)]
    stats["recommended-CA job of created persons dropped"] = n - len(out)
    out += identity_records(country, out, stats)
    out = fix_surnames(out, stats)
    out = merge_orphan_duplicates(out, stats)          # after the names: base targets get theirs there
    out = merge_port_duplicates(out, stats)
    out = create_absent_persons(country, out, stats)
    out = persons_without_creation(country, out, stats)
    out = drop_ops_on_empty_lists(out, stats)
    out += nation_table_records(country, stats)
    out += national_history_deletes(country, stats)
    out = successor_refs(country, out, stats)
    out = olvl_large_refs(out, stats)
    out = csrs_fm19_base_ops(out, stats)
    for c in json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8")).get("extinct") or []:
        out.append("\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                              f'\t\t\t<large id="db_unique_id" value="{c * MULT}"/>',
                              f'\t\t\t<unsigned id="property" value="{int.from_bytes(b"Cext", "big")}"/>',
                              '\t\t\t<boolean id="new_value" value="true"/>', '\t\t\t<integer id="version" value="3569"/>',
                              f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                              '\t\t\t<boolean id="odvl" value="false"/>', '\t\t\t<boolean id="is_client_field" value="true"/>',
                              "\t\t</record>"]))
        stats["clubs made extinct (rosters json)"] += 1
    out = fix_person_refs(out, stats)
    out = drop_foreign_refs(out, stats)
    out = deletes_only_lists_to_clear(out, stats)
    # clear_emptied_lists (port deletes of Cafl / Coin / CSrs → one clear): REVERTED, user 2026-12-12 - row
    # deletes as the port writes them (the port never clears; failures of rows FM24 differs on stay)
    out += clear_finance_lists(country, out, stats)
    out += club_nulls(country, out, stats)
    out += club_record_nulls(country, out, stats)
    out += legend_records(country, out, stats)
    # relation_clears / retired_number_deletes: reverted (user 2026-12-12: no list emptied, retired numbers
    # left as FM24 has them - both pending, docs/case-studies/2003-04/status.md)
    out += attribute_reset(country, out, stats)
    out += save_attributes(country, out, stats)
    out = fm13_records(country, out, stats)
    out += future_coaches(country, out, stats)
    out = positions_complete(out, stats)
    out = favourite_club_duplicates(country, out, stats)
    out += days_in_nation_clears(out, stats)
    out = existing_created_clears(out, stats)
    out = fm24_list_clears(country, out, stats)
    out = language_ops_after_clear(out, stats)
    out = free_absent_club_persons(out, stats)
    out = unit_weights(country, out, stats)
    out = mancini_venezia(out, stats)
    out = repeated_history_sets(out, stats)
    out = career_plan_deletes(out, stats)
    out = rebuild_kits(country, out, stats)
    out = attributes.repair(country, out, stats, prop_id, from_template, ADDR_ID)
    if "--balance-players" in sys.argv:                 # optional extra, off by default
        from extras.player_balancing.balance import balance
        out = balance(country, out, stats, prop_id, from_template, ADDR_ID)
    out = manual_edits(country, out, stats)            # last: the user's editor values win
    out = late_person_refs_last(out, stats)
    person_check(country, out)
    club_check(country, out)
    with open(path, "w", encoding="utf-8") as f:
        f.write(HEADER)
        for r in out:
            f.write(r + "\n")
        f.write(FOOTER)
    for k, n in sorted(stats.items()):
        print(f"  {k}: {n:,}")
    print(f"{len(out):,} records → {path}")


if __name__ == "__main__":
    main()
