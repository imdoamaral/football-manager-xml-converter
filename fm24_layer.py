"""
fm24_layer.py
The FM24 layer of the 2003/04 retro database: what the "port 5" adds on top of the FM23 editor file opened in
the FM24 editor (the base: its records load unchanged, 2026-12-06). One XML per country, loaded AFTER the base
file (last record wins).

Usage: python fm24_layer.py <country> [--club <team id> | --uids <id or uid,...>]        (FM_DB=2003)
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
     (reference/merge_rules.md; report fm19_lost_fields.py): career history up to 2002/03, weight, contract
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
  6. club league history: FM24's rows of seasons >= 2003/04 deleted (fm24_club_history.py → <country>_fm24_club_history.json)
Not yet: deletes of FM24-only persons (competition history: comp_history_records).
"""

import collections
import json
import os
import random
import re
import sys

import db_profile as DB
import fm21_club_history as H
from person_builder import Builder

MULT = 2 ** 32 + 1
FM24_VERSION = "3569"
RECOVER = {"Pwes", "Pcex", "Psnu", "Ppsq", "Piap", "Pigl", "Puia", "Puig",
           "PDcy", "PDdt", "PDim", "PDij", "PDvt", "Pcwg"}
PERSONALITY = {"Pada", "Pamb", "Ploy", "Ppre", "Ppro", "Pspo", "Ptem", "Pcvy"}
FM19_TO_FM24_YEARS = 5
FM23_TO_FM24_YEARS = DB.DATE_SHIFT_YEARS
REF_FIELDS = ("Ttea", "Nnat", "competition", "city", "Cclu", "Pers")

# header / footer of files saved by the user's FM24 editor (as convert_to_fm24.py)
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
    convert_to_fm24.py): the column "info" is "ntin" in FM24 and a blank FM24 row starts at ntin 80 ("Elegível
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


DELE_ID, ADDR_ID, PBNL_ID = "1145392197", "1094992978", "1348628076"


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
            elif 'lsop" value="2"' in r:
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
    first, last_ptyp, player, has_addr = {}, {}, set(), set()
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
    for u in player - set(last_ptyp):
        if u % MULT == 0 and ptyp_template:
            last_ptyp[u] = from_template(ptyp_template, u, 2)
            stats["Ptyp 2 added (base person with player data, no person type)"] += 1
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
    for r in H.records(country_xml):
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
                if k in want[u] and k not in covered[u]:
                    covered[u].add(k)
                    stats["club history: port deletes of FM24 rows kept"] += 1
                else:
                    stats["club history: port deletes of rows FM24 lacks dropped"] += 1
                    continue
        kept.append(r)
    new = []
    for u, rows in want.items():
        for k, row in rows.items():
            if k not in covered[u]:
                rec = port_history_to_fm24(H.delete_record(u // MULT, row))
                # blank columns (database: u8 255 / u16 65535) are null in the stored row (FM23 XML; Castel
                # di Sangro 2021 Eccellenza row, test 2026-12-11: the delete with 255 failed)
                rec = re.sub(r'<integer id="(posi|poin|play|wins|draw|lost|gfor|gaga)" value="(255|65535)"/>',
                             lambda m: f'<null id="{m.group(1)}"/>' if int(m.group(2)) == BLANK[m.group(1)]
                             else m.group(0), rec)
                new.append(rec)
                if row["year"] in (2005, 2006):
                    # the 2004/05 and 2005/06 rows mostly have orde 1 (port deletes: 193 of 235), which the save
                    # does not hold - both forms, one of them fails (Ancona / Lecco 2005-2006, test 2026-12-10)
                    new.append(new_random(rec.replace('<null id="orde"/>', '<integer id="orde" value="1"/>')))
    stats["club history: FM24 rows deleted (FM24 database)"] = len(new)
    for u, rows in rebuild.items():
        new += [port_history_to_fm24(r) for r in H.build_records(u // MULT, rows)]
        stats["club history: cleared and rebuilt (played seasons of the club FM24 keeps them under)"] += 1
    return kept, new


def comp_history_records(country, stats):
    """Competition history (chst): deletes of the FM24 rows after the 2002/03 season, read from the FM24 save
    (fm21_club_history.py of the 2001/02 project → output/fm21/<country>_save_comp_history.json: every FM24 row
    from 2001/02 on; 2022/23 rebuilt from the league history where the top three are known). The port's own
    deletes are FM19 rows (chsy = chey = year, chtf 0) and miss FM24's (season start = year - 1, chtf 4):
    Juventus 2004/05, 2011/12, 2014/15, 2015/16 and Napoli 2022/23 survived the Italy import (2026-12-08).
    Returns (records, competition uids whose port deletes are replaced, rows left to the user)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "fm21",
                        f"{country}_save_comp_history.json")
    if not os.path.exists(path):
        return [], set(), []
    out, comps, manual = [], set(), []
    for c, e in json.load(open(path, encoding="utf-8")).items():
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
        done = set()
        for rec in H.records(ed):
            done.add(int(UID_RE.search(rec).group(1)) // MULT)
            out.append(re.sub(r'(<integer id="db_random_id" value=")\d+', lambda m: m.group(1) + str(
                random.randint(1, 999_999_999)), rec.rstrip("\n")))
            stats["competition history: FM24 rows deleted (editor export, 2022/23)"] += 1
        manual = [(c, r) for c, r in manual if not (c in done and r["year"] == 2023)]
    return out, comps, manual


def main():
    if len(sys.argv) < 2 or DB.NAME != "2003":
        sys.exit(__doc__)
    country = sys.argv[1].lower()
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
    for r in H.records(country_xml):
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
            if sp.get("rtype") in (1, 2, 3) and sp.get("Psna"):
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
    for r in H.records(DB.VALIDATION_XML):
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

    # history
    plhs = prop_id("Plhs")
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
        if int(u23) % MULT == 0 and str(int(u23) // MULT) in fm19_check:
            hist = fm19_check[str(int(u23) // MULT)]["rows"]
            stats["history: FM19 block replaced by the FM23 block (check)"] += 1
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
            if str(u // MULT) not in fm23:
                continue
            block, how = fm23[str(u // MULT)]["rows"], "FM23 save"
        elif how == "same id" and str(u // MULT) in fm19_check:
            block, how = fm19_check[str(u // MULT)]["rows"], "FM23 save, FM19 block contradicted"
        else:
            block = hb["blocks"][j]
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
    for u23, c in compare.items():
        u23 = int(u23)
        if u23 in deleted or int(c["fm19"]) % MULT:
            continue
        sp = save19.get(str(int(c["fm19"]) // MULT)) or {}
        if "achievements" not in sp:
            stats["achievements: no FM19 block (port records kept)"] += u23 in port_pacl
            continue
        rows = sp["achievements"]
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
        base = [port_record(r, olvl19, layer_cleared, stats, ach_cleared, deleted) for r in H.records(country_xml)]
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
        for r in H.records(country_xml):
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
        out = [r for r in out if int(UID_RE.search(r).group(1)) not in gone]
        stats["records of base persons the port re-created (orphans) dropped"] = n - len(out)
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
