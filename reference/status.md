# Project status (moved from CLAUDE.md on 2026-12-06)

## 2003/04 retro DB → FM24 (NEW DIRECTION since 2026-12-06, user)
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
- Saves renamed (2026-12-06, user): the "Israel Amaral - …" saves are FM24 (game_db version 3569 / "2430") →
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
- **CURRENT STATE / NEXT (2026-12-07):** `python fm24_layer.py italy` → `output/2003/fm24/italy_fm24_final.xml`
  (281,506 records; `--club 1100` = Roma test file, 8,054 records, `--uids` = test file of given persons, `--layer-only`). Roma import tests
  2026-12-07: achievements (Totti 11, Samuel 6), history (Panucci, Tommasi, Pelizzoli, Lassissi), Lassissi's
  France second nation (after the PNRs fix), Musacco's history clear (option A) OK. Next:
  1. continue the review of the Italy file (user; deletes test and Musacco's rows 1999-2002 OK);
  2. divisions FM23 → FM24 (rosters; first the user confirms in the FM23 editor the flagged ids 1301394,
     1400403, 1301397) and 2023 history;
  3. large-scale check through a save (user starts a game with the file and saves; we read the save) -
     including second nations (EU passport);
  4. part 2 of the pre-2003 history recovery (FM23 save), if wanted.
- Orphans: FM19-base Totti (12230) is not in the FM23 base; his 131 FM19 records in the FM23 file apply to
  nobody; the FM20 port re-created him (uid 3965281820113271952) without history, weight, wage... ~1,810 FM19
  persons are orphaned this way (2,556 orphan base persons in the FM23 file). Match FM19 → re-created by
  birth date (+4) alone: 441 of 1,141 unique (Totti right) → names from the FM19 save needed.
- FM24 editor opens the FM23 .fmf (warning "base de dados antiga") and the FM19 .fmf: records unchanged, only
  header, nmcl → number_colour, FM19 kit colours red/blue swapped, 4 created-club refs renumbered. Dates NOT
  shifted: the porter shifted them in the XML text each year (2,595 of 2,666 persons +4 years FM19 → FM23 with
  the FM19 record version kept). (First plan "FM23 .fmf as base + separate layer XML" dropped: the user opens
  XMLs over the default FM24 database → one file per country, port records + layer.)
FM17 pass: left out of the first 2003/04 flow, done at the end (user, 2026-12-06). Add/replace rules
for every overlay source: `reference/merge_rules.md`.
Open: Pcti/Cdvi ownership in split pass 1 reads every layer (a last null keeps an earlier layer's value) -
use the last record / the save's club lists; comp_names.json for 2003; rosters FM23→FM24.

## Generation status
| Country | FM 2021 | FM 2024 | Records | Notes |
|---|---|---|---|---|
| Italy | ✅ regenerated (ADDR) | ⏳ 1,276 base persons re-created under new ids; import + merge 2026-12-04: league sizes OK, person deletes OK; club/competition history from the saves 2026-12-05; FM17 overlay 2026-12-05 | 115,950 fm21 / 227,150 fm24 | 605 mod-created + 1,238 re-created persons, 293 person deletes (ownership rule 2026-12-05); checklist `output/fm24/italy_checklist.md` |
| Spain | ✅ regenerated 2026-12-05 | ✅ import + merge + game test OK 2026-12-05 (nation transfer/wage tables fixed with `reference/nation_tables/spain.json`) | 91,379 fm21 / 157,812 fm24 | 556 mod-created + 749 re-created persons (2002044070–2002044818), 296 person deletes (ownership rule 2026-12-05; re-import pending); checklist `output/fm24/spain_checklist.md` |
| England | ✅ generated | ⏳ pending | 144,808 | predates the current pipeline; regenerate |
| Germany | ✅ generated | ⏳ pending | 38,862 | predates the current pipeline; regenerate |
| Scotland | ✅ generated | ⏳ pending | 34,592 | predates the current pipeline; League Two mapped since; regenerate |
| France | ✅ generated | ⏳ pending | 45,309 | predates the current pipeline; National 2 fully mapped since; regenerate |
| Rest of world | ✅ generated 2026-12-05 | ⏳ needs NEW_ID_BASE (user, after Italy/Spain re-import) | 25,240 fm21 | 692 persons; persons only |
| Other countries | ⏳ pending | ⏳ pending | — | — |

## Next steps
- [x] Person deletes (DELE) failed in FM24 (shown as "Criado" → "Não"): FM24 keeps `is_client_field` on DELE
      (sample `anexos-claude/fm24_apagar_pessoa.xml`); the odvl false replacing it failed every delete. Fixed
      2026-12-04; other changes to deleted persons (save type 16 / 5 + DELE; Italy 288) are dropped. To confirm
      in the next import (Magnanelli 834770 gone).
- [ ] **CURRENT WORK — Italy: finish and validate (state 2026-12-04)**
      Re-created persons: source = FM21 save `anexos-claude/The 2001 02 DB v5.fm` → `fm21_save_reader.py` →
      `output/fm21/italy_save_persons.json` → `person_builder.py` (via convert_to_fm24.py). New ids from
      **2002042191** (Italy 2002042191–2002043466; ranges per country in `reference/ids_confirmed.md`). Old FM24
      versions are not deleted (user: the final merge — Empty Database + country .fmf — keeps only changed
      entities, so the untouched old copies disappear; do not propose deleting them). Never written: hair length (Phln), wage unless the mod sets it, game-generated
      trained-in rows. "Valor estimado" (PbvE) = 0 for every created player. History of the work, tests and
      fixes: `reference/findings_2026-11.md` (sections from "FM21 save format" on).
      Small test file: `python person_builder.py italy --new-id-base 2002042191 --uids 8590222060456155507,53828825133301,86809879006964`
      then `python convert_to_fm24.py italy_rebuilt_test` (Totti, Montella, Zaccheroni).
      Full Italy import 2026-12-04 (after the ADDR-first / PNRs / cash / PbvE fixes): few change errors left.
      **Immediate plan, in order:**
      1. **Remaining import errors** — user sends one example per error type (name, field, description) → fix.
      2. *(DEFERRED by the user 2026-12-04: keep registered, not a priority; resume only if a solution appears)*
         **Personality values generated at FM21 game start** — Batistuta: Controvérsia 0 in the FM21 editor, 7 in
         the save (FM24). User wants 0 kept so FM24 draws it at game start. Ground truth for the research: the 604
         mod-created persons (patch = database value, save = after start; e.g. Pcvy: 498 generated). Look for a
         save marker of generated values (relations have one: extra 255). Found → write 0 for those; not found →
         decide with the user. Appearance checked: Batistuta = FM21 database (only hair length missing, by design).
      3. **Editor vs editor spot check** (FM21 editor vs FM24 editor, a few samples per entity type, results in
         findings): nation Italy (the 25 failed nation changes: what is lost?), competitions (Serie A / B / C1
         groups: teams, rules, active), clubs (2–3: name, division, reputation, finances, stadium), players (2–3
         stars, 1 youngster, 1 mod-created, 2 of the 49 "history matched by order only"), staff (1 manager,
         1 coach).
      4. Then **Spain** (new id range confirmed free in the FM24 editor first).
      Optional, can wait: save-diff test for fields not located (preferred number Ppsq, staff job preferences PP*,
      coaching attacking/defending/mental/tactical); contract flag bytes / u32 at +41 / date_18, PPM bits 48–50,
      u32 before the caps block, unmapped record regions. Type-5 stubs (Italy: 9 base persons) have no data.
- [x] (superseded) partial person-data sources (RTF exports, Genie Scout CSVs) — history moved to
      `reference/findings_2026-11.md`, "Partial person-data sources (superseded 2026-11-29)".
- [x] Relation rows to persons outside the country file: NOT worth recovering (user, 2026-12-05). Editor check
      (`reference/refcheck/italy_editor_2026-12-05.txt`): 62 of 464 referenced ids absent in FM24, mostly
      foreigners/ex-players named only as someone's favourite/disliked person; Nedved 8440 (the FM21-base
      director, besides the mod's player Nedved) discarded too.
- [x] Base persons the mod changes (age shift…) with no club/nationality in the patch landed in no country file.
      Fixed 2026-12-05: split_fm_xml.py writes `output/fm21/unassigned_persons.txt`; `fm21_save_reader.py
      --uids-file` decodes them and merges their nationality into `output/fm21/save_nationality.json`; the next
      split uses it as a fallback. Italy +59 (Spalletti, Sarri, Marotta, Baresi, De Laurentiis, Beghetto,
      Cervone…). Limit: the save's nation table only knows nations seen in the country's created persons
      (6,390 decoded, 265 nationalities) - each country's run adds its own nation.
- [x] **Spain** done 2026-12-05 (game test OK)
- [ ] Next: England, Germany, Scotland, France (FM24 save 'Ligas Jogáveis' already covers them).
      **England, paused 2026-12-05 — pending user answers:** (1) add National League North 5123054 / South
      5123055 to COMP_NATION? (`check_country_ids.py england` flags North as MISSING: the mod swaps 3 clubs
      League Two ↔ North; South is the same level; both have club lists in the FM24 save); (2) next free person id
      in the FM24 editor with Spain imported (Spain used 2002044070–2002044842). Other flags are known/harmless:
      11 = Cameroon nation id; FA Trophy 109202 and Papa John's Trophy 1301429 have no mod records.
- [ ] FUTURE (user, revised 2026-12-05): **FM17 as the source for "real-world" person values** (no external
      sources). Favourite clubs (shape the person's later path), relations, staff attributes and job preferences
      ("Preferências de trabalho": Treinador, Adjunto, Olheiro, Director Desportivo…). Older players who became
      real staff (Guardiola) → player/staff with FM17's staff values; younger ones → only job preferences.
      Open point: WHO gets this (selection criteria). Career plans ("Planos carreira") dropped: rarely filled in
      default or retro databases, probably of little weight in careers. Post-2001 favourite clubs / relations
      from FM17 are WANTED (they play the career-plan role). Players later naturalised who played for the new
      national team (Camoranesi, Italy) get the second nationality (PNRs). FM17 hidden attributes may join the
      personality item. Preferred moves from FM17 (added, never replacing): deferred to the balancing pass
      (user, 2026-12-05). After all these items: a game-attribute balancing pass (user).
      **FM17 work started 2026-12-05** (source: one FM17 save, `anexos-claude/Sem Título - Football Manager
      17.fm`, user chose one save: values generated at start are accepted). Scope (user): personality, career
      plans, achievements ("Feitos"), favourite/disliked persons and clubs ADDED to the retro rows (same target
      in both → FM17 level), second nationality only for pertinent cases (Camoranesi); nothing else from FM17.
      Save format: zlib container (FM21: zstd), game_db.dat 129 MB; person record like FM21 (identity, DOB,
      nation u32 at DOB+7, personality DOB+11..18 in FM21 order, relations count DOB+24, 12-byte entries),
      trailer [index][id][id]. FM17 ids = SI ids (Baresi 52 = FM21) except renumbered persons (Totti FM17
      12230, FM21 2000066931): match by id, else name + real DOB. Totti decoded and checked against the FM17
      editor (personality, 11 of 13 favourite persons - Musa and Del Piero missing in the save, open).
      **Implemented 2026-12-05** (`fm17_save_reader.py` → `output/fm21/<country>_fm17.json`, used by
      person_builder via convert_to_fm24.py): personality (replaces), favourite/disliked persons and clubs
      (added; person targets only when the FM17 person is one of our FM21 persons), career plans (only the
      "wants to be / player / club" layout decoded), achievements up to 2000/01 (types 1, 2, 51, 53; year only),
      preferred number Ppsq, feet and positions (REPLACE, user: for everyone; CA effect noted, nothing done),
      preferred moves (added; same bits as FM21 - bit 49 is a flag no editor shows, NOT the bicycle kick:
      fixed 2026-12-06 after Buffon got "Tenta Pontapés de Bicicleta"; bicycle kick PMok = bit 23). Totti test in the FM24 editor OK
      (2026-12-05; favourite-person errors only because the isolated file lacks the re-created persons).
      Persons without an FM17 match or without a field: nothing written (user). Pending: run for all of Italy,
      Guardiola (player/staff), second nationality (Camoranesi). Career history stays as in the mod (user, 2026-12-05; FM17 has Totti 1991/1992 and the mod lacks 1999/00).
      Roma run done 2026-12-05 (21 of 44 matched; editor test OK). **All Italy 2026-12-05**: 876 of 4,865
      persons matched (729 players, 147 non-players; 1,037 achievements, 2,424 relation rows, 11 career plans,
      47 birth dates from FM17 by the year rule - to spot-check), Italy file 227,150 records, report
      `output/fm24/italy_fm17_changes.md`. Job preferences NOT written: the save's values are generated by
      the game; the FM17 database (people_db.dat) holds the real ones - deferred (user).
      Mod-created persons (Cassano, Pepe...) get the overlay in convert_to_fm24.py (`fm17_created_records`; the
      mod's records of replaced properties are dropped, F17_REPLACED) - before 2026-12-05 only re-created
      persons had it. Relation target in both games → the FM17 row wins (level, reason, permanent; user:
      always the most recent FM - Cassano / Inter 100 → 75): a set on the existing row. FM17 disliked club = the
      person's 2001 club → row left out (user: Cassano / Roma; Roma run: Antonioli, Cassano, Lassissi, Siviglia). Match on surname + name + birth YEAR when the date differs → FM17's date is written
      (user: Pelizzoli 18/01 → 18/11/1980; also Emanuele Mancini 09/02 → 26/08/1983).
      **ONE FM17 save since 2026-12-06 (user):** `anexos-claude/Sem Título - Football Manager 17.0.0 (todas as
      ligas) v2.fm` - 17.0.0 with all playable leagues (Maldini at Miami FC, Di Natale still there) and the
      name fix (the earlier version had swapped / fake names). The other FM17 saves were deleted; the reader
      still accepts `"a.fm;b.fm"` but three big saves cost too much for little gain. Table indices differ per
      save: found by decoding Totti. Italy with v2: 984 persons matched, file 232,539 records. Person walk fixed ([i][-1][-1] false trailers).
      Persons not in FM17 (retired by 2016: Batistuta, Aldair, Cafu, Tommasi, Candela...): **FM 2007-08 as the
      next reference** (user, 2026-12-05; save format not decoded yet).
- [ ] **NEXT (user, 2026-12-05): coaches from FM17** - scope = persons of the country file. 2001 non-players
      present in FM17 as non-players (Italy 152: Ancelotti, Sarri...) → staff attributes REPLACED by FM17's.
      Future coaches (2001 players who are coaches in FM17; Italy candidates among 536 FM17 non-players) →
      job preference only (no staff attributes); those close to coaching age in 2001 (Guardiola) → player AND
      non-player. Ambition from FM17 kept for everyone, retired ones too (user: Maldini 20→8 accepted).
      Done 2026-12-05: FM17 staff attributes decoded (FM21 offset + 5, Ancelotti exact; FM17_STAFF_* in
      fm17_save_reader.py) and written for 2001 non-players (Italy file 230,225 records); current club job
      decoded (contract, job byte +42; 10 = probably Director Desportivo, 64/44/36 unknown). The non-player
      HISTORY is not in the saves (non_pl_hist holds only in-game rows) - FM17 database only. Candidate list
      `output/fm24/italy_future_coaches.md` (A 77 born <= 1971 with a coaching job, B 153, C 61 other jobs,
      D 237 no club job). Player+non-player = Ptyp 3 (odvl 2) + ND* integers (odvl 0),
      sample anexos-claude/jogador_nao_jogador.xml. Guardiola is in the Spain file.
      **Implemented 2026-12-05** (cut 1971 approved; `person_builder.future_coach` / `future_coach_records`):
      A (77) Ptyp 3 + FM17 staff attributes + FM17 staff CA/PA + job preference 20; B (153) job preference 20;
      C (58; codes 10 Director Desportivo, 64 Director do Futebol Jovem, 44 Chefe dos Olheiros, 12 physio)
      job preference 20. Preference codes: 16 PPmn, 20 PPam, 2/54/48 PPco, 26 PPfc, 34 PPgk, 22 PPpc, 14/44
      PPsc, 10 PPdf, 64 PPhy, 12 PPph; other preferences left as FM24 has them. Italy file 232,748 records.
      FM21 staff records: offsets shifted by 3 x r[1] (fixed 2026-12-05: Ancelotti, Sarri, Terim...).
      Also 2026-12-05: 2001 non-players with an FM17 club job get that job preference 20 (group "S": Ancelotti
      Treinador). **FM24 save as the most recent job source** (`fm24_save_reader.py "<Ligas Jogáveis.fm>"
      <country>` → `<country>_fm24_jobs.json`; contract team +47, job +59; matched by uid only - FM24 records do
      not hold the FM21 name ids, so mod-created persons are not matched): Pirlo (Sampdoria), Nesta (Reggiana)
      → B. A still needs FM17 staff attributes. FM24 job codes (editor, user): 58 Analista de Recrutamento, 62 Analista
      de Desempenho Profissional, 86 Gestor de Empréstimos (→ PPpd), 88 Diretor Técnico (→ PPtd); 58/62
      have no preference (editor: PPda = Analista de Dados Chefe). Contract days carry flag bits above bit 8 (De Rossi Roma: 0x1ab8) - masked since 2026-12-06: 325 jobs (was 226). Italy: A 86, B 258, C 97, D 303; file 233,209 records.
      Not in any save for 2001 non-players (game drops them): caps, player history, non-player history -
      only the databases (FM17 people_db.dat). Maldini: no career plan in FM17 (user checked).
- [ ] **NEXT BIG STEP (user, 2026-12-06): read the FM DATABASES, not only saves.** The saves drop or
      regenerate what the tasks below need; the database files hold the editor values. Sources (installed):
      FM17 `C:/Program Files (x86)/Steam/steamapps/common/Football Manager 2017/data/db/1730/1730_fm/people_db.dat`
      (zlib at offset 9 → 231 MB, cached `output/fm21/save_cache/fm17_db_people.dat`; holds pl_hist / non_pl_hist,
      names in another file - probably lang_db.dat, to decode) and the FM24 database (same idea, newest values).
      One decoding effort (person records + names + history tables) serves all of these:
      1. Non-player HISTORY → future coaches / directors without a club job at the save date (group D: Maldini
         Milan director, Batistuta, De Rossi-type gaps; persons the saves dropped).
      2. Caps and player history of persons who were already non-players in 2001 (Ancelotti, Zoff: the FM21 save
         keeps neither for non-players, so the re-created staff lose them).
      3. Real job preferences (the saves hold game-generated values; FM17 db stores them only where real -
         Cassano Olheiro 20).
      4. Career plans of the database (Totti's real plan = Jogador/Roma; save had code 6).
      5. Persons absent from every save (Baggio, Vieri, Albertini...: personality, relations, achievements).
      6. FM24 identity (names) → match mod-created persons in FM24 too (Gattuso's 2023 job; fm24_save_reader
         matches by uid only).
      7. Personality values generated at FM21 game start (deferred item): the FM21 database holds the real ones
         (Batistuta Controvérsia 0) - same reader, FM21 db.
      Related, other source: FM 2007-08 save for players retired by 2016 (Maldini feet/positions, Batistuta).
      Small open items: FM17 job code 36 (Bonomi, Napoli - editor check), 255 = invalid.
- [ ] FUTURE (user, 2026-12-05): **missing wonderkids**. Players absent from the retro DB, born up to
      30/06/1987 (14+ at the 2001 start; 1988+ are under the minimum age), PA >= 160 in FM17 (list down to
      >= 150 for the user to choose). Operation: candidate list from the FM17 save vs the full FM21 save person
      list (name + real birth date) → user approves → created as new persons (NEW_ID_BASE) in the file of their
      2001 club's country (FM17 "trained in club" relation; else a club chosen by the user); PA = FM17 value
      (fixed, user); attributes = FM17 scaled down to a youth CA; personality etc. as the FM17 overlay. Other
      FMs (03-04, 07-08, 12-13) only if FM17 is not enough. (The old "~20 per birth year with PA >= 160" was
      FM17 alone, before the cross-check: Neuer, Lloris, Benzema, Messi, Piqué, Fàbregas are IN the retro DB.)
      **Preliminary list 2026-12-06** (`python wonderkids_candidates.py` → `output/fm24/wonderkids_candidates.md`;
      user widened it: ANY age, PA >= 140, source = the FM17 save, not the database): 696 candidates — 636 born
      <= 30/06/1987 (111 aged 14 on 01/07/2001; 141 with PA >= 150, 26 >= 160: Marchisio, Keylor Navas, Lavezzi,
      Koscielny, Handanović...) + 60 born in 1987's 2nd half (Pedro, Higuaín: user decides). The mod deletes
      ~400,000 FM21 base persons (record type 16), so the absence is real. 11 rows "possível" (same surname +
      year) are mostly false alarms - re-check only the approved ones. Barcelona youth missing from the retro DB
      are below PA 140 (Víctor Vázquez 135, Oriol Riera 138). **Paused by the user 2026-12-06: the user marks the
      approved players on the list (names or FM17 ids), then:** each approved player's 2001 club (FM17 "trained
      in club" relation), CA-reduction rule for youth (open), birth-date convention (save real + 19), id range.
- [ ] **CURRENT (user, 2026-12-05): "treinado no país" / "treinado no clube"** computed from the career history
      (real ages) instead of FM21's game-generated rows. Start with Roma, mainly Italian players (needed for
      national/continental squad registration). Only level "3 anos entre os 15 e os 21" (hgty 1) for both
      nation (Phgn) and club (Phgc). Implemented: `person_builder.trained_in_rows` (UEFA count: season Y/Y+1
      when he turns 15..21, real birth year = save − 19, loans count for the loan club, any-country clubs,
      nation row only for the file's nation), `TRAINED_IN_SCOPE` in convert_to_fm24.py (Italy = {1100} Roma
      while testing; None = all). Roma: 12 rows (Totti, Tommasi, De Vezze, Cassano club + Italy; Emerson,
      Candela, Cufré, Samuel club). Roma editor test OK, no change errors (user, 2026-12-05) → scope = all Italy:
      400 rows (283 club, 117 nation; 19 from histories matched by order only, 25 to clubs without a name in
      the save's club list). Pending: Italy import, FM24 game start (does it add wrong rows on top?), Spain.
- [ ] FUTURE (user, 2026-12-04): review competition / player records history (league goals, goals per club…)
      — often lost in conversions, important for immersion.
- [ ] FUTURE (user, 2026-12-05): personality attributes (Dados pessoais > Atributos) from **FM17**, which holds
      most of these players in their mature, definitive state (the user has used it for 2000s saves for a long
      time). Only players present in FM17 are updated (matched by name + birth date?); this also removes the
      need to solve the "personality values generated at game start" item (deferred above).
- Competition reputation (`crep`): not our work, the retro DB author handles it (user, 2026-12-05).
- [ ] FUTURE, low priority (user, 2026-12-05): reputation of the competitions the mod does not set (Belgium,
      Switzerland, Brazil, Germany, France, Portugal…) from the CM/FM 2001-02 database itself.
- [ ] FUTURE (user, 2026-12-05): new playable leagues (Brazil, maybe Argentina): the mod barely covers South
      American clubs (Brazil file 175 persons, Argentina 265 vs England 2,079) - squads need a source beyond the
      mod. Candidates by the mod's 2001/02 reputation: Mexico 140, Russia 137, Ukraine 130, Czech Rep. 129,
      Austria 128, USA/Serbia 127, Croatia 126, Sweden 124, Norway 122, Chile 120.
- [ ] Generate FM21 XMLs for remaining countries (minimum ID standard first)
- [ ] Shared records file for award history (rtype 0: Ballon d'Or etc.) — `PERS_RE` in split_fm_xml.py compares
      entity ids with uids, so these are never captured; capturing per country would duplicate list ops
- [ ] Club affiliates (Cafl) and legend↔icon list switches — sample needed
- [x] Foreign clubs in a country's file: uid collision in split_fm_xml.py (club 826 Monaco = person 826); fixed
      2026-12-05 (person uids select only person records, club uids only club records). Italy: −10 clubs, −15 persons.
- [x] Club names for checklist/club sheets from the FM21 save (fm21_club_history.py → <country>_save_club_names.json).
