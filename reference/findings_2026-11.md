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
Fixed: split copies ADDR; Capello appears at Roma in FM24. (`reference/staff_investigation.md` documents the earlier,
wrong "mod limitation" conclusion.)

## Minimal editor samples (`xml_minimo_fm21.xml` / `_fm24.xml`, `xml_minimo_fm2x_v2.xml`)
- ADDR format identical in FM21 and FM24 (see CLAUDE.md). The Retro-FM-Workbench repo said nested rtype 7 — wrong, it is 1.
- Same property FourCCs in both versions: Pfna 1348890209, Psna 1349742177, Pdob 1348759394, Pnti 1349416041,
  Pcti 1348695145, PDtc 1346663523, DELE 1145392197.
- FM24 footer: `EDvb`, `EDfb`, version 3569, rule_group_version 1536, orvs/svvs 2430.
- Player history (Plhs) is verified with Candela (`teste_candela_fm24_v4.xml`): creation, name, DOB, nationality,
  contract, attributes, birth city (Pcbi `city`), favourite/disliked clubs (Pfvc/Pdsc) and full history.
  Getting the olvl rules wrong (DBID inside olvl, missing `trib`) made every season show as 1990 with blank clubs.
  Years must NOT be shifted (a −1 shift made every season display one year too high).
- `<unsigned id="id" value="nwvl"/"odvl">` tags inside new_value/odvl are optional.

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

## Editor behaviour
- The FM24 editor lists every change with a "Sucesso" column (Sim/Não) — the way to see which changes failed.
  The entity list cannot be sorted/filtered or copied.
- "Save as" in the FM24 editor keeps ALL records, failed ones included (only adds `<unsigned id="id">` markers and
  drops some odvl) → cannot be used to detect failures.
- The old header (svvs 2400, empty orvs, verf 24.0.0, XSvC/EdBr/EdDt) caused the "base de dados antiga" warning;
  header and footer now copied from editor-saved FM24 files.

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
