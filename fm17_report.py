"""
fm17_report.py
What the FM17 overlay changes, person by person, for checking in the editors.

Usage: python fm17_report.py <country> [--club <club id>]
       python fm17_report.py <country> --coaches   → <country>_fm17_coaches.md (staff attributes of the 2001
                                                    non-players, old → new) and <country>_future_coaches.md
    reads  output/fm21/<country>_save_persons.json, output/fm21/<country>_fm17.json (fm17_save_reader.py)
    writes output/fm24/<country>[_<club>]_fm17_changes.md
Rules as applied by person_builder / convert_to_fm24.py: personality, positions, feet, preferred number REPLACE;
preferred moves, relations, career plans, achievements ADDED; a relation target in both games takes the FM17 row;
disliked club = own 2001 club removed.
"""

import glob
import json
import os
import sys

from person_builder import relation_rows, REL_COLUMN, fm17_rows, to20

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PERSONALITY = {"Pada": "Adaptabilidade", "Pamb": "Ambição", "Ploy": "Lealdade", "Ppre": "Pressão",
               "Ppro": "Profissionalismo", "Pspo": "Desportivismo", "Ptem": "Temperamento", "Pcvy": "Controvérsia"}
POSITIONS = {"Pgoa": "GR", "Pdls": "DE", "Pdce": "DC", "Pdrs": "DD", "Pdmc": "MD", "Pmls": "ME", "Pmce": "MC",
             "Pmrs": "MDir", "Paml": "MOE", "Pamc": "MOC", "Pamr": "MOD", "Pace": "PL", "Pwbl": "DAE", "Pwbr": "DAD"}
LISTS = {"Pfvc": "Clubes favoritos", "Pdsc": "Clubes que não gosta", "Pfvp": "Pessoas favoritas",
         "Pdsp": "Pessoas pouco apreciadas"}
JOBS = {1: "Jogador", 16: "Treinador", 20: "Treinador Adjunto", 2: "Preparador", 54: "Treinador da Equipa Principal",
        26: "Preparador Físico", 34: "Treinador de Guarda-Redes", 48: "Treinador Equipa de Juniores", 14: "Olheiro",
        12: "Fisioterapeuta", 22: "Preparador de lances de bola parada"}
# current FM17 club job (contract): career-plan codes + 10 / 64 / 44 (FM17 editor: Petrachi, Tarantino, Milanetto)
JOBS.update({10: "Director Desportivo", 64: "Director do Futebol Jovem", 44: "Chefe dos Olheiros"})
COACHING_JOBS = {16, 20, 2, 54, 26, 34, 48, 22}
STAFF = {"NDca": "Treino Ofensivo", "NDdf": "Treino Defensivo", "NDfi": "Treino Físico", "NDgs": "Treino GR (remates)",
         "NDgh": "Treino GR (mãos)", "NDgd": "Treino GR (distribuição)", "NDmn": "Treino Mental", "NDtc": "Treino Táctico",
         "NDth": "Treino Técnico", "NDwy": "Trabalho Com Jovens", "NDde": "Determinação", "NDld": "Nível de Disciplina",
         "NDmm": "Gestão de Recursos Humanos", "NDmo": "Motivação", "NDja": "Avaliação de Capacidade",
         "NDjp": "Avaliação do Potencial", "NDtk": "Conhecimento Táctico", "NDmg": "Jogos Psicológicos",
         "NDph": "Fisioterapia", "NDbp": "Comprar Jogadores", "NDht": "Dureza do Treino", "NDsr": "Rotatividade do Plantel",
         "NDat": "Ataque", "NDdi": "Jogo Directo", "NDpr": "Pressão", "NDdp": "Profundidade", "NDfx": "Flexibilidade",
         "NDfm": "Dinâmica", "NDto": "Ritmo", "NDwd": "Largura"}
PLAC = {1: "Vencedor", 2: "Vice", 51: "Estreia no Clube Sénior", 53: "Primeiro objectivo do Clube Sénior"}
COMPS = {32: "Serie A", 33: "Serie B", 1301412: "Coppa Italia", 1301414: "Supercoppa Italiana"}
MULT = 2 ** 32 + 1


def old_staff(p):
    """The staff values person_builder.build_staff writes without FM17 (FM21 save, 1-20)."""
    raw = p.get("staff_raw_1_20") or {}
    scale100 = any(v > 20 for v in raw.values())
    vals = {k: (to20(v) if scale100 else max(1, v)) for k, v in raw.items()}
    vals.update({k: to20(v) for k, v in (p.get("staff_ca_shifted_1_100") or {}).items()})
    vals.update({k: to20(v) for k, v in (p.get("staff_non_ca_1_100") or {}).items()})
    return vals


def coaches(country, persons, f17, club_name, out_dir):
    def name(p):
        return " ".join(x for x in (p.get("Pfna"), p.get("Psna")) if x) or p.get("Pcna")

    def job(f):
        j = f.get("job")
        return f"{JOBS.get(j['job'], 'cargo ' + str(j['job']))} / {club_name(j['team'])}" if j else "sem cargo de clube"

    sel = sorted((u for u in f17 if u in persons and persons[u].get("rtype") == 1 and f17[u].get("staff")),
                 key=lambda u: persons[u].get("Psna") or "")
    lines = [f"# Treinadores e não-jogadores de 2001 — atributos do FM17 ({country})", "",
             f"{len(sel)} pessoas. Os atributos de staff do FM17 substituem os do FM21; CA/PA e reputação ficam "
             "como no mod. Ficam de fora: atributos de presidente, NDda e os de estilo sem código FM24.", ""]
    for u in sel:
        p, f = persons[u], f17[u]
        old = old_staff(p)
        ch = [f"{STAFF[k]} {old.get(k, '?')}→{v}" for k, v in f["staff"].items() if old.get(k) != v]
        lines += [f"## {name(p)} — FM17: {job(f)}", "",
                  "- " + (", ".join(ch) if ch else "sem diferença"), ""]
    path = os.path.join(out_dir, "fm24", f"{country}_fm17_coaches.md")
    open(path, "w", encoding="utf-8").write("\n".join(lines))
    print("written", path)
    rows = []
    for u, f in f17.items():
        p = persons.get(u)
        if not p or p.get("rtype") not in (2, 3) or not f.get("staff"):
            continue
        year = int(p["Pdob"][:4]) - 19     # real birth year (FM21 save dates are 19 years later)
        rows.append((year, name(p), f.get("job"), club_name((p.get("contract") or {}).get("Ttea"))))
    rows.sort(key=lambda r: (r[0], r[1]))
    groups = [
        ("A. Cargo técnico no FM17, nascidos até 1971 — jogador + não-jogador (atributos do FM17)",
         [r for r in rows if r[2] and r[2]["job"] in COACHING_JOBS and r[0] <= 1971]),
        ("B. Cargo técnico no FM17, nascidos depois de 1971 — só preferência de trabalho",
         [r for r in rows if r[2] and r[2]["job"] in COACHING_JOBS and r[0] > 1971]),
        ("C. Outro cargo no FM17 — preferência de trabalho do cargo",
         [r for r in rows if r[2] and r[2]["job"] not in COACHING_JOBS])]
    lines = [f"# Futuros treinadores — {country} (jogadores em 2001, não-jogadores no FM17)", "",
             "Cargo atual no FM17 (contrato com clube, 2016/17). Ano = nascimento real. Corte de 1971 aprovado "
             "(user, 2026-12-05).", ""]
    for title, grp in groups:
        lines += [f"## {title} ({len(grp)})", "", "| Pessoa | Nasc. | Clube 2001 | Cargo FM17 |", "|---|---|---|---|"]
        lines += [f"| {r[1]} | {r[0]} | {r[3]} | {JOBS.get(r[2]['job'], 'cargo ' + str(r[2]['job']))} / "
                  f"{club_name(r[2]['team'])} |" for r in grp]
        lines.append("")
    none = [r for r in rows if not r[2]]
    lines += [f"## D. Sem cargo de clube no FM17 ({len(none)}) — nada por enquanto", "",
              ", ".join(f"{r[1]} ({r[0]})" for r in none), ""]
    path = os.path.join(out_dir, "fm24", f"{country}_future_coaches.md")
    open(path, "w", encoding="utf-8").write("\n".join(lines))
    print("written", path)


def main():
    country = sys.argv[1].lower()
    club = int(sys.argv[sys.argv.index("--club") + 1]) if "--club" in sys.argv else None
    out_dir = os.path.join(BASE_DIR, "output")
    persons = json.load(open(os.path.join(out_dir, "fm21", f"{country}_save_persons.json"), encoding="utf-8"))
    f17 = json.load(open(os.path.join(out_dir, "fm21", f"{country}_fm17.json"), encoding="utf-8"))
    names = {}
    for path in glob.glob(os.path.join(out_dir, "fm21", "*_save_persons.json")):
        for u, p in json.load(open(path, encoding="utf-8")).items():
            names.setdefault(int(u), " ".join(x for x in (p.get("Pfna"), p.get("Psna")) if x) or p.get("Pcna"))
    clubs = {}
    for path in glob.glob(os.path.join(out_dir, "fm21", "*_save_club_names.json")):
        for c, v in json.load(open(path, encoding="utf-8")).items():
            clubs.setdefault(int(c), v[-1] if isinstance(v, list) else v)

    def club_name(c):
        return f"{clubs.get(c, '?')} ({c})"

    def target(prop, t):
        return club_name(t) if REL_COLUMN[prop] == "club" else f"{names.get(t, '?')}"

    if "--coaches" in sys.argv:
        return coaches(country, persons, f17, club_name, out_dir)
    sel = [u for u in f17 if u in persons and (club is None or (persons[u].get("contract") or {}).get("Ttea") == club)]
    sel.sort(key=lambda u: persons[u].get("Psna") or "")
    lines = [f"# FM17 changes — {country}" + (f", club {club_name(club)}" if club else ""), "",
             f"{len(sel)} persons with FM17 data. Persons of the club without a match in FM17 get no change.", ""]
    for u in sel:
        p, f = persons[u], f17[u]
        kind = "criado pelo mod" if int(u) % MULT else "recriado (id novo)"
        lines += [f"## {names.get(int(u))} — FM17 id {f['fm17_id']} ({kind})", ""]
        if f.get("Pdob"):
            lines.append(f"- **Data de nascimento** (FM21 save, +19 anos): {p['Pdob']} → {f['Pdob']}")
        old = p.get("personality") or {}
        ch = [f"{PERSONALITY[k]} {old.get(k)}→{v}" for k, v in (f.get("personality") or {}).items() if old.get(k) != v]
        lines.append("- **Personalidade**: " + (", ".join(ch) if ch else "sem diferença"))
        if f.get("positions"):
            op = dict(p.get("positions") or {}, Pgoa=p.get("Pgoa"))
            np_ = dict(f["positions"], Pgoa=f.get("Pgoa"))
            ch = [f"{POSITIONS[k]} {op.get(k)}→{v}" for k, v in np_.items() if op.get(k) != v]
            lines.append("- **Posições** (1 = vazio): " + (", ".join(ch) if ch else "sem diferença"))
        if f.get("feet"):
            oa = p.get("attributes_non_ca_1_100") or {}
            ch = [f"{'Pé esquerdo' if k == 'PDlf' else 'Pé direito'} {to20(oa[k]) if k in oa else '?'}→{to20(v)}"
                  for k, v in f["feet"].items() if k not in oa or to20(oa[k]) != to20(v)]
            lines.append("- **Pés**: " + (", ".join(ch) if ch else "sem diferença"))
        if f.get("Ppsq"):
            lines.append(f"- **Número preferido**: {f['Ppsq']}")
        have = set(p.get("preferred_moves") or [])
        add = [m for m in f.get("preferred_moves") or [] if m not in have]
        if add:
            lines.append(f"- **Movimentos preferidos acrescentados**: {', '.join(add)}")
        own = (p.get("contract") or {}).get("Ttea")
        cur = {(pr, row[REL_COLUMN[pr]]): row for pr, row in relation_rows(p) if pr in LISTS}
        for (pr, t), row in cur.items():
            if pr == "Pdsc" and own and t == own:
                lines.append(f"- **{LISTS[pr]}**: removido {target(pr, t)} (clube atual)")
        for pr, row in fm17_rows(f, own):
            if pr not in LISTS:
                continue
            t = row[REL_COLUMN[pr]]
            extra = "" if pr not in ("Pfvp", "Pdsp") else (", permanente" if row.get("perm") else "")
            if (pr, t) in cur:
                o = cur[(pr, t)]
                if o.get("leve") != row.get("leve") or o.get("rrea") != row.get("rrea") or \
                        bool(o.get("perm")) != bool(row.get("perm")):
                    lines.append(f"- **{LISTS[pr]}**: {target(pr, t)} nível {o.get('leve')}→{row['leve']}"
                                 f" (razão {o.get('rrea')}→{row.get('rrea')}{extra})")
            else:
                lines.append(f"- **{LISTS[pr]}**: + {target(pr, t)} nível {row['leve']}"
                             f"{' razão ' + str(row['rrea']) if row.get('rrea') else ''}{extra}")
        for x in f.get("career_plans") or []:
            if x.get("unmapped"):
                lines.append(f"- **Plano de carreira** NÃO escrito (código FM17 {x['job_fm17']}): {club_name(x['club'])}")
            else:
                lines.append(f"- **Plano de carreira**: + {'Quer ser' if x['condition'] == 1 else 'Não quer ser'} / "
                             f"{JOBS.get(x['job'], x['job'])} / {club_name(x['club'])}")
        for a in f.get("achievements") or []:
            opp = f", adversário {club_name(a['otea'])}" if a.get("otea") else ""
            lines.append(f"- **Feito**: + {a['year']} {club_name(a['team'])} / {COMPS.get(a['comp'], a['comp'])} / "
                         f"{PLAC[a['plac']]}{opp}")
        lines.append("")
    if club:
        none = sorted(" ".join(x for x in (q.get("Pfna"), q.get("Psna")) if x) for u, q in persons.items()
                      if (q.get("contract") or {}).get("Ttea") == club and u not in f17)
        lines += ["## Sem correspondência no FM17 (nada alterado)", "", ", ".join(none), ""]
    path = os.path.join(out_dir, "fm24", f"{country}{'_' + str(club) if club else ''}_fm17_changes.md")
    open(path, "w", encoding="utf-8").write("\n".join(lines))
    print("written", path)


if __name__ == "__main__":
    main()
