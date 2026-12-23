"""
wonderkids_candidates.py
Candidate list for the "missing wonderkids" task (user, 2026-12-05/06): FM17 players with PA >= MIN_PA, born up to
31/12/1987, absent from the FM21 retro save (the full 2001/02 database: FM21 base + mod). Any age (older players
the retro DB missed count too); the list shows the age on 01/07/2001. Born after 30/06/1987 = under the minimum
age in 2001 → separate section, user decides.

Usage: python -m tools.wonderkids_candidates ["<FM17 save .fm>" "<FM21 save .fm>"] [--min-pa 140]
    caches  output/2001/src/wonderkids_fm17_all.json, output/2001/src/wonderkids_fm21_all.json (delete to re-read)
    writes  output/2001/fm24/wonderkids_candidates.md

Absent = no FM21 save person with the same real birth date (FM21 save = real + 19) and a name token in common,
nor one with the same first name (4-letter prefix) and surname whose date differs in one part only (day, month
or year: Farfan, Storari, Riise, Mousa/Moussa Dembele). Same surname + year, other day and month → "possível".
The mod deletes ~400,000 FM21 base persons (save record type 16, no identity): Higuain, Marchisio... are really
absent. FM17 player record: CA u16 at +7, PA u16 at +9 (as FM21; Messi 198/200). Retired players are
non-players in the FM17 save (no PA): only 5 player records born before 1977 have PA >= 150.
Result 2026-12-06 (PA >= 140): 696 (636 born <= 30/06/1987, 111 of them aged 14; 60 born in 1987's 2nd half).

Profile FM_DB=2003 (default since 2026-12-08): the retro DB is the FM23 port. Its person list =
  - one pass over the FM23 XML (every port layer, last record wins): names, birth date (real + 19), DELE, ADDR
    → cache output/2003/src/wonderkids_fm23_xml_persons.json;
  - the FM23 base persons the port never touches (day-one save game_db walk, 331,224 uids; 174,674 without any
    XML record) → cache output/2003/src/wonderkids_fm23_base_uids.json.
  Names of base persons the port does not rename come from the FM17 save (same SI id) or the FM21 save (same uid).
  Deleted = DELE true and no other record (DELE plus other records = alive, as Totti in 2001/02: De Rossi,
  Casillas). A candidate whose FM17 id is a base person of the port is matched by id first: alive → present; untouched base person →
  separate section (present with the FM23 real date, i.e. a modern age). Age on 01/07/2003, minimum age =
  born up to 30/06/1989. Writes output/2003/fm24/wonderkids_candidates.md.
"""

import collections
import datetime
import glob
import json
import os
import re
import struct
import sys
import unicodedata

from fmretro import fm17_save_reader as F
from fmretro import fm21_save_reader as R
from fmretro import db_profile as DB
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FM17_SAVE = os.path.join(BASE_DIR, "anexos-claude", "Sem Título - Football Manager 17.0.0 (todas as ligas) v2.fm")
FM21_SAVE = os.path.join(BASE_DIR, "anexos-claude", "The 2001 02 DB v5.fm")
FM21_ANCHOR = 2454507090256627      # a mod-created person: walks the FM21 person table (Totti's uid does not)
AGE_SHIFT = 19
MULT = 2 ** 32 + 1
FM23_PROPS = {1348890209: "f", 1349742177: "s", 1348693601: "c", 1348759394: "dob", 1145392197: "del"}
ADDR = 1094992978
FM23_ANCHOR = 20178 * MULT          # Ancelotti, walks the FM23 base person table of the day-one save
STOP = {"da", "de", "do", "dos", "das", "del", "la", "le", "van", "der", "den", "el", "di"}
# display names of the nation ids confirmed in docs/rules/ids_confirmed.md (+ the learned FRA/GER/MAR/AUS)
NATION_NAMES = {
    776: "Itália", 796: "Espanha", 765: "Inglaterra", 793: "Escócia", 788: "Portugal", 784: "Holanda",
    799: "Turquia", 764: "Dinamarca", 772: "Grécia", 1651: "Brasil", 1649: "Argentina", 1652: "Chile",
    1653: "Colômbia", 1657: "Uruguai", 1655: "Paraguai", 156: "Peru", 1654: "Equador", 1658: "Venezuela",
    379: "México", 390: "EUA", 364: "Canadá", 757: "Bélgica", 798: "Suíça", 755: "Áustria", 791: "Rússia",
    787: "Polónia", 797: "Suécia", 763: "Rep. Checa", 794: "Eslováquia", 773: "Hungria", 790: "Roménia",
    760: "Bulgária", 761: "Croácia", 802: "Sérvia", 795: "Eslovénia", 759: "Bósnia", 800: "Ucrânia",
    789: "Irlanda", 785: "Irlanda do Norte", 801: "País de Gales", 786: "Noruega", 768: "Finlândia",
    774: "Islândia", 752: "Albânia", 781: "Macedónia do Norte", 770: "Geórgia", 775: "Israel",
    769: "França", 771: "Alemanha", 34: "Marrocos", 1435: "Austrália", 62002127: "Montenegro", 758: "Bielorrússia"}
POS = [("GR", "gk"), ("DD", "Pdrs"), ("DC", "Pdce"), ("DE", "Pdls"), ("MDC", "Pdmc"), ("MD", "Pmrs"),
       ("MC", "Pmce"), ("ME", "Pmls"), ("MOD", "Pamr"), ("MOC", "Pamc"), ("MOE", "Paml"), ("PL", "Pace")]


def to_date(r, p):
    day, year = struct.unpack_from("<HH", r, p)
    try:
        return (datetime.date(year, 1, 1) + datetime.timedelta(days=day - 1)).isoformat()
    except (ValueError, OverflowError):
        return None


def dump_fm17(save):
    b = F.load_file(save, "game_db.dat")
    names = R.find_name_tables(b)
    out = {}
    for pid, (s, e, _) in F.walk_persons(b, names).items():
        r = b[s:e]
        ident = R.locate_identity(r, *names)
        if not ident:
            continue
        p, f, su, c, _ = ident
        row = {"f": names[0].get(f), "s": names[1].get(su), "c": names[2].get(c), "dob": to_date(r, p),
               "t": r[0], "nat": struct.unpack_from("<I", r, p + 7)[0]}
        if r[0] in (2, 3) and len(r) > 130:
            row["ca"], row["pa"] = struct.unpack_from("<hh", r, 7)
            row["pos"] = {k: r[o] for k, o in F.FM17_POSITIONS.items()}
            row["gk"] = r[F.FM17_GK]
        out[pid] = row
    return out


def dump_fm21(save):
    b = R.load_game_db(save)
    names = R.find_name_tables(b)
    out = {}
    for u, (s, e) in R.walk_person_records(b, FM21_ANCHOR).items():
        r = b[s:e]
        ident = R.locate_identity(r, *names)
        if ident:
            p, f, su, c, full = ident
            out[u] = {"f": names[0].get(f), "s": names[1].get(su), "c": names[2].get(c), "dob": to_date(r, p),
                      "t": r[0], "full": full}
    return out


def dump_fm23_xml(path):
    """{uid: {f, s, c, dob, del, n, nd, addr}} from every person record of the FM23 port XML (last value wins)."""
    P, created = {}, set()
    rt = uid = prop = None
    inner = False
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if s == "<record>":
                rt = uid = prop = None
                inner = False
            elif s.startswith('<record id="new_value"'):
                inner = True
            elif inner:
                if prop == ADDR and "db_unique_id" in s:
                    created.add(int(s.split('value="')[1].split('"')[0]))
                elif s == "</record>":
                    inner = False
            elif s.startswith('<integer id="database_table_type"'):
                rt = int(s.split('value="')[1].split('"')[0])
            elif s.startswith('<large id="db_unique_id"'):
                uid = int(s.split('value="')[1].split('"')[0])
            elif s.startswith('<unsigned id="property"'):
                prop = int(s.split('value="')[1].split('"')[0])
            elif rt == 1 and 'id="new_value"' in s:
                p = P.setdefault(uid, {})
                p["n"] = p.get("n", 0) + 1
                k = FM23_PROPS.get(prop)
                if k is None:
                    continue
                if s.startswith("<null"):
                    p[k] = None
                elif k in ("f", "s", "c"):
                    v = s.split('value="', 1)[1].rsplit('"', 1)[0]
                    p[k] = v.replace("&apos;", "'").replace("&quot;", '"').replace("&lt;", "<").replace(
                        "&gt;", ">").replace("&amp;", "&")
                elif k == "dob":
                    d = {a: int(b) for a, b in re.findall(r'(day|month|year)="(\d+)"', s)}
                    p[k] = f"{d['year']:04d}-{d['month']:02d}-{d['day']:02d}"
                else:
                    p[k] = 'value="true"' in s
                    p["nd"] = p.get("nd", 0) + 1
    for u in created:
        P.setdefault(u, {})["addr"] = True
    return {str(k): v for k, v in P.items()}


def fm23_base_uids(save):
    return sorted(R.walk_person_records(R.load_game_db(save), FM23_ANCHOR))


def cached_at(path, fn, arg, label):
    if not os.path.exists(path):
        print(f"reading {label}...")
        json.dump(fn(arg), open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return json.load(open(path, encoding="utf-8"))


def retro_2003(fm17, fm21):
    """Persons of the 2003/04 DB as dump_fm21 rows {f, s, c, dob, full} (dob = FM date, real + 19) keyed by uid,
    plus the uid sets of deleted, 'DELE + other records' and untouched base persons."""
    xml = cached_at(DB.src("wonderkids_fm23_xml_persons.json"), dump_fm23_xml, DB.MASTER, "the FM23 XML (~1 min)")
    base = set(cached_at(DB.src("wonderkids_fm23_base_uids.json"), fm23_base_uids, DB.SAVE, "the FM23 save"))
    people, deleted, dele_other, untouched = {}, set(), set(), set()
    for u, p in xml.items():
        other = p.get("n", 0) - p.get("nd", 0)
        if p.get("del") and not other:
            deleted.add(int(u))
            continue
        if p.get("del"):
            dele_other.add(int(u))
        people[int(u)] = p
    for u in base:
        if str(u) not in xml:
            untouched.add(u)
            people[u] = {}
    out = {}
    for u, p in people.items():
        q17 = fm17.get(str(u & 0xFFFFFFFF)) if u % MULT == 0 else None
        q21 = fm21.get(str(u))
        row = {k: p.get(k) for k in ("f", "s", "c")}
        full = []
        for q in (q17, q21):
            if q:
                full += [q.get("f"), q.get("s"), q.get("c"), q.get("full")]
        dob = p.get("dob")
        if not dob and q17 and q17.get("dob"):        # base person, date not changed: FM23 = real date
            dob = f"{int(q17['dob'][:4]) + AGE_SHIFT}{q17['dob'][4:]}" if u not in untouched else None
        if not any(row.values()) and not full:
            continue
        row["dob"], row["full"] = dob, " ".join(x for x in full if x)
        out[u] = row
    return out, deleted, dele_other, untouched


def cached(name, fn, save):
    path = os.path.join(BASE_DIR, "output", "2001", "src", f"wonderkids_{name}_all.json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    print(f"reading the {name.upper()} save...")
    data = fn(save)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return json.load(open(path, encoding="utf-8"))


def norm(x):
    if not x:
        return []
    x = unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().lower()
    return [t for t in x.replace("-", " ").replace(".", " ").replace("'", " ").split() if len(t) > 1]


def real(d):
    return f"{int(d[:4]) - AGE_SHIFT}{d[4:]}"


def nation_labels(fm17):
    """FM17 nation index → name, by majority vote over persons of the *_save_persons.json files (FM21 Pnti)."""
    key = collections.defaultdict(list)
    for pid, q in fm17.items():
        if q.get("dob") and q.get("s"):
            key[(q["s"], q["dob"])].append(pid)
    votes = collections.defaultdict(collections.Counter)
    for path in glob.glob(os.path.join(BASE_DIR, "output", "2001", "src", "*_save_persons.json")):
        for p in json.load(open(path, encoding="utf-8")).values():
            if isinstance(p.get("Pnti"), int) and p.get("Pdob") and p.get("Psna"):
                ids = key.get((p["Psna"], real(p["Pdob"])), [])
                if len(ids) == 1:
                    votes[fm17[ids[0]]["nat"]][p["Pnti"]] += 1
    out = {}
    for idx, c in votes.items():
        nid, n = c.most_common(1)[0]
        if n >= 2 and nid in NATION_NAMES:
            out[idx] = NATION_NAMES[nid]
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    min_pa = int(sys.argv[sys.argv.index("--min-pa") + 1]) if "--min-pa" in sys.argv else 140
    if "--min-pa" in sys.argv:
        args.remove(str(min_pa))
    fm17_save, fm21_save = (args + [FM17_SAVE, FM21_SAVE][len(args):])[:2]
    fm17 = cached("fm17", dump_fm17, fm17_save)
    fm21 = cached("fm21", dump_fm21, fm21_save)
    year = DB.SEASON_END_YEAR - 1                       # 2001 or 2003
    last_ok, last_dob = f"{year - 14}-06-30", f"{year - 14}-12-31"
    deleted, dele_other, untouched = set(), set(), set()
    if DB.NAME == "2003":
        retro, deleted, dele_other, untouched = retro_2003(fm17, fm21)
        retro_label = (f"pessoas da DB 2003/04 (port FM23: XML com todas as camadas + base FM23 do save dia 1; "
                       f"{len(retro):,} pessoas)")
        out_path = DB.out("wonderkids_candidates.md")
    else:
        retro = {int(u): p for u, p in fm21.items()}
        retro_label = f"save FM21 *The 2001 02 DB v5* ({len(fm21):,} pessoas)"
        out_path = os.path.join(BASE_DIR, "output", "2001", "fm24", "wonderkids_candidates.md")

    by_dob, by_name = collections.defaultdict(list), collections.defaultdict(list)
    for p in retro.values():
        if not p.get("dob"):
            continue
        d = real(p["dob"])
        toks = set(norm(p.get("f")) + norm(p.get("s")) + norm(p.get("c")) + norm(p.get("full")))
        by_dob[d].append(toks)
        for t in norm(p.get("s")) + norm(p.get("c")) + norm(p.get("full")):
            by_name[t].append((d, toks))
    nat_name = nation_labels(fm17)

    rows, kept_base = [], []
    for pid, q in fm17.items():
        if q.get("pa", 0) < min_pa or not q.get("dob") or q["dob"] > last_dob or q.get("t") not in (2, 3):
            continue
        uid = int(pid) * MULT
        status = "ausente"
        if DB.NAME == "2003" and uid in retro:
            if uid in untouched:
                status = "base FM23 intocada"
            else:                                       # DELE + other records = alive (De Rossi, Casillas)
                continue
        toks = set(norm(q.get("f")) + norm(q.get("s")) + norm(q.get("c")))
        if status == "ausente" and any(toks & t for t in by_dob.get(q["dob"], [])):
            continue
        gone = False
        first4 = {t[:4] for t in norm(q.get("f"))}
        if status == "ausente":
            for t in set(norm(q.get("c")) or norm(q.get("s"))):
                for d, t2 in by_name.get(t, []):
                    if abs(int(d[:4]) - int(q["dob"][:4])) > 1:
                        continue
                    same = sum(a == b for a, b in zip(d.split("-"), q["dob"].split("-")))
                    if same >= 2 and (not first4 or first4 & {x[:4] for x in t2}):
                        gone = True
                    elif d[:4] == q["dob"][:4] and (toks - {t}) & t2 - STOP:
                        status = f"possível ({d})"
        if gone:
            continue
        p = q.get("pos", {}) | {"gk": q.get("gk", 0)}
        row = (q["pa"], q["ca"], q.get("c") or " ".join(x for x in (q.get("f"), q.get("s")) if x), q["dob"],
               year - int(q["dob"][:4]) - (q["dob"][5:] > "07-01"), nat_name.get(q["nat"], f"nat#{q['nat']}"),
               "/".join(n for n, k in POS if p.get(k, 0) >= 15) or "?", status, pid)
        (kept_base if status == "base FM23 intocada" else rows).append(row)
    rows.sort(key=lambda r: (-r[0], r[3]))
    kept_base.sort(key=lambda r: (-r[0], r[3]))

    out = ["# Wonderkids / jogadores ausentes da base retrô — lista preliminar", "",
           f"Fonte: save FM17 17.0.0 (todas as ligas) v2 vs {retro_label}.",
           f"Critério: jogador no FM17 com PA ≥ {min_pa}, nascido até {last_dob[8:]}/{last_dob[5:7]}/{last_dob[:4]}, "
           "sem ninguém na base retrô com a mesma",
           "data de nascimento real e um nome em comum. \"possível\" = homónimo com data próxima na base retrô (conferir).",
           f"CA/PA = valores do save FM17 (2016). Posições = rating ≥ 15. Idade = em 01/07/{year}.",
           "Já descartados: homónimos com o mesmo nome e a data diferente numa só parte (Farfán, Storari...)."]
    if DB.NAME == "2003":
        out += ["Mesmo id SI no port e pessoa viva = presente (fora da lista; DELE com outros registros = viva, como De Rossi).",
                "Pessoas da base FM23 que o port não toca estão",
                "numa secção à parte: existem, mas com a data real (idade de 2022)."]
    out.append("")
    sections = [(f"Nascidos até {last_ok[8:]}/{last_ok[5:7]}/{last_ok[:4]}", rows, lambda r: r[3] <= last_ok),
                (f"Nascidos 01/07–31/12/{year - 14} (abaixo da idade mínima em {year}; decidir)", rows,
                 lambda r: r[3] > last_ok)]
    if kept_base:
        sections.append(("Na base FM23 sem nenhuma mudança do port (presentes com a idade moderna)", kept_base,
                         lambda r: True))
    for title, src_rows, cond in sections:
        sel = [r for r in src_rows if cond(r)]
        out += [f"## {title} — {len(sel)}", "",
                f"| PA | CA | Nome | Nascimento | Idade {year} | Nação | Posições | Situação | FM17 id |",
                "|---|---|---|---|---|---|---|---|---|"]
        out += ["| " + " | ".join(str(x) for x in r) + " |" for r in sel]
        ages = collections.Counter(r[4] for r in sel)
        out += ["", f"Por idade em {year}: " + ", ".join(f"{a}: {n}" for a, n in sorted(ages.items())), ""]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    open(out_path, "w", encoding="utf-8").write("\n".join(out))
    print(f"{len(rows):,} candidates ({sum(r[7] != 'ausente' for r in rows)} to check), "
          f"{len(kept_base)} untouched base persons -> {out_path}")


if __name__ == "__main__":
    main()
