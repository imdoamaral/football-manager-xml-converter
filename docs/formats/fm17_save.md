# FM17 save (.fm) format

Working notes of the 2001/02 conversion (Git tag `retro2001-final`), where this format was decoded.

## FM17 save format (2026-12-05, Totti test; source `anexos-claude/Sem Título - Football Manager 17.fm`)
- Container: `02 01 fmf.` header, zlib streams (FM21: zstd). Trailer `02 01 fmf.` + zlib TOC: per file
  [name][ext][u32 off][u32 stored][u32 orig][16 bytes]; data at 18 + off, one zlib stream per file.
  game_db.dat 33 MB → 129 MB (cached in output/<profile>/src/save_cache/fm17_game_db.dat).
- Person records: trailer [u32 index][u32 id][u32 id] after each record (FM21: [index][u64 uid]); 107,324
  records walked from Totti, 88,292 with an identity (FM21 `find_name_tables` / `locate_identity` work as is).
  FM17 ids = SI ids for persons kept continuously (Franco Baresi 52 = FM21); renumbered ones differ (Totti
  FM17 12230, FM21 2000066931) → match by id, else name + real birth date.
- Identity layout (P = DOB position): [first][surname][common][u32 full-name length][text][u16 day][u16 year];
  P+4..6 three bytes, nation index u32 at P+7, personality P+11..18 in the FM21 order
  (Pada Pamb Ploy Ppre Ppro Pspo Ptem Pcvy; Totti 5 13 20 10 16 9 9 13 = FM17 editor), u32 at P+19 (city?),
  relation count at P+24, 12-byte entries from P+25 as in FM21 ([u32 ref][reason][?][kind][sub][level][extra]
  [?][ff]); kinds: (1,3) favourite club, (1,4) disliked club, (3,1) favourite person, (3,2) disliked person,
  (1,72)/(2,70) trained in club/nation (extra 255 = generated at start). Person refs = person index (trailer
  index), club refs = club table index (Roma 777 → 1100; table anchored on [777][1100][1100]).
  Totti: 11 of the editor's 13 favourite persons (Silio Musa 85 and Del Piero 75 missing - open).
- Preferred moves: u64 right before the first-name id, same bits as FM21 (Totti: 6 bits = 6 ticks).
- Job preferences: Totti's are the game defaults (not useful for him); bytes near record offset 509.
- Team table (Ttea): Roma 954, Brescia 967 (FM21 contract team_index is the same kind of index).
- Achievements ("Feitos"): `person_record_history_ls.dat` (header 13 bytes, u32 block count, per block
  [u32 n][n u32 offsets]) + `person_record_history_dt.cmt` (rows at those offsets). The person record holds
  its block index (Totti: 1578 at record offset 389). Row: [3 bytes][u16 kind][ff×4][00][u32 team][00]
  [u32 opponent][ff×4][u16 competition index][u16 ?][u16 day][u16 year][flags…, placing byte at row+36
  (1 winner, 2 runner-up…)]. Kind 0x7a + placing 0 = senior debut / first goal (Brescia 28/3/1993, Foggia
  1994); kind 0x20 rows (15 for Totti) are season records, not achievements.
- FM24 formats (editor sample `anexos-claude/fm24_planos_feitos.xml`):
  career plans `Pcpl`: add row, then columns PcPj (job, 1 player), PcPc (condition, 1 wants to be / 2 does not),
  PcPs (scope, 1 club), CPcl club / CPcm competition / CPnt nation / CPco continent ("contents"); PcPt + PcPo
  (dref = type<<24 | FM24 table index) are DERIVED from the reference column → set the reference column LAST
  so every olvl holds the blank state (PcPt -1, dref -8388609).
  achievements `Pacl` (1348559724): olvl columns team, competition, plac (1 Vencedor), date, year, ajob,
  prom, otea (opponent), wgps (won on penalties); column ids seen: 'team', 'comp'; the others presumed the
  first four letters of the olvl tag (to confirm in the import test).
- Achievement types (FM24 sample `anexos-claude/fm24_feitos_tipos.xml`, 2026-12-05): plac 1 Vencedor, 2 Vice,
  51 Estreia no Clube Sénior, 53 Primeiro objectivo do Clube Sénior. The editor writes date/year sets with value
  1900 while the stored row (next olvl) holds the typed 2000: the set's value is not reliable → only `year`
  written (integer, real year), date left blank; "won on penalties" could not be ticked in the editor (not used).
  FM17 → FM24 mapping in fm17_save_reader.achievement_rows; FM17 tables: teams anchored on [954][1100][1100],
  competitions on [22][32][32] (Coppa Italia 599 → 1301412, Supercoppa 601 → 1301414 as in ids_confirmed.md).
  Totti up to 2000/01: 8 rows (debut v Brescia 1993, Coppa vice 1993, first goal v Foggia 1994, Italy U21
  vice 1995 / winner 1996, Mediterranean Games 1997, Euro 2000 vice, Serie A 2001) = FM17 editor.
  The mod's own Pacl rows have `<unsigned id="year">` (FM21); converted to `<integer>` like Clhs since this
  date (Modica's failed Pacl deletes in the 2026-12-04 import may come from that).
- FM17 player block (2026-12-05): FM21 save offsets - 1 (positions 26..39, GK 25, feet PDlf/PDri 64/65; Buffon
  feet 35/100 and Pirlo positions agree with the FM21 save). Preferred moves: same u64 and bits as FM21 (Totti
  bits 7 8 21 36 47 49; bit 49 is NOT a move - see the correction of 2026-12-06 below). Preferred number (Ppsq, FM21 form `<integer new_value>`
  + `<null odvl>`): pattern after the relations, see fm17_save_reader.PREF_NUMBER_RE (equal pairs only).
  User decision: FM17 positions and feet REPLACE the FM21 values, preferred moves are ADDED.
- Isolated Totti test file: FM17 favourite persons point at the FM21 ids (Montella 12533...), which in an FM24
  database without the Italy file are the FM24/FM17 persons; Lippi (mod-created 2000068809) does not exist
  there → empty rows. In the full Italy file the converter remaps them to the re-created ids (checked:
  Scala 2002043139, De Rossi 2002042829, Montella 2002042445, Buffon 2002042385...).
- FM17 Roma run (2026-12-05): 19 of the 44 Roma persons matched (Totti, De Rossi, Montella, Panucci, Samuel,
  Cassano, Aquilani...). The rest are not in FM17 (retired: Batistuta, Aldair, Cafu, Tommasi...) or differ
  (Pelizzoli: born 18/01/1980 in the mod, 18/11/1980 in FM17 - strict match, not taken). The person walk is
  now merged from several anchors (one walk had given Panucci and 237 others wrong bounds).
- FM17 overlay missed the mod-created persons (Cassano's feet unchanged in the Roma test): person_builder only
  builds the re-created base persons. Fixed in the 2001/02 converter (fm17_created_records). Roma: 5 of the 21
  matched are mod-created (Cassano, Ferronetti, Lassissi, Pelizzoli, Pepe).
- Roma audit (2026-12-05, Cassano in the FM24/FM17 editors): preferred number = the SECOND number of the pair
  (first = current squad number, ff without a club: Cassano ff / 99). Achievement pointer = [u32 block][05]
  before the birth date at a variable offset (Cassano 2977 at -138; the old [0a 00][block][05 00 01] pattern
  missed him); unique candidate for 30,721 persons, else the block no other person claims. Career plans:
  [u32 count] + count x [condition][job][03][club][club]; job codes seen: Totti 06 (player, checked),
  Cassano 01 + 0e (player + scout per the FM17 editor - conflicts with Totti's 06), Palombo 01 + 06,
  Antonioli 34 → only 06 mapped until checked. Job preferences ("Preferências de trabalho"): FM17 bytes
  after the plans (Cassano scout 20) - FM17 order and FM24 property ids unknown.
- Bicycle kick = PMok (FM24 sample anexos-claude/fm24_bicicleta.xml) = bit 23 in FM21 AND FM17.
  **Correction 2026-12-06:** the old "FM17 bit 49 = PMok" (from Totti alone) was wrong - Buffon came out with
  "Tenta Pontapés de Bicicleta" in FM24. Editors (user): Totti FM17 = 5 moves (PMkb Tenta Desmarcar Colegas,
  PMsl Tiros de Longe, PMlk Chapéus ao GR, PMlr Livres de Longe, PMof Mudar a Bola de Flanco), no bicycle kick,
  while the save has 6 bits (+49). Buffon: FM17/FM21 saves PMaw PMGc + bit 49; FM21 editor = Evita Utilizar Pé
  Mais Fraco + Puxa Pelos Adeptos (PMaw / PMGc; by the codes: aw = avoids weaker foot, Gc = gets crowd going),
  FM17 editor = only the first (FM17's list has no "Puxa Pelos Adeptos", the save keeps the bit). Bit 49 = a flag
  no editor shows (FM21 Italy: 4 persons) → ignored in both readers. Italy had 7 false bicycle kicks
  (Totti, Buffon, Kolousek, Ceccarelli, De Sanctis, Donati, 1 mod-created); after the fix 11 PMok left, all from
  bit 23 (FM21: Quagliarella, Montella, Ferrara...; FM17: Di Vicino). Regenerated with the single FM17 save v2
  (2026-12-06): 984 Italy persons matched (1,010 with the old three saves: 35 lost - only in 17.3 / plain 17.0
  or names changed by the name fix - and 9 gained); Totti's FM17 moves = the 5 of the FM17 editor.
  Run the reader with PYTHONIOENCODING=utf-8 when its output is redirected (the final print has a "→").
- Job preferences, FM24 properties (sample anexos-claude/fm24_preferencias_trabalho.xml, `<integer>` new value +
  `<integer>` odvl): PPmn Treinador, PPam Adjunto, PPco Preparador, PPfc Prep. físico, PPgk GR, PPpc bola parada,
  PPhy Director do futebol jovem, PPdf Director desportivo, PPtd, PPsc Olheiro, PPda Analista de dados, PPpd,
  PPph Fisioterapeuta, PPss Cientista desportivo, PPch Presidente; PPtd = Director Técnico, PPpd = Gestor
  de Empréstimos, PPda = Analista de Dados Chefe (FM24 editor screen, 2026-12-05).
  FM17 SAVE values are not the database ones: Totti editor 10 10 10 1 1 10 10 1 1 5 5 1, save
  20 20 20 1 1 1 1 1 5 5 1 1 (the game recalculates them) → not used from the save.
- Career-plan job codes: Antonioli 34 = "Treinador de Guarda-Redes" (FM17 editor), Cassano 01 + 0e = Jogador +
  Olheiro, Totti 06 = ? (written as Jogador in the first test - to check).
- Disliked club = own 2001 club removed for every person (user): Italy 15 FM21 rows (Vieri, Godeas, Manis...,
  all re-created → row not written); mod-created persons get a delete (lsop 2) after the loop.
- Career-plan job codes (FM24 menu, one row per job: anexos-claude/fm24_planos_todos_empregos.xml):
  1 16 20 2 54 26 34 14... in menu order = Jogador, Treinador, Adjunto, Preparador, (54), (26), Treinador de GR,
  (48), Olheiro, (12), (22); by the FM17 menu order 54 = Treinador da equipa principal, 26 = Preparador físico,
  48 = Treinador de juniores, 12 = Fisioterapeuta, 22 = new in FM24 (names to confirm). Code 6 (Totti, Buffon,
  Palombo, Zanetti in the FM17 save) is not in the FM24 menu → skipped.
- Job preferences: Skjelbred, Lewington and Drobný show the DEFAULT values in the FM17 editor (10 10 10 1 1 10 10
  1 1 5 5 1, = Totti) while the save holds other values for each → the save's job preferences are generated by
  the game; the database has real values only for a few persons (Cassano: scout 20). Not taken from the save.
- FM17 DATABASE is installed locally (Steam, `Football Manager 2017/data/db/1730/1730_fm/people_db.dat`; 1730 =
  last update): header `02 01 tad.` + 3 bytes, one zlib stream at offset 9 → 231 MB, same structures as the
  save. Totti's career plan there = 01 01 03 Roma Roma (Jogador, = FM17 editor; the save had job 6). Cassano's
  plans identical to the save; job preferences stored only for persons with real values (flag 01 + 12 bytes,
  0 = none: Cassano 00 00 00 00 14 00 00 01 ... = scout 20, chairman 1; Totti flag 00 = editor defaults).
  Also pl_hist_dt.dat (player history) and non_pl_hist_*.dat. Candidate source replacing the save (user to
  decide, 2026-12-05).
