# FM Retro Database 2001/02 — Project Context

## Objective
Split the FM 2021 patch file into separate XMLs by country (italy.xml, spain.xml, etc.)
and convert them to the FM 2024 format.

## Project structure
```
split_fm_xml.py          # Step 1: output/fm21/<country>.xml from the FM 2021 master
convert_to_fm24.py       # Step 2: FM 2021 → FM 2024 (output/fm24/<country>_fm24_final.xml)
build_checklist.py       # output/fm24/<country>_checklist.md (what to check/delete by hand after import)
fm21_save_reader.py      # person data (base + mod) from an FM21 save .fm → output/fm21/<country>_save_persons.json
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
- **NEVER guess IDs for competitions, nations, clubs, or any FM entity.** Ask the user to confirm in the FM 2021 editor.
- Before generating (or regenerating) a nation, the user must confirm: nation ID, divisions 1–3, main national cup
  (details and recommended extras in `reference/ids_confirmed.md`).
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
| `is_client_field` | kept on ADDR and legend/icon records; elsewhere replaced by `<boolean id="odvl" value="false"/>`, or just dropped when the record already has an `odvl` (Cext, Cnam… — a second odvl broke them) |
| Dates | +3 years on every `<date>` in person records (rtype=1), new value and olvl, not odvl, not 1900. olvl gets the shift only for patch-built rows (created persons, lists cleared earlier); base rows keep real dates |

### Entity IDs
- `db_unique_id = (hi << 32) | entity_id`. Base entities have hi == entity_id, i.e. `uid = id × (2^32+1)` (MULT);
  created entities get a random `hi`. Entity ID = `uid & 0xFFFFFFFF`.
- ADDR (creation) record, identical in FM21/FM24: outer `database_table_type=55`, outer `db_unique_id=4294967297`
  (constant), `property=1094992978` ('ADDR'), nested `new_value` with `database_table_type=1` (person),
  `<unsigned id="dcty">` (2 player, 1 non-player), `db_unique_id` of the person.

### Persons — hybrid strategy
0. **FM21-base persons alive in the FM21 save (record type 1/2)** → RE-CREATED under NEW ids (since 2026-11-30,
   `plan_rebuild` / `rebuild_records` in convert_to_fm24.py; Italy 1,227 persons, ids 2002042191–2002043417, map in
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
lists + club-page "Division" field, read through the user's Chrome; direct HTTP gets 403). convert_to_fm24.py sets
every club not touched by the mod back to its FM21 division (null = none) when it differs and either side is a
tracked division. Reserve/B teams are not in those lists. sortitoutsi club/competition ids = FM ids (checked).
Reserve teams are added by hand from the editors. Where FM24's division sizes differ from the mod's (FM21 rules), the
json's `adjustments` hold user decisions (rule: fill with the best-placed club of the division below in 2000/01; same
level → move by geography). The converter prints the expected size of every tracked division: check it against the
FM24 rules (editor) BEFORE an import test — a full import/merge/game cycle is expensive for the user.

### Deletes and history
`lsop`: 0 add row, 1 set column, 2 delete row (olvl must match the stored row EXACTLY), 3 clear list, 4 duplicate row.
- Always on: the mod's own deletes (converted row by row); Plhs clear for FM21-base persons whose history the mod
  builds from scratch (adds, no deletes — Totti-type); clear of Cfvp/Cdsp lists where the mod deletes entries.
- Never clear Plhs of persons with deletes (wipes real pre-2001 career — Montella) nor Clhs (wipes club history).
- **User decision: deletes of FM24-only content are done BY HAND in the editor.** `--auto-deletes` gates the
  generated ones: FM24-corrected chst variants, legend/icon ratio/name variants. Club/competition history rows
  2021–2023 (FM24-only) are always manual: their generator read Wikipedia tables and was removed 2026-11-28 (user
  goal: minimum external sources; the checklist lists the clubs from the MASTER's Clhs deletes). Focus is on what
  must be CREATED or ALTERED.
- **User decision: keep FM24-only legends/icons** (clearing would remove classic legends the mod kept, e.g. Maradona).

---

## Per-country workflow (Italy is the reference, fully tested)
1. User confirms the minimum IDs in the FM21 editor (`reference/ids_confirmed.md`).
2. `python split_fm_xml.py <country>` → `python convert_to_fm24.py <country>` → `python build_checklist.py <country>`.
3. User imports `<country>_fm24_final.xml` in FM24 (check the "Sucesso" column), checks 2–3 big squads, then works
   through `output/fm24/<country>_checklist.md` (essential: competitions active; cosmetic: manual deletes).
4. Editor samples only when something in the checklist fails.

## Generation status
| Country | FM 2021 | FM 2024 | Records | Notes |
|---|---|---|---|---|
| Italy | ✅ regenerated (ADDR) | ⏳ regenerated 2026-11-30 with 1,227 base persons re-created under new ids — full import test pending | 119,869 fm21 / ~224,000 fm24 | 605 mod-created + 1,227 re-created persons; checklist `output/fm24/italy_checklist.md` |
| Spain | ✅ generated | ⏳ pending | 91,597 | predates the current pipeline; regenerate |
| England | ✅ generated | ⏳ pending | 144,808 | predates the current pipeline; regenerate |
| Germany | ✅ generated | ⏳ pending | 38,862 | predates the current pipeline; regenerate |
| Scotland | ✅ generated | ⏳ pending | 34,592 | predates the current pipeline; League Two mapped since; regenerate |
| France | ✅ generated | ⏳ pending | 45,309 | predates the current pipeline; National 2 fully mapped since; regenerate |
| Other countries | ⏳ pending | ⏳ pending | — | — |

## Next steps
- [ ] **CURRENT WORK — re-create FM21-base persons with NEW ids (state 2026-11-30)**
      Source = the FM21 save (user decision 2026-11-29), `anexos-claude/The 2001 02 DB v5.fm` (mod v5 = MASTER).
      `fm21_save_reader.py` → `output/fm21/italy_save_persons.json`; `person_builder.py` → FM21-format records;
      format notes in `reference/findings_2026-11.md` ("FM21 save format", "FM21 save v5", PPAR/Phln, caps).
      New ids start at **2002042191** (confirmed free in the FM24 editor; shared by all countries, log the ranges in
      `reference/ids_confirmed.md`). The old FM24 versions of re-created persons are NOT deleted (user: the merge only
      adds what changed). Hair length (Phln) is never written (user decision). "Valor estimado" stays empty (never written).
      Test `output/fm24/italy_rebuilt_test_fm24_final.xml` (Totti 2002042191, Montella 2002042192) imported OK by the
      user: names, DOB, hair unknown. Regenerated since with caps (Totti 24/5/8/4) and empty positions as 0 — re-import pending.
      Rebuild the test: `python person_builder.py italy --new-id-base 2002042191 --uids 8590222060456155507,53828825133301`
      then `python convert_to_fm24.py italy_rebuilt_test` (zstandard needed only by fm21_save_reader.py).
      Next, in order:
      1. DONE (user test): caps OK, positions 0 (goalkeeper Pgoa fixed after the test).
      2. DONE in person_builder.py (2026-11-30): relations, languages, staff data — user test OK (Totti, Montella,
         Zaccheroni 2002042193). Since: PnrI nationality info (83 = declared for nation; user: TOP priority), game-
         generated trained-in rows kept (Totti Roma 1/5, Italy 1/3/6), staff NDht/NDsr/NDfi/NDda/NDgd/NDgh/NDgs.
         Re-import pending: Totti "Informação sobre nacionalidade" must show "Declarado para o país" + Itália, and
         what the trained-in rows show (hgty 3/5/6 labels). Open: Zaccheroni's FM21 editor staff attributes are
         needed to place NDca/NDdf/NDmn/NDtc (coaching attacking/defending/mental/tactical). Totti's favourite
         person Giannini comes from the patch (see the list-merge rule in findings, "User test 2026-11-30").
         Rebuild with `--uids 8590222060456155507,53828825133301,86809879006964`.
      3. DONE 2026-11-30: convert_to_fm24.py re-creates all 1,227 Italian base persons alive in the save (see
         "Persons — hybrid strategy" item 0). Full import test 2026-12-04: errors reported one per type and fixed
         (findings "Full Italy import test"): history 255/yror/alignment (Samuel), favourite persons absent in FM24.
         The FM24 editor renumbers created persons (editor id ≠ ours; use the name to find them).
         OPEN: FM24 editor sample needed for (a) a second-nation (PNRs) row added + nation set, (b) a history row
         "Data de chegada" set — then fix PNRs (mod-created persons too) and write join/leaving dates (no +3 shift).
         User question pending: what "Itália criada com 25/25 erros" means; editor crashed once while browsing.
      4. Optional save-diff test (user edits distinctive values in the FM21 editor, starts a game, saves; diff vs v5)
         for what is still not located: preferred number (Ppsq; comes from the patch where the mod sets it), staff job
         preferences (PP*), coaching attacking/defending/mental/tactical offsets (mostly game-generated anyway:
         user chose to keep generated staff attributes, 2026-11-30).
      Unknowns that can wait: contract flag bytes / u32 at +41 / date_18, history cash and byte +27, PPM bits 48–50,
      u32 before the caps block, large unmapped record regions. Type-5 stubs (Italy: 9 base persons) have no data.
- [ ] (superseded by the line above) one complete, documented extraction of FM21 person data. User decision
      2026-11-28: no patching person data together from partial sources (in-game RTF, Genie Scout CSVs, sortitoutsi)
      without full field-level detail; wait for a single complete source (the modder's tool or equivalent). Needed per
      person, keyed by FM21 Unique ID: Pfna/Psna/Pfln/Pcna, DOB, nationalities, CA/PA, all technical/mental/physical/GK
      attributes, hidden attributes, personality, feet, height/weight, position ratings, reputation, contract; staff:
      coaching/knowledge attributes. If the source assigns new IDs, it must give the old→new ID mapping.
      Partial sources checked (were in anexos-claude/; removed by the user 2026-11-28 — the converter now fills no
      names/nationalities from exports, so the "-" names below are gone too):
      - `fm21_jogadores.rtf` (in-game export) is BROKEN: 8,486 of 8,497 rows have Nome "- -", Clube "-", no
        position (only the first 11 rows complete); IDU/nation/DOB are fine. **Known bug:** `load_export()` accepts
        "- -" as a name → current Italy XML has 1,910 name records "-" (955 persons). Not fixed yet (waits for the
        complete source); fix = reject names without letters + warn on exports with many placeholders.
      - `players_list.csv` (Genie Scout, cp1252, `;`): 15,631 players, name ("Surname, First" or common name),
        nation (pt names, 1:1 with RTF codes), DOB (matches RTF 100%), club, contract, wage. No attributes.
      - `staff_list.csv` (Genie Scout): 44,750 staff, IDs with thousand dots, name/nation/job/age/club. No DOB, no
        attributes. Both CSVs give names for 6,514 club ids (231 of 334 Italian roster clubs).
      - Italy: 474 base persons without any name source today; 287 of them are persons the mod deletes (DELE).
- [ ] **Spain** next (IDs confirmed), then England, Germany, Scotland, France
- [ ] Generate FM21 XMLs for remaining countries (minimum ID standard first)
- [ ] Shared records file for award history (rtype 0: Ballon d'Or etc.) — `PERS_RE` in split_fm_xml.py compares
      entity ids with uids, so these are never captured; capturing per country would duplicate list ops
- [ ] Club affiliates (Cafl) and legend↔icon list switches — sample needed
- [ ] Cups (Coppa Italia, Supercoppa…) competition history — finals, not tables (only if automated deletes return)
- [ ] Foreign clubs that land in a country's file (e.g. Italy file has French/Greek/Spanish clubs) — review
- [ ] Checklist: 51 Italian clubs still shown by id (not renamed by the mod) — names could come from an FM21 club export
- [ ] Confirm "Serie C/A (v1) 23127172" (probably 43127172) in the editor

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
