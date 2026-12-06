"""
fm24_layer.py
The FM24 layer of the 2003/04 retro database: what the "port 5" adds on top of the FM23 editor file opened in
the FM24 editor (the base: its records load unchanged, 2026-12-06). One XML per country, loaded AFTER the base
file (last record wins).

Usage: python fm24_layer.py <country> [--club <team id>]        (FM_DB=2003)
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
       2001/02 imports); FM23-base persons get a clear first (their FM24 base history runs to 2023)
Not yet: divisions FM23 → FM24 base, competition / club history 2023, deletes of FM24-only persons.
"""

import collections
import json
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


RID_RE = re.compile(r'db_random_id" value="(\d+)"')
UID_RE = re.compile(r'<large id="db_unique_id" value="(\d+)"')
PROP_RE = re.compile(r'<unsigned id="property" value="(\d+)"')
OLVL_END = "\n\t\t\t\t</record>"


def olvl_block(rec):
    i = rec.index('<record id="olvl">')
    return rec[i:rec.index(OLVL_END, i) + len(OLVL_END)]


def port_record(rec, olvl19, layer_cleared, stats):
    """A port record for the single file (None = dropped).
    - list rows the port deletes / edits by their dates (achievements, contracts, loans...): the porter shifted
      every date in the XML text, olvl included, so the old value names no FM24 row (Walter Samuel's Inter
      titles: 22/05/2010 in the MadScientist's file, 2012 in the FM23 file; FM24 stores the real date -
      "Entrada apagada" Não, 2026-12-06). The record keeps its db_random_id through the ports: the FM19
      original's olvl is put back.
    - history records of persons whose history the layer clears and rebuilds: dropped (their deletes failed
      on FM24 rows that differ - Samuel - and the clear wipes those rows anyway)."""
    rec = rec.rstrip("\n")
    m = RID_RE.search(rec)
    if m and m.group(1) in olvl19:
        rec = rec.replace(olvl_block(rec), olvl19[m.group(1)], 1)
        stats["port olvl dates restored from FM19"] += 1
    mp = PROP_RE.search(rec)
    if mp and mp.group(1) == PLHS_ID and int(UID_RE.search(rec).group(1)) in layer_cleared:
        stats["port history records dropped (layer clears)"] += 1
        return None
    return port_history_to_fm24(rec)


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
    dated_olvl = {}                   # db_random_id → (uid, property) of list records with a date in the olvl
    for r in H.records(country_xml):
        if 'id="olvl"' in r and "<date " in r.split('id="olvl"', 1)[1]:
            m = RID_RE.search(r)
            if m:
                dated_olvl[m.group(1)] = (UID_RE.search(r).group(1), PROP_RE.search(r).group(1))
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
    for u23, c in compare.items():
        n19, n23 = c["lists"].get("Plhs", [0, 0])
        if not n19 or n23 > 0 or int(u23) in deleted:
            continue
        sp = save19.get(str(int(c["fm19"]) // MULT)) if int(c["fm19"]) % MULT == 0 else None
        rows = history_rows((sp or {}).get("history") or [], DB.SEASON_END_YEAR)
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

    path = DB.out(f"{country}_fm24_final.xml")
    if "--layer-only" in sys.argv:
        path = DB.out(f"{country}_layer_fm24.xml")
    elif "--club" not in sys.argv:
        # the single file (user 2026-12-06: XMLs are opened over the default FM24 database, no .fmf first):
        # the country file's port records, history in the FM24 row form, then the layer (last record wins)
        base = [port_record(r, olvl19, layer_cleared, stats) for r in H.records(country_xml)]
        base = [r for r in base if r]
        stats["port records"] = len(base)
        stats["port history records → FM24 form"] = sum(1 for r in base if PLHS_ID in r[:300])
        out = base + out
    if "--club" in sys.argv:
        club = int(sys.argv[sys.argv.index("--club") + 1])
        squad = set()
        for (u, prop), r in last.items():
            if prop == "Pcti" and u not in deleted:
                m = re.search(r'<record id="new_value">.*?<(integer|large) id="Ttea" value="(\d+)"', r, re.S)
                if m and (int(m.group(2)) if m.group(1) == "integer" else int(m.group(2)) // MULT) == club:
                    squad.add(u)
        base = []
        for r in H.records(country_xml):
            uids = [int(x) for x in re.findall(r'<large id="db_unique_id" value="(\d+)"', r)]
            if uids and uids[-1] in squad and ('<integer id="database_table_type" value="1"/>' in r[:120]
                                                or 'value="1094992978"' in r):
                r = port_record(r, olvl19, layer_cleared, stats)
                if r:
                    base.append(r)
        layer = [r for r in out if int(re.search(r'db_unique_id" value="(\d+)"', r).group(1)) in squad]
        out = base + layer
        path = DB.out(f"{country}_{club}_test_fm24.xml")
        print(f"test file: {len(squad)} persons at club {club}, {len(base):,} port records + "
              f"{len(layer):,} layer records")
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
