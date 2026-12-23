# FM Retro Databases → FM24 — Project Context

## Objective
Turn retro FM databases into FM 2024 change files, one XML per country:
- **2003/04 (current work, since 2026-12-06):** FM23 port + FM19 original + FM13 / FM07-08 overlays → `retro2003/`
  (Italy, Spain, Brazil built). Steps of a country: `docs/new_country.md`. Profile `FM_DB=2003` (default).
- **2001/02 (paused):** FM21 patch split by country and converted → `retro2001/`. Profile `FM_DB=2001`.
  The sections below from "Source file" on describe this pipeline.

## Project structure
- Code (run from the repo root as modules, `python -m <package>.<script>`, with `PYTHONIOENCODING=utf-8`):
  `fmretro/` shared library (db_profile, split_fm_xml, save readers, person_builder), `retro2003/`, `retro2001/`, `tools/`.
  Usage in each script's docstring. Outputs in `output/<2001|2003>/{src,fm24}`, code paths only through `db_profile`.
- `docs/status.md` — CURRENT state and open items: read it when resuming work or before a new step; keep it short
  and current. Dated findings / user decisions go to the end of `docs/log/retro2003.md` (or `docs/log/retro2001.md`).
- `docs/new_country.md` — order of the scripts, reference data and checks of a 2003/04 country
- `docs/rules/merge_rules.md` — overlay sources (FM13/FM17/FM19/FM24): which fields REPLACE, which ADD, conflicts, order
- `docs/rules/ids_confirmed.md` — all IDs confirmed in the FM21 editor + minimum ID standard — READ before generating a country
- `docs/formats/` — editor XML, FM21 / FM17 save formats (FM13/FM19/FM23/FM24 formats: their readers' docstrings)
- `docs/log/retro2001_findings.md` — evidence behind the 2001/02 conversion rules, import tests, dead ends
- `docs/checklists/ingame_checklist_2003.md` — in-game minimum check after an import
- `reference/<2001|2003>/` — data the code reads: `rosters/<country>.json` (club lists per division), nation tables;
  2001: comp names; 2003: competition history exports, manual edits, captains
- `anexos-claude/` — sources, saves, editor samples (gitignored)

## Source file of 2001/02 (read-only)
- **Path**: `anexos-claude\The 2001 02 DB MASTER.xml` — 483 MB, 13,102,216 lines, 1,141,867 records.
- FM 2021 **differential patch**: only changes on top of the standard database. **NEVER modify this file.**
- Structure: line 1 `<record>`, lines 2–15 metadata, line 16 `<list id="db_changes">`, records in `\t\t<record>`,
  closing `</list>` / `</record>` on the last two lines.

## Critical rules
- **NEVER guess IDs for competitions, nations, clubs, or any FM entity.** IDs come from the data (MASTER, saves) or
  the editor — never from memory or a pattern alone.
- Before generating (or regenerating) a nation: `python -m retro2001.check_country_ids <country>` (since 2026-12-05, user).
  It checks the configured ids (`COMP_NATION` / `NNAT_NATION`) against the MASTER and the FM21 save's competition
  table and lists the competitions the country's clubs use. The user confirms in the editor **only what it flags**
  (MISSING, NOT IN SAVE, UNUSED, NATION ID) — details in `docs/rules/ids_confirmed.md`. The next free person id
  in the FM24 editor (`NEW_ID_BASE`) is still read by the user (the editor renumbers created persons).
- Competition IDs and nation IDs share the same integer namespace (e.g. 34 = Serie C1/A and Morocco). Competitions are
  captured via `rtype=25`, nations via `rtype=9` — never add a shared ID to both sets.

---

## Step 1 — split_fm_xml.py (FM 2021)
`python -m fmretro.split_fm_xml <country>` → `output/2001/src/<country>.xml`. Two streaming passes (never loads everything into RAM).

**Pass 1** builds lookup dicts: person uid → club Ttea (Pcti 1348695145), person uid → nationality (Pnti 1349416041),
club Ttea → nation (Plhs 1349281907), club uid → nation (Cdvi 1130657385), club uid → competition history (Clhs 1131178099).

**CRITICAL — null-Pcti pattern**: some Pcti records have `<null id="new_value"/>` (contract deleted) and only ONE Ttea
in the blob (the `odvl` one). `NEWVAL_TTEA_RE` and `ODVL_TTEA_RE` parse them separately so the odvl Ttea is not taken
as the new club. Never use `TTEA_RE.findall(blob)` length to distinguish these cases.

**Pass 2** copies records whose `db_unique_id` belongs to a TARGET entity: persons with current/previous contract at a
TARGET club; clubs in a TARGET division or in the FM21 league rosters (`reference/2001/rosters/`, catches clubs the mod only
makes extinct — Cext); NO synthetic records (the old synthetic Cdvi from the last Clhs row invented divisions); nationality fallback;
competition entity records (`rtype=25`); nation financial records NTRv/NWGv (`rtype=9`); the ADDR (rtype=55) record
of every target person/club.

**Person ownership (user, 2026-12-05):** every person the mod changes belongs to exactly ONE file — a
country with its own file (configured competition, not in REGIONS: italy, spain, england, germany, scotland,
france, portugal, netherlands, turkey, denmark, greece, brazil, argentina) or `rest_of_world` (all other
nations, regions merged; persons only, no clubs/competitions). Owner = nation of the 2001/02 club
(configured competitions first, else the FM21 save's club table: `python -m retro2001.save_club_nations` →
`output/2001/src/save_club_nations.json`, 435/438 right on the Italy/Spain rosters); no club → nationality
(patch, else the save); deleted persons without a new club → their FM21-base club (the delete removes that
old person), only clubs of the configured competitions (user: fewer changes; with the save's club table Italy
had 3,023 deletes instead of 293, mostly amateur/youth clubs). The old "departure" rule is gone (it created re-created persons twice: Ribéry in Italy, 9 persons
in Italy and Spain). The split prints the persons left without owner (784 on 2026-12-05).

---

## Step 2 — convert_to_fm24.py (FM 2024)
`python -m retro2001.convert_to_fm24 <country>` → `output/2001/fm24/<country>_fm24_final.xml`. Flag `--auto-deletes` (default OFF).

### Format rules (verified against editor samples — evidence in `docs/log/retro2001_findings.md`)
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
   `output/2001/fm24/<country>_new_ids.csv`). Data = person_builder.py from `output/2001/src/<country>_save_persons.json`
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
   did not change: attributes, personality — waiting for an export tool). Evidence in `docs/log/retro2001_findings.md`. dcty 2 if they have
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
`reference/2001/rosters/<country>.json` holds each club's division in FM21 and FM24 (sortitoutsi.net "Teams in FM2x"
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
- **Club league history (Clhs), since 2026-12-05: automatic from two saves.** `python -m fmretro.fm21_club_history
  "<FM21 save>" <country> "<FM24 save>"` (FM24 save = new game on the FM24 database with the country's league
  loaded; Italy: `anexos-claude/<FM24 save>.fm`) → json with each club's FM21 rows and its FM24-only
  rows. convert_to_fm24.py then deletes exactly the FM24 rows the FM21 history lacks (olvl = FM24 row): the
  mod's deletes that match are kept as they are, the others dropped, the rest added (2021–2023 etc.). Older
  FM24-only seasons (1945/46) are kept. User chose this over clear + re-add (tested OK, ~30,000 changes vs ~1,000:
  fewer changes = faster editor). Clubs absent from the FM24 save (foreign clubs) keep the mod's deletes.
- **User decision: keep FM24-only legends/icons** (clearing would remove classic legends the mod kept, e.g. Maradona).

---

## Per-country workflow (Italy is the reference, fully tested)
0. Once (or after a new country's save run): `python -m retro2001.save_club_nations` (club → nation from the FM21 save).
1. `python -m retro2001.check_country_ids <country>`; the user confirms only the flagged ids, and gives the next free person id
   in the FM24 editor (`NEW_ID_BASE`).
2. `python -m fmretro.split_fm_xml <country>` → `fm21_save_reader.py <save> <country> --uids-file output/2001/src/unassigned_persons.txt`
   → split again (save-nationality fallback) → `fm21_save_reader.py <save> <country>` → `fm21_club_history.py` → `python -m retro2001.convert_to_fm24 <country>` → `python -m retro2001.build_checklist <country>`.
3. User imports `<country>_fm24_final.xml` in FM24 and checks the failed changes through the Persons / Clubs tabs
   filtered by errors (standard step for every country, user 2026-12-12), checks 2–3 big squads, then works
   through `output/2001/fm24/<country>_checklist.md` (essential: competitions active; cosmetic: manual deletes).
4. Editor samples only when something in the checklist fails.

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
