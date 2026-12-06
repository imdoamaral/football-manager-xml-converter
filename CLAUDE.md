# FM Retro Database 2001/02 — Project Context

## Objective
Split the FM 2021 patch file into separate XMLs by country (italy.xml, spain.xml, etc.)
and convert them to the FM 2024 format.

## Project structure
```
check_country_ids.py     # Step 0: automated check of a country's competition / nation ids (flags only)
split_fm_xml.py          # Step 1: output/fm21/<country>.xml from the FM 2021 master
convert_to_fm24.py       # Step 2: FM 2021 → FM 2024 (output/fm24/<country>_fm24_final.xml)
build_checklist.py       # output/fm24/<country>_checklist.md (what to check/delete by hand after import)
build_club_sheets.py     # output/fm24/<country>_club_sheets.md (per-club sheet: mod changes + expected squad, editor vs editor)
fm21_save_reader.py      # person data (base + mod) from an FM21 save .fm → output/fm21/<country>_save_persons.json
fm21_club_history.py     # club league + competition history from the FM21/FM24 saves → output/fm21/<country>_save_{club,comp}_history.json
fm17_save_reader.py      # FM17 save → output/fm21/<country>_fm17.json (personality, relations, plans, achievements...)
fm17_report.py           # output/fm24/<country>[_<club>]_fm17_changes.md: what the FM17 overlay changes, per person
wonderkids_candidates.py # FM17 players (PA >= 140) absent from the FM21 retro save → output/fm24/wonderkids_candidates.md
person_builder.py        # re-creates FM21-base persons under NEW ids from that JSON (FM21 patch format; test mode)
output/fm21/, output/fm24/
reference/
  ids_confirmed.md       # all IDs confirmed in the FM21 editor + minimum ID standard — READ before generating a country
  findings_2026-11.md    # evidence behind the conversion rules, import test results, dead ends
  rosters/               # <country>.json: FM21/FM24 club lists per division (sortitoutsi), used by convert_to_fm24.py
  staff_investigation.md # OBSOLETE conclusion (staff was missing ADDR records, not a mod limitation)
anexos-claude/           # editor samples + FM21 exports (gitignored)
```

## Source file (read-only)
- **Path**: `football-manager-xml-converter\The 2001 02 DB MASTER.xml` — 483 MB, 13,102,216 lines, 1,141,867 records.
- FM 2021 **differential patch**: only changes on top of the standard database. **NEVER modify this file.**
- Structure: line 1 `<record>`, lines 2–15 metadata, line 16 `<list id="db_changes">`, records in `\t\t<record>`,
  closing `</list>` / `</record>` on the last two lines.

## Critical rules
- **NEVER guess IDs for competitions, nations, clubs, or any FM entity.** IDs come from the data (MASTER, saves) or
  the editor — never from memory or a pattern alone.
- Before generating (or regenerating) a nation: `python check_country_ids.py <country>` (since 2026-12-05, user).
  It checks the configured ids (`COMP_NATION` / `NNAT_NATION`) against the MASTER and the FM21 save's competition
  table and lists the competitions the country's clubs use. The user confirms in the editor **only what it flags**
  (MISSING, NOT IN SAVE, UNUSED, NATION ID) — details in `reference/ids_confirmed.md`. The next free person id
  in the FM24 editor (`NEW_ID_BASE`) is still read by the user (the editor renumbers created persons).
- Competition IDs and nation IDs share the same integer namespace (e.g. 34 = Serie C1/A and Morocco). Competitions are
  captured via `rtype=25`, nations via `rtype=9` — never add a shared ID to both sets.

---

## Step 1 — split_fm_xml.py (FM 2021)
`python split_fm_xml.py <country>` → `output/fm21/<country>.xml`. Two streaming passes (never loads everything into RAM).

**Pass 1** builds lookup dicts: person uid → club Ttea (Pcti 1348695145), person uid → nationality (Pnti 1349416041),
club Ttea → nation (Plhs 1349281907), club uid → nation (Cdvi 1130657385), club uid → competition history (Clhs 1131178099).

**CRITICAL — null-Pcti pattern**: some Pcti records have `<null id="new_value"/>` (contract deleted) and only ONE Ttea
in the blob (the `odvl` one). `NEWVAL_TTEA_RE` and `ODVL_TTEA_RE` parse them separately so the odvl Ttea is not taken
as the new club. Never use `TTEA_RE.findall(blob)` length to distinguish these cases.

**Pass 2** copies records whose `db_unique_id` belongs to a TARGET entity: persons with current/previous contract at a
TARGET club; clubs in a TARGET division or in the FM21 league rosters (`reference/rosters/`, catches clubs the mod only
makes extinct — Cext); NO synthetic records (the old synthetic Cdvi from the last Clhs row invented divisions); nationality fallback;
competition entity records (`rtype=25`); nation financial records NTRv/NWGv (`rtype=9`); the ADDR (rtype=55) record
of every target person/club.

**Person ownership (user, 2026-12-05):** every person the mod changes belongs to exactly ONE file — a
country with its own file (configured competition, not in REGIONS: italy, spain, england, germany, scotland,
france, portugal, netherlands, turkey, denmark, greece, brazil, argentina) or `rest_of_world` (all other
nations, regions merged; persons only, no clubs/competitions). Owner = nation of the 2001/02 club
(configured competitions first, else the FM21 save's club table: `python save_club_nations.py` →
`output/fm21/save_club_nations.json`, 435/438 right on the Italy/Spain rosters); no club → nationality
(patch, else the save); deleted persons without a new club → their FM21-base club (the delete removes that
old person), only clubs of the configured competitions (user: fewer changes; with the save's club table Italy
had 3,023 deletes instead of 293, mostly amateur/youth clubs). The old "departure" rule is gone (it created re-created persons twice: Ribéry in Italy, 9 persons
in Italy and Spain). The split prints the persons left without owner (784 on 2026-12-05).

---

## Step 2 — convert_to_fm24.py (FM 2024)
`python convert_to_fm24.py <country>` → `output/fm24/<country>_fm24_final.xml`. Flag `--auto-deletes` (default OFF).

### Format rules (verified against editor samples — evidence in `reference/findings_2026-11.md`)
| What | Rule |
|---|---|
| Header / footer | Copied from editor-saved FM24 files (old header caused the "base de dados antiga" warning) |
| `version` per record | 2959/2961 → 3569 |
| Entity references | `<integer id="Ttea" value="N"/>` → `<large … value="N×MULT"/>` + `<integer id="DBID" value="N"/>` in new_value; inside `olvl`/`odvl` only the `<large>`, no DBID. FM21 `<large>` refs (created entities) keep uid, DBID = low 32 bits. Verified: Ttea, Nnat, competition, city; unverified: Cclu, Pers, lang, stad |
| Dropped properties | `DROP_PROPS` in convert_to_fm24.py: Phln (hair length; FM21/FM24 numbering differs, user chose "unknown" for all) |
| Plhs `olvl` | add `<boolean id="trib" value="false"/>` after `onln`; history years copied unchanged |
| Clhs `year` | `<integer>` in FM24 (`<unsigned>` in FM21) |
| `is_client_field` | kept on ADDR, person delete (DELE) and legend/icon records; elsewhere replaced by `<boolean id="odvl" value="false"/>`, or just dropped when the record already has an `odvl` (Cext, Cnam… — a second odvl broke them) |
| Dates | +3 years on every `<date>` in person records (rtype=1), new value and olvl, not odvl, not 1900. olvl gets the shift only for patch-built rows (created persons, lists cleared earlier); base rows keep real dates |

### Entity IDs
- `db_unique_id = (hi << 32) | entity_id`. Base entities have hi == entity_id, i.e. `uid = id × (2^32+1)` (MULT);
  created entities get a random `hi`. Entity ID = `uid & 0xFFFFFFFF`.
- ADDR (creation) record, identical in FM21/FM24: outer `database_table_type=55`, outer `db_unique_id=4294967297`
  (constant), `property=1094992978` ('ADDR'), nested `new_value` with `database_table_type=1` (person),
  `<unsigned id="dcty">` (2 player, 1 non-player), `db_unique_id` of the person.

### Persons — hybrid strategy
0. **FM21-base persons alive in the FM21 save (record type 1/2)** → RE-CREATED under NEW ids (since 2026-11-30,
   `plan_rebuild` / `rebuild_records` in convert_to_fm24.py; Italy 1,276 persons, ids 2002042191–2002043466, map in
   `output/fm24/<country>_new_ids.csv`). Data = person_builder.py from `output/fm21/<country>_save_persons.json`
   (run `fm21_save_reader.py` first) + the mod's scalar records the builder does not write (PPAR, Ppsq…) + mod list
   rows missing from the save (Giannini) + other lists' adds/sets (PNRs). Every Pers reference to them → new uid,
   except in deletes / odvl (FM24 content = old person). `NEW_ID_BASE[country]` must be a range confirmed free in
   the FM24 editor, not overlapping other countries. A DELE record does NOT mean deleted (Totti has one); the save
   type decides (16 = deleted). Items 2–3 below now apply only to the few base persons not in the save.
1. **Mod-created persons** (ADDR in MASTER, 4,292, full data) → re-created with their FM21 uid.
2. **FM21-base persons with non-DELE records** → "promoted": an ADDR is emitted before their first record (creates
   them if absent — Assunção). **KNOWN PROBLEM:** for persons that already exist in FM24 the editor merge (Empty
   Database + country .fmf, the modders' standard) rejects identity fields — names, birth date, nationality — whatever
   the odvl, so the mod's age shift is lost. Fix planned: re-create them with NEW IDs (needs FM21-base data the mod
   did not change: attributes, personality — waiting for an export tool). Evidence in `reference/findings_2026-11.md`. dcty 2 if they have
   Plhs/PCAB/PPAB/PD* records, else 1. Persons with no name (neither in MASTER nor in the FM21 export) are skipped.
   Missing names / Pnti are filled from `anexos-claude/fm21_*.rtf` (as Pfna+Psna, Pcna only for single names, and Pnti
   with odvl — the format of the mod's created persons; Pcna alone left persons nameless in FM24) (FM21 in-game export with UID column; global except
   the club the user manages there — Roma exported separately).
3. **FM21-base persons in 2,000,040,000–2,000,070,000** (e.g. Totti): absent in FM24 under that id →
   `player_id_fm24 = player_id_retro - 60238`, exceptions in `ID_OVERRIDE` (convert_to_fm24.py; `None` = keep retro id).
   Mod-created persons are not remapped. Formula may produce a duplicate (retro player + FM24 retired version) — resolve
   in the editor. **New country:** list base uids (`uid mod MULT == 0`, id in range), check each formula result in
   the FM24 editor, add exceptions to `ID_OVERRIDE`.

### League rosters (division reconciliation)
The mod writes Cdvi only for clubs whose division differs from the FM21 base (2020/21). Untouched clubs stay where
the FM24 base (2023/24) puts them → wrong league sizes ("Requer 20 equipas para a Serie B, foram encontradas 21").
`reference/rosters/<country>.json` holds each club's division in FM21 and FM24 (sortitoutsi.net "Teams in FM2x"
lists + club-page "Division" field, read through the user's Chrome; direct HTTP gets 403).
**Internal source first (user, 2026-12-05):** each save holds the club list of the top competitions in
`rgman/comp_<id>.dat` (tag `ytCC`: `01 0a`, u32 n, then n × [u32 club id][01 11 00]). FM21 save = the mod's 2001/02
list (Primera/Segunda, Serie A/B…, top 2 levels only); FM24 save "Ligas Jogáveis" (all FM21-playable nations,
deepest level) = 36 lists, Spain down to Segunda Federación (checked equal to sortitoutsi). Below that, and the
FM21 third level, still sortitoutsi (lists + club-page Division). One FM24 save for every country: Italy's history
from it equals the Roma save's. convert_to_fm24.py sets
every club not touched by the mod back to its FM21 division (null = none) when it differs and either side is a
tracked division. Reserve/B teams are not in those lists. sortitoutsi club/competition ids = FM ids (checked).
Reserve teams are added by hand from the editors; FM24 ignores Cdvi changes of B teams (Juve U23 / Atalanta U23
stay where FM24 puts them — user accepted for Italy). Where FM24's division sizes differ from the mod's (FM21 rules), the
json's `adjustments` hold user decisions (rule: fill with the best-placed club of the division below in 2000/01; same
level → move by geography). Json keys added 2026-12-05: `fixed` (B teams: no Cdvi, counted where FM24 has them);
an adjustment of a club the mod moves is written after the mod's Cdvi, also when it only undoes the move.
**Spain (user, 2026-12-05): FM24's structure is kept below the Segunda** (Primera Federación 2×20, Segunda
Federación 5×18; no league activated/deactivated — last resort only). The mod never rebuilt Spain's Segunda B
(FM21 base 2020/21 groups, no rules changed), so its groups 69–72/B5 get no club; the 13 Segunda↔lower swaps are
absorbed by Primera/Segunda Federación (geography, surplus down by 2000/01 level, details in the json). The converter prints the expected size of every tracked division: check it against the
FM24 rules (editor) BEFORE an import test — a full import/merge/game cycle is expensive for the user.

### Deletes and history
`lsop`: 0 add row, 1 set column, 2 delete row (olvl must match the stored row EXACTLY), 3 clear list, 4 duplicate row.
- Always on: the mod's own deletes (converted row by row); Plhs clear for FM21-base persons whose history the mod
  builds from scratch (adds, no deletes — Totti-type). Club Cfvp/Cdsp: the mod's row deletes as they are (no clear,
  user 2026-12-04: a clear wiped the FM21 rows the mod keeps; FM24-only rows by hand).
- Never clear Plhs of persons with deletes (wipes real pre-2001 career — Montella) nor Clhs (wipes club history).
- **User decision: deletes of FM24-only content are done BY HAND in the editor.** `--auto-deletes` gates the
  generated ones: legend/icon ratio/name variants (and the old chst variants, now only for competitions absent
  from the FM24 save). Focus is on what must be CREATED or ALTERED.
- **Competition history (chst), since 2026-12-05: also from the saves** (same command, →
  `<country>_save_comp_history.json`). The mod's chst deletes of those competitions are replaced by deletes of
  the FM24 rows read from the save (FM24 stores them with season start = year-1, chtf 4…). The latest season
  (2023) is not in the save: rebuilt from the FM24 league history when the top three clubs are identified
  (Serie A), else manual. Cup final venues decoded (stadium table). Checklist 2.2 lists the rest.
- **Club league history (Clhs), since 2026-12-05: automatic from two saves.** `python fm21_club_history.py
  "<FM21 save>" <country> "<FM24 save>"` (FM24 save = new game on the FM24 database with the country's league
  loaded; Italy: `anexos-claude/<FM24 save>.fm`) → json with each club's FM21 rows and its FM24-only
  rows. convert_to_fm24.py then deletes exactly the FM24 rows the FM21 history lacks (olvl = FM24 row): the
  mod's deletes that match are kept as they are, the others dropped, the rest added (2021–2023 etc.). Older
  FM24-only seasons (1945/46) are kept. User chose this over clear + re-add (tested OK, ~30,000 changes vs ~1,000:
  fewer changes = faster editor). Clubs absent from the FM24 save (foreign clubs) keep the mod's deletes.
- **User decision: keep FM24-only legends/icons** (clearing would remove classic legends the mod kept, e.g. Maradona).

---

## Per-country workflow (Italy is the reference, fully tested)
0. Once (or after a new country's save run): `python save_club_nations.py` (club → nation from the FM21 save).
1. `python check_country_ids.py <country>`; the user confirms only the flagged ids, and gives the next free person id
   in the FM24 editor (`NEW_ID_BASE`).
2. `python split_fm_xml.py <country>` → `fm21_save_reader.py <save> <country> --uids-file output/fm21/unassigned_persons.txt`
   → split again (save-nationality fallback) → `fm21_save_reader.py <save> <country>` → `fm21_club_history.py` → `python convert_to_fm24.py <country>` → `python build_checklist.py <country>`.
3. User imports `<country>_fm24_final.xml` in FM24 (check the "Sucesso" column), checks 2–3 big squads, then works
   through `output/fm24/<country>_checklist.md` (essential: competitions active; cosmetic: manual deletes).
4. Editor samples only when something in the checklist fails.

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

## Relevant database_table_types
| Type | Meaning |
|---|---|
| 0 | Award history |
| 1 | Persons (players, managers, staff) |
| 3 | Clubs and competitions |
| 9 | Financial (nation NTRv/NWGv) |
| 21 | Boolean flags |
| 25 | Competition entity / history records |
| 55 | Entity creation container (ADDR) |

## Known limitations
- `.fmf` manipulation ruled out (proprietary binary); `.fm` save-file path unexplored.
- Competition "record" fields (best scorer…) may show current-era players — mod-level, clear by hand.
- Rows whose FM24 content differs from FM21 survive the mod's deletes (e.g. Montella 2006/2007) — delete by hand.
