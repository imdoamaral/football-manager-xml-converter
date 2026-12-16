# Findings — FM21 → FM24 conversion (2026-11)

Detailed record of what was verified with editor samples and import tests (Italy as reference).
The rules that came out of it are summarised in CLAUDE.md; this file holds the evidence and the dead ends.
Editor samples live in `anexos-claude/` (outside git).

## MASTER.xml contents
- 4,297 ADDR records: 4,292 persons (3,993 players dcty=2, 297 non-players dcty=1, 2 dcty=3), 3 clubs/comps (rtype 3),
  2 rtype 21. Created person entity IDs 2000066267–2000071939, all with random `hi`.
- Created persons carry **full data** (Pfna/Psna ~100%, Pcti 99%, Pdob 98%, attributes PCAB/PPAB/PD** 50–88%).
- Diff-only persons (exist in FM21 base, no ADDR): 35,999 (741 with entity ≥ 2e9, e.g. Totti, Batistuta, Aldair).
- 400,771 persons are only `DELE` (deleted modern persons; `<boolean new_value=true>` + is_client_field).
- The mod changes NO structure of Italian competitions (only history + Serie A records). 2001/02 runs on FM21's modern
  structure (Serie A 20, Serie C groups A/B/C).

## Why players and staff were missing (old pipeline)
split_fm_xml.py never copied ADDR records (outer uid 4294967297 is not a target), so property records of
mod-created persons arrived with no creation record and the editor dropped them. That explained the 18 missing Roma
players (Balbo, Candela, Cassano, Zebina…) and the "missing coaching staff" (Capello, Sensi, Galbiati, Negrisolo).
Fixed: split copies ADDR; Capello appears at Roma in FM24. (`docs/log/retro2001_staff_investigation_obsolete.md` documents the earlier,
wrong "mod limitation" conclusion.)

## Date shift (+19 / +3 years)
The mod shifts person dates +19 years so FM21's 2020 start represents 2001 (DOB of 5,873 base persons changed by
exactly +19; Assunção 1976→1995; Candela DOB 1992, real 1973; contract end 2024 = real 2005). Plhs years are real
seasons (not shifted). FM24 starts in 2023 → convert adds +3 years to every `<date>` in person records.
Candela after the shift: DOB 1995, contract end 2027, joined 2018.

## Player history (Plhs) deletes
- FM24 Plhs base rows differ from FM21 (De Rossi Boca 2018: FM21 leaving 31/12/2019, FM24 1900; FM24 has a 1998
  youth row FM21 lacks) and store REAL dates (no +19 shift) → FM21 row deletes can't be relied on.
- Partial-olvl delete (year only) → Sucesso: Não. olvl must match the full row.
- Clearing (`lsop=3`) persons whose Plhs the mod builds from scratch works (Totti ✅; 22 such persons in Italy).
- Clearing persons that also have deletes was tried and reverted: it wiped the real pre-2001 career kept from the
  base (Montella, eid 12533, lost 1990–2000). After the revert Montella's FM24 rows 2006 (Ttea 654) and 2007
  (Ttea 1167) survive — expected residue.
- Totti (FM21 2000066931 → FM24 2000006693): FM21 entity had no history, MASTER only adds rows 1993–2000; FM24 entity
  has his full career → that is why the clear is needed.

## Club history (Clhs 1131178099, year = season END year)
- MASTER deletes the FM21 base rows 2002–2020; FM24 also has 2021–2023. Clhs `year` is `<integer>` in FM24
  (`<unsigned>` in FM21) — fixed; Roma 2002/2020 deletes byte-identical to the editor's.
- Clubs cannot be cleared (would wipe real pre-2001 history).
- `teste_roma_2021_2023_fm24.xml`: all 3 deletes Sucesso = Sim → FM24 club rows = real final league tables.
- build_club_history.py identifies clubs by their 2020 row (comp + position + points) in the real 2019/20 Wikipedia
  table and follows the canonical Wikipedia article through 2020/21–2022/23 (Sports-table templates).
  Italy: 42 of 55 clubs, 120 rows; skipped: 10 foreign clubs, 2 without 2020 row, 1 Serie C 2019/20 club (season
  cut short, points differ).
- Points: FM24 stores points AFTER `adjust_points` (Juventus 2022/23: 62 after −10 ✅).
- `maximum_number_teams`: Catania 2020/21 has 19 (Trapani excluded mid-season not counted), but Catania 2021/22, also
  excluded mid-season, IS counted → builder emits both counts when a group has a status-D team.
- Catania 2023 = Serie D Girone I (1400408). Other Serie D groups not learned (vote polluted by foreign clubs).

## Club relations (Cfvp favourite persons, Cdsp disliked, Cafl affiliates)
The mod deletes FM21 entries row by row (olvl = leve, Pers, perm, rrea, rnsp); FM24 entries differ or are new
(Juventus favourite Ronaldo, eid 735216, leve 75, is FM24-only). → Cfvp/Cdsp lists where the mod deletes entries are
cleared (lsop=3, 35 lists in Italy). Affiliates (Cafl) not changed yet — sample needed.
**Reverted 2026-12-04** (user, Bologna): the clear also wiped the FM21 rows the mod keeps and made the mod's
edit fail ("Entrada editada → Não"); the mod never clears these lists (Italy: 140 deletes, 1 edit, 0 adds).
Now converted row by row: deletes/edits succeed where FM24 has the FM21 row; FM24-only rows by hand. Option of
reading club lists from the save and rewriting them rejected by the user (unnecessary).

## Legends (Clgl) / icons (CIcl)
- Same row format in FM21/FM24 (stage_name, ratio, rrea, cnst, stid = person uid). Records keep `is_client_field`.
- Ratios differ between versions (Pirlo Reggina legend 75 in MASTER vs Juventus icon 90 in FM24; Mertens Napoli icon
  85 vs 90). → each mod delete is emitted with all 11 ratios (50–100 step 5); one matches, the rest fail.
- Names can differ (Hamsik → "Marek Hamšík") → `LEGEND_NAME_FM24`.
- List switches (legend ↔ icon) not handled. FM24-only icons (Zielinski) kept by user decision.

## Competition history (chst, rtype 25, e.g. Serie A uid 32×MULT)
- Mod deletes 2002–2020 rows (pla1/pla2/pla3 = top 3, chsy/chey, chtf, flags); FM24 also has 2021–2023.
- build_club_history.py writes `competitions` (top 3 per season); convert uses the mod's 2020 chst row as template.
  Italy: 11 rows (only Serie C/B 2022/23 skipped — Virtus Entella in top 3, not in FM21).
- FM24 fixed FM21 chst quirks: Serie A 2016 (FM21 chsy 2016 / chtf 0 / acro false), 2012 (yror 1), 2005 (pla1 empty
  → FM24 Juventus 1139) → FM24-corrected variant (chsy=year-1, chtf=4, acro=true, yror=0) + `CHST_FIXES`.
- Serie B: FM24 stores the promotion play-off winner `plwn` (Spezia 2020, Cagliari 2023; FM21 null). Wikipedia status
  "O"+"P" = play-off winner ("O" alone = relegation play-out) → `PLAYOFF_WINNER`.
- Cups (Coppa Italia, Supercoppa) not handled (finals, not tables).
- Competition "record" fields (best scorer, etc.) may show current-era players (e.g. Higuaín in Serie A goals record):
  the mod doesn't clear these references. Mod-level issue; clear manually in the editor if needed.

## Promotion of FM21-base persons (ADDR on diff-only persons)
- Assunção (`teste_assuncao_fm24.xml`, base eid 3301247, absent from FM24): created, but wrong nationality (default),
  no surname, no history (pre-2001 rows came from the FM21 base, not in MASTER).
- De Rossi (`teste_derossi_addr_fm24.xml`): ADDR on a person that EXISTS in FM24 is harmless (one De Rossi, data intact).
- Import test of promotion: Assunção, Emanuele Mancini (830648), Aldair appear at Roma. Promoted persons with no
  name in MASTER appeared as nameless English players → nameless persons are skipped unless the FM21 export names them.
- Cerci (7984079), Panucci (11947), Tommasi (12237) have diff records in MASTER but none with a name; filled from the
  Roma export.
- Italy: 2,091 persons with a 2001/02 contract — 596 ADDR-created, 1,495 FM21-base diff-only (only 43 with a name in
  MASTER). Final: 1,056 promoted, 474 skipped, 1,011 names / 1,015 nationalities filled.
- Caveat: a missing player whose MASTER records hold no history/ability is created as non-player (dcty 1).

## FM21 in-game export (`anexos-claude/fm21_*.rtf`)
- Player search with custom view (Unique ID column) + Ctrl+P → pipe tables. Columns: IDU (= entity id), Nome (single
  field; sometimes "Name - Italiano"), Nac / 2ª Nac (3-letter codes), Clube, Idade, Data Nasc. (players only).
- Full export: 8,497 players + 7,105 staff. The user's own club in the game (Roma) is excluded from searches →
  exported separately (`fm21_jogadores_roma.rtf`, `fm21_staff_roma.rtf`).
- 293 of Italy's promoted persons go to free agents (1171), mostly modern non-players — not in the export.
- Nome → Pcna (no first/last split); Nac → Nnat via `CONFIRMED_NATION_CODES` + majority vote.

## Other open findings
- `Pers` references hold entity IDs, but split_fm_xml.py's `PERS_RE` compares them with uids → award/history records
  linked to target persons are never captured. Not fixed on purpose: award lists (rtype 0, e.g. uid
  439830421016582) contain persons of every country; capturing them per country would duplicate list ops when several
  country files are loaded. Needs a dedicated "shared records" file.
- Rare reference fields not converted (unverified): stgn, dref, contents, regi (rtype 9 nation records).
- Competitions where the patch places clubs (Cdvi) must be active in FM24 — Italy: 32, 33, 43127172/3/4, Serie D
  groups 14004xx, old-format 34 and 38, plus unknown ids 43064519/30/32/34/41/42, 43104667, 2000029415.

## Ruled out
- **`.fmf` manipulation** (2026-05-24): proprietary, version-specific SI binary (entropy ~6.6 bits/byte, no known
  compression magic, no readable strings). FM Resource Archiver opens only graphics `.fmf`; no community tool parses
  database `.fmf`; FM editors are version-locked. The XML workflow is the only viable approach.
  **Re-analysis 2026-11-29 (`The 2001 02 DB v5.fmf`, 13,114,314 B):** the container IS parseable; the contents are
  encrypted. Layout: `02 01 "afe."` chunk (data from 0x1a to 0xc81b1a) + trailing `02 01 "fmf."` chunk = u32 len +
  zstd frame holding the file table (folder "The 2001 02 DB MASTER"; `.dbc` 13,099,315 B, `data update.jpg` 14,542 B,
  `_data/details.aom` 133 B; per file: offset, stored size, original size, timestamps). Each stored file = original + 40:
  `u32 16, u32 16` + two 16-byte fields (IV + tag/MAC, by the sizes) + ciphertext of exactly the plaintext length
  (stream/AEAD mode, no padding). Entropy 8.00 bits/byte, no repeated 16-byte blocks; the jpg does not start with FFD8
  → encrypted, not just compressed. Reading it needs the key from the FM21 binary — not pursued. FM21 `.fm` saves
  (`fmf.` container, zstd/zlib, no `afe.` layer) are not encrypted.
- `.fm` save-file manipulation: theoretically open, unexplored.

## League rosters (2026-11-28)
- Italy load error in FM24: "Requer 20 equipas para a Serie B, foram encontradas 21" (Girone A 21, Girone B 24).
- Cause: clubs the mod never moves keep their FM24 2023/24 division. Serie B: mod's 19 + Catanzaro (1119) +
  Lecco (2205) = 21, exactly the game's count. Girone A: 12 + 8 untouched + Atalanta U23 = 21 (matches).
  Girone B: prediction 26 + B team vs 24 reported — not explained.
- sortitoutsi.net (FM21/FM24 competition and club pages) club and competition ids match FM ids (Palermo 2194,
  Como 1123, Ternana 2227, Serie B 33, Serie C groups 43127172/3/4). The Italy nation page lists every competition
  id (Serie D groups 1400400–1400408, Eccellenze 430645xx…).
- FM21 + mod (sortitoutsi FM21 lists) gives Serie B 20 (incl. Virtus Entella, untouched FM21 Serie B club) but
  Serie C Girone A 18 / B 22 / C 20 — the reconciliation reproduces this; group balance still open.
- 2nd load test (after reconciliation): Serie B OK; Girone A 19, B 21, C 18. Missing clubs were clubs the mod revives
  with Cext=false (extinct in the base: Giulianova 1133, Lodigiani 43079153, Rondinella 701264, Biellese 707637, Alzano
  1103). Cause: is_client_field → odvl=false was added to records that already had an odvl (57 records: 30 Cnam,
  13 Cext, 6 Csnm, 4 Csxn, 2 crep, Snam, TCnn) → duplicate odvl. Fixed: dropped instead when odvl exists.
- 3rd test: same numbers → the duplicate odvl was not the cause (fix kept: format now matches editor samples).
  Ground truth from the FM21 editor (MASTER loaded), Serie C groups in 2001/02: A 20 (incl. Juve U23 43457016),
  B 20, C 19. Real causes: (1) split_fm_xml.py's synthetic Cdvi (Fix 2, from the last Clhs row) sent Lucchese 1144,
  Livorno 2206, Monza 1149 to 34 and Foggia 1131 to 38 (extinct comps) — not in the mod; removed. (2) The mod makes
  clubs extinct (Cext=true: Giana Erminio 7983711, 6100024, Olbia 2212, 43006436, Feralpisalò 43058693); the first two
  were never captured (no Cdvi/Ttea) → now captured via the FM21 rosters. FM21 roster + mod Cdvi − Cext reproduces the
  editor's three lists club by club (only diff: Juve U23, reserve teams are not in sortitoutsi lists).
- Reserve teams: 43457016 = "Zebre U23" in FM21 (Girone A with the mod), "Juventus F.C. Next Gen" in FM24 (division not
  shown on sortitoutsi). Atalanta U23 (FM24 Girone A) id not found on sortitoutsi.
- FM24 editor (base DB): Serie C group lists = sortitoutsi lists + reserve teams (Atalanta U23 2000277208 in A,
  Juventus Next Gen 43457016 in B). FM24 rules: Serie C groups 20; Serie D A 20, B 20, C 18, I 18 (FM21: B 18, C 20).
  The mod has Serie C Girone C with 19 (confirmed in the FM21 editor). Adjustments decided by the user: Savoia →
  Serie C/C, Palmese → Serie D/G, Caldiero Terme + Ambrosiana → Serie D/B. Expected sizes now match every rule.
- 4th test (2026-11-28): game starts. Roma: 9 of 27 players nameless (Antonioli, Cejas, Samuel, Siviglia, Cufré, Bovo,
  Aquilani, Lima, Montella) and Samuel shown as ITA — all FM21-base persons whose name/nationality come from the FM21
  export fill (Pcna only, Pnti without odvl). The mod's created persons (Pfna+Psna, Pnti with odvl) were fine. Fill
  switched to that format — to verify in the editor. Also: B-team Cdvi is ignored by FM24 (Juve U23 stayed in Girone B,
  Atalanta U23 in A); Giulianova 1133 does not exist in FM24 (successor 43315321 does); extinct-by-mod clubs must not
  get a Cdvi after their Cext (Entella/Imolese were counted again).
- MERGE (Empty Database 24.3.0.fmf + italy_to_merge.fmf, the modders' standard): import and the saved .fmf show no
  errors; the merge re-applies every change and rejects person changes whose odvl does not match the base value
  (Samuel without ADDR: names odvl "" vs "Walter", Pnti odvl England vs Argentina, Pdob odvl 1981 → Não; Ptyp, caps
  with matching odvl → Sim). Clubs pass because most Cdvi chains start from an odvl equal to FM24's value.
- BUG fixed 2026-11-28: scalar date odvl (<date id="odvl"/>) was shifted +3 years (Samuel 1978 → 1981, ~4,400 dates):
  shift_dates now skips id="odvl". Diagnostic file anexos-claude/teste_merge_odvl_fm24.xml (import → save → merge):
  Samuel fixed odvl, no ADDR; Antonioli all odvl removed; Cejas odvl → null; Montella fixed odvl + ADDR.
- Save-reading tools: fm-open-scout (FM24/26/27) fails on FM21 ("Unknown frame descriptor"); fmsave is FM26/27 only.
  The FM21 .fm is an fmf. container with ~3,300 zstd + ~1,400 zlib frames (decompressible; layout unknown). Genie
  Scout 21 CSV: IDs, names, DOB (with the mod's shift), contracts — no attributes; nation/division columns broken.
- MERGE diagnostic result (teste_merge_odvl_fm24.xml): Samuel (correct odvl), Antonioli (no odvl), Cejas (null odvl):
  birth date → Não in all three; Ptyp, club, contract, squad numbers, nationality info → Sim. Montella (ADDR): names
  and nation → Não. CONCLUSION: the merge never changes identity fields (names, DOB, nationality) of a person that
  already exists in FM24, whatever the odvl, and ADDR does not re-create it. The mod's age shift needs a new DOB →
  persons that exist in FM24 must be re-created with NEW IDs (the modder's approach). Data gaps for that: FM21-base
  values the mod did not change (attributes complete for 59% of base players, personality 40%).

## User review 2026-12-04 (Batistuta, Totti, Samuel, Montella, Cafu)
- **Wage**: the save's Pcwg is the stored value (Batistuta 66,346 = the mod's Pcwg). The editors show it in
  euros at different rates: FM21 ×1.094 (€72,602), FM24 ×1.166 (€77,375). Totti has no Pcwg in the database
  (FM21 editor 0); the 42,170 in the save was generated at game start. The builder no longer writes Pcwg; the
  mod's 75 Pcwg records come through the patch overlay.
- **Trained-in rows generated by the game** (extra 255) are wrong: the game compares real history years with
  the birth date shifted +19 (Batistuta born "1988" → Fiorentina 1991 at "3", level 2 "3 anos antes dos 21";
  Montella Sampdoria; Cafu Roma/Italy). Dropped again; only base/mod rows (extra 0) are written. FM24 may
  generate the same wrong rows at game start (FM21 did, even next to existing rows: Montella).
- **Favourite person failed** (Batistuta → Rui Costa, both re-created): the set came ~125,000 records before
  Rui Costa's ADDR. convert_to_fm24.py now writes every ADDR first.
- **Transfer fee** (history "Montante da transferência"): save +7 (u32, -1 none), on the row of the club the
  player LEFT (Samuel: Boca 1999, 11,517,166 → €12,603,120 in FM21). Not written: the FM24 column id is
  unknown (the mod never sets it), editor sample needed.
- **Valor estimado**: about 610 € on re-created persons in FM24 (Batistuta 613, Montella 610) although no
  record writes it; user wants it empty → sample of the field cleared in the FM24 editor needed.

## Personality values generated at game start (2026-12-04)
The FM21 database leaves fields at 0 = "draw at game start"; the save holds the drawn value (Batistuta
Controvérsia 0 in the FM21 editor, 7 in the save). Search for a save marker on the 599 mod-created persons
(patch = database value): every bit of bytes p-60..p+26 around the DOB and of bytes 0..139 of player
records tested against "patch has a value" per personality field → best 80–86 %, i.e. no marker (that
much comes from the values themselves). Patterns: 211 created persons have no personality at all, most others
all 7 or all 8 fields; Controvérsia is 0 for many with full personality (90).
Next: a second FM21 save started from the same database (same leagues / database size, saved right after
the start). Fields that differ between the two saves are drawn at start (a coincidental match ≈ 1/20 per
1–20 field; a third save → 1/400). The same diff covers wages, squad numbers, appearance and staff
attributes. Raw records dump: scratchpad dump_raw.py / gen_flag.py (session scripts).

## Import errors, round 2 (user, 2026-12-04)
- **Favourite persons left empty ("Progenitor", 100, no person)** — Armenia → Aldo Spinelli (705176), Cacia →
  Mario Beretta (3803643), Ibrahimovic → Marco van Basten (852152), Behrami (5 targets outside the file, two of
  them DELETED in FM21). Targets are FM21-base persons outside the Italy file. fm21_save_reader.py now writes
  `output/fm21/<country>_save_ref_status.json` (save record type of every person a relation names: Italy 994
  → 16 deleted 150, 5 stub 20, absent 6, alive 818); convert_to_fm24.py drops rows to non-alive targets
  (170 rows dropped, was 10). Alive targets that still fail (Spinelli, Beretta, van Basten) → probably
  absent in FM24 (inactive persons removed by SI?) — ids to check in the FM24 editor.
- **Modena affiliations, "Entrada apagada" failed**: the mod only deletes FM21 rows; the Feyenoord row
  (15/10/2020) differs in FM24 (end 30/6/2023, probability 25) → olvl mismatch. Same class as other FM24-
  corrected rows: delete by hand. FM24-only rows (2022 dates, Atalanta…) are manual too. Low priority.
- **Serie B history delete failed**: the 2020 season (playoff winner corrected in FM24), already in the
  checklist; `--auto-deletes` generates the FM24 variant.
- **Reggina, every league-history delete failed**: the FM24 club 1165 ("Reggina 1914") has NO league history
  at all (refounded club); the mod's deletes (2002–2020) find nothing. Harmless; the pre-2002 history the mod
  keeps in FM21 is missing in FM24 (optional: restore it).

## Import errors, round 3 (user, 2026-12-04)
- **Languages wrong (Javorcic: Somali / Zulu / empty instead of Slovenian / Bosnian / Montenegrin)**: the
  save's language table was read from the first `[7][8][8]` in the save, which belongs to ANOTHER table
  (~47 KB earlier, same record start, ids 1-32 equal, then shifted; past index 113 it ran into a third table
  → 2000066298). The real table: records `[idx][id][id][00][u32 len][name]` with localized names, ids like
  the FM database (1 Albanian … 15 Italian, 23 Serbian, 53 Slovenian, 54 Somali, 62 Bosnian, 64 Zulu, 116
  Montenegrin; FM24 shows 54 Somali, 64 Zulu, consistent). `find_language_table` + strict
  `walk_language_table` (named records, next index within 200 bytes): 123 languages; 84 of 862 Italian
  language rows changed, nothing else.
- **"Valor estimado 0 > 0" failed** on mod-created managers / directors (Capello, Sacchi, Mazzone, Cesare
  Maldini, Simoni…): the mod creates them with ADDR dcty 2 but no player data; FM24 leaves them at 0. PbvE
  now only for persons with a PCAB record (1,553). Marco Arena: the mod creates a Marco Arena (2000068950,
  6 records) besides the re-created player — the empty screen is that stub.
- **Italy nation, 25 failed changes**: NTRv (transfer values) / NWGv (weekly wages) by reputation. Every
  mod set names the FM21 row (olvl value + repu); FM24 values differ → all fail. FM24 sample
  `anexos-claude/italy_salario_transf.xml`: these records are `database_table_type` **10** in FM24 (9 in FM21);
  the tables have 20 fixed rows (repu 0-19, no add button). Fix: FM24 values per nation in
  `reference/nation_tables/<country>.json` (euro amounts from the editor screenshots; stored = round(euro /
  1.16622887), each amount maps to exactly one stored value, the sample's 4 values match); the converter
  writes rtype 10 and the FM24 value in the olvl, chained when the mod sets a row twice. New countries: two
  screenshots per nation (transfer values, weekly wages) if the mod changes them. Import 2026-12-04: all OK
  but 171-180: large amounts can match two stored values (rate known to ~6e-9); 55735199 failed, 55735200
  is right → `stored_overrides` in the json. Ambiguous rows without an override get one record per candidate
  (only the matching one succeeds; the other shows as failed in the editor log).
- **Colasante, history rows left at 1900 without club**: the 1993/1995/1996 rows are at team 1109 = Nuova
  Avezzano (FM21), absent in FM24 (user). The club set failed and every later set of the row with it. Fix:
  person_builder.py sets the club LAST (year / order first): an absent club now only leaves the club cell
  empty; year, division, apps, goals, dates survive.
- **Favourite / disliked persons empty** (Borriello → van Basten, Zivkovic → 7582264 / 7581170, Sanna →
  Gian Piero Ventura): targets outside the file and absent in FM24 → the cross-country pending item.


## Base persons the rebuild missed (2026-12-04)
User report: Giacomo Modica (706627) and Antonino Piazza (2418) imported under their FM21 ids (promoted, not
re-created) with failed changes (Modica: Pacl deletes; Piazza: whole player history).
- **Save rtype 3** (Modica, Ivano Bonetti; 44 records in the save): a player with a staff job too. Same layout as
  rtype 2 (checked: CA/PA, height, weight, attributes match the patch). The reader decoded only rtype 2 as player
  and the rebuild took only rtype 1/2 → now rtype 3 counts as a player everywhere.
- **Re-keyed by the game** (Piazza): the mod changes his person type; at game start FM21 gave him a new uid with
  high word 0xFFFFFF (72057594021151754). Only one such person in the save; matched back by birth date.
- **Unflagged history owners**: Piazza's record has no "has history" flag, so his block (221) was left unowned.
  New second pass `claim_orphan_blocks` gives an unowned block to a patch player without history when the first
  season fits the real age, the match is unique, and either (1) position: the block's direct neighbours belong
  to the persons just before / after him in index order, or (2) team: the last season is at his contract team.
  Position wins (2 Crotone squad-mates also passed the team test for block 221). Claimed 5: Piazza (position;
  Torino 1994, Fasano, Carpi, Crotone 1997-2000 = the FM21 editor), Rebecchi, Rigoni, Bocchetti, Mertens (team).
- Italy: 1,230 re-created persons (was 1,227). Ids are allocated in uid order, so most new ids shifted; harmless
  because every import starts from an empty database.
- Still promoted under the FM21 id: 3 base persons not in the save (14437, 14433, 832912) and the rtype 5 stubs.

### Round 2 (user report on the 219,980-record import)
- **Fabio Rossitto (14437)**: also re-keyed by the game, other pattern (17179869183: low word 0xFFFFFFFF).
  Re-key detection now takes both patterns; his history block is claimed by position (Fontanafredda 1988,
  Udinese 1989-96, Napoli 1997-98, Fiorentina 1999-2000 = FM21 editor). Re-created: 1,231 persons,
  2002042191-2002043421.
- **Maurizio Peccarisi (mod-created, 2000069203; FM24 editor renumbered him 2002043529)**: first row (1998
  Giulianova, club 1133) left at 1900 / empty: the mod's own ops set the club first and 1133 is absent in FM24
  (inferred from the result, like Nuova Avezzano). Fix `plan_created_history`: mod-created persons whose save
  history has team evidence and the same row count as the mod's adds + duplicates get person_builder rows
  (club last) instead of the mod's Plhs ops. Others keep the mod's ops.
- **Luigi Turci (14433)** and **Massimo Storgato (832912)**: not in the save at all (no record under any uid,
  name not found) → still promoted under their FM21/FM24 id (they exist in FM24). Turci's failed changes are
  the mod's 7 deletes of FM21-only rows 2001-2006 (Cremonese/Sampdoria/Cesena in FM21's version); FM24's own
  later rows (2002 Sampdoria, 2005 Cesena) stay → manual delete. Storgato: only contract, DOB and one Ncra
  change, all accepted.

### Round 3 (import of the 221,662-record file)
- **The FM24 editor renumbers re-created persons too**: Rossitto is 2002042477 in `italy_new_ids.csv`,
  2002043039 in the editor; Abeijón 2002043127 → 2002043567. The csv ids are only the file's ids: look persons
  up by name in the editor.
- **Abeijón, disliked person with an empty cell**: target Gian Piero Ventura (705184), alive in the save
  (non-player, Italian, no contract), untouched by the mod, absent in FM24 (user). Not covered by
  `person_missing` (normal base id, assumed present in FM24). `fm21_save_reader.py` now writes
  `<country>_save_refs.json`: full data of the 470 referenced persons outside the patch that are alive in the
  save (Italy: 187 Italian). Test file `output/fm24/italy_refcheck_fm24.xml` (464 base persons, one height
  change each, no ADDR) to find which exist in FM24: a change on an absent person should fail.

### Person deletes (2026-12-04)
- Every mod DELE failed in the FM24 import (editor label "Criado", Sucesso "Não"; Magnanelli 834770 and the
  other persons the mod deletes stayed, moved to Italian clubs by the preceding Pcti).
- FM24 editor sample `anexos-claude/fm24_apagar_pessoa.xml` (delete Magnanelli): identical to the FM21 record
  — `<boolean new_value true>` + `is_client_field true`, version 3569. Our conversion had replaced
  is_client_field by `odvl false` ("only if not created yet") → fail. Fix: DELE keeps is_client_field.
- Persons with DELE true and save type 16 (or 5, stub) = deleted (Italy 288): their other records (Pcti, list
  clears… 318) are dropped. DELE on persons alive in the save (Totti) is still never written (rebuild).

### Merge: wrong league sizes (2026-12-04) — uid collision bug
- Merge errors: Serie A 18 (needs 20), Serie C/A 18, Serie C/B 22. Cagliari, Genoa (mod: Serie B) stayed in
  Serie A, Perugia (mod: Serie A) and Cesena (mod: C/A) stayed in C/B: the mod's Cdvi records were missing from
  the FM24 file.
- Cause: base entities of every table share the uid formula, so club 1114 (Cagliari) and person 1114 have the
  same db_unique_id. The main loop keyed rebuilds on the uid alone → the club's records were swallowed by the
  rebuild of person 1114, and convert() remapped any db_unique_id found in REBUILD. Italy: 1,059 records of 31
  entities lost (clubs Cagliari, Genoa, Perugia, Cesena, Atalanta…; competitions 45, 60, 68; one nation).
- Fix: main loop and uid remap only for person records (`database_table_type` 1, incl. the ADDR nested value,
  `PERSON_UID_RE`). Italy file: 222,496 records (+1,059).

## Club league history from the FM21 save (2026-12-05) — `fm21_club_history.py`
Goal (user, option A): rewrite the Clhs list of the clubs whose history the mod cuts (clear + add the FM21
rows), so FM24-only rows (2021-2023, corrected years) disappear automatically, for every country.
- Files: `tc_league_history_ls.dat` / `tc_league_history_dt.cmt` (cup history: tc_cup_history_*, competition
  history: comp_history_dt + rgman/comp_history_ls — not decoded yet).
- Row (24 bytes): u16 year (season end), u16 competition INDEX, u8 position 0-based, u8 teams, 2 bytes 0,
  i32 (mostly -1, unknown), u16 played, u8 won, u8 drawn, u16 lost, u16 GF, u16 GA, u16 points. Checked: Roma
  2000/01 1st 22-9-3 68-33 75; Celtic 2000/01 0 → champion, 97 pts; Torino 1947-49 champions.
- ls: count at 12, blocks [n][n u32], first value = dt offset. No club id: blocks follow the club table index
  order (game_db [index][id][id] table, 73,602 clubs), one per club with a non-empty history. A bit near the
  end of the club record matched locally (clubs 775-851) but not globally (variable record layout).
- Block → club: monotonic alignment of the 690 blocks ending <= 2001 with the 405 clubs that have Clhs deletes
  in the whole MASTER (club gap >= block gap). Validated: the 16 Serie A 2000/01 clubs identified by their
  statistics, plus Serie B 2000/01 (Torino 1st, Piacenza 2nd, Chievo 3rd, Venezia 4th), Palermo C1/B 1st,
  Crotone (B 2000/01 9th = Piazza's FM21 history). Italy: all 55 clubs with deletes matched, 2,710 rows.
  Clubs whose FM21 history only started after 2001 (all rows deleted) have no block.
- Competition index → id: game_db competition table (6,176; index 22 → 32).
- Row builder (format of the MASTER's only added Clhs row, a created club): clear (lsop 3), then per row
  add → year → numbers → division last (an FM21 competition absent in FM24 then only empties the division);
  blank row = year 0, divi null, numbers 0, maximum_number_teams 24, orde null.
- Test file for the user: `output/fm24/italy_clhs_test_fm24_final.xml` (Bologna 1111, Torino 1174; 1,322
  changes). Not yet in convert_to_fm24.py.

### FM24 save: delete only the FM24-only rows (2026-12-05)
User preferred fewer changes (editor speed) to clear + re-add (the clear test passed: Bologna/Torino identical to
the FM21 editor; one editor crash on opening Bologna's history, not reproduced after a restart).
- FM24 save (the FM24 save, new game, large database, Italian league only): container header 4
  bytes shorter (data base 0x16, FM21 0x1A; `extract` detects it). Same 24-byte league history rows; ls values
  are [n][n u32] with the block's rows contiguous from the first value (the values are pairs, not row offsets).
  2,771 blocks. Competition table: index 22 → 32 again, but a larger table also holds the ids with other indices
  → `entity_table` picks the candidate agreeing with the index→id pairs known from matched rows (30/30).
- Every FM21 row of the 47 Italian clubs found (1947–2001, 2,373 rows) is in FM24 unchanged → club = the FM24
  block holding its rows. FM24-only rows: 141 seasons 2021–2023, 888 rows 2002–2020 (all equal to the mod's
  deletes, competition and teams included), 8 × 1945/46 Serie A (FM21 lacks it: kept), Messina 1995–1998 (FM24 has
  other leagues; 1997/98 conflict with FM21 → deleted, 1995/96 FM24-only → kept).
- `orde` is not in the save row (the 24 bytes are all accounted for; i32 at +8 is something else, mostly -1).
  The MASTER has orde 1 on some 2005/2006 Italian deletes: kept as the mod wrote them; generated deletes use null.
- Italy: mod deletes kept 888, dropped 1 (row not in FM24), added 143. Test: `output/fm24/italy_clhs_delete_test.xml`
  (Roma, Bologna, Torino, Messina; 90 deletes).

## Competition history (chst) in the saves (2026-12-05)
- Files: `comp_history_dt.cmt` (header 8 bytes, rows 55 bytes) + `rgman/comp_history_ls.dat`: u32 at 8 = n
  stray offsets (16 in FM21, 55 in FM24: leftover rows, not used), then u32 count (FM21 3,054, FM24 3,012), then
  blocks [n][n u32], rows contiguous from the first value (as in the league history).
- Row: u32 competition INDEX (the block names its competition: index 22 = 32 Serie A in both saves), u32 year
  (= XML year, season end), u32 pla1, pla2, pla3, then 6 × u32 (first = plwn; the others -1 for Italian
  leagues — host/stgn/hst1-3, order not confirmed), u8 yror, u8 flags = XML `chtf` (4 = acro, 2 = sing; 8 and
  1 seen, meaning unknown), u8 (0/1, hjtw?), u16 chsy, u16 chey, u16 day of year + u16 year = dtdc (1/1900
  default). Team references are TEAM-table indices: FM21 table of 35,296 (952 → 1099 Milan), FM24 table of 30,051
  (855 → 1139 Juventus) — not the club table.
- FM24 rows equal the converter's old "FM24-corrected variant" guess (chsy = year-1, chtf 4, yror 0): confirmed.
- **The latest season is not in the block** in either save: FM21 Serie A ends 2000 (1999/2000; the database has
  2000/01), FM24 ends 2022 (2021/22; the database has 2022/23). The game moves it somewhere at start (not found).
  → the 2023 row cannot be read from the FM24 save; pla1-3 could come from the FM24 league history (positions
  1-3), plwn (play-off winner, Serie B/C) not.
- Implemented (`comp_history` in fm21_club_history.py): team tables picked as the pair agreeing most on seasons
  both saves hold (1,483 placings). dtdc = day of year (1 = 1 January) + year: Serie A 2014/15 → 31/05/2015, Coppa
  final 2015 → 20/05/2015 (real dates). Only seasons after 2001 (older differences were team-table gaps: Serie A
  1925 runner-up). Generated only when the five extra slots are -1 and flags in {0,2,4}; Coppa/Supercoppa rows
  with a venue (extra slot 4) → manual. Italy: 128 deletes (Serie A 22 incl. 2023 Napoli/Lazio/Inter from the
  league history), 43 seasons manual (2023 of B/C, most cup seasons). Test: `output/fm24/italy_chst_delete_test.xml`.
- Cup venues (2026-12-05): save slot extra[3] (offset 36) = final venue, a STADIUM-table index (FM24 table of
  25,168; 11/11 venues known from the MASTER's deletes agree, e.g. 506 → 1211 Olimpico). Written as
  `<record id="host"><integer id="stad">`. Coppa Italia / Supercoppa now automatic except 2023 (Supercoppa 2019:
  Lazio, Juventus, 22/12/2019, Riyadh). Italy: 163 chst deletes, 8 seasons manual (2023 of every competition but
  Serie A). Test: `output/fm24/italy_cups_delete_test.xml` (41 changes).
- The 17 "players without a save history block": all youngsters whose FM21 career was after 2001 (Palombo,
  Matri, Cristiano Ronaldo…) - the mod deletes every row, the save history is empty, nothing is written. The
  warning now only lists histories the mod ADDS to.

## Italy technical leftovers (2026-12-05)
- split_fm_xml.py: `uid in target_person_uids` also selected CLUB records with the same uid (club 826 Monaco =
  person 826; Betis, Badajoz, 967/969…) and `uid in target_club_uids` selected PERSON records (persons 1106,
  1114… = Atalanta, Cagliari): −10 clubs, −15 persons, −1,406 records. Same bug class as the converter's
  (2026-12-04). rtype 21 (stadium names) still matches either set.
- Serie C/A was listed as 23127172 in COMP_NATION: that id exists nowhere (MASTER, both saves); 43127172 is in
  both saves and 153 MASTER rows. Fixed: +5 persons, +1 competition record, Serie C/A chst now from the saves.
- Club names (country clubs + every Ttea the file references; 1,505 of 1,537): in the save's club table each club's long/short name are the last two length-prefixed strings
  before its [index][id][id] record (A.C. Milan / Milan). 336 of 350 Italy-file clubs named.
- Italy after the fixes: 118,676 FM21 records, 223,447 FM24 changes, 1,276 re-created persons
  (2002042191–2002043466).
- Same collision for competitions: persons 45, 60, 68 pulled the history of the Scottish Premiership (45),
  Primeira Liga (60) and Segunda División (68) into the Italy file (rtype 25, 58 records). Person/club uids no
  longer select rtype 25/9 records; competitions only through COMP_NATION. Italy: 118,609 FM21 records,
  223,374 FM24 changes, chst from the saves for 7 Italian competitions (6 seasons manual, all 2023).
- Reserve teams (2026-12-05 import): the Cdvi changes of B teams do NOT apply. Juve U23 43457016 stays in
  Girone B (FM24 base; "Última Divisão" Girone A), Atalanta U23 2000277208 stays in Girone A instead of no
  division. Sizes still right (A 20, game started after the merge). User: keep it as it is (both U23 teams are
  anachronistic in 2001/02 anyway). For other countries: B-team divisions are not reliable through Cdvi.
