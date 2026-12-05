"""
build_club_sheets.py
Writes output/fm24/<country>_club_sheets.md: one sheet per club of the playable divisions, to compare the
FM21 editor (mod loaded) with the FM24 editor (country file imported) side by side.

Per club: final division, the mod's changes to the club (editor labels where known, stored values), and the
expected squad = persons of the file whose FM21-save contract is at the club (re-created base persons and
mod-created persons; search them BY NAME in the FM24 editor: the editor renumbers created persons).
Players in the FM24 squad that are not on the list are FM24 content the mod does not touch.

Inputs: output/fm21/<country>.xml, output/fm21/<country>_save_persons.json, reference/rosters/<country>.json
Usage:  python build_club_sheets.py italy [comp_id ...]   (default: the country's first two divisions)
"""

import json
import os
import re
import sys
from collections import defaultdict

TARGET = sys.argv[1] if len(sys.argv) > 1 else "italy"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FM21 = os.path.join(BASE_DIR, "output", "fm21", f"{TARGET}.xml")
SAVE = os.path.join(BASE_DIR, "output", "fm21", f"{TARGET}_save_persons.json")
ROSTERS = os.path.join(BASE_DIR, "reference", "rosters", f"{TARGET}.json")
OUT = os.path.join(BASE_DIR, "output", "fm24", f"{TARGET}_club_sheets.md")
MULT, LOW32 = 2 ** 32 + 1, 0xFFFFFFFF

DEFAULT_COMPS = {"italy": [32, 33], "spain": [67, 68]}
COMP_NAMES = {"italy": {32: "Serie A", 33: "Serie B", 43127172: "Serie C – Grupo A",
                        43127173: "Serie C – Grupo B", 43127174: "Serie C – Grupo C"},
              "spain": {67: "Primera División", 68: "Segunda División", 69: "Segunda B – Grupo I",
                        70: "Segunda B – Grupo II", 71: "Segunda B – Grupo III", 72: "Segunda B – Grupo IV",
                        2000032789: "Segunda B – Grupo V"}}
# club short names as shown by the FM24 editor (screenshots 2026-12-04); others by id / the mod's Cnam
CLUB_NAMES = {"italy": {
    1099: "Milan", 1100: "Roma", 1106: "Atalanta", 1111: "Bologna", 1114: "Cagliari", 1129: "Fiorentina",
    1132: "Genoa", 1135: "Inter", 1139: "Juventus", 1140: "Lazio", 1141: "Lecce", 1156: "Parma", 1165: "Reggina",
    1174: "Torino", 1178: "Udinese", 1179: "Venezia", 1181: "Vicenza", 2201: "Hellas Verona", 1102: "Alessandria",
    1105: "Ascoli", 1108: "Avellino", 1118: "Castel di Sangro", 1120: "Cesena", 1121: "Chieti", 1151: "Nocerina",
    1157: "Perugia", 1158: "Pescara", 1171: "Sora", 2188: "Benevento", 2193: "Catania", 1103: "Alzano Virescit",
}}
# club properties → FM editor labels, matched on Bologna's change list (FM21 and FM24 editors, 2026-12-04)
LABELS = {
    "Cnam": "Nome", "Cdvi": "Divisão", "Cext": "Extinto", "Crep": "Reputação", "Cmle": "Moral",
    "Catd": "Assistência", "Cmna": "Assistência Mínima", "Cmxa": "Assistência Máxima", "Ctlv": "Treino",
    "Ccba": "Balanço", "Ctbu": "Orçamento para Transferências", "Coin": "Outras Receitas", "Cdbt": "Dívidas",
    "Csoc": "Cláusulas de Venda", "Cmti": "Prestações", "Clps": "Última Classificação",
    "Cfvp": "Pessoas Favoritas", "Cdsp": "Pessoas Pouco Apreciadas", "Clgl": "Lendas do Clube",
    "CIcl": "Ícones do Clube", "Cafl": "Afiliações Actuais", "Clhs": "Historial",
}
MONEY = {"Ccba", "Ctbu"}
LSOP = {"0": "linha adicionada", "1": "coluna alterada", "2": "linha apagada", "3": "lista limpa",
        "4": "linha duplicada"}
POS = {"Pgoa": "GR", "Pdls": "DE", "Pdce": "DC", "Pdrs": "DD", "Pwbl": "DAE", "Pwbr": "DAD", "Pdmc": "MDC",
       "Pmls": "ME", "Pmce": "MC", "Pmrs": "MD", "Paml": "MOE", "Pamc": "MOC", "Pamr": "MOD", "Pace": "PL"}


def fcc(p):
    return int(p).to_bytes(4, "big").decode("latin1")


def records(path):
    buf = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("\t\t<record>"):
                buf = [line]
            elif buf:
                buf.append(line)
                if line.startswith("\t\t</record>"):
                    yield "".join(buf)
                    buf = []


def main():
    comps = [int(x) for x in sys.argv[2:]] or DEFAULT_COMPS.get(TARGET, [])
    names = dict(CLUB_NAMES.get(TARGET, {}))
    sn = os.path.join(BASE_DIR, "output", "fm21", f"{TARGET}_save_club_names.json")
    if os.path.exists(sn):    # short names from the FM21 save (fm21_club_history.py); editor names win
        for k, v in json.load(open(sn, encoding="utf-8")).items():
            names.setdefault(int(k), v[1])
    R = json.load(open(ROSTERS, encoding="utf-8"))
    div = {int(c): int(comp) for comp, clubs in R["fm21"].items() for c in clubs}
    adjust = {int(c): (int(a["comp"]) if a["comp"] else None) for c, a in R.get("adjustments", {}).items()}
    div.update(adjust)

    changes = defaultdict(list)          # club id → [(fourcc, text)]
    created_persons = set()
    extinct = {}
    for r in records(FM21):
        m = re.search(r'database_table_type" value="(\d+)"/>\s*<large id="db_unique_id" value="(\d+)"', r)
        prop = re.search(r'<unsigned id="property" value="(\d+)"', r)
        if not m or not prop:
            continue
        if prop.group(1) == str(int.from_bytes(b"ADDR", "big")):
            created_persons.add(int(re.findall(r'db_unique_id" value="(\d+)"', r)[-1]))
            continue
        if m.group(1) != "3":
            continue
        uid = int(m.group(2))
        if uid % MULT:
            continue                      # created entity (clubs in Italy are base)
        cid, p = uid // MULT, fcc(prop.group(1))
        if p == "Cdvi":
            c = re.search(r'<record id="new_value">\s*<(?:integer|large) id="competition" value="(\d+)"', r)
            div[cid] = int(c.group(1)) & LOW32 if c else None
        if p == "Cext":
            extinct[cid] = '<boolean id="new_value" value="true"/>' in r
        if p == "Cnam":
            n = re.search(r'<string id="new_value" value="([^"]*)"', r)
            if n:
                names[cid] = n.group(1)
        ls = re.search(r'<integer id="lsop" value="(\d)"', r)
        if ls:
            text = LSOP.get(ls.group(1), ls.group(1))
        else:
            v = re.search(r'<(\w+) id="new_value"(?: value="([^"]*)")?', r)
            if v and v.group(1) == "null":
                text = "vazio"
            elif v and v.group(1) == "record":
                c = re.search(r'id="(?:competition|Ttea|Cclu)" value="(\d+)"', r)
                text = f"→ {int(c.group(1)) & LOW32}" if c else "registro"
            else:
                val = v.group(2) if v else "?"
                text = (f"{int(float(val)):,} (valor guardado; o editor mostra em €)" if p in MONEY and val not in (None, "?")
                        else f"→ {val}")
        changes[cid].append((p, text))
    div.update(adjust)       # user decisions win over the mod's Cdvi (the converter writes them after it)

    save = json.load(open(SAVE, encoding="utf-8"))
    squads = defaultdict(list)
    for u, p in save.items():
        t = (p.get("contract") or {}).get("Ttea")
        if t is None or p.get("rtype") not in (1, 2, 3):
            continue
        name = p.get("Pcna") or " ".join(x for x in (p.get("Pfna"), p.get("Psna")) if x)
        pos = p.get("positions") or {}
        if p.get("Pgoa"):
            pos = dict(pos, Pgoa=p["Pgoa"])
        best = max(pos.values()) if pos else 0
        position = "/".join(POS.get(k, k) for k, v in pos.items() if v == best and best >= 15) or \
            ("staff" if p.get("rtype") == 1 else "?")
        kind = "criado pelo mod" if int(u) in created_persons else "recriado (base FM21)"
        squads[t].append((position, name, p.get("Pdob") or "", p.get("PCAB"), p.get("PPAB"),
                          (p.get("contract") or {}).get("Psnu"), kind))

    out = [f"# Fichas por clube — {TARGET} (FM21 com o mod × FM24 com o arquivo importado)", "",
           "Gerado por `build_club_sheets.py`. Para cada clube: divisão final, alterações do mod no clube (o que o",
           "editor do FM21 mostra na lista de alterações do clube) e o elenco esperado. Pessoas: **procurar pelo",
           "nome** no editor do FM24 (os IDs são renumerados na importação). Nasc. = data do mod (editor do FM21); o",
           "FM24 mostra 3 anos depois (todas as datas de pessoas são deslocadas +3 anos, de propósito).",
           "Jogadores no elenco do FM24 que não estão na lista são conteúdo do FM24 que o mod não toca: anotar.",
           "Linhas de historial 2021–2023 do clube: só existem no FM24 (apagar à mão).", ""]
    for comp in comps:
        clubs = sorted(c for c, d in div.items() if d == comp and not extinct.get(c))
        out += [f"## {COMP_NAMES.get(TARGET, {}).get(comp, comp)} ({comp}) — {len(clubs)} clubes", ""]
        for c in sorted(clubs, key=lambda c: names.get(c, str(c))):
            out += [f"### {names.get(c, 'clube ' + str(c))} ({c})", "", "- [ ] conferido", ""]
            ch = changes.get(c, [])
            if ch:
                agg = defaultdict(list)
                for p, text in ch:
                    agg[p].append(text)
                out += ["| Campo | Alteração do mod |", "|---|---|"]
                other = [p for p in agg if p not in LABELS]
                for p, texts in agg.items():
                    if p not in LABELS:
                        continue
                    label = LABELS[p]
                    if len(texts) > 2:
                        cnt = defaultdict(int)
                        for t in texts:
                            cnt[t] += 1
                        texts = [f"{n}× {t}" for t, n in cnt.items()]
                    out.append(f"| {label} | {'; '.join(texts)} |")
                if other:
                    out.append(f"| outros campos (rótulo não mapeado; quase todos limpos para vazio/0) | "
                               f"{', '.join('`' + p + '`' for p in other)} |")
                out.append("")
            else:
                out += ["Sem alterações do mod no clube (fica como no FM24, exceto divisão se ajustada).", ""]
            sq = sorted(squads.get(c, []), key=lambda x: (list(POS.values()).index(x[0].split("/")[0])
                                                         if x[0].split("/")[0] in POS.values() else 99, x[1]))
            if sq:
                out += [f"Elenco esperado ({len(sq)}):", "",
                        "| Pos | Nome | Nasc. (mod) | CA | PA | Nº | Origem |", "|---|---|---|---|---|---|---|"]
                for pos, name, dob, ca, pa, num, kind in sq:
                    out.append(f"| {pos} | {name} | {dob} | {ca or ''} | {pa or ''} | {num if num not in (None, 255) else ''} | {kind} |")
                out.append("")
    open(OUT, "w", encoding="utf-8").write("\n".join(out))
    print(f"written {OUT}: " + ", ".join(f"{k} {sum(1 for c, d in div.items() if d == k and not extinct.get(c))}"
                                          for k in comps))


if __name__ == "__main__":
    main()
