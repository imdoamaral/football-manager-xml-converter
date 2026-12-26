# Decision log — 2003/04 retro DB (FM23 port + FM19 + FM13 → FM24)

Dated findings and user decisions, oldest first (moved from docs/status.md on 2026-12-15). Current state and open items: [status.md](status.md). Paths in older entries are the ones of their date; `retro2001` files are in the tag `retro2001-final`.

Source = the FM23 port by Ruh Roh / casualdevon ("shmevon" on Steam; 63 leagues); the original FM19 release by
MadScientistFM (8 countries, attributes from CM 03/04) only VALIDATES (wages, values, history the ports lose).
Pilot: all of Italy, checked through Roma. Profile `FM_DB=2003` (default; `db_profile.py`), outputs in
`output/2003/src` and `output/2003/fm24`, references in `reference/2003/`. The 2001/02 work stays reproducible
with `FM_DB=2001` (Spain reconverted byte-identical, random ids aside, 2026-12-06).
Files (`anexos-claude/`, names start with "2003-04 Database"): FM23 XML (1.75 GB, 4,312,398 records, saved
from the editor file by the user; FM23 editor load ~20-30 min), FM19 XML (465 MB, 1,047,201 records), the two
.fmf editor files, FM23 day-one save (all 63 leagues), FM19 save (= the FM19 editor file).
Findings 2026-12-06:
- FM23 XML = the stack of every port layer (record versions 2636-2640 FM19, 2767/2773 FM20, 2959/2961 FM21,
  3029-3035 FM22, 3506-3509 FM23). Several records per (entity, property): the LAST one wins, a null
  new_value = back to the base value (Cdvi: 694/721 clubs = the save's club lists, the 27 others end in null).
  Collapsing the layers would only drop ~324k records (8%).
- FM22+ layers write refs as `<large>` + DBID (FM24 style), older layers `<integer>`: split_fm_xml.py
  normalises large refs for matching (`norm_refs`), records are written unchanged.
- 44,043 ADDR (mod-created persons, full data in the patch) vs 4,292 in 2001/02; 33,075 FM23-base persons
  changed; 593,116 persons deleted.
- FM19 ↔ FM23: the port kept the uids - 27,615 of the 28,099 persons the FM19 file changes have the same uid
  in FM23 → validation can match by uid.
- Person dates: mod offset +19 as before (Totti 27/09/1995 in FM23, which starts in 2022) → +1 year to FM24.
- FM23 day-one save: container OK (fm21_save_reader), game_db.dat 208 MB = the FM23 BASE database (331,224
  person records walked from Ancelotti; none of the 44,043 mod-created; 146,113 of the persons the mod deletes);
  the mod's changes are in person_db_changes.cmt (237 MB, binary change list, not decoded). Totti is not a
  record in game_db. Good source for the unchanged data of the FM23-base persons the mod alters (values before
  game start: no generated personality); 21,396 of the 108,543 changed uids found there - to investigate.
- check_country_ids italy (2003): FM23 save club lists 32/33 = 20 clubs each, Serie C = FM23's 43127172-74
  (3 x 20). Flags to confirm in the FM23 editor: MISSING 1301394, 1400403 (5 clubs' Cdvi), 1301397.
  Confirmed by the user 2026-12-08 (FM23 editor, 2003/04 DB loaded): 1301394 = UEFA Champions League,
  1301397 = UEFA Super Cup (international, not Italy's), 1400403 = Serie D Girone D.
- FM19 save reader (`fm19_save_reader.py` → `output/2003/src/fm19_save_persons.json`, 2026-12-06): zlib v07
  container (fm17_save_reader.load_file now reads v06 and v07), game_db WITH the patch applied (Totti 1991 =
  +15), FM17-style trailers, FM21 record layout except weight/height +116/+118. Validated against the FM19 XML
  (MadScientist's values): CA 5054/5054, height 3254/3255, weight 3206/3208, personality ~99.6%, positions
  97-99%; bravery / leadership 72% / 66% (open). 120,475 records = 27,110 live persons with identity + 89,995
  type-16 deleted stubs + 3,244 type 5; FM19-created persons (3,008, random uid) are not walked (data in the XML).
  Lookup tables (nation, club, person index) not resolved yet.
- FM19 ↔ FM23 match (`fm19_match.py` → `output/2003/src/fm19_fm23_match.json`, 2026-12-06): 17,441 FM23
  persons with an FM19 counterpart (uid 15,751; name + birth date +4 1,647; birth date + surname 43). Persons
  the MadScientist edited: players 4,726 of 4,947 matched, non-players 516 of 633; the ~12,000 unmatched are
  FM19-base persons he never touched (2018 staff with real birth dates). Totti FM19 12230 → FM23
  3965281820113271952 (name rule). Italy file: 1,705 of 3,823 persons matched (the rest are later-port
  creations: FM19 had only Serie A/B). The FM23 save's base records do NOT decode with the FM21 identity layout
  (Ancelotti → garbage): uid matches rely on the uid + the person being in the FM23 base walk.
- FM19 player history (fm19_save_reader, 2026-12-06): pl_hist rows carry real team / competition ids (no
  table); blocks have no pointer from the person and are aligned by anchors (2003/04 club from the FM19 XML in the
  last three rows + plausible age, LIS, equal gaps filled): 4,164 of 5,041 flagged persons get a block (Totti
  Roma 1991-2002 = real career, Maldini, Buffon Parma → Juventus). FM19 contract: FM21 layout - 1 (team index
  +44, wage +48: Totti 70,000 = the XML's Pcwg, marker 01 0b +52).
- Lost-fields report (`fm19_lost_fields.py italy` → `output/2003/fm24/italy_fm19_lost_fields.md`, per person
  `output/2003/src/italy_fm19_compare.json`), 1,705 matched persons: history lost for 252 created persons (Totti
  12 rows → 0) + 538 base; hidden attributes (versatility, consistency, injury proneness, dirtiness, important
  matches) lost for 100-211 created + ~290 base; weight 260 created; contract end 211, squad number 150, wage
  53 lost / 211 differ; personality lost almost only for base persons (= FM24 value by the confirmed order).
  WAITING: user's choice of what the FM24 layer recovers.
- **FM24 layer, first version** (`fm24_layer.py italy` → `output/2003/fm24/italy_layer_fm24.xml`, 2026-12-06,
  user approved the recoveries): 49,318 records - dates +1 (Pdob 3,367, Pcjd 1,235, Pcex 1,211: the port's last
  record copied with year + 1), FM19 recoveries where the port has no value (hidden attributes ~1,700, U21 caps
  ~280, weight 310, contract end 211, squad number 150, wage 53, personality of created persons ~90), career
  history for 788 persons (7,138 rows; 538 FM23-base persons cleared first). FM19 XML records copied as they are
  (FM19 version, dates +5); save-only values on an FM23 template record; history rows = person_builder + FM24
  rules. NOT YET: divisions FM23 → FM24, 2023 history, deletes. NEXT: user's import test (base .fmf opened in
  the FM24 editor, then import the layer, check "Sucesso"; Totti: born 1976+20=1996, weight 78, Roma history).
- Import tests over the DEFAULT FM24 database (user: XMLs are opened without the .fmf; the "Sucesso" column is
  only readable on small files), 2026-12-06: Totti alone OK; Roma (54 persons) → Emerson's port history failed
  (FM19 Plhs olvl lacks trib / join / leaving: every set "Não", rows at 1900) → port Plhs records rewritten
  in the FM24 row form (`port_history_to_fm24`; also Clhs / Pacl year <integer>, Pacl plac <integer>) → Emerson
  OK. Single file `fm24_layer.py italy` → `output/2003/fm24/italy_fm24_final.xml` (246,115 port records,
  30,089 history records converted, + layer = 295,433). Large-scale check planned through a save (start a game,
  save, read it) instead of the Sucesso column.
- Walter Samuel (108414, FM23-base person, keeps his id): achievement deletes failed - the porter shifted every
  date in the XML text, olvl included (Inter titles 22/05/2010 → 2012); records keep their db_random_id
  through the ports → `port_record` puts back the FM19 original's olvl (2,028 Italy records: Pacl, Coin, Cafl,
  Pnph). History deletes of persons the layer clears dropped (6,451). Undated achievement deletes can still fail
  where FM24's row differs (Boca 2nd place) - would need FM24 rows (save). FM20-FM23 records with dated olvl
  not checked (no originals).
- Saves renamed (2026-12-06, user): the saves with the user's manager name are FM24 (game_db version 3569 / "2430") →
  `anexos-claude/FM24 - Ligas Jogáveis.fm`, `FM24 - Roma.fm`, `FM24 - Barcelona.fm`.
- FM24 achievements (Ligas Jogáveis save, 2026-12-06, PARTIAL, scratch only): person_record_history_ls/dt as
  FM17; ls = 'tad.' header, u32 block count at 12 (45,008), blocks [u32 n][n u32 offsets]; dt rows 42 bytes,
  date (day 0-based, year) at dt[8+o], row = dt[8+o-18 : 8+o+24]: team index u32 at -15 (fm24_save_reader
  team table → real ids: Inter 881 → 1135), competition index at -7, opponent at -4, type +4, placing +8.
  NOT solved: person → rows. Blocks mix teams / years of different persons; no [u32 block][05] pointer in the
  person record (statistical search over 9,964 players with a contract: no consistent position).
  **DECISION (user 2026-12-06): option 2, LATER** - for FM23-base persons whose achievements the MadScientist
  edits, the layer clears Pacl and rebuilds their achievements up to 2003/04 from the FM19 save (FM17 layout:
  fm17_save_reader.achievement_rows + reference tables), like the history. FM24-only pre-2003 achievements are
  lost (accepted by choosing option 2).
- **Achievements from the FM19 save (option 2), done 2026-12-07** (`fm19_save_reader.read_achievements` →
  `achievements` in fm19_save_persons.json; fm24_layer.py step 3): FM19 rows = FM17 layout except the kind u16
  at +51; team / competition indexes as FM17 17.3.0 (Roma 954, Serie A 22), competition table needs a wide walk
  (records > 60 KB): 5,128 competitions. 13,214 persons with a block, 4,522 with rows up to 30/06/2003, 23,228
  rows. Placings 1-6 written as they are (3 = third place: Maldini / Milan 1989, 2000, 2003; Italy 1990).
  Checked: Totti 11 rows (debut v Brescia 1993, first goal v Foggia 1994, Coppa runner-up 1993 / 2003, U21
  1995 / 1996, Mediterranean Games 1997, Euro 2000, Serie A 2001 / 2002, Supercoppa 2001), Maldini (European
  Cups 1989 / 1990 / 1994 / 2003, World Cup runner-up 1994), Samuel (River 1997-98, Boca 1998-2000).
  Italy layer: 528 FM23-base persons with port Pacl records → clear + 965 FM19 rows (their 1,517 port Pacl
  records dropped); 97 port-created persons matched to FM19 (Totti) → 318 rows added; 32 without an FM19
  block keep the port's records; base persons with port Pacl but no FM19 match (~400) keep them too.
  NOT written: placing 255 rows (flag 64 relegated, 8 / 32 / 40 promotions; FM19 XML codes 50 / 52 / 54,
  FM24 codes unknown - needs an FM24 editor sample: a relegation and a promotion), 616 rows whose competition
  is not in the table. FM24-only achievements of FM23-base persons the port does NOT edit stay (FM24
  achievement table not decoded).
- **Second nations (PNRs) of the FM21 / FM22 port layers, fixed 2026-12-07** (Roma test): Lassissi (the FM21
  port's re-created person 3776994877757627585 - FM19 401279 is an orphan, absent from FM24 24.3.0) showed an
  empty "Segundos países" row instead of France = NO EU PASSPORT. The FM21 / FM22 layers write the column as
  "info" (blank 0); FM24 calls it "ntin" (blank 80 "Elegível para país"): the add worked, the set failed.
  `fm24_layer.port_pnrs_to_fm24` applies the 2001/02 converter's rule (info → ntin; a set on a blank row gets a
  set ntin 80 → 0 first). Italy: 107 records (FM23-layer records already use ntin: Emerson was OK). Column
  check of every port list property vs the FM23 layer: only PNRs, Plhs (already converted) and chst (FM19-FM22
  forms; competition history - with the divisions step) differ. Second nationality decides the EU passport
  (user): the large-scale save check must compare second nations (expected vs game).
  Seen in the test: Walter Samuel has Spanish second nationality from the FM24 base (no port record) - maybe
  anachronistic for 2003 (Real Madrid 2004/05): to review with the second-nations report (FM19 base values).
- **History of FM23-base persons the port edits with row deletes only, cleared 2026-12-07** (user, option A):
  Musacco 826261 (Roma test): 17 of 20 "Entrada apagada" Não - the deletes are FM19 rows (no join / leaving,
  written as 1900) and FM24's rows have join dates; only rows without a date in FM24 matched. Italy: 792 base
  persons outside the FM19 clear + rebuild had port Plhs deletes, 9,876 of their 9,881 deleted rows are >= 2003
  (the post-2003 career; FM19 layer 404 persons, FM21 layer 381). 185 are deleted by the port; the other 607
  get a clear and lose all port history records (39 sets on rows the clear removes). FM24 save: pl_hist is
  EMPTY (FM24 does not keep the database history there) - no FM24 rows to write exact deletes.
  **Pre-2003 rows written back from the FM19 save, 2026-12-07 (part 1)** (`fm24_layer.fm19_history_block`;
  fm19_save_reader also writes `fm19_history_blocks.json`: every block, flagged-person order, alignment): 135
  of the 607 get their FM19 block minus the rows the port deletes (1,151 rows): 129 by the block already
  aligned to the same id (they were missing from fm19_fm23_match - Musacco: Cosenza 1999-2000, Thiene 2001,
  Frosinone 2002 = FM24), 6 by a port anchor (free block in the order window; two (year, team) rows in common
  with the port deletes, or continuity: last row before 2003 at the club of the first deleted season). Sample
  checked (Scarpi, Frick, Pinilla, Taldo, Goretti...: each block ends where the port's deleted career starts).
  Still without rows: 391 not flagged in the FM19 save (absent or no history), 48 no anchor, 31 no free block,
  1 tie. **Part 2 (later, user decides after part 1):** the FM23 day-one save's pl_hist holds the history WITH
  the port applied (10,108 blocks, most ending 1995-2004; ls: block count at 12, blocks from 16; dt rows 40
  bytes at offset + 8: [u16 year][u16 year][flag][apps][goals][i32 -1][u32 team id x2][u32 comp id x2]..
  [join day u16, year u16][leaving] - team / competition are IDS); no person → block pointer and the FM23
  save's person records do not decode yet → continuity anchor only (weak).
- **Person deletes (DELE) failing in the Italy file, 2026-12-07** ("Criado" Não, user review: Marco Turati
  830819 and others): the record is the editor's form (anexos-claude/fm24_apagar_pessoa.xml, only the version
  differs); the 204 persons the file deletes carried 12,750 changes of earlier port layers. `port_record` now
  applies the 2001/02 converter's rule (deletes worked there): every other change of a deleted person dropped
  (created + deleted person: creation and delete dropped too). Test file `fm24_layer.py italy --uids
  830819,836330,1915386812,11252,15027,7983853` → `output/2003/fm24/italy_uids_test_fm24.xml` (6 deletes,
  FM19-FM23 layers): all 6 "Removido" Sim (user 2026-12-07). Absent from FM24 ("Registo não encontrado", delete
  still Sim): Davide Astori 1915386812, 836330.
- **Person type 5 and suspension clears, 2026-12-07** (Italy file review): "Criado" Não on Tomei 7980298 = his
  Ptyp 2 → 5 (FM19 layer). The 216 persons whose last Ptyp is 5 are type-5 stubs WITHOUT data in the FM19 save
  (the MadScientist's way of removing persons); FM24 refuses type 5 → written as a delete (`dele_record`, FM24
  form), their other changes dropped like the deleted persons' (215; 1 kept: alive with a name in the FM19
  save). "Suspensões / Lista limpa" Não (Comotto 829632, Narciso 3800030, Burzigotti 1408522): the FM19 / FM20
  layers' Pbnl clears, most likely failing on an empty list (no 2023 bans for 2003 persons) → dropped (39; the
  others belonged to deleted persons). Narciso is a type-5 person → now deleted. Test file `--uids
  7980298,829632,3800030,1408522` (100 records).
- **Uids test 2026-12-07 read in the FM24 editor (computer use):** Tomei / Narciso deletes Sim; Comotto,
  Burzigotti: club, contract, weight, birth date, Pslr, Pres/Plhs clears + rows Sim; every player field Não
  (CA/PA, reputations, PD* attributes integer AND string, Prid, Pdfn "Criado", Pcij clear). Cause: in the FM24
  base both are NON-players (editor: Comotto "Não Jogador", squad coach at Piacenza); Burzigotti's Ptyp 2 is the
  file's last change of him (order 71, after the player fields), Comotto has no Ptyp at all. Italy file:
  base persons with player data and no Ptyp 295, Ptyp after player data 4 (+2 created). Fix proposed: Ptyp
  first per person, and Ptyp 2 for base persons with player data and no Ptyp (no-op where FM24 has a player).
  **Implemented 2026-12-07** (`fm24_layer.ptyp_first`, on port records + layer): per person the last Ptyp
  moves right before his first record (after ADDR for created persons); FM23-base persons with player data
  (PCAB / PPAB / PD*) and no Ptyp get a Ptyp 2 (FM23-file Ptyp record as template). Italy: 295 Ptyp 2 added,
  796 persons with the type first. Uids test file 101 records (Comotto: added Ptyp 2; Burzigotti: his Ptyp 2
  first). Roma test file: 82 persons (7989206, a type-5 stub at Roma, is now deleted).
  **Bug fixed 2026-12-07 (late):** that first version skipped a Ptyp record BEFORE checking whether it was the
  person's first record, so persons whose first record was their Ptyp (Accardi 828431, Adami 705457, Alessi
  704635...) lost their type - the 524 found in the full import were 229 lost + 295 never added. Now: 0 base
  persons with player data without Ptyp, 1,322 persons with exactly one Ptyp, always their first record.
- **Editor tip: list the entities with failed changes** (FM24 editor, after loading a file): Base de Dados →
  Pessoas (or any table) → Editar Filtro → Juntar Condição → "Número de Alterações Falhadas" → "Pelo Menos" →
  double-click the value box, type 1, Enter → Aplicar Filtro. Shows the failing persons with their CURRENT
  type / club / job (Comotto: Não Jogador, squad coach). "Número de Alterações" works the same way (all changed
  entities). The table without a filter lists only 500 records; the bottom-left "Filtrar" box filters the
  menu, not the table.
  **Reading the errors of a big file (computer use, 2026-12-07):** with the full Italy file (280,882 changes,
  29,161 items) the "Alterações na Base de Dados" screen is unusable: "Filtrar Por ID/Nome" is disabled, "Ver
  Por" does not open, and typed keys go to the Ficheiro menu (Importar highlighted - risky). Working flow:
  Pessoas + the failed-changes filter (list capped at 500; click the "Tipo de Pessoa" / "Idade" headers to
  sort) → select a person → Editar → "Alterações" in the person's left menu = every change of that person
  with Sucesso, ONE scroll bar (scroll 20 per step). Limit used: a handful of persons per error pattern.
- **Full Italy file import 2026-12-07 (file of 22:40):** the 500+ failing persons are mostly "Não Jogador"
  (squad / assistant coaches in Serie C/D in FM24, ages 20-34): the file has NO Ptyp for 524 base persons with
  player data (Accardi 828431, Adami 705457, Alessi 704635) - it was written before ptyp_first's "Ptyp 2
  added" branch (the current code adds exactly 524 on that file) → regenerate. Players with failures: Seedorf
  11946 1 of 272 (Pfvp "Pessoas Favoritas" row set, favourite = 1915390286, a person created by an earlier
  port, absent from FM24 - known, not recovered); Dida 3301076 1 of 308 (PElg "Linguagens Adicionais" row
  delete: FM24 row differs from the olvl - manual-delete class).
- **Full Italy file import 2026-12-07 (file of 23:28, 281,408 changes): 80 persons with failed changes.**
  Read in the editor (Editar → Alterações) for 4 of them. Ids of created persons are the editor's own
  (renumbered): Cei 2002044091 = uid 3600755924174946334, Caccavale 2002042625 = uid 2748377736726347192.
  - **Davide Cei (editor 2002044091), 107 changes, 56 Não - player fields on a NON-player.** One created uid,
    two persons: the FM21 port (v3035) creates "Aleksandr Samedov" (ADDR dcty 2, then Ptyp 1 = non-player, then
    player data), later in the same block renames the slot "Davide Cei", coach (Brindisi, Treinador Primeira
    Equipa, N* staff CA/PA/reputations, PP* job preferences). The full list of what failed (= player-only
    fields; XML property in brackets):
    - ability / reputation: Capacidade Actual > 102 (PCAB), Capacidade Potencial > -85 (PPAB), Reputação
      Actual > 97 (PCRP), Reputação no seu País > 97 (PHRP), Reputação no Mundo > 20 (PWRP);
    - player traits (PPMs): Corre com a Bola pelo... > Sim (PMrr), Explora os Espaços > Sim (PMmc), Faz Entradas
      de Carrinho > Sim (PMdt);
    - feet: Pé Esquerdo > 20 (PDlf), Pé Direito > 8 (PDri);
    - positions: Médio Ofensivo Direito > 20 (Pamr), Médio Direito > 18 (Pmrs), Médio Ofensivo Esquerdo > 15
      (Paml), Médio Esquerdo > 12 (Pmls), Ponta-de-Lança > 10 (Pace), Médio Ofensivo Centro > 7 (Pamc);
    - technical (PD*): Cantos 8, Cruzamentos 13, Finta 13, Finalização 12, Primeiro Toque 13, Livres 12,
      Cabeceamento 9, Remates de Longe 12, Lançamentos Longos 10, Marcação 7, Passe 13, Marcação de Penáltis 6,
      Desarme 10, Técnica 13;
    - hidden (PD*): Versatilidade 12, Propensão a Lesões 14, Jogo Sujo 5, Jogos Importantes 10;
    - physical (PD*): Aceleração 15, Agilidade 12, Equilíbrio 12, Impulsão 10, Aptidão Física 10, Velocidade 16,
      Resistência 12, Força 7;
    - mental (PD*): Agressividade 14, Antecipação 13, Bravura 13, Compostura 10, Concentração 9, Decisões 11,
      Determinação 8, Imprevisibilidade 15, Liderança 9, Movimentação 14, Posicionamento 7, Trabalho de Equipa
      6, Visão de Jogo 13, Índice de Trabalho 10.
    Accepted on the same non-player (NOT player-only): names, ethnicity, birth date, nationality, birth city,
    club / join date, Altura (Phes), personality (Pada, Pamb, Pcvy, Ploy, Ppre, Ppro, Pspo, Ptem), Treinado no
    clube / país (Phgc / Phgn), N* staff CA / PA / reputations, PCJO job, PP* job preferences.
  - **Pellegrino 705882 (39 changes, 16 Não) and Sannino 3803733 (35 changes, 16 Não):** all 16 = Historial
    Como Não-Jogador / Entrada apagada (non-player history row deletes; the FM24 rows differ from the olvl).
    Everything else Sim (birth date, club, job, CA / PA, staff job preferences).
  - **Caccavale (editor 2002042625, created player), 71 changes, 11 Não:** all 11 = Historial Jogador /
    Entrada editada (Plhs lsop 1), right after "Entrada duplicada" rows (lsop 4) - the sets that follow the
    duplicates do not find their row.
  - **Fixed 2026-12-07 (`fix_person_lists`, fm24_layer.py), awaiting the import test:** (1) player fields of
    persons whose last Ptyp is 1 dropped (PCAB, PPAB, PCRP, PHRP, PWRP, PD*, PM*, the 6 positions; caps Piap /
    Pigl kept): Italy 58, Cei 56 = his 56 Não; (2) Pnph row deletes (FM21 port, 33 persons, 372 deletes)
    → one Pnph clear per person (the port itself clears Pnph for 1,358 persons and never adds rows; cost: the
    pre-2003 coaching rows FM24 has for those 33 go too); (3) created persons with Plhs duplicates (lsop 4):
    operations replayed (list empty in FM24) and the final rows written as the FM19 rows (person_builder), no
    duplicates: 279 persons / 2,063 rows (Caccavale 1995-2002, 8 rows); 11 whose operations name no row kept
    as they are. Test file: `--uids 3600755924174946334,705882,3803733,2748377736726347192,7986937,6100609,835610`
    (237 records).
- **Full Italy file import 2026-12-08 (282,304 changes): 46 persons with failed changes.** Read in the editor
  (Editar → Alterações) for 7 of them; every Não, as the editor shows it (campo / descrição):
  - **Costanzi 703901** (Não Jogador, 27 changes, 4 Não): "Criado" (no description); Emprego "Director do
    Futebol Jovem > Treinador do Plantel Principal"; Data Assinatura Último... "31 de Ago de 2018 >"; Contrato
    Expira "30 de Jun de 2023 >". (Tipo de Pessoa "Jogador / Não Jogador > Não Jogador" Sim; the later Clube
    Atalanta > / > ChievoVerona and the 2020 dates Sim.)
  - **Zahálka 3802675** (Jogador, 35 changes, 3 Não): Salário "0 (€) > 2.916 (€)"; Contrato Expira "> 30 de
    Jun de 2024"; Data Assinatura Último... "1 de Jul de 2020 >". All three come before his only Clube change
    ("> Como 1907", near the end); a later Contrato Expira "> 30 de Jun de 2025" Sim.
  - **Godeas 705375** (Jogador, 155 changes, 2 Não): Com Contrato Provisório "Não > Sim"; Com Contrato
    Provisório "Sim > Não".
  - **Ranocchia 7988517** (Jogador, 41 changes, 2 Não): Treinado no clube "Entrada apagada" (twice).
  - **Baiocco 705928** (Jogador, 164 changes, 2 Não): Feitos "Entrada editada" (twice) - the last two changes
    of the list, after Feitos "Lista limpa" + adds / edits that passed.
  - **Milanese 10277** (Jogador, 183 changes, 2 Não): Contrato Expira "> 30 de Jun de 2024"; Salário "0 (€) >
    3.849 (€)" - the first ones, before Clube "Unione Sportiva Triestina >" / "> Associazione Calcio Ancona";
    the same two values repeated right after the club change Sim.
  - **Marchegiani (editor 2002042489, created player)** (140 changes, 4 Não): Historial Jogador "Entrada
    editada" × 4, inside the history block that has many "Entrada duplicada" rows (the duplicates themselves
    Sim; the 4 failing sets are among ~40 sets that passed).
  Patterns: contract fields (Salário, Contrato Expira, Data Assinatura Último...) set before the person has
  a club in FM24 (Zahálka, Milanese, Costanzi); "Com Contrato Provisório" toggled Sim then Não (Godeas); Treinado no clube row
  deletes (Ranocchia); Feitos row sets (Baiocco); Plhs sets after duplicates (Marchegiani, like Caccavale).
  - **Fixed 2026-12-08 (fix_person_lists / Builder.list_row), awaiting the import test:** (1) repeated person
    scalars collapsed to the last record (Italy 18,897 records less; the earlier ones only failed); (2) booleans
    switched and switched back (final value = the first record's odvl) dropped: 633 (Godeas Pirc); (3) the
    person's last non-null club (Pcti) written first, right after Ptyp: 3,395 persons (Zahálka, Milanese,
    Costanzi); (4) Phgc / Phgn row deletes → one clear, like Pnph (Phgc 5 persons, Phgn 2; Ranocchia);
    (5) achievement rows from the FM19 save write the competition last (`list_row(..., last=("comp",))`): a
    competition FM24 lacks then fails alone (Baiocco: competition 37 and the year after it); (6) the history
    replay of created persons skips operations that name no row, as the editor does, and reads null values:
    290 persons / 2,182 rows, none kept (Marchegiani). Italy file 262,703 records. Test file: `--uids
    703901,3802675,705375,7988517,705928,10277,784962509993573680` (691 records).
    Uids test 2026-12-08: 5 of 7 clean. Left: Costanzi "Criado" (Pdfn) Não - a player field, now dropped on
    final non-players too; Baiocco's second FM19 achievement row (team 2232, absent in FM24: the team set Sim
    with a blank team, the 2 later sets Não) - Pacl rows now write competition then team last. Italy file
    262,702 records; test `--uids 703901,705928` (179 records).
- **Full Italy file import 2026-12-08, second (262,805 changes): 33 persons with failed changes.** Read in the
  editor (Editar → Alterações) for 7 of them; every Não (campo / descrição as the editor shows it):
  - **Baggi 3800847** (Não Jogador, 9 changes, 3 Não): Emprego "Treinador do Plantel Principal > Preparador
    Físico (Primeira Equipa)"; Data Assinatura Último... "1 de Jul de 2020 >"; Contrato Expira "> 30 de Jun de
    2028". Before them: Clube "> Piacenza Calcio" Sim, then Clube ">" (club removed) Sim.
  - **Toma 7990062** (Não Jogador, 8 changes, 2 Não): Emprego "Treinador do Plantel Principal > Fisioterapeuta
    (Equipa Principal)"; Contrato Expira "> 30 de Jun de 2028". Before them: Clube "> Parma" Sim, Clube ">" Sim.
  - **Frara 3804605** (Jogador, 75 changes, 2 Não): Salário "1.399 (€) > 3.149 (€)"; Contrato Expira "> 30 de
    Jun de 2026". Earlier: Clube "> Ternana Calcio" Sim, then Clube ">" Sim.
  - **D'Arrigo (editor 2002043358, created)** (Não Jogador, 49 changes, 2 Não): Emprego "Director do Futebol
    Jovem > Treinador (Primeira Equipa)"; Salário "0 (€) > 0 (€)". His Clube change reads "> * NENHUM REGISTO
    ENCONTRADO PARA 1133" (Sim: club 1133 does not exist in FM24).
  - **Baggio (editor 2002042712, created player)** (140 changes, 2 Não): Pessoas Favoritas "Entrada editada"
    (twice) - after Pessoas Favoritas "Nova entrada adicionada" Sim and a first "Entrada editada" Sim.
  - **Sarri 7981826** (Não Jogador, 12 changes, 1 Não): Linguagens Adicionais "Entrada editada" (XML: PElg
    lsop 1, column prof value 5, olvl lang 8 / prof 10 / proe 2, version 2637). Current language list:
    Idioma por Omissão Italiano; Linguagens Adicionais 1 row: Inglês, proficiência 2, Básico, "Não consegue
    falar língua" unticked.
  - **Gyan 1401127** (Jogador, 36 changes, 1 Não): Linguagens Adicionais "Entrada apagada" - the first of two;
    the second "Entrada apagada" Sim (XML: two PElg lsop 2, olvl lang 25 / prof 3 / proe 4 then lang 4 /
    prof 1 / proe 5, version 2637). Current language list: Idioma por Omissão Inglês; Linguagens Adicionais 2
    rows: Árabe proficiência 1 Nenhum, Francês proficiência 2 Básico, both "Não consegue falar língua" unticked.
  Patterns: contract / job fields after the port's null club (Baggi, Toma, Frara: Clube ">" then contract;
  D'Arrigo: club 1133 missing in FM24); favourite-person row sets (Baggio); language rows whose olvl is not
  in FM24's list (Sarri, Gyan).
  - **Fixed 2026-12-08:** the FM19 layer's Ptaj with team -1 (9 records, 9 persons: Baggi, Toma, Frara,
    D'Antoni 703593, Paresce 7990086, 707953, 11236, 705610, 704774) is the "Clube >" that removes the club
    → dropped. Italy file 262,693 records; test `--uids 3800847,7990062,3804605,703593,7990086` (264 records).
    **Manual (not fixable from the file):** D'Arrigo's club 1133 does not exist in FM24 (job / salary fail
    with it - pick his club in the editor); favourite persons created by an FM19-era layer, absent from FM24
    (Baggio 1915386331, Seedorf 1915390286 - remove the blank row); language rows that differ in FM24 (Sarri:
    English prof 2 → set 5 by hand; Gyan: Arabic row delete; Dida, Stojkov deletes).
- **Record order / fragmentation (checked 2026-12-07, uids test after the Ptyp fix):** the file keeps the FM23
  port file's order record for record (Comotto / Burzigotti: FM19 block v2636, FM20 2640, 2768, 2773, 2961,
  FM21 Ptyp 3032, then the layer 3569). The port file is itself fragmented (4,312,398 records in 1,244,586
  runs of one entity: each yearly port appended its block); the editor shows each run of consecutive records
  of one entity as one item, hence 18 items for 4 persons. Order matters only for dependencies (ADDR / Ptyp
  before the role's fields, clear before adds, last value wins). Editor's own form of a type change (sample
  `anexos-claude/jogador_nao_jogador.xml`): one Ptyp record with odvl = previous type (1 non-player,
  2 player, 3 both), then the new role's fields (ND* staff attributes, NPAT). Our Ptyp: Burzigotti's (FM21
  port) has no odvl, Comotto's added one odvl 0 (FM24 value 1) - accepted anyway. Possible cleanup, not done:
  per entity keep only the last value of each scalar (Burzigotti PPAB 111 → -7 → -6 → -75; Pslr / Prid
  true then false = no-op) and write one block per person - fewer changes, same result.
- **CURRENT STATE / NEXT (2026-12-08):** `python -m retro2003.fm24_layer italy` → `output/2003/fm24/italy_fm24_final.xml`
  (262,693 records; `--club 1100` = Roma test file, 8,049 records, `--uids` = test file of given persons, `--layer-only`). Roma import tests
  2026-12-07: achievements (Totti 11, Samuel 6), history (Panucci, Tommasi, Pelizzoli, Lassissi), Lassissi's
  France second nation (after the PNRs fix), Musacco's history clear (option A) OK. Full Italy import
  2026-12-08: 28 persons with failed changes (from 80), most with one failure - the hunt stopped there (user):
  the rest is manual in the editor (list above: D'Arrigo's club, Baggio / Seedorf favourites, languages,
  then the failed-changes filter). Next:
  1. user: manual fixes of the 28 persons (no rush);
  2. divisions FM23 → FM24 (rosters; first the user confirms in the FM23 editor the flagged ids 1301394,
     1400403, 1301397) and 2023 history;
     DONE 2026-12-08 (divisions; 2023 history still open): `reference/2003/rosters/italy.json` (target
     2003/04 rosters) → `fm24_layer.division_records` (86 Cdvi after the port's records: 51 to a tracked
     division, 35 null = out of Serie D); list for review `output/2003/fm24/italy_divisions.md`. Serie A/B/C
     = FM23 save club lists (the port's Cdvi already match them, except Cremonese 1167, untouched by the port:
     FM23 base Serie A, FM24 Serie B). Serie D: the port's group ids ignore geography (Bisceglie / Monopoli in
     FM24's Lombardy group) → FM24 group kept for its Serie D clubs, the others by region. Surplus (35) = FM24
     Serie D clubs not in the real 2003/04 Serie D (it.wikipedia) and not moved by the port, modern first
     (user). Future improvement (user): real 2003/04 Serie D clubs FM24 has below Serie D instead of modern ones.
     Absent from FM24: Giulianova 1133, Valenzana 6100166 (the port puts them in Serie C/A; the save does
     not list them). B teams (Atalanta U23 2000277208 C/A, Juventus NG 43457016 C/B; FM24 ignores their
     Cdvi). Editor check (user's prints): Atalanta U23 in Girone A (21, the other 20 = the 2003/04 target
     exactly); Juventus NG is NOT in Serie C in FM24 (division "Eccellenza Veneto
     Gr. B": the port's own C2dv record on Juventus 1139, FM19 layer) → Girone B = 20, nothing to do.
     Editor export (anexos-claude/fm24_atalanta_u23_sem_divisao.xml): a B team's division = C2dv
     (1127375990) of the PARENT club (Atalanta 1106) - why a Cdvi on the B team is ignored. The record is now
     generated (rosters json "b_team_division") → no manual removal; all tracked divisions 20 / 18 (262,780
     records). User's import 2026-12-08: import, merge, new game OK (divisions work). Seen in game: Roma
     players without names (FM23-base persons the port edits without name records - 12533 = Montella in
     FM24's base; open) and Serie A winners of FM24 left (Juventus 2004/05, 2011/12, 2014/15, 2015/16,
     Napoli 2022/23).
     Competition history DONE 2026-12-08 (`fm24_layer.comp_history_records`): the port's 117 chst deletes
     (FM19 rows: chsy = chey = year, chtf 0 - FM24 has season start = year - 1, chtf 4) replaced by 96 deletes
     of the FM24 rows read from the FM24 save (the 2001/02 project's `output/fm21/italy_save_comp_history.json`,
     rows after 2002/03; same form as the 2001/02 file). 2022/23 (not in the save; Serie A rebuilt from the
     league history, the other 6 not: Serie B play-off winner plwn, cup final venue / date): the user's editor
     export, kept in `reference/2003/comp_history/italy_2022-23.xml` (other countries: same export).
     Fix 2026-12-10 (user: Serie A showed a 2004 champion after the reimport; Roque Junior / Kaladze /
     Pelizzoli once only - duplicates fix OK): FM24's year = season END (Serie A 2004 = Milan, 2003/04), so the
     cut is the season start chsy >= 2003 (also the Supercoppa 2003 / 2004 rows, played in August after the
     game starts): 101 FM24 rows deleted (was 96).
     Club league history (Clhs) 2003+ still open.
     Survey of the 471 base persons left without pre-2003 history (2026-12-08, list
     `output/2003/src/italy_history_missing.json`): clubs Serie A 55, B 36, C 342, D 29, other 9; 46 with
     CA >= 120 (Helveg, Okan Buruk, Kily González, Antonioli, E. Chiesa, Manninger...). 287 (all "not flagged
     in the FM19 save") have NO name in the port nor in the FM19 save under the same id (Juventus 8074 CA 187,
     Milan 703963 CA 177 among them; their names come from FM24's base person of that id). The 10 nameless
     Roma players are NOT among the 471. Decoding the FM23 save's person records would also give names
     (useful for the nameless problem). Part 2: next round (user).
  3. part 2 of the pre-2003 history recovery - DONE 2026-12-10 (`fm23_history.py`, details in its
     docstring): the FM23 save's blocks follow the person index (trailer index of the game_db records, like
     FM21); FM19-known persons matched to FM23 blocks by (year, team) rows give 2,242 increasing anchors;
     between its anchors each person gets the block with evidence (rows the port deletes - they did not apply
     in FM23 either -, 2003 club, continuity). 260 of the 471 get FM23 rows (2,542 rows; Serie A 21, B 13,
     C 207...; Del Piero 8074 Padova → Juventus, Pirlo 703963 Brescia / Inter / Reggina / Milan). Left without
     rows: 76 not in the FM23 base, 14 no block between the anchors + 108 no block with evidence (most: no
     history in the FM23 save - retired in FM23's base: Helveg, Antonioli, Kily González, Okan Buruk, Tare),
     4 ties, 9 blocks taken by a better match. Person names: NOT decoded (game_db is the FM23 base; the
     port's changes are in person_db_changes.cmt). Run order: fm24_layer → fm23_history → fm24_layer.
     Import test `--uids 8074,703963,704213` (Del Piero, Pirlo, Colucci): OK (user, 2026-12-10);
  4. large-scale check through a save (user starts a game with the file and saves; we read the save) -
     including second nations (EU passport);
     FM19 alignment check (2026-12-10, user: Nesta in game with Chamot's career - FM19 block shifted by one,
     Chamot 8430 / Nesta 8432 both at Milan 2002, Rosario Central at 12): `fm23_history.py` now also aligns
     every flagged FM23 person (anchors without blocks starting before 13, DP between anchors) and checks the
     FM19 blocks the layer writes: Italy 539 checked, 526 agree, 13 disagree; the FM23 block replaces the FM19
     one only when the port facts (2003 club in 2002, continuity, age) support it better: Nesta, Grieco
     704863, Damonte 3804715 (`<country>_fm19_check.json`); 10 kept (Schopp: FM19 right). Port-created persons'
     FM19 history is not checkable this way (no FM23 base record). Test `--uids 8432,704863,3804715`: OK (user,
     2026-12-10).
     Duplicated players in game (user 2026-12-10: Roque Junior and Kaladze at Milan, Pelizzoli at Roma) = the
     "orphans" below: base persons absent from the FM23 base that the FM20 port re-created; their FM19-era
     records applied to nobody in FM23 but revive FM24's base person. Italy: 298 base persons of the file are
     absent from the FM23 base; 184 have a port re-creation with the same name (FM19 save names) → all their
     records dropped (15,022; `<country>_orphans.json`). Left (review): 88 without an FM19 name, 24 without a
     re-creation (Fernando Couto 1108, Branca 7944, Colomba 20187, De Canio 708021...; the 1915386xxx ones -
     Pirlo, Del Piero, Simic - are not in FM24 either), 2 with several matches.
  5. nameless players in game (Roma: 4606, 12533 Montella, 108414, 121098, 826261, 2008259, 3801597,
     3801611, 3801694, 7200103 - FM23-base persons the port edits without name records; Montella exists in
     FM24's base; cause not understood; first step: compare him in the editor, default database vs after
     the import); user 2026-12-10: name shown in the editor after the import AND in the merged database;
     in game without the merge: names OK (but FM24's default players stay - the merge is required, also to
     join the countries in one .fmf, modders' standard); Montella and Longo are NOT in the Empty Database.
     So the name is lost when the game is created from the merged database - cause open. Test 2026-12-10
     (`italy_1100_names_test_fm24.xml`: Roma file + Pfna / Psna (/ Pcna) with odvl = the same name, version
     3569, for 8 of them): all names shown after merge + new game, BUT Samuel, Dellas, Tomic, Chivu shown as
     Italian (no Pnti record in the file; their Phgn heritage nation is right) - the merge / game start loses
     the identity fields of these persons; written explicitly they survive. Musacco 826261 / Pelizzoli 3801694
     were orphan duplicates (dropped). FM24's shipped database (data/database/db/2300/2300_fm/people_db.dat:
     [8-byte header][u32 len][zstd frame]..., 377 MB) holds every person record (uid found for Montella,
     Samuel, Longo); names are not inline (name ids; lang_db.dat does not decompress the same way) - a source
     of FM24's exact identity values if decoded (client_db.dat / lang_db.dat = fmf. containers after 8 bytes:
     name_table_0/1/2, person_names...). Empty Database 24.3.0 (user's XML export, anexos-claude/Empty
     Database 24.3.0.xml, 2026-12-10) = 674,200 person deletes only (DELE true, is_client_field, version 3561);
     the 10 nameless ARE deleted there, but so are Longo, Malafronte, Cufre... (named); Panucci, Tommasi,
     Lassissi are not deleted (kept). Test built: `italy_1100_undelete_test_fm24.xml` = Roma file + DELE
     false for its 21 base persons (no explicit names). RESULT (user, 2026-12-10): nationality still Italian.
     The merged editor shows for Samuel / Montella "Removido" (Empty DB), "Removido" (the undelete), then
     "Criado": a person the Empty Database deletes is CREATED anew by the merge with only the fields the
     country .fmf carries. Samuel in game: birth city wrong; foot, height / weight, positions right (the file
     writes them). So every base person the file changes needs its full identity written: names, nationality
     (+ second), birth city... (2001/02 conclusion again). Source (user, 2026-12-10): FIRST an FM24 save (new game on the default
     database; the "Ligas Jogáveis" save already used for divisions / club history) read with the existing
     save reader - check that it gives names, nationality (+ second), birth city and covers every person the
     file changes; if persons are missing, the user creates an FM24 game with more leagues / full detail (as
     for FM19). Decoding FM24's shipped database (people_db.dat + name tables) only if saves are not enough.
     Postponed by the user ("em outro momento", 2026-12-10). Undelete records: not used.
     STARTED 2026-12-11 (user: item 5): `fm24_identity.py` reads the FM24 save "todas as ligas" (person
     layout = FM21's + one u32: nation index at DOB+9, birth city index at DOB+25; checked on 754 persons
     against the FM21 save: nation 752, city 741, names 733) → `<country>_fm24_identity.json` (Italy: 1,138
     base persons; 720 not in FM24). fm24_layer.identity_records writes Pfna / Psna / Pcna / Pnti / Pcbi with
     odvl = same value when no record of the file sets them (Italy ~1,115 each; file 277,764 records). Not
     yet: second nationalities, ethnicity / hair / skin (FM24 offsets unknown). Test: Roma file
     `italy_1100_test_fm24.xml` (17 persons) - import, merge, new game: OK (user, 2026-12-11: no failed
     change; Samuel, Montella, Dellas, Tomic, Chivu, Lupatelli, D'Agostino right).
     Second nationalities (2026-12-12, user: "siga"): relation list after the birth city ([01][n] at DOB+33,
     16-byte entries, kind 8 / sub 9 = other nation, extra = ntin; checked on Thiago Motta / Eder / Retegui).
     Written (editor-sample form: add, ntin set when not 80, nation set) only for persons the Empty Database
     deletes - all 1,138 Italian ones - and whose PNRs no record of the file touches: Italy 105 rows (file
     277,975 records). Roma test (user, 2026-12-12): no failed change, but Samuel had Spain TWICE - the merge
     keeps FM24's second-nation rows of the persons it re-creates (only identity fields are lost); Emerson OK.
     → rows no longer written (WRITE_PNRS = False); the reader stays (other_nations) for checks.
   - Full Italy import (user, 2026-12-12): 277,867 changes, errors on 5 persons only:
     Seedorf 11946 favourite person = Jurgen Seedorf, created in another country's file → FIXED
     (drop_foreign_refs: lists pointing at a port-created person this file does not create; Italy 4 records,
     also a club icon row of club 1189); Dida 3301076 language deletes and Zanetti 7931 career-plan delete:
     FM23 rows FM24 does not have (FM24 keeps Italian 10 / "wants to be Inter player" - plausible for 2003,
     left); Leonardo 11096 contract expiry (Pcex without odvl, FM24 director with blank contract) and Lippi
     (created person 2000067663, NRCJ recommended-CA role odvl 2 ≠ the created person's default): one field
     each, by hand. Merge / new game checks pending.
     Club errors (same import): Inter etc. - "Outras Receitas" (Coin) and "Afiliações Actuais" (Cafl) deletes
     "Não". The port only deletes those lists' FM23 (2022) rows (2003 lists empty); FM24's rows differ. FIXED
     (clear_emptied_lists): a club list whose port records are all deletes → one clear (Italy: 26 Cafl, 38
     Coin lists; 502 deletes replaced; file 277,322 records). Test: `italy_inter_milan_club_test_fm24.xml`
     (Inter + Milan club records only, 143).
     Follow-up (user, 2026-12-12; the editor's change list cannot be sorted: errors found per division):
     - ~276 persons OUTSIDE Italy with 4 failed changes (Rincón, Berisha...): identity records on persons the
       file DELETES → FIXED (identity skipped when the file has a DELE for the person).
     - Milan's debt (2022) left: the port clears Cdbt only for some clubs → FIXED (clear_finance_lists: Cdbt
       cleared for every roster club, FM24 and 2003/04 sides: 272). Inter's installments (Casadei, Onana) and
       the other finance lists: property ids unknown → editor sample asked.
     - Leonardo 11096 and Giraldi 1403533 (both PCJO 38 = Director, port; FM24 directors): Pcex (contract
       expiry, no odvl) fails for both - the only failures of each. Lippi and Sonzogni (created managers,
       NRCJ 0 odvl 2): fail for both. Editor sample asked to see the FM24 form.
     Editor sample `anexos-claude/italy_fm24_finances_contract_role.xml` (user, 2026-12-12) → FIXED:
     finance lists Coin / Cdbt / Csoc / Camc / Cmti (installments) cleared for every roster club unless the
     port already clears or edits that list (~260-300 each); Pcex without odvl gets odvl 1 Jan 1900 (46;
     Leonardo / Giraldi: an FM24 person without a club contract has no expiry field); NRCJ of created persons
     dropped (the editor's own form, 0 / odvl 2, is the same and still fails for them; editor helper field).
     File 277,616 records. Full re-import pending.
   - Wrong-information findings on Roma (user, 2026-12-12; not failed changes) - analysis:
     - club records (Tcap captain / Tvcp vice, C??n name / C??p player / dates of CH* transfer, CM*, CO*,
       CY*, CW* records): the port only nulls what FM23's base had; it blanks the NAME of 66 record groups
       without touching their player ref (CHR Alisson, 14 clubs...) and nulls Tcap of 20 clubs, Tvcp of 13
       only. Records FM23 = FM24 the port left (Dzeko 39 goals, De Sanctis 2013, Totti fastest goal 2009)
       need FM24's values: decode the club records in server_db, then null a record whose date is from
       2003/04 on or whose player was not at the club by 2003. Test `italy_roma_nulls_test_fm24.xml`: Tvcp and
       CHRp null WITHOUT odvl (does the editor accept them?).
     - retired shirt numbers (Totti 10, De Rossi 16; Aldair 6 is right for 2003/04): rule = delete rows of
       players active in 2003; property / row form unknown → editor sample asked (with Roma's sell-on clause
       list, not one of Coin/Cdbt/Csoc/Camc/Cmti).
     - club favourite persons (post-2003 persons): most are persons the Empty Database deletes → check after
       the merge before any research.
     - "Importância da Juventude" = Youth Importance (club's weight on youth development / playing U21s).
     Done after the Roma sample (`anexos-claude/italy_roma_finances_numbers_records.xml`, Tvcp / CHRp nulls
     without odvl accepted): Cbbl (sell-on) added to the finance clears; Tcap + Tvcp nulled for every roster
     club the port does not set (282 / 289); C??p nulled where the port blanks C??n (67);
     `fm24_club_records.py` decodes server_db table_45 (club records, ~45,000 entries) → person / transfer
     records dated from 1 July 2003 on blanked for roster clubs unless the port writes them (Italy ~700
     records; Roma: Dzeko CMO, De Sanctis CMC, Totti CFG / COP / COS, Alisson CHR, Schick CHF). File 282,184
     records; Roma club test `italy_roma_club_test_fm24.xml`: OK (user, 2026-12-12: records gone, Pruzzo /
     Fasanelli / Volk kept, captains and transfer records empty, Abraham's clause gone, no failed change).
     Streaks mapped from the sample `anexos-claude/italy_club_records_delete.xml` (12 CWR, 13 CLR, 14 CWL,
     15 CWW, 18 CWC, 19 CWS; g = 0, s / e null): 90 more blanked; file 282,454 records.
     Match records mapped from `anexos-claude/italy_fm24_club_records_player_records_games.xml` (7 CHA,
     8 CBW, 9 CBD, 25 CHS, 26 CLA, 29 CAA, 30 CHL; every field null, as the editor writes them; CMC s is an
     integer): ~430 more blanked; file 284,254 records (full re-import pending). Types 3 / 4 (apps / goals in
     every competition, Totti 784 / 307) have no editor field: left.
     Re-import check (user, 2026-12-12): records OK on Roma and Milan. New findings on Roma:
     - legends / icons (Clgl 1131177836 / CIcl 1128883052, row columns stage_name, ratio, rrea, cnst, stid):
       FM24's rows are untouched (the port rebuilds them for few clubs - Italy 1 record). Rows point at FM24
       person ids absent from the retro world ("NENHUM REGISTO": Totti, Cafu, Aldair, Sensi...) or at no
       person (name only: De Rossi, Di Bartolomei) → the game creates a person from the name = a second Totti
       next to the file's. FM24's rows are in server_db table_45 too (entries with ratio / rrea / person /
       name). Proposal: rebuild each roster club's lists (clear + add) from FM24's rows, the person linked to
       the file's person of the same name, and drop rows of persons who were not legends yet in 2003 (De Rossi;
       rule to decide).
     - club favourite / disliked persons (Mourinho, Zaniolo): FM24 rows; proposal: drop rows whose person had
       no link with the club by 2003 (2003 history) or did not exist in 2003.
     - captains of the era: now wanted (user). Options: research Serie A / B 2003/04 captains, blank below.
     - retired numbers: proposals wanted (user).
     Decisions (user 2026-12-12): all four proposals accepted; captains option (a) research Serie A + B.
     Done (fm24_layer.py, fm24_club_records.legend_rows → <country>_fm24_legends.json):
     - legends / icons: table_45 rows [club][person or -1][name][ratio][0x4f legend / 0x00 icon - Zidane /
       Pirlo in the Juve samples][rrea][cnst]. Row named like ONE file person (accents ignored, namesakes: the
       one with a spell at the club, absent orphans out) → stid set to that person (301 legends, 103 icons);
       person joined the club from 2000/01 on (first Plhs year) → row deleted (57 + 28: De Rossi, Trezeguet,
       Materazzi...); same person twice → lower ratio deleted (Candela). Rows of persons not in the file are
       left (name-only ones: the game creates the person).
     - captains: reference/2003/captains_italy.json (it.wikipedia season squads, 13 clubs found; 12 captains + 2
       vices set, Ballotta (Modena) not in the file = FM24-only person, item 7). Others stay null.
     Re-import check (user 2026-12-12): legends / icons linked, De Rossi out, captains OK. Aldair (editor
     2002043867) and Cafu (2002043866) had no history / weight: the port's FM22 re-creation is the player, the
     history sat on the FM19-era base person (2000066648 / 2000066637, absent from FM24, no creation → applies
     to nobody). merge_orphan_duplicates: base persons in the orphans' "absent" list with ONE re-creation of the
     same first name + surname + birth date (else first name + common name + birth year: Cafu "Moraes" 19/6 vs
     "Morais" 7/6) → their records of the properties the re-creation lacks move to it (Plhs, Pwes...), row
     deletes and the rest dropped. Italy: 10 persons. Remaining same-name + birth-date pairs: absent base +
     FM24 base (Pirlo, Del Piero, Kallon - the absent one applies to nobody, harmless) and real ones to check in
     game: two port creations (Garilli, Servi, Bolzan, Proietti, Egbedi, Iori, Masiello) or base + creation
     (Baiocco 705928, Morgia 3803724).
     Club favourite / disliked persons (Cfvp 1130788464 row leve, pers, perm, rrea, rnsp / Cdsp 1130656624 row
     leve, pers, perm + is_client_field; editor sample italy_fm24_favorite_person_deleted.xml, Roma + Milan):
     FM24's rows not located in server_db, no internal 2003 source (FM19 retro XML has none, FM19/FM23 bases
     are recent). relation_clears (both lists cleared for every roster club) REVERTED (user 2026-12-12: neither
     list is emptied). PENDING (future, user): the disliked list (Cdsp) could be cleared; favourites stay as
     FM24 has them. Function kept in fm24_layer.py, not called. Add format known
     (port: lsop 0, then sets on the default row leve 100, pers null, perm false, rrea 1, rnsp false) if a
     2003 source turns up.
     Retired numbers (Cren 1131570542, olvl rsnp record Pers | null, rsnn, rsnr): editor sample
     italy_fm24_retired_numbers.xml → reference/2003/retired_numbers_italy.json (Roma 6 / 10 / 16, Milan 3 /
     9 / 21). retired_number_deletes REVERTED (user 2026-12-12): retired numbers stay as FM24 has them.
     PENDING (future, user): retired numbers of the 2003 world; json and function kept, not called. Other
     clubs: FM24's rows not located; need samples (or by hand).
     Research candidates (unverified): Inter 3 / 4, Fiorentina 13, Cagliari 11 / 13, Brescia 10, Parma 6,
     Livorno 25, Vicenza 25, Chievo 31, Genoa 7, Messina 41, Siena.
     Full import 2026-12-12 (user's prints; commit 7a04815 + fixes, file 283,683 records):
     - Buffon 11133 "<Registo não encontrado>", 3 changes incl. "Criado": base persons absent from FM24 are
       CREATED by the editor on their first change, nameless (and the absent orphans too - so they were
       duplicates). identity_fm19: base persons with no identity in the FM24 save (546: absent from FM24, or
       not loaded in the save - Martins 831776) get names (FM19 save, same id; 219), nationality / birth city
       (FM19 indexes mapped by the persons both saves have; 199 / 103). merge_orphan_duplicates now also
       merges an absent orphan into a BASE person of the same name + birth date (Pirlo 1915386318 → 703963, Del
       Piero, Kallon; 22 merged) and runs after the identity records; only properties the target lacks move.
     - club lists Cafl / Coin / CSrs (reserve teams to create: Sassuolo): the port's records of the list
       before its first add (deletes, sets of old rows - Juventus income 2015-2021) → one clear; 89 lists.
     - Acireale 1101 history kept 2009 / 2010 (two FM24 rows in one season; the port's deletes of such years
       carry orde 1 / 2): deletes in three forms (orde null, 1, 2) for two-row seasons - one form applies, the
       others fail harmlessly. The "2003" the user saw: not explained yet (FM24's 2002/03 row is kept on
       purpose; the 2003/04 row = year 2004 is deleted) - check which season / division it shows.
     - PENDING, LOW PRIORITY (user 2026-12-12, check later): person list deletes FM24's rows differ on (Zé
       Maria 11135 languages PElg, Dida, Zanetti 7931 career plan) - FM24's row stays; no rule yet.
     Re-import 2026-12-12 (user): Juventus income OK. Acireale: two-row seasons gone; of the three delete forms
     orde null = Sim, orde 1 / 2 = Não → only the null form now, also replacing the port's (failed) deletes of
     two-row seasons. History ends with "2003" = the 2002/03 season (FM24 year = season end), kept on purpose.
     Buffon 11133: shown only as a RETIRED person under a new id (2002041518) - the editor's implicit creation.
     create_absent_persons: an ADDR (dcty 2 with player data) right before the first record of every base
     person absent from FM24 (not in the FM24 save, not among the Empty Database deletes): Italy 123. To test.
     Sassuolo CSrs still 2 failed deletes (the port deletes 2 FM23 rows, adds its 2003 reserve teams, then
     deletes again → the delete→clear rule leaves the list). DECISION (user 2026-12-12): back to the port's
     row deletes - clear_emptied_lists no longer called (failures of rows FM24 differs on stay: Sassuolo
     CSrs 2, Juventus Coin 5, Inter Cafl...).
     Re-import 2026-12-12: Acireale OK; Buffon now a Juventus player with his name, but empty otherwise (no
     height, birth city, not declared for Italy): absent_person_fill writes every field the file lacks from
     the FM19 save (ethnicity / hair / skin, personality, height / weight, reputations, positions, caps + PnrI
     83, attributes, heritage nation) for the 123 created persons: 2,891 records. Birth city only where the
     FM19 city index maps (122 indexes known - Buffon's 436 not): open.  User 2026-12-12: list of created persons asked
     (missing persons = urgent) → `output/2003/fm24/italy_created_absent_persons.md`. Of the 123: A 58 in the
     FM23 base (the port's game) - created; B 18 absent orphans with an FM19 name, no port re-creation
     (Fernando Couto 1108, Branca, Colomba, De Canio, Bettega...) - created; C 47 absent orphans with no name
     in any source - 41 have a port creation with the same birth date (Chiumento 837115) → dropped (45),
     Thuram 2000066836 / Redondo 2000066583 merged (3rd merge rule: surname + birth year, one candidate).
     Names of A not in the FM19 save: port's FM23 save (`fm24_identity.py --fm23-names <country>` →
     `<country>_fm23_names.json`, the FM24 person layout reads FM23 identity). File 284,617 records. To test.
     OPEN: 24 created persons without nationality, 54 without birth city, 21 without height / attributes (not
     in the FM19 save; FM23 save: port-created persons are re-keyed there and fm21_save_reader's decode is
     misaligned on the FM23 layout - a FM23 decoder would cover them). NOT CHECKED: persons in the port's
     2003 squads the file never names (the Empty Database deletes them) - needs a squad check (item 4).
     Re-import 2026-12-12 (user): Buffon complete OK (wage 55,000 = the FM19 original record, version 2636;
     relations empty: neither the port nor the FM19 XML writes them → FM17 pass); Fernando Couto OK; Thuram
     once. Redondo shown 3 times: 2002041143 (FM24 retired person) and 67230612 (FM24 namesake, 29) are both
     Empty Database deletes - gone after the merge; the file has one Redondo. Not a fault.
     FM23 SAVE READER (user: "sim", 2026-12-12): `python -m retro2003.fm23_save_reader <country>` (run before
     fm24_layer.py) → `<country>_fm23_persons.json` (base persons of the file, decoded) +
     `<country>_fm23_squad_check.json`. Layout voted on 1,255 players in both saves: header as FM19, fixed
     block +4 (positions 32, attributes 45, weight / height 123 / 125); identity as FM24 (ethnicity p+5, skin
     p+8, nation p+9, personality p+17..24, city p+25); hair colour numbering differs (not read). Contract:
     [end][start] ... [01 00 6c 07] at +38, team index at +47 (669 / 669). Tables read from the save's own
     entity tables (nation 251, city 54,689, team). Port-created persons are re-keyed in the save (matched
     by surname + DOB). Agreement with FM19 on 676 players: height 636, surname 662, positions 572.
     absent_person_fill: FM23 values first, FM19 for the rest. Squad check: 1,623 persons under contract at
     Italian clubs in the port's game; 2 the file never names (Sora: Baldini 705700, Battisti 3803033 -
     Empty Database deletes) → created from the FM23 save (ADDR, identity, contract, attributes). File
     285,697 records. Left: 13 created persons without birth city, 2 without nationality / DOB (orphans of
     group B, not in the FM23 save); 15 non-players without attributes (presidents / directors / managers:
     staff attributes not written). PENDING (relations of created persons): FM17 pass.
     Re-import 2026-12-12 (user): Baldini / Battisti at Sora, but 73 of 94 changes failed (CA on): they
     exist in FM24's default database as NON-players (Empty Database deletes them) - the ADDR does nothing →
     person type Ptyp 2 written first (as the port does for Buffon). Weight / height 0 = not set (FM23: 555 of
     1,062 players without weight, the game generates it) → not written. Filipe da Costa: no weight, not
     declared for a nation (no caps) = his state in the retro database. File 285,686 records. To test.
     STANDARD CHECK (user, 2026-12-12): after the full pipeline of a country, the import's failed changes are
     checked in the editor through the Persons / Clubs tabs filtered by errors - for every country.
     Retired numbers: LATER (user, 2026-12-12). Cren rows: rsnp person (null for Totti), rsnn number, rsnr
     reason, no date → post-2003 rows need a source (research per club); FM24 rows not located in server_db.
  6. club league history (Clhs) from 2003/04 on: delete FM24's rows - DONE 2026-12-10 (`fm24_club_history.py`,
     details in its docstring): FM24 save with every league (user, `anexos-claude/Sem Título - Football
     Manager 24.3 (todas as ligas).fm`); blocks → clubs by the port's own Clhs deletes (116 clubs, content
     match) + alignment between them for the other division clubs (170; check with half the anchors hidden:
     52 / 57 right - a wrong block only makes deletes fail). fm24_layer: 1,856 port deletes kept (FM24 rows),
     31 dropped (rows FM24 lacks), 3,040 deletes added (2022/23 rows, clubs the port never touched). Left (no
     block found, port deletes only): Chievo 1122, Castel di Sangro, Gualdo, Gela, San Marino, Pizzighettone,
     Belluno, Melfi, Meda, Montichiari, Virtus Lanciano, Vigasio, Matelica, Flaminia, Turris, Real Giulianova,
     43460739, RG Ticino. Test file `italy_club_history_test_fm24.xml` (Roma, Reggina, Ancona, Trento, Lecco,
     Monterosi). User's test 2026-12-10: Trento OK; Roma ended in 2002 (the port deletes 5 played 2002/03 rows -
     Roma 8th, real → now dropped); Ancona 2005 / 2006 and Lecco 2006 failed (2004/05-2005/06 rows mostly have
     orde 1, not in the save → those two seasons get both deletes, orde null and 1, one fails); Reggina: every
     delete failed, the port's too (its block was a content match far out of the club order - FM24 successor
     club?) → Reggina and Giulianova 1133 ("out of order") get a clear + the played seasons of that block;
     Monterosi 43269673: all failed = wrong block from the alignment (FM24 rows 2010-2023 stay: by hand).
     Rebuilt file 266,151 records; new test file with the same six clubs: OK (user, 2026-12-10) - Roma, Ancona,
     Lecco, Trento, Reggina right; failures only the expected ones (one of each orde pair: Ancona / Lecco /
     Trento 2 each) and Monterosi's 21 (manual).
     EXACT SOURCE 2026-12-10 (user: automate Monterosi-type errors and the 18 clubs without a block): FM24's
     installed database `data/database/db/2430/2430_fm/server_db.dat` (fmf. container after 8 bytes) holds the
     club league history WITH the team: table_37 (40-byte rows, competition / team index), table_24 teams,
     table_25 competitions (layout in fm24_club_history.py) - no save, no alignment. Roma = team 953 (78 rows =
     the save block), Monterosi 2010-2023, Chievo found; Reggina 1165 has no rows of its own (FM24 keeps them
     under 2000294941, Reggina 1914) → clear + rebuild as before, also Giulianova 1133 (→ Real Giulianova).
     Scope: division clubs + port clubs + every club with a 2003/04+ row in an upper competition (>= 30% of
     its later rows by division clubs: Serie A, B, C1, C2, Serie C, Serie D; Eccellenza and below not:
     `--all` would make 4,475 clubs / 33,940 rows): 838 clubs, 11,429 rows. Layer: 10,365 deletes added,
     1,930 port deletes kept. File 273,288 records; test file adds Chievo 1122 and Castel di Sangro 1118.
     Test 2026-12-11 (user): Monterosi OK; Ancona / Lecco / Trento: 2 failures each = the orde pairs (2005,
     2006), history right; Castel di Sangro: a 2021 Eccellenza row left - blank row (database 255 / 65535 =
     null in the stored row, FM23 XML form `<null id="posi"/>`...) → blank columns now written as null (247
     such rows; Castel di Sangro test OK, user 2026-12-11). User decision: lower leagues (Eccellenza and below) NOT included (no `--all`).
     Same database also holds people (people_db / pl_hist) and names (server_db name tables) - the identity
     item (5) can use it too;
  7. deletes of FM24-only persons (players that appeared after 2003). STARTED 2026-12-12 (user). FM24 save "todas as ligas"
     (389,641 person records) vs the Empty Database's 674,200 deletes: FM24's database ids end at 2002042199
     (the last delete); everything above is made by the game at start (newgens born 2007, generated staff -
     the "Pierluca Donnarumma" 2002093486 is one) and never in a database. Database persons the Empty
     Database keeps: 83 - Chinese / Brazilian officials and staff, 28 players (24 born 2005-2007: Cesaro,
     Moisa, Durakiewicz...; Robinson, Eliel, Haojie Li), 3 women (type 4), 8 empty stubs (type 5). None Italian
     of note; none is post-2003 star. So FM24-only persons are already gone after the merge (Donnarumma,
     Zaniolo, Mourinho deleted). Limit: persons of FM24's database not loaded in that save are not covered
     (people_db.dat not decoded). What remains of item 7 = ROWS that name deleted persons in lists the merge
     keeps (club favourite / disliked persons - the Cdsp pending item; legends already rebuilt on file persons).
     DECISION (user 2026-12-12): option (b) - wait for the mass check through a save after the merge (item 4)
     to see where empty rows remain; no list change now. The 28 surviving players: not deleted.
- FAILED CHANGES after the full import (user's Persons / Clubs tabs sorted by failures, 2026-12-12; Italian
  competitions without failures):
  - Clubs (Lecce 57, Inter 30, Milan 29, Fiorentina 23 ... Como 2): the port's row deletes of other income
    (Coin) and affiliations (Cafl) - FM19 / FM23 rows (Lecce: 57 Coin deletes = 57 failures, 2017-2019 FM19
    rows, version 2636) that FM24 does not have; FM24's modern rows stay. User 2026-12-12: "what does the
    2019 version do? The FM19 original prevails over the port" → analysed: the FM19 original deletes EVERY
    row of its base's Coin / Cafl in 71 Italian lists and adds none (author: empty in 2003); the port copied
    those records unchanged (2636 / 2640), so they failed in the port's own game too. Coin was also already
    cleared for every roster club by clear_finance_lists (the deletes hit an empty list). RULE
    deletes_only_lists_to_clear: a club list (Coin / Cafl / CSrs) the file only deletes from → one clear:
    Coin 38, Cafl 26, CSrs 12 lists (527 row deletes replaced). Mixed lists stay (Sassuolo CSrs: 2 expected
    failures). D'Arrigo: club 1133 = Giulianova, absent from FM24; Real Giulianova 43315321 already holds its
    2003/04 division slot → rosters json "successor" {1133: 43315321}, fm24_layer.successor_refs redirects
    every reference (41 records). File 284,876 records. To test.
  Re-import 2026-12-12 (user): D'Arrigo OK, Milan / Inter affiliations empty OK. Left: Napoli / Juventus 6
  (Coin: 5 FM19 deletes + 1 FM19 EDIT of a base row - the author keeps one income at its 2003 value: Napoli
  8,977,144 → 2,977,144); Reggina / Ancona 2 (the 2004/05-2005/06 club history deletes sent in both orde
  forms: orde 1 Sim, null Não); Como / Torino 1 (CSrs: FM19 adds + a delete of a base row).
  - ORDE DECODED: the u8 before "teams" in FM24's table_37 rows = orde (0 = null): equal on 1,934 port
    deletes (1,745 null, 189 = 1). fm24_club_history writes it, fm24_layer uses it (no double forms).
  - mixed_lists (club Coin / Cafl / CSrs lists with deletes AND adds / edits): one clear first, deletes
    dropped, a Coin edit of a base row → an add of the edited row (FM19-world dates +5: Napoli 2020-2024),
    the mod's adds kept. Reserve-team lists with an edit of a base row the mod KEEPS (1124, 43058693...) are
    left alone (a clear would remove the club's youth team). Coin 2 lists, CSrs 7. File 284,006 records.
  Re-import 2026-12-12 #2 (user): Napoli income OK; 26 clubs still failing (Cisco Roma 5, Union Brescia 4...).
  - FM19-era rows copied by the port keep <integer> entity refs inside olvl: every reserve-team edit with them
    failed, every one with <large> passed → olvl_large_refs (all records: 404 Cclu, 99 Nnat, 96 lang, 50
    competition, 48 stad, 5 Pers).
  - Port Clhs deletes kept only when the team count matches FM24's row too (Paternò 2010, Pizzighettone 2014).
  - Cisco Roma: the port clears its Clhs list → our 5 deletes skipped.
  - Not explained yet: Mezzocorona 7980357 (1 failure, only Clhs deletes; its FM24 2019 row is odd: 67 pts in
    21 games, lost / gfor blank). Two "Reggina": 1165 = the 2003 club (the mod's), 2000294941 = FM24's
    refounded Reggina 1914 (no division, history after 2003 deleted, finances cleared) - extinct? user's call.
    Ancona: only 1104 has changes (Ancona Lumignacco / Portuali Ancona are other clubs). File 284,001 records.
  - FM17 coverage measured (Italy file, 1,062 FM23 players, surname + real birth date): FM17 has them as
    PLAYERS: born <=1970 0%, 1971-74 1%, 1975-78 6%, 1979-82 35%, >=1983 91%; CA >= 140: 15 of 104. The rest
    are non-players (no hidden attributes / positions) or absent. An FM11-FM13 save would cover 1971-78.
  Re-import 2026-12-12 #3 (user): olvl <large> did NOT fix the reserve-team (CSrs) failures → FM19 copies
  (version <= 2961) of base-row edits / deletes dropped (52; structure follows FM23 / FM24, merge_rules.md).
  Mezzocorona: FM24 2017 row has -2 points (signed i16; read as 65534) → fm24_club_history reads points signed,
  -1 = blank (65535). Reggina 1914 2000294941 made extinct (user; rosters json "extinct", Cext true).
  Hidden attributes (PDcy, PDdt, PDim, PDij, PDvs) are set by BOTH mods (FM19 patch ~4-5k each, FM23 port
  16-35k each) and ~1,750-1,890 each reach the Italy file: the FM17 pass is not needed for them.
  Re-import 2026-12-12 #4 (user): Mezzocorona OK (history ends 2003 = 2002/03, correct), Reggina 1914 extinct
  OK. Left: Treviso 1 income edit (FM19 edit of a base row, no deletes) → now clear + add as Napoli; ~18
  reserve-team (CSrs) EDITS of base rows by the port itself (versions 3029 / 3507; Union Brescia 3, Virtus
  Verona 2, 1 each at Legnago, Giana, Fiorenzuola, Olbia, Latina, Turris, Virtus Francavilla, Mantova, Monopoli,
  Alessandria, Benevento, Pisa, Sassuolo) - some edits of the same kind pass, so FM24's stored row differs per
  club; effect: the youth team's league. Known residual unless FM24's CSrs rows get decoded.
  Re-import 2026-12-12 #5 (user): Treviso OK. 14 clubs left, all CSrs edits (Union Brescia 3, Virtus Verona 2,
  12 clubs 1 each). USER DECISION (a): accepted as a known residual. Italy's club tab is done.
  - Persons: created persons (Buffon, Ekong, Couto, Berlusconi...) got deletes / sets / clears of FM19 /
    FM23 base rows on lists that start empty → drop_ops_on_empty_lists (ops before the first add of the
    list, created persons only): 7 sets, 21 deletes, 312 clears dropped. Base persons in FM24: language
    deletes FM24 differs on (Zé Maria, Dida, Pincolini: pending low priority); Giraldi 1403533: non-player
    history clear (Pnph) - a clear of an empty list seems to fail sometimes; D'Arrigo (created, 2 fails, no list
    op): cause unknown - needs the editor's detail.
- NATION TABLES (user 2026-12-12: "the FM23 port does not adjust Italy's transfer values / weekly wages?"):
  confirmed - the FM19 original has 19 sets for Italy (NTRv 8, NWGv 11: 191-200 transfer 85M → 55M, wage
  245,000 → 100,000), the port none. nation_table_records writes them in FM24 form (table type 10, olvl =
  FM24 stored value from reference/2003/nation_tables/italy.json, copied from the 2001/02 project's editor
  readings). File 285,365 records. To test (transfer / wage screen of Italy).
  Audit of FM19 non-person records the port lacks: NTRv 213 / NWGv 207 (all nations), Tchl 628 (national
  team competition history deletes; Italy 18 - FM24's post-2003 national rows, World Cup 2006 etc., stay),
  Tcap 6 / Tvcp 5 (national captains nulled; Italy 1 each - FM24's captain is an Empty Database delete),
  club finance fields Ctbu / CMWE / Crmb / Ccba / Crep of 36 non-Italian clubs. NEXT candidates: national
  team history (Tchl) from FM24's rows like the club history; other countries' nation tables need their
  FM24 values (editor readings) per country.
- Orphans: FM19-base Totti (12230) is not in the FM23 base; his 131 FM19 records in the FM23 file apply to
  nobody; the FM20 port re-created him (uid 3965281820113271952) without history, weight, wage... ~1,810 FM19
  persons are orphaned this way (2,556 orphan base persons in the FM23 file). Match FM19 → re-created by
  birth date (+4) alone: 441 of 1,141 unique (Totti right) → names from the FM19 save needed.
- FM24 editor opens the FM23 .fmf (warning "base de dados antiga") and the FM19 .fmf: records unchanged, only
  header, nmcl → number_colour, FM19 kit colours red/blue swapped, 4 created-club refs renumbered. Dates NOT
  shifted: the porter shifted them in the XML text each year (2,595 of 2,666 persons +4 years FM19 → FM23 with
  the FM19 record version kept). (First plan "FM23 .fmf as base + separate layer XML" dropped: the user opens
  XMLs over the default FM24 database → one file per country, port records + layer.)
FM13 REPLACES FM17 as the late overlay source (user, 2026-12-13): wider coverage of 2003/04-era players (FM17 had born <=1970 0%, 1971-74 1%, 1975-78 6% as players). Scope = ALL fields suggested for the FM17 pass (merge_rules.md tables + hidden attributes + job preferences / future coaches), not only personality and relations; FM13 installed (game + editor); save / database reader not written yet.
FM13 decisions (user, 2026-12-13): (a) FM13 REPLACES in every REPLACE field above (personality, positions, feet, preferred number, birth-date fix, staff attributes) - as planned for FM17; ADD fields as above. Hidden attributes (PDcy, PDdt, PDim, PDij, PDvs): FM13 value REPLACES the FM19 / FM23 one - those come from the original 2003/04 mod, taken from CM 03/04, where many values are inflated for FM. Persons absent from FM13 keep the current values.
In-game minimum checklist (reusable per country): `docs/checklists/ingame_checklist_2003.md`.
Merge 2026-12-14 (user): "Serie A 19, Serie C Girone B 21" - Perugia 1157 stayed in Girone B: the orphan filter (persons the port re-created, italy_orphans.json) dropped every record whose uid matched, any table; orphan PERSON 1157 = CLUB 1157 → Perugia's Cdvi and 43 other club records lost. Filter now person records only (table type 1); rebuild: only club 1157 changed (40 → 84 records). File 284,016 records. To test.
Failed changes after that merge (user, 2026-12-14): clubs = the 15 accepted CSrs residuals (Union Brescia 3, Virtus Verona 2, 13 x 1); Perugia gone from the list. Persons: 'Kishan Raj' 2002042212 (88) = FM19-base 956682, port type 5, kept by the 'alive in the FM19 save' exception on a misaligned save record (DOB 1900, three persons' names) and created → exception now needs a real birth date: delete instead (216 type-5 deletes). The other ~20 persons (1-5 each: Martins, Coe, Dida, Seedorf, Tare, Zé Maria...) = language list (PElg) deletes / sets on rows FM24 holds differently, plus P2ni deletes (Martins, Montezine) and one career-plan delete (Migliaccio) - the low-priority item. File 283,925 records.
In-game check 2026-12-15 (user, `reference/2003/ingame_checklist_italy.md`; Serie A + B loaded; '?' = not checked; save `anexos-claude/Sem Título - Football Manager 24 (Itália - teste de merge).fm`): league sizes, squads, ages, Roma history, first matchday OK. Fixed: (1) Fernando Couto twice - absent orphan 1108 had no name at merge time (FM19 names written later) → merge_orphan_duplicates reads FM19-save names + 4th signature (shown name + birth date): merged into the port's re-creation. (2) Juventus legends Marchisio / Chiellini / Pirlo / Barzagli / Bonucci → LEGEND_MIN_AGE 25 (file birth date, game = real + 20): the row's person or its re-creation under 25 in 2003 → delete; a row without a person or whose FM24 person outlives the merge = namesake, untouched (Paolo Rossi). 187 legend / icon rows deleted. OPEN: Chiellini (831079, Livorno, 75 records, Empty Database delete) is NOT in the game (no person carries the file's surname) - cause unknown; wages: the port's 2961 layer raises FM19 wages x2.5 median (228 persons: Montella 49,500 → 175,000, Chivu 140,000) - FM19 vs port, user decision; Mancini history (Roberto 12523: Pnph cleared, nothing added; player history = FM24 real years) - details asked; club favourite persons (Cfvp) still FM24's (Pirlo, Bonucci at Juventus) - item 7 decision (b). Merged save: persons re-created by the merge get NEW ids (2002042xxx), so a mass check must match by name + birth date, not uid. File 283,645 records.
2026-12-15 (user): LEGEND_MIN_AGE REVERTED (a player under 25 may already be a club legend - alternatives to propose). WAGES: FM19 original (user decision) - the port's last Pcwg differing from the FM19 XML's last one → a set to the FM19 value (238 persons: Montella 49,500, Chivu 40,000); the port's value only where FM19 has none. ID check (user: ports kept the original ids - conflicts person/person and person/club): fm24_layer filters now all test the table type; person/person: 986 file base persons also in FM24 have the same surname in FM24 (1 spelling: Bojinov/Bozhinov). Mancini (Amantino, Roma): Venezia row in 2001/02 Serie A (13 apps) = the FM19 original's own error (real: 2002/03 Serie B, 13 apps 0 goals, from January 2003); his 2001 loan row is club 104776, named Coritiba by the FM19 mod (Wikipedia: Portuguesa / São Caetano loans in 2001).
Merged editor check 2026-12-15 (user): Ancelotti, Quagliarella, Galliani, Chiellini absent; Nedved only as a retired person 2002041317 (the editor's nameless stub, Buffon pattern). Two causes: (1) persons FM24 retired under new ids (Chiellini, Quagliarella, Nedved: not in the FM24 save) but listed among the Empty Database's deletes got no ADDR → create_absent_persons now creates every base person absent from the FM24 save (347 ADDR, was ~123; fields filled from the FM23 / FM19 saves: 18,160); (2) non-players without a person type (Ancelotti, Galliani) are not re-created by the merge → ptyp_first writes Ptyp 1 first for base persons with non-player data (ND*, PCJO, N* reputations) and no player data (136). File 297,052 records. To test: the 89-person screening list `output/2003/fm24/italy_missing_after_merge.md`.
PERSON CHECK (user 2026-12-15, option 1): fm24_layer.person_check prints, at the end of every build, the persons the merge would not have: (1) changed, not deleted, absent from the FM24 save and without an ADDR before their first change; (2) deleted by the Empty Database, alive in the port's game (FM23 save type 1 / 2, else FM19) and whose first change is not the person type. Both lists must be EMPTY before an import. First run: (2) found 8 coaches / presidents with only a contract change (Ballardini, Cellino...) → ptyp_first gives Empty-Database deletes without data their type from the port's game (1 non-player, 2 player; 16 deleted / 5 stub left out - the merge drops them as the port's game did). Italy: Ptyp 1 added 145, Ptyp 2 added 307; both lists 0; file 297,073 records.
Re-import 2026-12-15 (user): Chiellini, Quagliarella, Ancelotti, Galliani OK. Nedved twice: 2002042462 (the file's 8440, created, player, 30 - right) and 2002041317 'Pavel Nedvěd', retired person, 5 changes = FM24's retired person (in the Empty Database's delete list, never named by the file; the file's only other mention of 8440 is the Juventus legend delete) - its 5 changes asked to the user. Answer: 5 x 'Removido', success = the Empty Database deleting it; the editor lists it until the data is saved / reloaded, gone in the game (same as Redondo 2002041143, 2026-12-12). RULE: a retired-person duplicate whose changes are only 'Removido' is an Empty Database delete, not a fault.
ITEM 4 STARTED 2026-12-15: `merged_check.py "<merged save>" <country>` → output/2003/fm24/<country>_merged_check.md. Reads the day-one save on the merged database (user: Italy, all divisions; user confirmed Chiellini, Ancelotti, Nedved, Couto OK in it). Matching: uid, or old id in the uid's high half (the merge re-creates a person as old id << 32 | new id: Nedved 8440 << 32 | 2002042462), or name + birth date; a raw trailer search covers the walk's false trailers at the table's start (Maldini 45, Baresi 52, Tassotti 68 were read as missing). Deleted persons keep a nameless record: 'present' needs a live (named) record. Italy result: 9,830 live persons; missing 11 (7 SV Mattersburg players - Austria not loaded; Raimondi 7986841 Gallipoli, Bracaloni 2763 Savona, L. Vitiello 836982 Melfi; 1 nameless port creation at Sampdoria) - asked to the user whether they exist in the merged editor (game pruning vs import); duplicates 9 pairs, ALL from the port itself (both uids live in the port's FM23 save): Baiocco, Garilli, Masiello, S. De Angelis, Servi, Bolzan, Proietti, Iori, Morgia - rule asked to the user. Not yet: type, club / contract, squads, club lists (next steps of item 4).
User 2026-12-15 (merged editor prints): Raimondi 7986841, Bracaloni 2763, L. Vitiello 836982 and Gregoritsch EXIST in the merged database (changes OK) - pruned by the game at start: Gallipoli / Savona are in no loaded division, Mattersburg is Austrian (not loaded); Vitiello (Melfi) gets reputation 0 / weight 0 from the port's own 2640 layer (FM19 save: weight 73) - low priority, port data. RULE: a person missing in the game but present in the merged editor = game pruning, not an import fault.
DECISION (user 2026-12-15): port duplicates are MERGED. fm24_layer.merge_port_duplicates: same first name + surname + birth date, neither deleted → the person with more records is kept, the other's missing properties move to it, its creation record goes, references to it name the kept one. Italy: 10 (the 9 of the check + Morgan Egbedi, two port creations born 1/1/2000); base copies dropped (Morgia 3803724) are all Empty Database deletes. File 296,639 records; to confirm in the next merged save (merged_check.py duplicates = 0).
FM13 PASS STARTED 2026-12-15: the user's FM13 save (`anexos-claude/Sem Título - Football Manager 2013 (Todas as ligas).fm`) is ENCRYPTED (container 'afe.', each file [16][16][16-byte block][cipher]) - not readable. The FM13 install's database (data/db/1330/*.dat, 'tad.' + zlib) is not, and holds every person (no game pruning): `fm13_db_reader.py <country>` → output/2003/src/<country>_fm13.json. Decoded: names, birth date, nation, personality (9-byte table, FM17 order), positions, feet, hidden attributes (70-byte player table) - field order by correlation with the FM19 save (3,117 matched persons); TO CONFIRM in the FM13 editor (Totti / Pirlo; Totti's adaptability reads 0). Italy: 409,443 FM13 persons decoded, 2,521 file persons matched (2,135 with personality, 1,752 player data); 577 not found - mostly retired before 2012 (lower-league players born ~1970, presidents). Not decoded yet: staff attributes (ND*), preferred moves, relations, achievements, preferred number, second nationality, job preference, career plans; not applied to the file yet.
FM13 mapping CONFIRMED by the user (FM13 editor, Totti / Pirlo, 2026-12-15; Totti's adaptability is 0 there too). APPLIED: fm24_layer.fm13_records - REPLACE of personality, positions, feet, hidden attributes (PDdt, PDcy, PDim, PDij, PDvt) and the birth day on a first name + surname + year match (106; review list output/2003/fm24/italy_fm13_birth_dates.md - FM13 mostly right: Mancini / Miccoli / Bothroyd; Igli Tare the file right). Italy: 2,390 persons, 51,165 values written, 28,217 older records dropped; file 319,587 records. Staff table found (42-byte records, Ancelotti 20178) but the FM19 correlation is weak (329 staff matched) → FM13 editor values of Ancelotti asked to the user; relations, preferred moves, preferred number, achievements not located yet (Totti's FM13 editor values asked). DECISION (user 2026-12-15): the FM13 birth-day rule applies to ALL 106 (Igli Tare included). FM13 editor prints of Ancelotti (staff) and Totti (relations, moves, achievements) 2026-12-15 → decoded: staff record = FM17's staff byte order - 23 (all 28 values exact; 0 = not set → not taken; CA/PA in the person record [index][01][rep x3][CA][PA]); preferred moves = u64 before the first-name id (FM21 bit list; Totti's 5 exact); relations = list at birth date +19 ([table][kind][level][extra 79 = permanent][u32 index]; persons by person-table index, clubs by the server_db club table, SI ids = FM24 ids: Roma 1100, Inter 1135, Juventus 1139, Lazio 1140). APPLIED: staff attributes + staff CA/PA (89 non-players, game type 1), preferred moves (union, 792 persons). Birth-day fix now compared with the file's date before the pass (the reader matches the built file). RELATIONS (user 2026-12-15): persons NOT taken (2012 relations clash with 2003/04, merge_rules (b)); clubs APPLIED - fm24_save_relations.py reads FM24's club rows from the 'Todas as ligas' save (16-byte entries, club table Roma 741 → 1100): Italy 1,145 favourite + 251 disliked added, 222 level sets on FM24 rows, 523 equal, 93 already added by the file, 1 own-club dislike left out; base persons absent from the save (301, retired / pruned) get adds - a duplicate row is possible there. ACHIEVEMENTS (user 2026-12-15) APPLIED: FM13 'Feitos' table found in server_db.dat (tagged records, SI ids; Totti's 25 rows = the editor list, same order). Added to the FM19 rows where the layer rebuilds achievements (persons with an FM19 block), same cutoff (before 1 July 2003), only (team, competition, year) FM19 lacks: Italy 432 rows (Totti: Serie A 4th 1998, Euro qualifying 1999, World Cup qualifying 2001). 37 FM13 rows differ from an FM19 row only by one year (season convention or a real next title) - added, check in the editor. PREFERRED NUMBER not located: squad number = byte after the contract start date ([start][00][19][squad], Totti 10, De Rossi 16, Giovinco 12, user prints); the preferred number (De Rossi 10, Giovinco 10, Anelka 39) not found anywhere: person record, contract block, statistics over 20,000 players, the tagged tables of server_db, id / index cross-references in people / server / client / basic_people, and lang_db.dat (169 language sections of translated names, zlib after a [language id][offset] table). NOT APPLIED yet: preferred number, achievements, second nationality, job preference, career plans (not located).
PENDING, FUTURE (user 2026-12-15): Mancini (Amantino, Roma) history errors of the FM19 original itself - Venezia 2001/02 Serie A should be 2002/03 Serie B (13 apps, 0 goals), the 2001 loan row is Coritiba 104776 (real: Portuguesa and São Caetano, ids to confirm in the editor), 2000 Atlético Mineiro 18 apps (Wikipedia 20). Same kind of check for other persons later.
PENDING, MEDIUM PRIORITY (user 2026-12-15): legends / icons keep the current rule (joined the club from 2000/01 on → deleted); to adjust later (alternatives: seasons at the club up to 2002/03 - legend >= 5, icon >= 3; exceptions per club). DECISION: club favourite persons (Cfvp) follow the SAME rule as legends / icons (user: one decision for the three) - needs FM24's Cfvp rows located (not decoded yet).
(Old) FM17 pass: left out of the first 2003/04 flow, done at the end (user, 2026-12-06). Add/replace rules
for every overlay source: `docs/rules/merge_rules.md`. Required fields so far (user, 2026-12-10, Totti pilot):
hidden attributes consistency PDcy, dirtiness PDdt, important matches PDim, injury proneness PDij, versatility PDvs
(user 2026-12-10) (not decoded
in fm17_save_reader.py yet).
Open: Pcti/Cdvi ownership in split pass 1 reads every layer (a last null keeps an earlier layer's value) -
use the last record / the save's club lists; comp_names.json for 2003; rosters FM23→FM24.
FUTURE COACHES 2003/04 (user 2026-12-15, the 2001/02 rule on FM13 + FM24; all 5 recommendations approved): fm24_layer.future_coaches. FM13 club job decoded (contract [02 ff 00x6][start][00 19][squad][00x7][person index][team index][job]; FM17 codes: Totti 1, Ancelotti 16). 2003/04 players with an FM13 coaching job (17 = player-manager counted, Davids) born <= 1973 → A: Ptyp 3 + FM13 staff attributes + staff CA/PA + job preference 20; younger → B (preference); other jobs → C (preference); no FM13 job → FM24 2023 job (fm24_save_relations.py writes <country>_fm24_jobs.json, FM24 uid = SI id: Pirlo / Nesta / Gattuso 16) → B / C preference only; 2003/04 non-players → S (FM13 job preference). Codes 21 / 5 and FM13 staff without a club left out. Italy: A 125, B 209, C 83 (186 from FM24), S 60; file 330,423 records.
FM13 zeros (user 2026-12-15, Totti seen in FM24: adaptability 1, empty positions 1): personality and position 0 now written as 0 (the game draws the personality value at start; position 0 shows 0).
DAYS IN CLUB / NATION (user 2026-12-15, Pirlo seen in FM24: United States 1,091, Juventus Next Gen 335, Fatih Karagümrük 353 - FM24's own post-2003 values, the file wrote nothing): fm24_layer.days_in_nation_clears empties Pdcn for every 2003/04 person (game type 1 / 2) the FM19 original does not already clear (FM19: 568). Italy: 629 clears, file 331,052 records. How the game fills an empty list: to check in game.
REVIEW 2026-12-16 (user prints after the 16/12 import): FUTURE COACHES group A now requires FM13's staff CA / PA (Davids had 3 staff attributes, no CA / PA; FM13 staff records with CA / PA average 12.8 attributes, without 4.4) → Italy A 78, B 259, C 83, S 67; file 333,310 records. GOALKEEPER: FM13's value kept as it is (Totti GK 1, user). Failed persons: Buglio = job edit on club 6100166 (FM23 base club, absent in FM24; as D'Arrigo 1133); Conte / Gemiti = language row edits (PElg lsop 1, FM24's row differs; file: 47 edits, 22 deletes). Panucci achievements: the 'R. Madrid C' Champions League 1998 row is team 1738 in BOTH FM19 and FM13 (source data); the FM13 rows one year off FM19 are real other seasons (LaLiga 4th 1998 next to the 1997 title). Lanzaro / Curci: matched since the widened FM13 / FM19 matching (history, relations, ambition written).
2026-12-16 (user decisions): (1) CLUB CHECK = HIGH PRIORITY manual item: fm24_layer.club_check lists the persons whose last Pcti names a club absent from FM24 (club ids of the FM24 database dumped by retro2003.fm24_save_relations → output/2003/src/fm24_club_ids.json, 47,226 clubs) → <country>_absent_clubs.md. Italy: 17, all Valenzana 6100166 (Buglio + 16 players). (2) Champions League rows of team 1738 (Real Madrid C in FM24) → Real Madrid 1736 in the rebuilt achievements (FM19 + FM13 both carry 1738; Italy 1 row, Panucci). (3) FM19 pairs by surname + first name + day / month, any year, both sides unused / unmatched (fm19_match.loose_matches, identity from the built country file): Italy 61 (Pirlo, Del Piero, Pazzini, Lippi, Materazzi, Della Valle...), review list output/2003/fm24/fm19_loose_matches.md (REJECTED (user) rows stay out); 1,768 Italy persons with an FM19 counterpart; file 334,144 records.
2026-12-16 (user): Valenzana's 17 persons → free agents (free_absent_club_persons: 26 contract records, 1 relation row dropped); CLUB CHECK 0. FM19 loose matches: Carmine Esposito rejected (FM19 person born 1955, file 1973), the other 60 accepted (Bettega: same id, the port's year off); 60 pairs. Roma manual edits (roma_att.xml): extra edits beyond attributes = Lanzaro (hidden, weight, personality, positions, squad number 55, a move, favourite clubs), Curci (ambition, weight 90, hidden, club relations), Longo (positions), Tomic (long name cleared); none in the file since the csv was deleted (user, FM07-08 first) - Lanzaro's / Curci's values equal FM13 / FM19's (sources), except number 55 and Curci's weight (FM19 95). File 334,117 records.
2026-12-16 (user): the Roma manual edits had become the default of the user's editor database (an attribute the file does not name keeps the edited value). Decision: write every attribute of Roma's players from the FM23 save, then the FM13 pass (not FM19: attributes come from FM23, merge_rules). fm23_save_reader now also decodes the port-created persons (surname + birth date, 1,885 of 1,915 → <country>_fm23_created_persons.json; De Rossi, Aquilani, Zotti...). attribute_reset: 59 players, 1,040 attributes; the 1,069 edited attributes all covered. File 335,104 records.
2026-12-16 (user): FM07-08 overlay decisions - hidden attributes from FM07-08 even though 4 years older (Maldini injury proneness 17); personality only where FM13 has none, partial = only the fields FM07-08 names (Maldini keeps FM13's); coaches and directors too. Matches: 869 by id, 368 by surname + birth date (review list). Italy: 278 persons filled. File 335,655 records.
2026-12-16 (user): FM07-08 surname + birth date pairs (98) accepted as reviewed; a wrong pair found later is marked REJECTED in italy_fm0708_matches.md (the reader keeps it out).
2026-12-18 (user's notes, italy_fm24_final_att_manual_update.xml): (1) history - the FM19 save's block of a person the FM19 base holds as a stub (Ptyp 5) and the MadScientist revives is another person's (Kaka had Pirlo's career, Pirlo a Milan reserve's, Del Piero a Udinese player's, Baggio a Brescia player's; 11 of 13 contradict the XML rows). Fix (user: start with histories): fm19_lost_fields.stub_history replays the FM19 XML's Plhs operations on an empty list (the whole career, the stub has none) → compare json 'xml_history', used by fm24_layer instead of the save block (14 Italy persons). The other 803 FM19 save blocks spot-checked plausible. (2) positions (user): every player the file gives positions gets all 14, 0 where no source names one (positions_complete: 994 players, 9,909 values) - Rui Costa's centre-back value was FM24's, Emerson's / Nakamura's the editor default of a created person. File 345,776 records.
2026-12-18 (user): applied A - injury proneness (PDij) from FM07-08 over FM13 where FM07-08 has it (FM13 = 2012, veterans inflated: Buffon 17 → 10, Nesta 19 → 9; the other hidden attributes - versatility, consistency, dirtiness, important matches - stay FM13's; 345 persons); C - a favourite / disliked club row the file adds for a club FM24 already holds is dropped (Del Piero / Juventus; 5); D - FM07-08 matching by birth date + first name and similar surname, or common name (Cafu de Morais / de Moraes, Fernando Couto, Guly do Prado, Sereni; 6 pairs, flagged in the review list); E - POSITIONS_FROM_PORT exception list, Mancini (Roma) keeps the port's positions. B (FM13 club relations decoding) later. File 345,763 records.
2026-12-18 (user: B): FM13 relation entries end with a reason byte (0-10), not always 0 - fm13_db_reader rejected every list holding a non-zero reason (Buffon, Kaka, Nedved, Del Piero, Zambrotta, Coloccini... had none). Now read (reason kept in the json, not written): 1,752 Italy persons with relations (was 1,211), no other FM13 field changed. Build: FM13 clubs 1,763 Pfvc + 387 Pdsc added, 904 same as FM24, 281 FM24's level kept. Note: FM13 relations are 2012's (Zambrotta favourite Milan, Nedved dislikes Roma) - clubs taken by the rule of 2026-12-15. File 347,693 records.
2026-12-18 (user): capture and apply the attribute edits of italy_fm24_final_att_manual_update.xml (62 players: Roma 27, Milan 25, Juventus 10; 1,619 values incl. Astori CA 73 → 95) → reference/2003/manual_edits/italy.csv, applied last (all 1,619 are the file's last value). FM13 relations describing 2012 (Zambrotta favourite Milan, Nedved dislikes Roma) kept: they make a more realistic future scenario. File 347,720 records.
2026-12-18 (user): the 4 FM07-08 surname-variant pairs accepted (Fernando Couto, Guly do Prado, Cafu de Morais / de Moraes, Marco Sereni / Serena, same birth dates).
2026-12-20 (user's notes on the Inter / Juventus manual round, all proposals approved):
- Edits of italy_fm24_final_att_manual_update.xml (2026-12-20: 48 players, Inter 33 / Juventus 15) added to reference/2003/manual_edits/italy.csv: 1,195 new values, 663 replaced; csv 2,814 values of 110 players, all the file's last value.
- Weight 0: the port writes Pwes 0 (odvl 55 / 120 / 0) - Kallon, Martins, Biabiany without weight; dropped in port_record (259), FM24's value stays. Missing height / weight of port-created persons (Cristiano Zanetti, Beati): FM13 location not found (people_db person / player records, basic_people_db: no byte correlates with ~1,000 known heights); waiting for the user's FM13 editor values of Totti / Buffon / Del Piero as anchors.
- Empty histories (Kily Gonzalez, Buruk Okan, Helveg: base persons cleared, no FM19 / FM23 block - retired in those bases): FM13 player history decoded (fm13_db_reader.player_history: pl_hist_index / _id / _dt, raw, 30-byte rows, FM ids, real season years), 2,486 Italy persons; used after the FM19 and FM23 blocks: 108 persons written back. Still without rows: 98, mostly youths born 1986+ (no career before 2003 - correct).
- Port-created persons FM24 already holds (ADDR under a base id the Empty Database deletes: 277, Obafemi Martins - FM24 career to 2020, non-player history, later achievements): Plhs / Pnph / Pacl cleared right after their Ptyp (existing_created_clears), the port's clears / deletes of those lists dropped.
- Farinos: FM07-08 CA 126 / PA 150, FM13 CA 92 / PA 130 (basic_people_db.dat: [u16 CA][u16 PA]... before the trailer; Totti 150/160, Buffon 160/170).
- The user's two rule-of-thirds practices documented in merge_rules.md (not automated); the Helveg practice not recorded (user).
File 354,997 records, PERSON / CLUB CHECK 0.
- Height / weight (2026-12-20): FM13 field found on the user's FM13 editor values (Totti 180 / 82, Buffon 190 / 80, Del Piero 173 / 73): people_db.dat player block [u32 person index][02]... +39 u16 weight, +41 u16 height (fm13_db_reader.heights_weights; 314,470 blocks; 255 of 410 Italy heights = FM19's, most others 1-2 cm off; 2012/13 non-players - Brunner, Jancker, Longo - have none). FM07-08 covers far less (a change file: ~11,000 persons; of the created persons without a value 12 heights / 156 weights vs FM13 67 / 777; where both have one, 6 / 8 heights and 89 / 137 weights equal). DECISION (user): FM13 first, FM07-08 where FM13 has none, only for persons the file creates and writes no value for. Italy: 63 heights, 796 weights filled (Cristiano Zanetti 180, Beati 76); FM07-08 review list +1 row (Diomansy Kamara, height / weight only). File 355,856 records, PERSON / CLUB CHECK 0.
- Height / weight, same day: DECISION REVISED (user) - FM07-08 first, FM13 where FM07-08 has none (2007/08 closer to 2003/04, more realism). fm0708_fill: FM07-08 over FM13 on 180 heights / 255 weights of matched persons (written only where the file creates the person with no value: still 63 heights / 796 weights). FM07-08 review list 103 → 176 rows: 74 name + birth date pairs whose only use is height / weight (Adriano, Luca Toni, Cassano...). File 355,856 records, PERSON / CLUB CHECK 0.
- Height / weight divergences (user, 2026-12-20): a doubtful value takes the FM version's value closest to the real one (Wikipedia), not the Wikipedia value itself. Vives (Wikipedia 1.78): FM19 / FM23 178 (FM13 180, FM07-08 166); Sedivec (1.81): FM23 181. Jiranek / Adriano: FM13's heavier weight = ageing, FM19 / FM23 values kept. All four already written that way (file values, the fill does not apply) - nothing changed.
- FM07-08 review list (user, 2026-12-20): height / weight pairs listed only when the value reaches the XML - the reader leaves height / weight out of its review rule; the build appends a section "Height / weight written from FM07-08" (fm24_layer.fm0708_body_review; REJECTED marks there read back by the reader). Italy: main list 102 rows (Kamara out), height / weight section 20 rows (19 weights, 1 height). File 355,856 records, PERSON / CLUB CHECK 0.
- FM07-08 height / weight pairs checked on the internet (user, 2026-12-20): all 20 the same person (name, birth date, clubs) - none rejected. Six weights where FM13 is closer to the published one (aggregator sites) put in the manual edits csv as FM13's value: Ghomsi 78, Tognozzi 74, Moro 65, Minelli 76, Gragnaniello 78, Danilevicius 81. File 355,856 records, PERSON / CLUB CHECK 0.
- Obafemi Martins missing in game (user, 2026-12-21): FM24 holds his player retirement 30/6/2023 (PErt, editor 'Reformas'); the merge re-creates persons kept under an FM24 id with FM24's list rows, the date is before the game start → retired. 715 persons under an FM24 id had no retirement clear from the port (285 absent from the FM24 save - Martins' profile; 67 players in 2003/04 who are FM24 coaches - Inzaghi, Legrottaglie, Galante...). DECISION (user): retirement list cleared for all 715 (fm24_layer.retirement_clears, after Ptyp); empty FM24 lists give 'Lista limpa' failures (noise). File 356,571 records, PERSON / CLUB CHECK 0. Same cause, open: FM24 languages (PElg - Martins: Chinese, German, Russian, Spanish from his later career) and favourite clubs of persons absent from the FM24 save (Martins: Inter twice - favourite_club_duplicates reads the FM24 save, which lacks them).
- A / B (user, 2026-12-21): languages (PElg) cleared for every person under an FM24 id (1,425 - the port's / FM19's rows written after stay; Martins' Chinese / German / Russian / Spanish came from FM24); favourite / disliked clubs cleared for those absent from the FM24 save (375; Martins had Inter twice). One function: fm24_layer.fm24_list_clears (retirements, languages, clubs). Relations > Others (Phgn, home-grown nation) of Martins = the port's Italy row, kept.
- Wrong careers (user, 2026-12-21: Fabio Cannavaro had Hernan Crespo's - River, Parma, Lazio, Inter): FM19 save history blocks have no pointer from the person and are aligned by anchors (fm19_save_reader.align_history); Crespo's block (last club Inter 2002) anchored on Cannavaro (Inter 2003). Every FM19 / FM23 block is now checked against FM13's player history (the person's own id): fewer than half of its (season, club) rows matching FM13's in the seasons both have → FM13's rows written (fm24_layer.checked_block). Italy: 48 persons (41 + 7; Cannavaro → Napoli / Parma / Inter, Nesta → Lazio only, Bonomi, Della Morte, Handanovic...). 31 FM19 blocks have no FM13 history to check (Di Biagio, Montero, Pagliuca, Dahl Tomasson...): spot-checked, careers right. File 358,843 records, PERSON / CLUB CHECK 0.
- Block check refined (user's print 2026-12-21, Handanovic got FM13's 2002 Slovan / 2003 Domzale 7 apps): FM13 is often one season later than FM19 → the match is taken at the best shift (0, +1, -1); and FM13 rows are written only before the retro season (its 2003 row holds the 2003/04 games; the FM19 blocks end in 2002) - also for the FM13 fallback of persons with no FM19 / FM23 block (Helveg: 2003 Inter row gone). Italy: 34 + 5 blocks replaced (Cannavaro, Nesta...), Handanovic / Jaime Gonzalez back to FM19. Martins' languages: none left (OK, user). File 358,606 records, PERSON / CLUB CHECK 0.
- Rule of thirds v3 (user, 2026-12-22; manual calibration, documentation only) recorded in merge_rules.md, replacing the two practices of 2026-12-20 and the user's v2: thirds rounded up, then ±1, then a cap of 3 points from the reference; FM13 as the reference, FM07-08 for the higher-value list of players born up to 1983; leadership, strength, jumping and balance added to that list; flair above the reference by age; no CA compensation. No comparison of the 2003 base with FM07-08 used as evidence (user: the 2003 base comes from CM, other criteria).
- CA / PA rule for players aged 14-18 (user, 2026-12-22; manual calibration, documentation only) recorded in merge_rules.md.
- Italy rebuilt without the user's manual edits (user, 2026-12-22: "simplesmente os valores da db original"): `fm24_layer italy --no-manual-edits` skips the rows of manual_edits/italy.csv captured from an editor XML (2,814); the 6 weights stay. No visible attribute differs from the port; FM13 / FM07-08 overlays kept. 135 of the edited attributes (25 players) have no record in the file: FM24's value, or the user's edit if the editor database holds it. File 358,471 records; the build with the edits kept as italy_fm24_final_manual_edits_2026-12-21.xml.
- Spain, first build (user, 2026-12-22). Split 4,685 persons; divisions reference/2003/rosters/spain.json (target = FM23 day-one lists for the top four, FM24's list + the port's moves for the Segunda Federacion). FM19 loose matches +52, no Italy match changed. Fixes the run needed: (1) fm24_identity: city index table not found from Spain's own pairs (the port changed 8 of its 9 cities) → another country file's pairs; anchor search faster; Italy's json identical. (2) fm23_save_reader squad check: base persons only - port-created persons are re-keyed in the save and came out as missing (13 of 15; 8 with an undecodable identity "born 1864"). (3) fm24_layer.future_coaches skipped while the FM13 json does not exist (first build). (4) COPIED_PERSONS: Luis Enrique 1123, duplicated (property COPY) and deleted by the port, was lost → kept under the base id. (5) SAME_PERSON: Figo, Canizares, Angel Cuellar, Alberto Lopez were twice at the same club → merged. File 291,876 records, PERSON / CLUB CHECK 0, no visible attribute differs from the port.
- Spain, not done: possible duplicate Miguel de las Cuevas (3390287558707944648 / 2110168175268503564, same club and birth date); 2022/23 rows of competitions 68, 1301422, 1301423 by hand; captains, retired numbers.
- Spain, second build (user, 2026-12-22): Segunda Federacion ids 2000099903-07 confirmed in the editor (COMP_NATION; none in the 2001/02 MASTER). That alone did not bring in the 4 foreign players: the split knew a club's nation only from player-history rows → the "target" lists of reference/2003/rosters count too (2003 profile): 30 persons more, none in Italy's file. The ids also brought six clubs the port puts in the Segunda Federacion (814834, 4212316, 109013, 59147824, 6703592, 67243421; no name in our tables) → left out (null), to keep the lists the user checked. Miguel de las Cuevas merged. Name matches: same name / surname and birth date accepted (user). fm19_match keeps a loose pair of the last run while its person is in a built file (the build writes FM13's birth day: Raul Garcia lost his pair). File 293,470 records, PERSON / CLUB CHECK 0.
- Scale of the FM23 save's attributes against the port's own values (Spain): within 1 point for 80-99% at CA 100+, but the save lowers a player whose attributes exceed his CA: Messi (CA 115) acceleration 22 → 16, pace / agility 18 → 14, stamina 14 → 10. Copying the save needs a per-player correction (Messi about +4).
- Spain, third build (user, 2026-12-22): 293,523 records, +53 against the second, none removed. (1) Segunda Federacion II and V equal to the user's prints. (2) Competition history: the user's editor export (reference/2003/comp_history/spain_2022-23.xml, 7 rows: 67, 68, 1301422, 2000048840 / 44 / 46, 2000099903; its Primera row = the one rebuilt from the league history, now written once) + the 2021/22 rows of 2000048844 / 46 and 2000099903-07 read from the FM24 save (spain_save_rows.json; team table agrees on 83 of 83 known rows).
- Correction to the scale note above: the save's CA-weighted attributes are 5 x editor + d, one d per player (Messi -22, the same on pace, agility, stamina, strength), so the editor value is recovered exactly, except those cut off at 1-2 (Messi marking, long throws: at most 4, written 4). Of Spain's 75 players with 20+ unnamed attributes, 37 give a single d, 7 several, 31 have no named attribute to read it from. Unnamed attributes are FM23's own 2022 values, not 2003 ones.
- Spain, fourth build (user, 2026-12-22): 293,529 records, +6: the user's second editor export (Supercopa 1301423 and Segunda Federacion II-V 2022/23, added to spain_2022-23.xml) and the 2021/22 play-off final 2000048840 (venue = stadium 1050, from the FM24 save's stadium table, 12 of 12 known venues agree).
- List of the other young players for review (user, 2026-12-22; not applied): output/2003/fm24/spain_save_attributes.md, 31 players, 1,176 values. Of the 37 with a single shift d (Messi not counted), 6 left out (Pedro Hernandez 813620, Cobos, Melero, Hernan Perez Cuesta, Pablo Villanueva, Escalona): save - d must be a multiple of 5 for every unnamed attribute too, and theirs is not (probably generated by the game). Goalkeepers: the shift covers the goalkeeping attributes and the shared ones; crossing, dribbling, finishing, long shots, long throws, marking, off the ball, tackling are stored 5 x editor without it. Single values off the grid are left out (20).
- The 31 approved and applied (user, 2026-12-22): ATTRIBUTES_FROM_SAVE; fifth Spain build 294,705 records, +1,176, exactly the listed values, none removed.
- Italy, list for review (user, 2026-12-22; not applied): output/2003/fm24/italy_save_attributes.md, 74 players, 2,416 values, of 285 with 20+ unnamed attributes (205 with a single d). Stricter test than Spain's: values generated by the game can fall on the d grid by chance, so a player enters if born from 1985 on (Spain + Italy: 1 of ~85 off the grid) or if the FM19 save agrees (mean difference < 1 point after removing the shift; the off-grid ones differ by 1.0-2.4). Goalkeeping values of outfield players and the outfield skills of goalkeepers are random in each game: left out.
- By that test 9 of Spain's 31 already written are not confirmed: Benito, Espana, Lozano, Pinola, Gancedo, Vera, Pindado, Marrama, Gaspar (268 values).
- FOUND, not fixed: attribute_reset (Roma, 2026-12-16) writes the save's CA-weighted attributes without taking the shift out. 15 youngsters with d <= -7 are 1-4 points low (Cerci, Scurto, De Martino, De Vita, Palermo, Virga, Simonetta, Petroccia, Briotti...).
- Applied (user, 2026-12-22): Italy's 74 (2,416 values, equal to the list), Spain's 9 unconfirmed out (268 values), Roma's shift taken out (attribute_reset: 149 values of 25 players changed, 144 up 1-4 points, 5 down 1). Italy built with --no-manual-edits.
- Spain import, failed changes (user's prints): 27 persons (3 changes at most) and 3 clubs. Cause of most: the port's language deletes / edits come after fm24_list_clears has emptied PElg → always fail, and the edited language was lost. New language_ops_after_clear: deletes dropped (Spain 55, Italy 21), edits written as adds (8 / 35, Ronaldo, Roberto Carlos), club history deletes after a clear dropped (Logrones, Extremadura). Not explained yet: Malaga 4 (its 4 old affiliation deletes, probably), Salgado 2, Queiroz 1 of 2, Guti 2 (two identical career plan deletes, no FM24 row matches, probably), Casillas 2, Ivan de la Pena 1, Inaki Saez 1. Files: Spain 294,392 records, Italy 360,906.
- Spain re-import (user's prints, 2026-12-22): clubs with failures = Malaga only, its 4 old affiliation deletes (rows FM24 lacks; no effect). Languages written as adds work (Ronaldo, Roberto Carlos: language 15 = Italian). Salgado 2 + Casillas 2 = one FM19 achievement each with year 1900 (= no year): the year is not stored, so the competition and team sets that name it fail. Only these two rows in Spain, none in Italy. Salgado = U21 title with Spain (150783 / 796): 1998, as his team-mates' rows (FM19 4, FM13 7). Casillas = Portuguese cup (1301421) final with Porto (1478): after 2003, does not belong. Applied (user): Salgado's year 1998 (ACHIEVEMENT_YEARS), Casillas's row out; Spain 294,387 records.
- Italy re-import (user's prints, 2026-12-22, file of 360,906 records): clubs = the same 15 accepted CSrs residuals (Union Brescia 3, Virtus Verona 2, 13 x 1). Persons = 7, 8 failures, no language failure left: Eddy Baggio 2 (favourite person 1915386331 does not exist in FM24; Roberto Baggio is 1270587255283826674 in this file and lists Eddy back), Diego Maradona junior 1 (favourite person 2000190, not in the file), Leonardo and Giraldi 1 each (contract expiry, known), Javier Zanetti 1 (career plan delete, known), Sabatini 1 and Berlusconi 1 (field not seen: probably contract expiry without a club / a clear of an empty list). Fixed the same day (user): PERSON_REF_FIX (Eddy → Roberto; Maradona's row out), SURNAME_FIX (Abruzzese, Cacciaglia, Gentilini). The typo hid a duplicate: Giuseppe Abruzzese 3801814 + 606092558227635673 (same birth date, club, CA / PA), now merged; FM13 / FM07-08 readers rerun. Italy 360,808 records, checks 0. User: Totti, Pirlo ok; Edgar Davids as decided (coach only in job preferences).
- Italy's medium / low items, investigated 2026-12-22, all PROPOSED, NOT applied:
  - Weight 1 kg: the port's 2640 layer writes Pwes 1 (Italy 214 persons, Spain 61: Messi, Sergio Ramos, Martins, L. Vitiello...); the port's FM23 game holds 0 for the Italian ones checked. Same family as the weight 0 records already dropped. Source by the height / weight order: FM19 save 146 / 48, FM07-08 21 / 6, FM13 39 / 7, none 8 / 0. FM19 = FM13 in 61 of Italy's pairs, most others within a few kg, a few 10-30 apart (review). The same players have reputation 0 (Italy 127, Spain 39): effect in game not known.
  - Random-uid persons with changes but no creation record: Italy 26 (105 records), Spain 13 (127). person_check only tests base ids, so it does not list them. Two are full players alive in the port's FM23 save: Catoldo Graziano 3609067089617673252 (Italy), Roberto Canella 3558242564057666261 (Spain) - missing in FM24 unless the editor creates them (to look up). The others hold 1-13 records and no name (the two nameless Valenzana players are among them).
  - Legends / icons: "seasons at the club" (legend >= 5, icon >= 3) would delete 148 rows the current rule keeps (Signori / Foggia, Baggio / Vicenza, Hubner / Brescia...) and bring back 9 icons: current rule better. Left over: rows of persons the file does not have, from after 2003 (Mourinho, Milito at Inter; Vidal, Lichtsteiner at Juventus).
  - National team history (Tchl): the FM19 XML has the deletes of the 2004-2018 rows (Italy 18, Spain 13; olvl complete), later tournaments not covered. FM24 match untested.
  - Retired numbers: no 2003 source (FM07-08 only clears the list of 142 clubs); six Roma / Milan rows known from the samples.
  - Mancini (Amantino): the file has Venezia 2001 Serie A, 13 apps; should be 2002 Serie B (32 → 33). Coritiba loan row: ids still to confirm.
- APPLIED the same day (user): unit_weights (Italy 206 values + 9 dropped without a source, Spain 62; review lists output/2003/fm24/<country>_weights.md, 8 + 2 players where FM19 and FM13 differ by 10 kg or more: De Falco 100 / 70, Piovaccari 103 / 77... FM19 kept, to decide); persons_without_creation (Graziano and Canella created, 25 + 12 persons dropped; person_check now tests random uids too); mancini_venezia; national_history_deletes (Tchl, Italy 18, Spain 13, FM24 match to be seen in the import). Italy 360,757 records, Spain 294,343, all checks 0, no other difference from the previous files.
- Weights of De Falco 70, Piovaccari 77, Salviato 82, Gerardi 79 from FM13 (user, WEIGHT_FROM_FM13: teenagers with 100+ kg in the FM19 save); the other six 10 kg differences keep FM19. Italy rebuilt, only these four values changed.
- Brazil, first build (user, 2026-12-22): 164,385 records. Serie A / B = the FM23 day-one save's club lists (equal to the port's Cdvi for all 40). Serie C: the port moves only 15 clubs there; the 5 vacancies PROVISIONALLY go to the best placed of the real 2003 Serie C not already in it (Santo Andre, Botafogo-PB, Campinense, Palmas, Tuna Luso; RS Futebol, 5th, left out). ABC, Sao Bernardo, Floresta, Altos, Pouso Alegre, Amazonas leave the three divisions (null). The Serie D is not tracked.
  - New json key "next_division" (Brazil only): the port writes Cndi (next division) with the division; the clubs the json moves, and three the port moves without it (Brusque, Mirassol, Novorizontino), get Cndi = the division: 15 records. Effect in game untested.
  - fm24_save_relations read reference/rosters (2001) instead of the profile's folder: fixed (it failed for Brazil). Italy / Spain not rebuilt; their club lists only locate the club table.
  - Squads: Serie A 28-54 persons with CA, Serie B 27-38; in the Serie C 12 clubs have 12 or fewer, 8 of them none (the port has no players for them).
  - Possible duplicates left, NOT merged: same club, birth date, CA and PA: Jonatas Domingo(s) (Flamengo); same club and birth date: Danilo Larangeira / Laranjeira (Paulista), Diogo / Diego Barcelos (Internacional; perhaps twins), Antonio Barbosa (Lima) (5661087); other clubs: Lopes (Fluminense / Palmeiras, same CA and PA), Flavio Kretzer (Avai / Sao Paulo), Gabriel Limeira (Santo Andre / Sao Caetano), Fabio Costa (1301102 / Santos), Geraldo (Joinville / America-RN, probably two persons).
  - Skipped for lack of data: nation tables and Tchl deletes (no nation_tables/brazil.json), the competition history rows after the port's deletes (up to 2021 / 2022).
- Brazil import, failed changes (user's prints, 2026-12-22; 164,411 changes in the editor), investigated, fixes PROPOSED, NOT applied:
  - Clubs: almost all are kit edits (Tko1 home / Tko2 away, port version 2636 mostly, 745 edits): each sets one cell of an FM23 kit row, FM24's rows differ. The chains of edits give the final rows (olvl holds the whole row; colours are signed ARGB integers in the edit, r/g/b in the olvl). The FM23 save and the FM24 server database were searched for the kits: not found.
  - 12 clubs have one failure more, plus Londrina and Anapolina: Csxp, a record of ours. club_nulls (the "blank" loop) takes Csxn (six-letter name, emptied before being set) for a club record name and nulls a player property that does not exist. No Csxp in Italy / Spain.
  - Persons, 5 (8 failures): Allan Delon and Tiba 2 each = the club of one history row set three times; Alex Lopes 1 = Phgc clear written between the port's adds and their set (his home-grown club is lost); Levir Culpi 1 = a port edit of an FM23 Pnph row, before our clear; Rogerio Ceni 2 = career-plan (Pcpl) row deletes FM24 has no row for.
- APPLIED (user, 2026-12-23): Brazil rebuilt, 163,695 records (+78 / -768). rebuild_kits: 38 kits written whole (29 home, 9 away; clear + row list, the form Spain's import accepted), 171 edits of 25 kits with parts missing or repeated dropped (FM24's kit stays: Flamengo home, both of Gremio...). club_nulls: record families only (no Csxp). clears_before_adds: a home-grown / job-history list the port adds to and deletes from gets its clear before the port's rows, own-row deletes kept (Alex Lopes). repeated_history_sets (Tiba, Allan Delon, 4 sets); career_plan_deletes (Rogerio Ceni, 2). Kits not verified as 2003 ones: they are the port's.
  - Test builds of Italy and Spain with the same code (their files NOT rewritten): only home-grown lists change, 4 persons in Italy and 9 in Spain, the clear no longer wiping the port's rows.
- Brazil, second build imported (user, 2026-12-23): 0 failed changes in persons and clubs; the whole-kit form (clear + row list) is accepted.
- Brazil, third build (user, 2026-12-23): Jonatas (Flamengo) merged, SAME_PERSON: 3377796011315068225 'Domingo' (port) → 1423738882665121517 'Domingos' (FM19 original, FM13's spelling), which takes the nickname, the home-grown club and 6 attributes it lacked. 163,614 records, checks 0, nothing else changed. A merge leaves the FM13 / FM07-08 files stale: readers rerun, then the build. The other 8 pairs stay as they are.
- Layout (user, 2026-12-23): 2001/02 data and outputs moved to reference/2001 and output/2001, split_fm_xml to fmretro/; docs/new_country.md written. Paths in older entries of the logs are the ones of their time.
- Player attributes (user, 2026-12-23): Ronaldinho calibrated by hand keeping acceleration, agility, pace and determination above FM13. Discussion, ageing measured FM07-08 → FM13 and a proposal in docs/discussions/player_attributes.md; no rule changed.
- Injury proneness (user, 2026-12-23): persons born 1984 or later keep FM13's value, FM07-08 only over FM13 for those born up to 1983 (fm24_layer.fm0708_fill). In the code, country files NOT rebuilt yet (the user is editing Spain); goes in at each next build.
- Rule of thirds v3, step 5 corrected (user, 2026-12-23): the ±1 also reaches the reference from below.
- Rule of thirds v3 (user, 2026-12-23): teamwork added to the higher-value list, FM13 as its reference at every age (manual calibration, documentation only). Growth cost: fm-arena.com, thread 152 'Summary of recent findings for optimal play in FM24', pages 3 and 10 (a forum, the figure's baseline not stated).
- CA / PA rule (user, 2026-12-23; manual calibration, documentation only): extended to ages 19-21 (gaps 35 / 30 / 25), and a negative PA replaced by FM13's fixed PA when it is 170+ and inside the draw range (18 players in Spain, Brazil and Italy). FM13 CA / PA found in people_db.dat (docs/discussions/player_attributes.md, technical note).
- CA rule, ages 22-23 (user, 2026-12-23; manual calibration, documentation only): CA = PA - 20, upwards only, when FM13's CA is 170+. Reason: after Iniesta's 124 → 152 Xavi (150, gap 34) fell behind him; Xavi → 164.
- Rule of thirds v4 (user, 2026-12-23; manual calibration, documentation only): FM13 is the only reference (FM07-08 when FM13 lacks the player); born up to 1983, physical attributes only raised and determination above the reference kept. Puyol's mental attributes checked: all 14 right.
- Rule of thirds v4 adjusted (user, 2026-12-23, on Riquelme): strength, jumping and balance above FM13 follow the thirds and ±1 at any age; only acceleration, pace, agility, stamina and natural fitness are never lowered (born up to 1983).
- Rule of thirds v4, review of decline / growth evidence (user, 2026-12-23; docs/discussions/player_attributes.md): leadership out of the higher-value list, natural fitness above FM13 follows the thirds, goalkeepers' reflexes kept when the anchor shows them at 35+. Anchor values are read in the editor, not on the game screen (Rüştü: CA-weighted ones mostly 1 higher on screen).
- CA of players aged 14-21, downward exception (user, 2026-12-23, on Saviola): CA 10+ above the editor's recommended CA after the calibration → the higher of the recommended and the safe CA (180 → 162). Documentation only.
- Second Luis Enrique at Barcelona (user, 2026-12-23: 2002043015 in the editor, CA 170, age 53, one change; also the nameless player seen in the game): the port's 'duplicate person' operation (property COPY) was still in the file, and the FM24 editor runs it on import - a new person from FM24's data under the next free id. fm24_layer.port_file now drops every COPY. Files had: Spain Luis Enrique 1123, Casillas 6700151 (retired one, deleted); Brazil Renaldo, Reginaldo Nascimento; Italy none. The current country files still have them (not rebuilt): delete the copies in the editor.
- Spain calibrated (user, 2026-12-23: 'apply it to the whole Spain xml', original values, not the manual edits): new module `retro2003/calibration.py`, run by fm24_layer before manual_edits; `--no-calibration` leaves it out. 3,178 players: anchor FM13 1,448, FM07-08 175, none 1,555 (attributes unchanged). 26,625 values written, about 8,500 of them attributes that had none; CA raised 165, lowered 7, PA fixed from FM13 13. The recommended CA is estimated from the FM23 day-one saves (attributes already fitted to the CA there), wrong by up to about 15 on stars, so differences of 7-12 are listed, not written (Torres 165, estimate 155). Originals above 20 count as 20 (the game cuts them), 100+ (131, 1113: port typing errors) as no value. 1,455 attributes of base persons the file does not name are left as FM24 has them. Against the previous build only attributes, CA / PA, injury proneness (67, FM13 for born 1984+), home-grown rows (9) and the two COPY records differ. Checks 0.
- Recommended CA read in the editor on the calibrated Spain file (user, 2026-12-23): Fernando Torres 150 (estimate 155) → CA 165 → 150; Joaquin 178 → CA 175 stays. In calibration.RECOMMENDED_CA; Torres is still 165 in the file of that day (edited by hand).
- Second calibrated Spain build (user, 2026-12-23, 'fix and generate'; Pique showed determination 3, Busquets 10, Messi CA 115): the attributes of base persons the file does not name now come from the anchor (1,455 values, 84 persons, about 35 of them with nearly every attribute missing: Pique, Busquets, Albiol, Jordi Alba, Parejo, Aspas, Adan, Diego Lopez); a PA the file does not name is taken from the port's day-one save and written (7 persons; Messi 200 → CA 115 → 140, Danilo Arrieta CA 45 → 76); Torres CA 150. This replaces the 'left as FM24 has them' of the entry above. Still open: 935 persons with a CA but no anchor have 20 or more outfield attributes missing (Carboni, Sonny Anderson) - the game draws them.
- Third calibrated Spain build (user, 2026-12-23, 'fix and generate'; Fabio Aurelio, left back, finishing 17): he had no anchor because both readers compared surnames only - the file has Fabio / Aurelio, FM13 and FM07-08 Fabio Aurelio / Rodrigues, common name 'Fabio Aurelio'. fm13_db_reader and fm0708_reader now also match the same full or common name with the exact birth date (whole_names; 'full name' in the review list). Spain: FM13 matches 2,427 → 2,495, FM07-08 798 → 812, none lost; anchors FM13 1,497, FM07-08 168, none 1,513. The new matches also bring personality, positions, feet, hidden attributes, moves, relations. Javi Martinez PA -10 → 175, CA 70 → 75. Italy (7 persons, Tomasson, Makinwa) and Brazil (10) gain them when their readers are run again; not done. Pere Marti is twice in the port (two file persons, one FM13 person 7453257): open.
- Import of the third calibrated Spain build (user's prints, 2026-12-23): Malaga 4 (old affiliation deletes, known), Guti 2, Queiroz 1, Ivan de la Pena 1, Inaki Saez 1 (all as on 2026-12-22), Pepe Reina 2 (not noted before; the change lines not seen yet, perhaps 2 of his 14 deletes of titles after 2003). Pere Marti twice at Villarreal: 7453257 kept (career history), 912091656549211339 (2002043215 in the user's editor) dropped by SAME_PERSON (user), its all-zero personality not moved. Checked in a test build only: 1 person fewer, no other person changes; the Spain file is not regenerated, the user deletes the copy by hand.
- Relations seen in the editor but not in game (user, 2026-12-23: Ronaldo; Messi without Barcelona the same day): the editor shows FM24's rows + the file's changes, but the Empty Database deletes the FM24 person and the merge re-creates him with the file's records only. Evidence: Italy save on the merged database (2026-12-18), 0 of 1,495 favourite / disliked clubs only FM24 had are in game, 80 of 96 the file wrote are (the other 16 not looked into). So 'FM24 already holds it, not written' was wrong for these persons. New fm24_layer.fm24_club_rows (inside fm24_list_clears): list cleared, FM24's rows written, then the file's own rows; a disliked club = own 2003/04 club left out. fm24_save_relations now also reads the persons without an FM13 match (Spain 322 → 941 persons; save = 'Todas as ligas', 47,226 clubs - 'Ligas Jogaveis' holds fewer clubs and persons). Spain: 333 persons, 703 favourite + 98 disliked rows; replay of the lists: editor = merge for every person, no club twice. Later clubs come along (Ronaldo: Corinthians, FM13 has it too). Fourth build 307,857 records, checks 0. Italy (647 persons, 1,556 rows counted on FM13-matched persons only) and Brazil not regenerated: rerun fm24_save_relations first. Favourite PERSONS of FM24 are lost the same way; not written (user 2026-12-15: no person relations from FM13).
- Italy, calibrated build (user, 2026-12-23: 'the complete pipeline, same as Spain'), original values (`--no-manual-edits`): fm13_db_reader, fm0708_reader, fm24_save_relations rerun (FM13 +6 persons, FM07-08 +2, club relations 648 → 923 persons, nothing lost), calibration.COUNTRIES + italy. 2,880 players: anchor FM13 1,764, FM07-08 265, none 851 (Peruzzi, Montero, Candela, Albertini, Roberto Baggio...); 44,763 values, CA raised 315, lowered 41 (Martins 157 → 145, estimate 137), PA from FM13 1 (Marchisio 175); FM24 clubs of 687 persons written (1,392 + 253 rows), replay editor = merge. 382,478 records, checks 0.
- PA correction (found on Italy, 2026-12-23): the PA taken from the port's day-one save when the file names none is real only for base persons (Messi 200, Pellicori, Foti); for persons the port creates the game had drawn it (Onwuachi 187, FM13 115) → now left empty, no CA / PA rule. The fourth Spain build still has it for 6 persons: Coromina 135, Arrieta 136 (and CA 45 → 76), Moso 130, Manga 129, Juvenal 125, Babangida 122.
- Alessandro Servi (1983-10-12) is twice in Italy's file, also before this build: 7985169 (club 1157, career history) and 3271151483813797090 (club 831161, no history). Open.
- Italy, calibrated build imported (user's prints, 2026-12-23): clubs = the 15 accepted residuals; persons: Schopp 2, Eddy Baggio 2, and the known 1 each (Sabatini, Giraldi, Leonardo, Zanetti, Berlusconi). Martins: editor recommends 138 (estimate 137), 145 = the safe value, right. Fixed (user):
  - Schopp: level byte 246 = -10 (i8) of a club he dislikes, read as a favourite → fm24_save_relations leaves out levels above 100 (only case; Spain none).
  - Eddy: his favourite, Roberto, is created further down the file (probable cause, to confirm at the re-import) → late_person_refs_last (only case in Italy).
  - Servi: one person. 2003/04 = Pizzighettone (C2, 7 games: tuttocalciatori.net, it.wikipedia squad; FM13: on loan, Perugia the season before) → SAME_PERSON 7985169 → 3271151483813797090, the 2002/03 Perugia row moves to him.
  - Italy 382,377 records, checks 0. After a new SAME_PERSON pair: build, fm13_db_reader, fm0708_reader, build again (the readers take the persons from the built file; else the dropped one gets FM13 records without a creation).
- Repository reorganised around the approach (user, 2026-12-23): `docs/approach/` (method), `docs/formats/` (one page per format), `docs/case-studies/` (2003/04 here, 2001/02 in one page). `retro2001/`, `reference/2001/`, its logs and `tools/` removed from the tree (tag `retro2001-final`); `save_club_nations.py` moved to `fmretro/`; `<country>_save_comp_history.json` copied to `output/2003/src/`. Proof: Italy, Spain and Brazil built before and after, no record differs; Brazil's split identical. MIT license added.
- Italy re-imported with the three fixes (user, 2026-12-23): persons with failures = Sabatini, Giraldi, Leonardo, Zanetti, Berlusconi (1 each), clubs = the 15 accepted ones. Schopp and Eddy Baggio have none: the order of the creation was the cause of Eddy's.
- Rule of thirds and CA / PA rules moved out of the conversion to `extras/player_balancing/` (user, 2026-12-23): optional, off by default, on with `--balance-players`. The data repairs that were in the same code (missing attribute, typing error, above 20, missing PA) became `retro2003/attributes.py`, always on, so Brazil gets them too in its next build. `calibration.py` = `balance.py` now; `player_attributes.md` = `evidence.md` there. Proof: Italy and Spain with the option have no record different from before; Brazil differs only by its 10,846 repairs.
- Brazil rebuilt with the attribute repairs, without the balancing (user, 2026-12-23): 174,898 records (163,614 before), checks 0, no duplicated attribute. New against the third build: 10,846 repairs; FM24's favourite (423) and disliked (63) club rows for persons the Empty Database deletes; injury proneness of 49 persons (FM13 for those born 1984 or later); 2 COPY records dropped (as in Spain).
- Fifth balanced Spain build (user, 2026-12-23): the drawn PA is gone for Coromina, Arrieta, Moso, Manga, Juvenal and Babangida (empty, the game draws it) and Arrieta's CA is the original 45. No other record differs from the fourth build: 307,851 records, checks 0. Previous file: `spain_fm24_final_before_arrieta_fix_2026-12-23.xml`.
- Brazil balanced (user, 2026-12-23): fifth build with `--balance-players`, 174,898 records, checks 0. 11,586 attribute values of 1,188 players, CA raised for 231 and lowered for 3, PA from FM13 for 4 (Thiago Silva 183, Marcelo 175, Hulk 172, Willian 172). 727 of 2,069 players have no anchor: attributes unchanged. To read in the editor: Marcos Tavares, Jairo, Lira, Neto (recommended CA near the limit).
- Sixth Brazil build (2026-12-23; the user asked why the balancing had been so quick): Brazil's FM13 / FM07-08 / relations files were from 00:21, before the full-name match existed (Spain and Italy had been read again). Read again: 7 more persons in FM13 (exact birth date and full name: Fabinho Capixaba, Ricardo Bovio, Tiago Soler...), 1 in FM07-08, FM24 relations of 16 more persons. 175,073 records, checks 0; 11,623 attribute values of 1,195 players balanced, the CA / PA list is the same, 720 players without an anchor.
- FM13 matches confirmed one by one (user, 2026-12-23): 34 persons in Spain and 40 in Brazil whom the reader left out (birth date days or years off, or two candidates), found by full or similar name + the same club in the same season, or the same birth date; three checked in public sources (Jersinho, Rodrigo Posso, Jessui). Pairs in `reference/2003/fm13_matches/<country>.csv`, read first by `fm13_db_reader`; the file's birth date is kept (sources gave the file right for Daniel Carvalho, Jersinho and Posso, FM13 for Jessui). Builds: Spain 308,570 records, Brazil 175,649, checks 0; only the 74 confirmed persons differ from the previous builds. Players without an anchor: Spain 1,479 of 3,177, Brazil 681 of 2,069. Italy's 6 pairs are recorded too and enter with its next build (its file is already imported). List of the doubtful names: `output/2003/fm24/doubtful_names.md`.
- CA of players of 22+ far above the recommended one (Vieri 188 / 149): left as it is, recommended to the user, who accepted the explanation for Vieri (2026-12-23) and has not asked for a rule. For the record: 457 of 1,983 players with an estimate are 10 or more above it, 149 are 20 or more.
- Eighth Brazil build (user, 2026-12-23): Alexandre Pato (13, turns 14 in September; CA 19 and no PA in the database) set to CA 72 / PA 172 (FM13's PA, minus the 100 of age 14), `DECIDED` in `extras/player_balancing/balance.py`. 175,650 records, checks 0, no other record differs.
- Young players absent from the port (2026-12-23), list for the user to choose from: `output/2003/fm24/young_absent_players.md`. Born 1981-07-02 to 1989-12-31, PA 140+ in FM13 or FM17: Italy 12, Spain 38, Brazil 87 (by the club of 2003/04 in FM13's history, else nationality); most were deleted by the port. Nothing created yet.
- User (2026-12-23): creating the absent young players is future work, perhaps together with clubs FM24 lacks, from the complete FM 2008 database; reading FM 2008 is the next general step.
- FM 2008 database read (user installed it, 2026-12-23; 'create reader and list'): `retro2003/fm08_db_reader.py`, patch 8.0.2, 326,773 of 347,896 persons. The 2007/08 XML was almost certainly built on it (81-97 % of the values equal). Surname + birth date finds the same person as the FM13 pair in 4,491 of 4,501 cases. (Not an independent measure: both sides used the same name rule, see the correction below.) Players without an anchor who get attributes: Italy 559 (394 with 30 or more of 36), Spain 702 (359), Brazil 381 (158). CA / PA not used: 2007/08, many in decline (Delvecchio 155 in the file, 112). Of the 137 absent young players 112 are in it, none with attributes FM13 lacks. No build changed.
- FM 2008 pairs rejected (user, 2026-12-23), marked in the lists: Ruben Souto / Ruben Fernandes, Roberto Rodriguez / Jorge Alejandro Rodriguez, Joan Manuel Nieto / Pedro Antonio Nieto, Henrique da Silva Gomes / Carlos Henrique, Andre Melo Alves / Andre Nicolodi. Totals now: Italy 559, Spain 699, Brazil 379. The FM13 reader had paired Joan Manuel Nieto (1768780522197524618) with that Pedro Antonio too (4203860, same surname and birth date), so the Spain file has his personality and a favourite club (1725): pair rejected in `spain_fm13_loose_matches.md` (user), readers rerun, no other person changes. The Spain file is not regenerated: the next build drops both (personality back to the source's 0). FM 2008's Juan Manuel Nieto (4210751, same birth date) is probably him, without attributes.
- Pairs by a common name alone (user, 2026-12-23: 'correct the rule'): the readers took 'Moises' / 'Moises' with the same birth date for one person whatever the surnames, and the FM 2008 reader inherited the FM13 pairs. Careers compared: in Spain 29 and in Brazil 19 of the FM13 pairs of this kind were probably another person, 23 had no career to compare. Rule now (`same_person` in fm13_db_reader, used by the three readers): first name and surname agree (spelling variants accepted; another birth date only with the same first name and surname and the same day or month), or the file's own id, or a club in common until 2004, or a confirmed pair. Added to `reference/2003/fm13_matches/`: Vouzela, Ion Erice, Pablo Cendros, Antonio Cazorla (same surname and birth date, first name in another language or spelling).
  - FM13 pairs: Spain 2,528 -> 2,487 (47 out, 6 in: Carricondo, Arnau Riera, Roberto Pazos...), Brazil 1,562 -> 1,540 (27 out, 5 in, 1 changed: Francis), Italy 2,598 -> 2,602 (the 6 confirmed ones in, 2 out, Federico Del Grosso no longer paired with Cristiano). 2007/08 XML: Spain 2 out (Gustavo Montana, Carlos Lopez). FM 2008: Italy 2,989, Spain 3,153, Brazil 1,920.
  - Check: every pair now kept by a common club has it in the source file too, not only through history written from the pair itself. The price: a few right pairs are lost (Arrigo Sacchi, Eurico Miranda in FM 2008: birth year off and the career not at hand). No file built.
- FM 2008 attributes in the build (user, 2026-12-23: 'apply and generate'): `attributes.anchors`, third source, only players without FM13 / 2007/08 values and with 10 or more of the 36 (1,319: Italy 505, Spain 527, Brazil 287). No recommended CA is estimated from them, so no CA / PA of theirs changes (0 records).
- A wrong pair proved itself (found while building, 2026-12-23): the build writes FM13's birth date into the file, and the readers read the built file, so a person matched on name + year had the 'exact date' of the other one in the next reading. Now the build keeps the dates before the fix (`output/2003/src/<country>_original_dob.json`) and `fm13_db_reader.file_persons` returns those; fm0708_reader may use FM13's date, as the pair is already proved. This also explains the odd birth years (Vagner 1992 -> 1971, Eduardo 1994 -> 1970, Martinez 1990 -> 1981, Reginaldo 1990 -> 1966).
  - The figures of the entry above are of the intermediate state. Final, against the files built before: FM13 pairs Italy 2,598 -> 2,601 (3 out, 6 in, 1 other person), Spain 2,528 -> 2,483 (51 / 6 / 15: David Garcia of Espanyol, Pedro Lopez of Valencia, Raul Garcia...), Brazil 1,562 -> 1,537 (30 / 5 / 3).
  - Eleven pairs that lost their proof were confirmed (same name, the only one of that name in FM13, same birth year: Zurutuza, Valdson, Viola, Marcelo Cordeiro...). Left out: Fabio Costa (the file's is at Chernomorets, FM13's is the Santos goalkeeper), Miguel Angel Nunez (two clubs in 2003), and common names.
- Builds of 2026-12-23, late (balanced; Italy without the manual edits): Italy 384,933 records, Spain 310,419, Brazil 177,235; person and club checks 0. Differences from the previous files only in persons with an FM 2008 anchor, a changed pair, or Joan Manuel Nieto (rejected pair). Reading the new files again gives the same pairs. CA changed by the rule: Daniel Chafer 71 -> 55, Fabio (Goias) 74 -> 75, Wilson back to 112.
- Italy merged (user, 2026-12-24): merged with the Empty Database and a game started; no new failure in persons. The contents of the game were not checked against the [checklist](ingame_checklist.md) yet.
- Championship Manager 03/04, original database (files of 2003-11-21; user, 2026-12-24): read complete (237,204 persons, clubs, careers, division of each club). The retro database comes from it: in Italy 76 % of the comparable attributes are still equal.
  - Decision (user): NOT a reference of attributes, for good. The rule of thirds stays with FM13 first, because FM13's weight on the attributes of a more technical game is the wanted effect; moving away from the 2003 values is not a defect.
  - Decision (user): league rules and formats are not changed in any country. The database may be used only to complete clubs and squads.
- Italy's squads completed (user, 2026-12-24: include them, if no duplicate is made and the author had no reason to leave them out). Of the 162 players of 17 or more and CA 60 or more under contract at a playable club in CM 03/04 and missing from our file, 147 are in now.
  - Reason of the deletes: none about these players. The port deletes 593,116 of its 656,299 persons in batches (the whole modern database, by layer) and creates the 2003 players again; 613 of the Italian players we matched to CM 03/04 have their original id among the deletes. These had no re-creation.
  - 10 were missing by our own faults, and with them 24 more persons. (a) Italy had been split on 2026-12-06, before the rule that gives a file every player of the clubs in the rosters json; and the splitter took club 1171 (Sora) for the free agents of the 2001/02 source: 21 persons of Sora, Giulianova, Valenzana and Lucchese. (b) The layer applied a delete of an early layer to persons a later one had brought back: 13 in Italy (Pinna, Serao, Morganti, Avallone, Bernardi, Tarantino...), 2 in Spain (Geli 894, Mateo 813811). The port's day-one save tells them apart: a deleted person has type 16, these have type 2 (`revived_persons`).
  - 137 come from CM 03/04 itself (`cm0304_reader`, `reference/2003/cm0304_players/italy.csv`), with its values, under their original id. The FM13 / 2007/08 / FM 2008 passes, the attribute repairs and the balancing then treat them like everybody else; 44 have no attributes and 73 no height in any source (the game draws them).
  - 15 left out: 13 already in the file under another id, some without a birth date, with another spelling or date (Zoro, Zaaboub, Molinari, Cristiano, Colletto, Masciantonio, Cutolo, Raul Gonzalez, Anderson, Batista Machado, Cavalheiro, Ballarin, Nomvete); Mandelli, a non-player in the retro; Dino Baggio, whom the retro has at Blackburn.
  - Doubtful clubs decided by the data: on players both have, the CM club is the retro's in 165 of 177 without a career row to compare, and in 67 % (against 28 %) when the career names another club; the database is of 2003-11-21, after the transfer window. The CM club is used.
  - Duplicate check: against every living person of both retro files and saves and the three country files before; again on the built file (same date or same name, surname variants, clubs in common), where Nomvete / Nomvethe appeared. `merge_orphan_duplicates` had merged Andrea Natali into Cesare Natali (surname + birth year): players of the csv are not merged.
  - Build: 398,943 records, PERSON / CLUB CHECK 0, no person lost, none shared with Spain or Brazil. Other persons changed: 12 (Baldini and Battisti now with the port's own records, Abruzzese matched to FM19, small effects of the balancing on Maggi and Panepinto, record order).
- Italy's clubs against CM 03/04 (user, 2026-12-24: 'correct and generate'). The retro already uses its values for most of Serie A and B, which shows the errors and what was left at FM24's present-day values.
  - Stadium: the port changes Juventus' only. Chievo (FM24: 286 places) to Verona's, Torino to the Delle Alpi, AlbinoLeffe to Atalanta's, Frosinone, Viterbese and L'Aquila to the ones CM 03/04 gives; all ids exist in FM24.
  - Typing errors: average and minimum attendance swapped in Udinese and Parma; Brescia had Chievo's attendance, training facilities and balance.
  - Last position (77 of 97 clubs) and last division (46 records) follow FM24's own table of 2002/03; the old C1 / C2 groups are written as a Serie C group of today. Written only where the file had no value: training 32, junior coaching 29, balance 35, attendances.
  - Not touched: reputation (the author's levels), league rules, stadium capacities (CM 03/04 has two numbers that disagree), competitions (not decoded in CM 03/04; ours show nothing to correct).
  - Build: 399,164 records, checks 0; compared with the previous one, only the nine club properties changed and no person. Effect in the game not tested.
- Import of that file (user's print, 2026-12-24): clubs = the same 15 accepted reserve-team residuals (Union Brescia 3, Virtus Verona 2, 13 x 1). None of the new club fields failed, the 6 stadiums among them. Persons tab, merge and game not reported yet.
- Persons tab of the same import (user's print): 5 failures, all known since 2026-12-22 (Sabatini, Giraldi, Leonardo, Berlusconi contract; Javier Zanetti career plan). Eddy Baggio and Maradona junior no longer fail.
- Nation tables: FM24's own NTRv / NWGv values are in the installed database (table_9.dat, 56 nations; docs/formats/fm24_save.md), equal to the user's editor readings of Italy and Spain (80 bands, 3 off by 1 euro of rounding). Italy's 19 changes all name the stored value: none should fail. Brazil's values are there too (FM19 has 12 sets), so no editor reading is needed. Not applied yet: proposed.
- Nations (user, 2026-12-24: include Italy's reputation 9000 of CM 03/04; Brazil's values proposed in the same question): `nation_records` reads FM24's stored values from the installed database, so `reference/2003/nation_tables/` (editor readings of Italy and Spain) is only kept to check it: all 80 bands agree. Brazil: 12 sets of the FM19 original, now possible. The first reading of Brazil hit a false block (olvl 93,440 for 24,130,808); the lists must grow band by band.
  - Table type: every nation record FM24 itself wrote (2007/08 file, version 3561 or later, 8 properties) has type 10; type 9 appears only with older versions. Our national-team deletes (Tchl) went out as type 9 with FM24's version, so they probably did nothing: now type 10 (Italy 18, Spain 13, Brazil 17). Not tested in the editor.
- CM 03/04 step for any country (user: is it in the pipeline? test another country). It applied a list but the list was made by hand: `cm0304_find` now makes it. Control on Italy: none of the 14 known duplicates is proposed. It found 4 players of Vicenza (Magnani, Abubakari, Di Gennaro, Lirussi) the first list had skipped, included; Ze and Peccarisi are in the retro with a wrong birth year (1982, 1972), from which the rule 'same name, another date, club / birthday / year in common' comes.
  - Spain: of 3,831 players under contract at our 172 clubs in CM 03/04, 1,811 of 17 or more and CA 60 or more are in the file; 190 included; 38 are elsewhere in the retro (Insua, Serrizuela...) and the doubtful stay out (`spain_cm0304_doubtful.csv`). 8 refounded clubs paired by the players in common.
  - Clubs: FM24 had Barcelona at Montjuic, Espanyol at Cornella (2009), Athletic at the new San Mames, Xerez on a ground of 800. Real Sociedad and Las Palmas left: the id read for the first is Oviedo's ground, the second moved in 2003.
  - The club reader missed the clubs followed by a B team without a nation (Real Madrid, Valencia...): it now follows the unbroken series of positions (16,066 clubs); Italy's values did not change.
- Club stadiums and facilities (user's prints of Barcelona, Athletic, Espanyol, 2026-12-24): the 3 stadiums are right.
  - Stadium moves (Cstc 1131639907): FM24 sends Barcelona to the Camp Nou on 1 Dec 2024. Editor sample spain_fm24_remove_stadium_change.xml (lsop 2, full olvl); the 2007/08 file clears the list with lsop 3, used here: 6 clubs of Spain, 13 of Italy, none of Brazil (table_22). The club's stadium equals the row's old one, so it stays at home. Not tested in the editor.
  - Youth fields: `cm0304_clubs` had written CM 03/04's second youth value (recruitment, Crcb) into youth facilities (Cyfb): 29 clubs of Italy, 3 of Spain. Now the first value → Cyfb, the second → Crcb (44 + 3 clubs). Youth importance (Cyim), youth coaching, corporate facilities, supporter profile and objectives: not found in CM 03/04. Barcelona's youth importance 19 (user's choice, no source).
  - Compared with the build before: only these club records changed.
- Club favourite / disliked persons (Cfvp / Cdsp) read from the installed database. Linked rows: Spain 773 + 196, Italy 1,440 + 379, Brazil 331 + 87. Favourites of Spain / Italy / Brazil: person absent from the file 435 / 786 / 213; the file has another version of him (Iniesta 824041 → the created one) 146 / 101 / 83; same id 192 / 553 / 35. Nothing written yet: the rule waits for the user.
- Club favourite / disliked persons applied (user, 2026-12-24: "Aplicar e gerar"; `fm24_club_relations.py` → `club_relation_records`). Replaces the decision of 2026-12-15 (same rule as the legends) for these two lists; legends / icons keep theirs (De Rossi out).
  - Rule: row linked to the file's version of the person (not a namesake, birth year more than one apart); person absent from the file: row left. Favourites: out are the players who arrived in 2003/04 (Kaka / Milan) or were not at the club yet (Villa, Belletti / Barcelona; user's idea: keep everybody who came before 2003). Disliked: a player stays when he is or was at a rival (FM24's list of rivals) or at the club itself (user's idea, instead of a minimum age); coaches and directors stay.
  - Favourites linked / deleted / same person / left: Spain 67 / 103 / 152 / 451, Italy 38 / 210 / 401 / 791, Brazil 41 / 39 / 27 / 224. Disliked: Spain 24 / 12 / 45 / 115, Italy 20 / 44 / 138 / 177, Brazil 16 / 2 / 10 / 59.
  - Rows as the editor writes them: 49 of 49 rows of its sample equal to the ones read; the set of `pers` has the form of the port's. No link to a missing person, none before the creation record. Compared with the build before, only these records were added. Not tested in the editor.
- Blank rows in the clubs' favourite / disliked persons: cause found (user's screens of Barcelona, 2026-12-24). The editor applies the file in order, and a row loses its person when the file deletes him (Xavi, Puyol, Villa) or turns a non-player into a player (Luis Enrique, Valdes, Nadal, Roberto Carlos, Ronaldo; FM24's type 1 → 2). Changes of those rows came later and failed. The legends do not have the problem: their rows are found by `stid`.
  - Fix (user: "ok, prossiga"): every row of a person of the file is deleted at the start of the file; the ones that stay are added at the end (lsop 0, then `pers`, `leve`, `perm`, `rrea` on the default row 100 / null / false / 1 / false, the form of the persons' own list `Pfvp`, accepted by the editor). Default row of the disliked list assumed equal (100 / null / false).
  - Replay of the files over FM24's rows in the editor's order: 0 failed changes; Barcelona 23 favourites, none blank. Over the Empty Database, which empties every row first, the added rows still name the right persons; the deletes find nothing and the emptied rows remain.
- Contracts and later persons (user, 2026-12-24: "sim", and "e quanto aos jogadores com situacao salarial semelhante ao de messi?").
  - Contracts (`contract_leftovers`): Messi's 367,050 a week, contract type and old transfers were FM24's own, shown by the editor because the file did not write them. For every base person at a club: wage 0, signing date and release clause empty where the file has none (Spain 671 persons, Italy 1,352, Brazil 103; 36 / 94 / 21 of them had a wage of today). Wage 0 = the game draws one: 600 of the 601 zero wages of the port in its day-one save.
  - Dropped: the 151 release clauses of Spain (port only; the FM19 original has none) and the 7 wages above the FM19 original's highest, 90,000 (Figo 250,000, Rustu and Saviola 150,000, Raul 110,000, Canizares, Baraja, Aimar 100,000).
  - Not written: contract type, extension options, old transfers. No sample names their properties; the merge should drop them. To check in a merged database.
  - Later persons: rows of persons absent from the file who came to the club from 2003 on are deleted, by FM24's own player / staff history. Deleted favourites / disliked / legends / icons: Spain 226 / 73 / 101 / 75, Italy 435 / 126 / 225 / 167, Brazil 104 / 44 / 39 / 74. Disliked: only a rival of level 50 or more explains the row (Sergio Ramos, Barcelona: Sevilla is 35).
  - A later job counts only for a person whose playing career FM24 has: Domenghini, Pruzzo and Branco have only their later jobs there and would have left the legends of the clubs they played for.
  - Checks: person and club checks 0; replay 0 failed changes in the two lists; no person lost; only these records differ from the build before. Not tested in the editor.
- Fields the merge loses (user, 2026-12-24, prints of Messi in the merged database): contract type and old transfers go, as wanted, but so do full name, height, appearance, squad number and preferred number. A base person is created again with the simple fields the file carries only; lists (languages, second nationality) stay. Squad number not returned (it is of today's club).
  - Preferred number found in FM24's database after the relation rows, on six values the user read in the editor (Messi 10, Pedro 7, Navas 22, Ramos 15, Busquets 5, Aspas none).
  - `Porl` = the player's preferred role, one bit per role (value 1: 602 of 608 are goalkeepers): inferred, not checked in the editor. Not written.
  - Saves hold drawn numbers too: of the visible attributes missing in Spain's file, 66 of 333 are equal in the FM19 and FM23 saves; of the personality ones, 101 of 244 (92 % of those the file has).
- The 2007/08 retro XML retired (user, 2026-12-24: 'apply and generate'), FM 2008's own database in its place. `fm08_db_reader` now reads preferred moves (player block +95, u64), staff attributes and staff CA / PA, and the release database (811 players the patch left without attributes: Stam, Romario). `fm0708_reader` removed.
  - Lost with it: attributes of 35 players (172 values; Pedraza 39, Paoletti 17, Vanigli and Riccio 16, Narciso 13...). Moves only the XML had: 127 (gained: 945).
  - Four of the five players the rules had not paired are twice in the retro database under two spellings (status.md).
- Hair colours our layer had written in FM19's scale (345 records, 1-6) go to FM24's (2 x old + 5); skin / hair 255 dropped.
- Staff block of FM24: [u16 n][n x 3 bytes] before the reputations (Culpi, Tedino); without it their values were read 3 or 6 bytes off - caught before delivery.
- Builds: checks 0, no person lost, no CA / PA changed. Not tested in the editor.
- 2003 positions restored (user, 2026-12-24: 'restore and generate'): the 155 players (Spain 71, Italy 53, Brazil 31) whose main position FM 2008 changed entirely. Same record counts; only their position records differ from the build before; checks 0.
- The same for the 34 players (Spain 14, Italy 16, Brazil 4) who had later positions since the 2007/08 XML (user, 2026-12-24: 'restore and generate'): 189 in all, no exception list. Only position records differ; checks 0. Records: Spain 332,338, Italy 412,764, Brazil 180,541.
- Import of the Spain file with the lost fields and the 2003 positions (user's print, 2026-12-24): Messi and Helguera right; 7 persons with failed changes: Reina 2, Valdano 2, Guti 2, Queiroz 1, Ivan de la Pena 1, Inaki Saez 1, Rustu 1. Five are those of 2026-12-23; Rustu and Valdano were not noted then.
  - Compared with the 4,793 persons of the file (what only they have): Guti = his two identical career plan deletes, the only ones in the file; Rustu = a language edit just before the list is cleared, the only one, no effect; Queiroz = probably the squad number 1 of a non-player. All three records are in the builds of 2026-12-23 too. Reina: only 2 of his 14 title deletes stay as a guess. Valdano, Saez, de la Pena: not explained, the change lines are needed.
- Brazil: the 5 filled clubs of the Serie C confirmed (user, 2026-12-24).
- Brazil's 527 doubtful players tested against every similar person, by first name and nickname instead of the surname: 155 differ in both and would go in, 372 stay out (251 same first name or nickname, 62 same birth date, 59 similar name). The 261 / 266 given before looked at the surname only. Nothing written yet.
- Failed changes of Spain, causes read in the user's prints (2026-12-24): Reina = his only two title deletes with a year and no date (Bayern 2015, Liverpool 2009); de la Pena = contract expiry of 2028 on a person without a club (the only one in Spain; Italy has Storari and Sabatini); Valdano = signing date and release clause emptied where they already are empty (`contract_leftovers`). Saez not seen. Fixes proposed, not made: clear Reina's titles (his edited list keeps titles of Liverpool, Napoli, Bayern, Milan, Aston Villa), no expiry without a club, no emptying where FM24 has no contract, and the three of Guti, Rustu, Queiroz.
- Brazil, all 1,027 candidates of CM 03/04 validated by script (user: too many to review by hand; result to be reviewed before they go in). The retro comes from CM 03/04: a similar retro person who is another player there (id, or birth date and name) is proved to be someone else.
  - In: 635 (345 without any similar person, 156 whose similar ones are all other players of CM 03/04, 134 with another first name, nickname and birth date). Of them 285 of the 325 missing, 252 of the 527 doubtful, 98 of the 175 filtered.
  - Out: 199 already in the retro (mostly the same full name with another date: Marcos, Alex Dias, Jairo; 16 of them among the 325, which `cm0304_find` had not seen because the dates are more than two years apart) and 193 without proof. Italy and Spain used the same `cm0304_find`: their 141 + 190 to be checked with this test.
- Brazil completed from CM 03/04 (user, 2026-12-24: 'yes, go on' to the 635 validated players, the clubs' data and the fixes). Built, not tested in the editor.
  - 634 players written. The 635th, Ishdorj Otgonbayar (5634564, Internacional), is left out: his nation (number 202 of CM 03/04) is not decoded. 483 have few or no attributes in any source: the game draws them from the CA. The CA / PA rule for young players raised 375 of them (Floriano 70 to 123): an error, corrected in the next entry.
  - Clubs: the reader took one nickname only; clubs with two (`general_block`) and records without the usual name block are read now: Brazil 55 of 60, Italy 99 of 100, Spain 140 of 172, no value read before changed. Italy gained 34 club values, Spain 33.
  - Stadiums of 2003 for 13 Brazilian clubs, id from CM 03/04 where FM24's own is later or another ground. FM24's kept for CSA, Gama and Palmas.
  - Last position / division: FM24's table of 2003, only of the three national divisions (the clubs have rows of state championships too).
  - Italy's 141 and Spain's 190 players checked by full name: no clear duplicate.
- Failed changes of Spain, last cause (user's prints of Saez, 2026-12-24): the emptied signing date of his national-team contract; the date stays. All seven fixed (`refused_records`, `contract_leftovers`, `career_plan_deletes`). Same cause elsewhere, in Italy: Sabatini and Storari (expiry without a club), Bettega (as Valdano), Trapattoni (as Saez), Thuram and Motta (languages). Reina's list is cleared: his debut for Barcelona goes too.
- Compared with the build before: Spain and Italy differ only in these records and the new club values; no person lost, no CA / PA of an earlier person changed.
- Brazil's players from CM 03/04 cut from 634 to 92 (user, 2026-12-24: 'apply and generate'). The user saw Levi (Atletico Mineiro, PA 167, 2 attributes) and Floriano (PA 148, none).
  - The PA is CM 03/04's own, read correctly: the retro keeps the same high PAs on empty profiles (Renato Medeiros 107 / 171). The error was ours: the CA / PA rule takes the PA as true, and it ran on profiles nothing supports (Levi 81 to 127); the checks looked for duplicates and lost records, not at the highest values.
  - The empty profiles were probably left out on purpose: of CM 03/04's players at the 60 clubs, the retro has 26 % of those without attributes, 49 % with 1-4, 70 % with 5-9, 86 % with 30 or more; low CA counts more (below 90: 15 %).
  - Now: only players with 20 or more of the 50 attributes in the built file (CM 03/04 + FM 2008 + FM13; a complete outfield player has about 39), with CM 03/04's CA and PA. No PA is altered. The 634 are in `brazil_cm0304_validacao.xlsx` (gitignored output).
  - CA / PA rule: not applied to players with fewer than 20 attributes, in any country (`balance.MIN_ATTRIBUTES`). `<country>_balancing.md` now ends with the extremes to look at before a delivery.
  - Cost: Sampaio Correa, Botafogo-PB, Campinense, Brasil de Pelotas, Palmas, Tuna Luso and Operario-PR have no player.
  - Club legends / icons are linked by name, and the added players had entered that match: Josimar (born in 1985) became a legend of Ceara, Tite and Dudu lost their link. They no longer take part (`legend_records`); 7 rows back as before in Brazil, 7 corrected in Spain, 1 in Italy.
  - Builds: checks 0, no PA changed; CA back to the original for 80 players in Brazil (61 of them added ones), 62 in Italy, 10 in Spain. Not tested in the editor.
- The same cut in Italy and Spain (user, 2026-12-24: 'remove and generate'): players from CM 03/04 with fewer than 20 attributes left out, Italy 141 to 72, Spain 190 to 67. Records 409,604 and 325,538, checks 0, no other person changed. The lists before: `output/2003/src/<country>_cm0304_players_before_cut_2026-12-24.csv`.
  - Two of Italy's removed players came back as loose overlay records: the FM13 / FM 2008 files still had them, and the readers match against the built file, so they kept themselves alive. Removed from those files by hand (step in new_country.md).
  - Their CA too stays CM 03/04's, as in Brazil (user, 2026-12-24: 'put back and generate'): 26 players in Italy, 2 in Spain (Ceccarelli 115 to 81, Cebolla 110 to 82); nothing else changed. Not tested in the editor.
- Careers, birth dates and favourite clubs completed (user, 2026-12-24, after Marques in a game of Brazil: 'ok, agreed' to the three). Not tested in the editor.
  - Careers of CM 03/04 (`cm0304_history`) for created persons with an empty history: Brazil 894, Italy 971, Spain 2,016. No existing history changed; no person lost.
  - FM 2008 pairs by CM 03/04's id, name and date: Brazil +18, Italy +10, Spain +20; no pair lost. Birth date corrected where both databases agree: 26, 14, 28.
  - Favourite / disliked clubs of FM 2008 decoded (fm08_database.md) and added where FM13 has none: 87, 148, 151 persons; clubs FM24 lacks left out.
  - The careers reach the legend rule (joined from 2000/01 on = deleted): 19 more rows in Brazil, 25 in Italy, 28 in Spain (Fernando Diniz at Fluminense, Clemer).
  - Leonardo Silva: FM13 has one favourite club, Bahia (75), not Atletico Mineiro.
  - Players without a club table entry stay in the file of their nationality (user: so that they appear although their league is not built).
- Wages of 35-40 euros at Atletico Mineiro (user's print): the file states no wage and the game seems to take it from the reputation; those players have CM 03/04's 30-70 (Alexandre CA 143, 60). CA 110+, reputation below 80 and no wage in the national divisions: Brazil 165, Italy 15, Spain 13. Copying CM 03/04's wages does not help (few, 250-375). Decided (user: 'ok, we can test'): their three reputations are left out, in Brazil only (`drop_low_reputations`).
- Atletico Mineiro in the editor (user's prints and decisions, 2026-12-24):
  - Mineirao is an alternative stadium too: FM24's own list (`Calt`, user's sample `brazil_fm24_atm_alt_stadium_delete.xml`: lsop 3), cleared now for every club whose stadium the file changes.
  - Legends / icons who came from 2003 on but are persons of the file stay (Hulk, Leonardo Silva, Tardelli): the test ran only for persons the file lacks. Now for all (`legend_records`, `later`). Count before the fix, by FM24's / FM13's career: Brazil 43, Italy 287, Spain 138.
  - Affiliations: cleared only where the original does (Italy 28 clubs, Spain 21); Brazil keeps FM24's. Stays so (user).
  - Final build: Spain 372,204, Italy 430,450, Brazil 204,248 records, checks 0, no person lost. Legends / icons deleted among the file's persons: 45, 287, 135 (Brazil, Italy, Spain). Alternative stadiums cleared at 13, 7, 10 clubs. Low reputations left out: 145 players. Not tested in the editor.
  - Old legends linked to a namesake (Paulo Isidoro of Atletico Mineiro, Paolo Rossi of Vicenza; 99 suspects: Brazil 42, Italy 36, Spain 21) stay as they are (user, 2026-12-24: no; some legends only have namesakes, not every one has a profile with history and relations).
- Brazil merged and in a game (user, 2026-12-24): wages right after the reputation test, so it now covers Italy (10 players) and Spain (11) too.
  - Legends and favourites of 2023 still shown (Hulk, Keno, Jair...) although the file deletes them; the rows it adds were there. Likely cause: the Empty Database deletes the persons first, and the delete no longer finds the row (the merged file is encrypted, not confirmed).
  - The four lists (legends, icons, favourites, disliked) are written anew: clear + the rows that stay (user: 'redo and generate'), as the FM23 port does. Persons found by id first (Marques, nameless in the save). Coaches follow the date rule (Cuca). FM13's careers cover those FM24 does not tell (Ronaldinho, Fernandao, D'Alessandro; `fm24_club_relations --fm13`).
  - Replayed: no record needs an old row, nobody twice in a list, checks 0. Spain 374,785, Italy 435,925, Brazil 206,456 records. To see in the game: rows of persons the file lacks (Reinaldo, Taffarel).
- Import of that Brazil file (user's print, 2026-12-24): persons 0 failures; in the editor Hulk, Jair and Keno are gone and Reinaldo, Eder and Taffarel stay (not merged yet). Clubs 13, one each: the alternative stadiums, written with a property that does not exist ('Cast', the sample's number read wrong; it is `Calt`). Fixed in the three countries, nothing else changed.
- Brazil: young players, duplicates, competition history (user, 2026-12-24: 'apply and generate'). 206,456 -> 213,317 records, checks 0; nothing changed outside these three groups.
  - 79 young players no retro database has (`young_reader`; `reference/2003/young_players/brazil.csv`), PA 115-173. User: no new rule is needed, FM13 is the first source of attributes and rule 2 gives the CA; club = the first one known (Dede, PA 173: Volta Redonda, his next club after SE Alianca). No 2003 value to compare with, so the attributes are FM13's of 2012; the game fits the CA-weighted ones to the CA. Left out: Walter and Bruno (no attributes in any source), six of 13 years (wait for Pato in a game). Cortez has no club (his of 2006 is not in FM24).
  - SAME_PERSON, six pairs: Danilo Larangeira, Lopes (Fluminense), Flavio Kretzer (Avai), Gabriel Limeira (Sao Caetano), each with one id in FM13; Antonio Barbosa Lima and Geraldo (America RN), same birth date and CA. Kept apart: Diego / Diogo Barcelos (two ids in FM 2008 and FM13) and the two Fabio Costa (birth dates and ids differ).
  - Competition history: 138 rows of 2004-2023 of 11 competitions survived the port's deletes (chtf 0 against FM24's 2 in the state championships, dates two years late from 2015 on, last seasons missing). Read now from the installed database (`fm24_comp_history`, table_26; equal to the user's export of Spain in 12 of 12 rows): 219 exact deletes replace the port's 287.
  - Divisions in the file: Serie A, B, C 20 clubs each; Serie D 73, FM24 has 64. No state championship is changed by the file.
- 2026-12-25 (user): Pato (13) appears in the game. Prints of failed changes: they are of the import of the previous Brazil file (206,456 changes; the current one has 213,317), so the missing Dede and the failed competition deletes say nothing about the new file. It is the build before the `Cast` -> `Calt` fix too (13 `Cast` records), which explains the 13 failed clubs.
  - National team history: `table_34.dat` of the installed database holds it: [u32 competition index][u32 team index][u16 start year][u16 end year][u32 stage index][u32 second stage index][u8 won][u8 result][5 x ff or value][u32 opponent team index]...[u32 index][u32 id][u32 id]; stages in `table_23.dat`. The 48 deletes of the three countries compared with it: one differs, Brazil's 1301389 of 2016 (file: stage 77, no second; FM24: 73, second 77), the one that failed in the editor. Not deleted by the files, after 2003: Brazil 4 (1301389 of 2019 and 2021, 1301387 of 2021, 1301385 of 2022), Italy 10, Spain 4.
- 2026-12-25 (user: 'apply and generate'): three files rebuilt. Compared with the previous builds, nothing else changed. Checks 0. Not tested in the editor.
  - `retro2003.fm24_national_history`: the national team's rows come from the installed database, no longer from the FM19 original; `national_history_deletes` writes them. Copa America 2016 corrected, later results added: Brazil 17 -> 21, Italy 18 -> 28, Spain 13 -> 17; the other 47 records came out identical.
  - Six Brazilians of 13 added (`young_players/brazil.csv`), real birth dates, CA = PA - 100: Sidnei (Internacional), Elkeson (Vitoria), Pedro Botelho (Figueirense), Alan (Londrina; his other club of that year, Vasco, is a loan), Rene Junior (Criciuma), Edenilson (Caxias).
  - Records: Brazil 213,902, Italy 435,935, Spain 374,789.
- Brazil imported (user, 2026-12-25; the file of 213,902 records): no failed change in persons, clubs, competitions and nations. Dede is at Volta Redonda, Elkeson at Vitoria. Merge and game not done yet.
- Birth date of Ricardo Annes Guimaraes, president of Atletico Mineiro (user, 2026-12-25: 'correct and generate'): the port creates him with 1991, CM 03/04 and FM 2008 have no date. Now 1962-03-27, from Banco BMG's public reference form of 2019 (`fm24_layer.BIRTH_DATES`). He was the only dated person of the three files born after 1989. Brazil built again: 213,902 records, checks 0, only this record differs.
- Supporters (user, 2026-12-25: keep FM24's values). FM13 has loyalty, passion, patience, affluence and temperament (Csly, Csps, Cspt, Csaf, Cste in its editor; not expectations) with values of its own for 160 of our clubs (Brazil 41, Italy 86, Spain 33), the others 10 in all; FM 2008 has only a percentage of hardcore fans; nothing found in CM 03/04. Supporter objectives: in none of the three.
- Italy imported (user, 2026-12-25; the file of 435,935 records). Clubs: the 15 known reserve-team changes. Persons: 9. Eight are presidents or directors: the emptied signing date and release clause of `contract_leftovers` (+ contract expiry of Berlusconi, Giraldi, Leonardo) are refused for the board jobs (PCJO 1, 2, 38); no longer written (`refused_records`, also Alemany in Spain). Javier Zanetti: his career-plan delete, dropped.
- Retired numbers (user, 2026-12-25: 'apply and generate'). FM24's rows found in `table_extra_3.dat` of the installed database: [u8 count] + rows [u8 number][u32 person position, ffffffff none][u8 reason], sorted by number. Checked against the user's print of Roma and the editor sample of Milan / Roma. 106 rows in the clubs of the three countries; 10 roster clubs not located.
  - Rule: a number stays if the tribute was already valid in 2003/04 and nobody of the file wears it. Aldair's 6 stays (user: he left Roma in 2003; retired that year, back in use in 2013). Vasco 11 stays (reserved to Romario since January 2002).
  - 68 deleted (Italy 41, Spain 20, Brazil 7), exact rows in `reference/2003/retired_numbers_<country>.json`, written first in the file: the rows must still name FM24's person (the file deletes FM24's De Rossi). Left as FM24 has them: rows without a year found. Years from numericalcio.it and other pages, listed with links in `output/2003/fm24/retired_numbers.md`; for five numbers only the year of the honoree's death is known.
  - A club without a located start gives its rows to the club before it: Rogerio Ceni's 1 was read at Uniao Sao Joao (336), it is Sao Paulo's (337, by position and person). Xerez 1 has the same doubt, not touched.
  - Records: Italy 435,954, Spain 374,807, Brazil 213,909. Compared with the previous builds: only these records differ. Not tested in the editor.
- Italy imported again (user, 2026-12-25; 435,954 records): persons no failed change, clubs only the 15 known reserve-team ones, none from the retired numbers. Roma showed only the 6, without a player.
- Four retired numbers given back (user, 2026-12-25): Roma 7 Bruno Conti, Sampdoria 10 Mancini, Athletic 1 Iribar, Betis 3 Gordillo. They had been deleted because a player of the file wears the number, but reason 4 ('Famoso') is a historic number others may wear: Pellegrini has worn Roma's 7 since 2017, Sartor did in 2003-05. Now deleted: Italy 39, Spain 18, Brazil 7 = 64. Italy 435,952, Spain 374,805 records; only these rows differ, checks 0.
  - Roma 6 stays without a linked player, as FM24 has it (user: only the four numbers back). Not tested: whether the rows keep their person after the merge with the Empty Database.

## 2026-12-25 - history moved from status.md

Text as it stood in status.md; superseded by its current state.

**Italy (pilot):** `python -m retro2003.fm24_layer italy` → `output/2003/fm24/italy_fm24_final.xml`. Imported over the
default FM24 database, merged with the Empty Database, failed changes checked in the editor.

**Done:** the port's records in FM24 form, divisions, competition / club / player history, identity, finances,
records, legends / icons, captains, orphans, port duplicates merged, person check before import (both lists 0).
FM13 overlay: personality, positions, feet, hidden attributes, birth days, staff attributes, preferred moves,
club relations, achievements, future coaches (groups A / B / C / S; A needs FM13 staff CA / PA). FM 2008 overlay
for the groups FM13 lacks (Maldini, Nedved, Panucci...). Height / weight of created persons without one: FM 2008, else
FM13. Days in club / nation emptied. Last build 360,757 records (2026-12-22), with `--no-manual-edits` (user: the
original database's values only): the 2,814 values captured from the editor are not applied; the 6 hand-checked
weights and the FM13 / FM 2008 overlays are.

**Italy, balanced build (`--no-manual-edits --balance-players`; 2026-12-23; merged with the Empty Database and a game started by the user 2026-12-24, no new failure in persons; next: [in-game checklist](ingame_checklist.md)):** same pipeline as Spain (rule of thirds v4, CA / PA rules, full-name matches,
FM24's favourite clubs written), `--no-manual-edits`, 384,933 records, checks 0; previous file:
`italy_fm24_final_before_calibration_2026-12-23.xml`.

**Italy, squads completed (2026-12-24; not imported yet):** 171 persons added: 137 players of the
[CM 03/04 database](../../formats/cm0304_database.md) and 34 of the port that our split or layer had lost (log, 2026-12-24).
The file merged and in a game is the one before it: `italy_fm24_final_before_cm0304_2026-12-24.xml`.

**Italy, file before it (2026-12-24, 406,860 records, checks 0; not imported yet):** the one below + reputation 9000, the national-team deletes in
table type 10 and 4 players of Vicenza the first list had skipped.

**Italy, clubs completed (2026-12-24; imported, clubs and persons tabs ok; includes the squads above):** `retro2003/cm0304_clubs.py` with
`reference/2003/clubs/italy.json`: stadium of 2003 for 6 clubs (Chievo had one of 286 places), attendance typing errors, last position
and division of 2002/03, missing facilities / balances / attendances from CM 03/04. 399,164 records, checks 0; only club records changed.
Previous file: `italy_fm24_final_before_cm0304_clubs_2026-12-24.xml`. Not done: capacities smaller than in 2003 (Udinese, Ascoli, Cagliari...).

**Spain, file before it (2026-12-24, 326,919 records, checks 0; an earlier build of the day was opened in the editor by the user):** first country done with the whole CM 03/04 step (`cm0304_find`, `cm0304_reader`,
`cm0304_clubs`): 190 players, Geli and Mateo back, clubs completed (6 stadiums, 66 last positions, attendance / training facilities);
previous file `spain_fm24_final_before_cm0304_2026-12-24.xml`.

**Spain before it (2026-12-23):** calibrated build, rule of thirds v4 + CA / PA rules on every player (`--balance-players`, the optional
[player balancing](../../../extras/player_balancing/README.md); changes in `output/2003/fm24/spain_balancing.csv` / `.md`), 308,570 records (sixth balanced build, 34 more persons matched to FM13 one by one; since the fourth: drawn PA of 6 created persons left empty, Arrieta CA 45, attributes missing in the file from the anchor; FM13 / FM07-08 matched by full name too; FM24's favourite / disliked clubs written for the persons the Empty Database deletes), original values only (the user's manual edits not
used, user), not imported yet. Before it (2026-12-22): `spain_fm24_final_before_calibration_2026-12-23.xml`, 294,343 records, PERSON / CLUB CHECK 0, division sizes
20 / 22 / 20x2 / 18x5. Imported by the user but for the last fix (see "Waiting for the user").

**Brazil (eighth build, Pato's CA / PA set; the seventh: 40 more persons matched to FM13 one by one, 2026-12-23; `--balance-players`):** `output/2003/fm24/brazil_fm24_final.xml`, 178,264 records (2026-12-24: 12 transfer / wage values, 17 national-team deletes and the club favourite / disliked persons added), PERSON / CLUB CHECK 0, divisions
20 / 20 / 20; attribute repairs and player balancing (12,216 values; `brazil_balancing.md`); not imported yet. Previous file:
`brazil_fm24_final_before_pato_2026-12-23.xml`; the second build was imported by the user with no failed change. Division list for review: `output/2003/fm24/brazil_divisions.md` (the 5 filled clubs of the Serie C confirmed by the user, 2026-12-24).

**2026-12-16:** FM13 / FM19 matches widened (birth year off by one or more, surname spellings, first-name
variants; review list `output/2003/fm24/italy_fm13_loose_matches.md`, rejections marked "REJECTED (user)" there:
Sereni, Lenzi); FM13 goalkeeper byte fixed (byte 2 = sweeper, was read as GK); after the user's import: FM13
staff values dropped for persons the file makes players (Valoti), FM13 level sets on FM24's club rows dropped
(Sicignano). Manual editor edits: `python -m retro2003.editor_edits` captures them into
reference/2003/manual_edits/<country>.csv, applied last by the layer (Italy: 1,619 values, 2026-12-18).

**HIGH PRIORITY - persons at a club the FM24 database lacks (user 2026-12-16):** the club cell stays empty and
their job / contract changes fail. Rule: they become free agents (`free_absent_club_persons`: contract records and
relation rows naming that club dropped); every build still prints the CLUB CHECK (must be 0) and writes
`output/2003/fm24/<country>_absent_clubs.md`. Italy: Valenzana 6100166, 17 persons (Buglio + 16 players, PA <= 115)
now free agents; 2 of them have no name in the file (3266182137932848476, 4110142666136002064) - to investigate.

**2026-12-18 (user's notes on the manual-update XML):** histories of the FM19 base stubs the MadScientist
revives (Kaka had Pirlo's career; Pirlo, Del Piero, Baggio, Vieri, Thuram... another player's) now come from the
FM19 XML's own rows (14 persons); all 14 positions written for 994 players (0 where no source names one: Rui
Costa / Emerson / Nakamura centre-back values). Applied the same day (user): injury proneness from FM07-08 over
FM13 (345 persons), no second favourite-club row where FM24 holds the club (5), looser FM07-08 matching (6 pairs,
accepted by the user: Cafu, Fernando Couto, Guly, Sereni / Serena), Mancini's positions from the
port (exception list POSITIONS_FROM_PORT). FM13 club relations decoded for all (the reason byte was read as a
parse failure): 1,752 Italy persons with relations (was 1,211); 1,763 favourite + 387 disliked clubs added. The user's
attribute edits (62 players of Roma / Milan / Juventus, 1,619 values) captured into
reference/2003/manual_edits/italy.csv and applied last (user 2026-12-18); 2026-12-20 round (48 Inter / Juventus players) added: 2,814 values
of 110 players.

**Waiting for the user**
- Italy: import the file with the completed squads and clubs; look at the stadiums of Chievo, Torino and AlbinoLeffe (first use of `Csti` by the layer).
- Spain: import the new file; the 7 persons with failed changes should be gone. Then a new game.
- Brazil: import the new file; look at the clubs with a new stadium. Look at the legends, icons and favourites of Atletico Mineiro: the names of 2023 gone, Reinaldo, Eder and Taffarel still there (they are persons the Empty Database deletes). The other candidates of CM 03/04 stay out: 392 not proved new, 542 with fewer than 20 attributes (`output/2003/fm24/brazil_cm0304_validacao.xlsx`). In all three countries: look at the failed changes in the Nations tab, never checked.
- Brazil: merge with the Empty Database and a new game (postponed by the user). To see there: the Serie D, 73 clubs in the file against 64 in FM24. State championships: the file moves no club, their sizes are not known.
- All three: no failed change is left to expect in the Nations tab; look at the national team's history (nothing after 2003). Least certain: Spain's World Cup of 2022, the only row with a stage of a long id (2000223074).
- Spain's file still has 3 records of the port that delete Joaozinho (19010554), a young player now in Brazil's file.
- Spain: every division down to Segunda Federacion checked in the editor (user 2026-12-22, equal to the file). Imported
  by the user 2026-12-22: `spain_fm24_final.xml` (293,529 records). Competition history complete, nothing left to delete by hand.
- Messi test (7458500, `ATTRIBUTES_FROM_SAVE`): his 40 unnamed attributes written from the FM23 save. These are FM23's
  own 2022 values (the port does not edit them), not 2003 research. Checked by the user (2026-12-22): ok. Same for 22 more in Spain and 74 in Italy
  (`output/2003/fm24/<country>_save_attributes.md`). Both files rebuilt 2026-12-22 (Spain 294,343 records, Italy
  360,757), Spain imported by the user but for the last fix (Salgado / Casillas achievement without a year, log).
- Italy re-imported 2026-12-22: 15 clubs (accepted) and 7 persons with failed changes, none serious (log). Merged and a
  game started 2026-12-24, no new failure in persons. Next: the in-game checklist and a day-one save.
- Manual Roma edits (`anexos-claude/italy_fm24_final_roma_att.xml`, 693 values of 24 players): NOT in the file
  (csv deleted at the user's request, 2026-12-16; user: the FM07-08 overlay comes first). They became the default
  of the user's editor database, so the file now writes EVERY attribute of Roma's players (`attribute_reset`,
  FM23 save values, then the FM13 pass): 59 players, 1,040 attributes; all 1,069 edited attributes covered.
- FM 2008 overlay done (`python -m retro2003.fm08_db_reader <country>`, then the build): fills the groups FM13 has
  no value for; Italy 278 persons (positions 264, feet 258, hidden 260, moves 157, personality 45, staff 3).
  Its 98 pairs by surname + birth date (`output/2003/fm24/italy_fm0708_matches.md`) accepted by the user
  2026-12-16; a wrong one found later: mark it REJECTED there and rerun the reader.
- Earlier checks still open:
  - Future coaches of group A: Aloisi (Totti, Pirlo and Davids ok, user 2026-12-22).
  - FM13 achievements, including 37 rows that differ from an FM19 row by one year.
- Item 4 (mass check of the merged save, `python -m retro2003.merged_check`) still open:
  - check person type, club / contract, squads and club lists;
  - confirm duplicates = 0.

FM 2008 row of the open items, as it was:

| Item | Priority |
|---|---|
| **FM 2008 (original game), complete database** ([format](../../formats/fm08_database.md)): second source after FM13 for every field group since 2026-12-24 (the 2007/08 XML is retired): Italy 505, Spain 527, Brazil 287; attributes only, not CA / PA. The three files were rebuilt with it and with the corrected pairs: Italy imported, merged and in a game (user 2026-12-24); **import Spain and Brazil** (the previous Spain and Brazil files hold data of other persons; Italy's of four). Still open: values against the FM 2008 editor (Totti, Delvecchio, Marcelinho Carioca), rows 'not used' in `output/2003/fm24/<country>_fm08_matches.md` | **next step: import Spain, Brazil** |

## Spain imported, retired numbers of Barcelona and Celta (2026-12-25)

- Spain imported (user's print; 374,805 records): clubs with failures = Malaga only, 4 of its 225 changes, the count of its known old affiliation deletes. Persons and Nations tabs not reported.
- Barcelona still showed five retired numbers: 1, 3 and 5 without a player, 4 Koeman, 4 Guardiola. Cause: the scan of `table_extra_3.dat` accepted only lists without a repeated number, and Barcelona has two 4s. Scan repeated without that condition for the three countries: only Barcelona and Celta (two 10s) had been missed.
- FM24's rows: Barcelona 1 Victor Valdes, 3 Pique, 5 Puyol; Celta 10 Iago Aspas and a 10 without a person. Deleted (user: 'delete and generate'): these four named ones. Kept: both 4s of Barcelona, Celta's 10 without a person (honoree unknown).
- Spain 374,809 records; only these 4 rows differ from the file before, checks 0. Deleted now: Italy 39, Spain 22, Brazil 7 = 68.
- Current Spain file imported (user, 2026-12-25; 374,809 records): Barcelona shows only the two 4s (Koeman, Guardiola), Celta only the 10 without a player; other tabs ok (user). Next: merge and game.
- Current Italy file imported (user, 2026-12-25; 435,952 records): Roma's 6 without a player and 7 Bruno Conti, Nations tab ok (user). Stadiums right (user's prints): Chievo Marcantonio Bentegodi, Torino Stadio delle Alpi, AlbinoLeffe Gewiss Stadium (Atalanta's, under FM24's present name). `Csti` written by the layer works. Next: merge and game.
- Current Brazil file imported (user, 2026-12-25; 213,909 records): Atletico Mineiro right - retired 1 and 12 gone, Mineirao, Reinaldo / Eder / Taffarel among the legends, Hulk / Jair / Keno not.
- Review list for the user, nothing applied: `output/2003/fm24/review_duplicates_young.md` - the four duplicate pairs (one person each in FM13, FM 2008, CM 03/04 and on the web) and 48 absent young players (Italy 12, Spain 36), clubs checked on the web.

## Four duplicates merged, 48 young players added (2026-12-25, user: "apply and generate")

- Duplicates (`SAME_PERSON`): Vashchuk 106993, David Castedo 9350, Mohamed Sarr 837276 (surname Sars -> Sarr), Possato (Bahia) keep their record and CA / PA; the copies go. Their entries in `fm08_db_reader.CONFIRMED` are no longer needed.
- Young players: `reference/2003/young_players/italy.csv` (12) and `spain.csv` (36). PA of FM13, CA = PA - the age's gap, first club known from 2003 on. Seven clubs changed by public sources (Azpilicueta, Ekiza, Xumetra, Aleix Vidal, Sergio Escudero, Hervas, Marilungo). Club of 2003 not confirmed: Viera, Ibai Gomez, Borja Gomez, Viola, Matilla, Nsue, Victor. Left out, no attributes: Mandi, David Lopez.
- Found by the comparison with the build before:
  - The new persons brought back rows of FM24's present club lists: Zapater (18) favourite and icon of Zaragoza, Cala and Jonathan Viera (13) disliked by Valencia, Tenerife... A young player added from FM13 is now left out of the four lists (10 rows, Spain only).
  - With the careers of CM 03/04 in the file, a common name + a club in common paired Roberto Gomez Lopez (815002) with Roberto Gonzalez Fernandez (6703243): kept apart (`fm13_db_reader.NOT_SAME`). The same rule now pairs Chupi (Alberto Moreno, 811150, the same id in FM 2008 and CM 03/04): attributes and birth date (14 October, was 24 March as in CM 03/04) of FM13.
- Italy 436,913, Spain 377,639, Brazil 213,796 records; checks 0; besides the 52 persons only Chupi and Zaragoza's two lists differ. Not imported yet.
