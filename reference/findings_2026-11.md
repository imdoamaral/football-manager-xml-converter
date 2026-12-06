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

## FM21 save format (`The 2001 02 DB v4.fm`, 2026-11-29)
- Container (no encryption): `02 01 "fmf." 08 00 00` + u32 total + header; data from 0x1a = chunks `[u32 len][zstd frame]`
  (3,233 frames, 128 KiB each decompressed). Trailer `02 01 "fmf."` + u32 len + zstd = file table: u32-prefixed title
  ("The 2001 02 DB v4"), then a recursive dir: u32 file count, per file name + ext (u32-prefixed strings), u64 offset
  (from 0x1a), u64 stored size, u64 original size, 2×u64 timestamps; u32 subdir count, per subdir name + dir. 1,120 files
  (root + `rgman/comp_*.dat`), 288 MB decompressed, sizes verified. Inner files start with `03 01 "dat."`/`"tmc."` + u16
  version 0x0b91 = 2961 (FM21 db version). Game date in the save: 2020 (day 0x1ac3 → July, i.e. a fresh start); save 21.4.
- `person_db_changes.cmt` (84 MB) = the mod's db_changes in binary (fourcc reversed: `ytrp`, `srev`, `inud`…) — same content
  as the MASTER XML, nothing new.
- `game_db.dat` (134 MB) = the full live database (base + mod). Name tables as `[u32 len][string][u32 name id]`.
- Player records (~0x7600000–0x7f00000): each record ENDS with a trailer `[date u16 day|flags, u16 year][u32 flags]
  [u32 sequential index][u64 db_unique_id]`; the bytes after a uid belong to the NEXT person (checked 470/472). Relative to
  the record start (type byte 2 = player; 1 = non-player has other layout): +1..+6 three u16 reputations, +7 u16 CA,
  +9 u16 PA, +28..+40 position ratings 1-20 (Pdls 28, Pdce 29, Pdrs 30, Pdmc 31, Pmls 32, Pmce 33, Pmrs 34, Paml 35,
  Pamc 36, Pamr 37, Pace 38, Pwbr 40), +114 PnrI, +119 weight, +121 height. Non-CA attributes exact ×5 (1-100 scale; first labelled "physical" by mistake):
  PDfl 67 (also PDlf 65, PDri 66 partly), PDdt 82, PDbr 84, PDcy 85, PDag 86, PDim 88, PDij 89, PDvt 90, PDnf 91,
  PDde 92, PDld 81. Technical/mental at +41..+80 (PDcr 41, PDdr 42, PDfn 43, PDhd 44, PDls 45, PDmr 46, PDmv 47, PDps 48,
  PDpn 49, PDtk 50, PDvs 51, PDpt 61, PDft 63, PDtc 64, PDcs 68, PDtm 69, PDwr 70, PDlt 71, PDac 75, PDfk 76, PDst 77,
  PDsm 78, PDpc 79, PDjm 80, PDbl 83, PDal 87, PDcp 93, PDcc 94) follow `save = 5 × editor + d`: ONE additive shift d
  per player for all CA-weighted attributes (technical, mental AND physical: PDac, PDal, PDsm, PDst, PDpc, PDjm, PDbl);
  the "exact ×5" group above is the non-CA attributes (hidden + flair/determination/bravery/aggression/leadership-type
  codes), not "physical" (276 players: median residual 0, ~92% of values
  exact, part of the rest clamped at 1/100). d ranges −31..+14; only 13/276 have d = 0. The game sets d at start so the
  attributes fit the fixed CA. Editor values are NOT recoverable: d mod 5 is visible (editor ×5 ≡ 0), but the
  multiple-of-5 part is a uniform 1-20 shift that nothing in the save pins down (only bounds from 1 ≤ editor ≤ 20). Personality (Pamb, Ppro, Ploy…) not in this record —
  probably the person table (~0x2d00000, entries `[u32 idx][u64 uid]…`). Scripts were in the session scratchpad.
- Validation 2026-11-29 (Totti 2000066931, FM21 editor with the retro DB): Passing 20, Finishing 16, Heading 13,
  Marking 6, Pace 15 vs save 89/69/54/19/64 → all five give d = −11 (save = 5×editor − 11). Labels PDps, PDfn, PDhd,
  PDmr, PDpc confirmed. Totti record (ends with his uid): CA 185, PA 196, height 180, weight 78. In game the editor
  values show 2.2 lower (Passing 17.8). d = −11 was the lowest shift that keeps every attribute ≤ 20 (Passing 20 at the
  ceiling) — bounds can pin d only when the editor has a 20 or a 1.
- Person identity (same record as the player data, located from the DOB; validated on 605 mod-created persons, save v4
  vs MASTER v5): `[u32 first-name id][u32 surname id][u32 common-name id or FFFFFFFF][u32 len + full name (Pfln)]
  [u16 day-of-year 1-based][u16 year]` then +4 FF, +5 Peth, +6 Phcl, +8 Pskt, +9 u32 nation INDEX, +13..+20 personality
  (Pada, Pamb, Ploy, Ppre, Ppro, Pspo, Ptem, Pcvy), then a list of 12-byte entries (languages/nations, not mapped yet).
  Hits: DOB 580/580, nation 596/599, surname 590/600, first name 585/600, personality 97–99% (Pcvy/Pada "0" in the
  MASTER = value generated by the game at start). Mismatches are v4→v5 changes (Candela "Marcos"→"Vincent", Kutuzov
  spelling, Trapattoni named "Tiago Cardoso dos Santos" in v4, ~10 persons carrying the previous id's name). 5 records
  are 5-byte stubs (type 5). Totti: Francesco Totti, 1995-09-27, nation 776, personality 16/20/18/18/18/14/10/10.
- Name tables in game_db.dat: entries `[u32 len][utf-8][u32 id]`; first names at 88,054,456 (213,920), surnames at
  91,372,957 (458,452), common names at 98,718,897 (77,355, ids up to 240,453).
- Nation table: records start `[u32 index][u32 id][u32 id]`, ids ascending; index 0–234 (Italy = 150 → 776), from
  ~23.05 MB. References in person records are table INDEXES, not FM ids (same expected for city, club).
- More fields (2026-11-29): DOB+21 u32 = city-of-birth INDEX (city table at ~0.23–2.5 MB, 53,148 entries, 421/422);
  feet PDlf +65 / PDri +66 exact ×5 (the MASTER writes "022", "22", "222", "0222" for 20 — leading/repeated digits are an
  export quirk; "012" = 12); reputations ×50 u16: player home +1, current +3, world +5; staff (type 1) Nhmr +3, Ncrr +5,
  Nwrr +7, Ncra +9, Npta +11; staff attributes NDat 19, NDbs 20, NDdi 22, NDld 23, NDin 25, NDpt 28, NDpr 29, NDrs 30,
  NDwy 31 raw 1-20; NDja 47, NDjp 48, NDmm 49, NDmo 50, NDtk 52, NDth 57 follow the CA shift (42 staff only — verify).
  Team reference: team-table index at record end −5 or start +22 for ~75%; layout varies → not used. Nation table is
  irregular (some records lack the [i][id][id] head): fm21_save_reader.py falls back to a longest increasing chain.
- `fm21_save_reader.py italy` on save v4: 240,302 person records; Italy XML 2,135 persons → 1,972 found (163 absent:
  persons the v4 lacks/deletes), 189 without identity (mostly rtype byte 16 — another layout, open). Validation vs XML
  (605 mod-created): CA 492/493, PA 475/478, height 400/400, DOB 579/584, surname 589/604, first 584/604, nation
  593/603, city 421/422, personality 92–100%.
- FIX 2026-11-29: name-table entries are `[u32 id][u32 len][text]` (id BEFORE the text). Reading the id after the text
  shifted every id by one; mod-created names hid it (their names sit in duplicate pairs). Now Montella (12533), Samuel,
  Aquilani, Totti decode correctly; created persons 599/604 on first/surname.
- Record "type" byte (first byte): 2 player (15,573), 1 non-player (44,516), 4/6/8/18 other full layouts; 16 (160,268),
  5 (15,501) and 7 are 12–26-byte stubs = persons the mod deletes (Italy: 174 of 188 stubs have DELE). The save keeps
  full records for ~65k persons.
- History: `pl_hist_dt.cmt` (tmc container, data from offset 8) = rows of 36 bytes: u16 year ×2, u8 flag, u8 apps,
  u8 goals, i32 cash(?), u32 team id ×2, u32 competition id ×2, u8, 2 dates (u16 day, u16 year). Only years ≤ 2001
  (the mod's world). `pl_hist_ls.dat`: u32 count (6,049) then per person `[u32 n][n × u32]`, first value = block start
  in dt; blocks are contiguous and in person-index order. Montella = block 857 (Empoli 1989 → Roma 2000, 13 rows).
  Link person → block: bit 3 of the record's second-to-last byte flags "has history" (explains 530/536 anchor
  intervals), but ~485 flagged persons have no block (cumulative drift) — link NOT solved yet. Totti has no block in
  v4 (his history is built by the mod in v5).
- Preferred moves: u64 bitfield right BEFORE the first-name id (8 bytes before the name ids). Bits 0–51 mapped to the
  patch's PM* codes by correlation over 1,070 players (MCC 0.93–1.00, except PMML 0.87 with 3 cases; popcount equals
  the number of PM codes for 1,042/1,070); order in fm21_save_reader.PREFERRED_MOVES; bits 48–50 and >51 rare/unknown.
  Totti: 12 moves, Montella: 5.
- Goalkeeper attributes (485 players): CA-shifted PDhn 52, PDae 53, PDca 54, PDcm 55, PDkc 56, PDth 57, PDoo 60,
  PDrf 62 (93–100%); non-CA ×5 PDec 72, PDro 73, PDtp 74 (100%).
- Relations list (DOB+25 u8 flag, DOB+26 u8 count, then 12-byte entries `[u32 ref][2 bytes][u8 kind][u8 subtype]
  [u8 level][u8 extra][..]`; kind 1 = club-table index, 2 = nation index, 3 = person index (= trailer index),
  4 = team index): (1,3) Pfvc favourite club, (1,4) Pdsc disliked club, (1,72) Phgc, (2,70) Phgn heritage nation
  (level = hgty), (2,9) PNRs, (3,1) Pfvp, (3,2) Pdsp; (2,14), (4,25), (0,64) not identified. Matches vs the MASTER:
  Pfvc 969/978, Pdsc 246/249, Phgc 3387/3441, Phgn 4748/5170, PNRs 675/770, Pfvp 238/257, Pdsp 22/23. Totti: favourite
  clubs Roma + 1736, dislikes Lazio (1140), heritage club Roma, heritage nation Italy. Club table (index → club id)
  anchored on persons with a single favourite club.
- More player fields: Pgoa (goalkeeper position rating) +26, PkCA +116, PkPA +117 (98%), Phln DOB+7 (97%).
- NOT in the person record: international caps/goals (Piap, Pigl, Puia, Puig), squad number, wage/contract, languages
  (PElg) — elsewhere in the save, open.
- Staff (type 1, 294 staff with ND* values in the full MASTER): raw 1-20 (exact, ~95–100%) NDat 19, NDbs 20, NDdi 22,
  NDld 23, NDin 25, NDpt 28, NDpr 29, NDrs 30, NDwy 31, NDbp 33, NDmg 34, NDdp 38, NDfm 39, NDfx 40, NDto 43, NDwd 44;
  CA-shifted (5×editor+d, 63–80% exact — staff CA balance, verify) NDde 32, NDja 47, NDjp 48, NDmm 49, NDmo 50,
  NDtk 52, NDth 57; ×5 exact NDph 51; goalkeeping coaching at 46/60/61 (NDgd/NDgh/NDgs — always equal in the sample,
  order unknown). PP* (PPmn, PPco, PPam, PPsc, PPdf, PPgk, PPhy…) = job preferences of non-players (players: 0);
  not at a fixed offset (probably a list) — open. PPAR: negative values (−6…−95), meaning unknown.
- Contract (inside the person record, before the identity block): `[end date = Pcex][start date = Pcjd][u8 type]
  [9 flag bytes][date +18 (≈Pcsd)][squad number +25][date or null +37][u32 ? +41][u32 team index +45][u32 wage +49]
  [01 0b 00 +53]`. Italy: contract found with the right team for 1,436/1,535 players with a patch contract; Pcex
  610/615, Pcjd 643/652, wage 773/776, squad number 92%. Dates are in the FM21 game calendar (2020 = 2001/02), like
  the patch. Team table anchored on contract team pairs.
- Languages (PElg): last `[FF FF FF FF 00][u8 n][n × (u32 language index, u8 proficiency)]` before the name ids
  (right after the contract block when there is one). Language table `[index][id][id]` at ~22.99 MB (index = id − 1
  where checked). All patch languages found for 783/838 persons. n = 0 for most base persons (only the native
  language, implied by the nationality — e.g. Totti, Montella).
- International caps/goals (Piap, Pigl, Puia, Puig): NOT found — not in the person record (any anchor), not as
  (apps, goals) pairs near a person reference anywhere in game_db or the other inner files, not as national-team rows
  in pl_hist, not next to person references inside the nation records (~22.9–24.2 MB, which do list person indexes).
  Open; possibly not stored at game start or kept in an unrecognised encoding.

## FM21 save v5 (`The 2001 02 DB v5.fm`, 2026-11-29)
- 510,702 person records (v4: 240,302). Italy XML: 2,130 of 2,135 persons found. v5 fixes the v4 names (Candela,
  Trapattoni, Kutuzov); validation numbers vs the MASTER unchanged — the earlier "v4 differences" were mostly the
  name-id bug. Record type 16 = persons the mod deletes (Italy: 287/287 have DELE); type 5 = 26-byte stubs with no
  data (Italy: 15 — Sacchi, Arena, Mondonico, Simoni, Cagni, Grabbi + 9 base persons; the six named ones are
  mod-created, full data in the patch).
- HISTORY LINK SOLVED: pl_hist_ls entry = `[u32 n rows][n × u32]` (first value = block start). Blocks are in
  person-index order, one per flagged person (bit 3 of the record's second-to-last byte) EXCEPT flagged persons with
  an empty history (6,775 flagged, 6,251 blocks; e.g. Kaluzny, André Luiz Moreira) — nothing in the record tells them
  apart. fm21_save_reader.align_history aligns persons and blocks by dynamic programming (block's last season at the
  contract team +3, team overlap with heritage/favourite clubs +2, first season ≥ real birth year + 13, real birth
  year = save DOB − 19). Result: 533/533 anchors right (503 with team evidence, 30 by order only); 5,112/6,251
  blocks have team evidence. Totti = block 4748 (Roma 1993–2000, apps/goals), Montella = block 905.

### PPAR and Phln (user hints 2026-11-29)
- **PPAR = potential ability range** (editor "Amplitude Capacidade Potencial"; -10 = 170-200, -95 = 160-190,
  -9 = 150-180, -85 = 140-170 ... the usual negative-PA codes). Not in the save: the game rolls the range into a
  concrete PA at game start (Italy: PPAR -9 -> PPAB 174/166/175, -85 -> 151/140/161, all inside the range). Re-created
  persons take PPAR from the patch where the mod sets it (53 Italian persons); the others keep the rolled PA.
- **Phln = hair length**: record byte p+7, 66/66 exact against the patch (values 3/4/5). The save holds 1 for 90% of
  persons (1,644 of 1,828 in Italy; never a value the mod sets) - a default, not data: 1 imported into FM24 showed as
  "Curto" for Totti/Montella (both long-haired then). person_builder.py skips 1. The patch odvl is 6 for most persons
  the mod changes, so the FM21 enum differs from the FM24 dropdown order - mapping still open.
- Offset scan (scratchpad scan_fields.py: every u8/i8/u16/i16 at offsets from identity/start/end vs patch values):
  Ppsq best 22% (p-110), PCJO 54% (p-81) - not located. Prid (all false) and PLic (all true) have no variation in
  the patch, so they cannot be located this way.
- FM21 editor check (user, 2026-11-30): save/XML 1 = Desconhecido (Totti), 3 = Comprido (Baggio, Torricelli, Doni),
  4 = Careca (Dabo, Falcone), 5 = Careca (Zago). FM24 shows an imported 1 as "Curto" - different numbering.
  **User decision: hair length left "unknown" for everyone** - convert_to_fm24.py drops every Phln record
  (DROP_PROPS) and person_builder.py writes none.

### International caps found (2026-11-30)
- Player record block: `[u32 ?][u8 caps Piap][u8 goals Pigl][u8 U21 apps Puia][u8 U21 goals Puig][date][date][u16][u32]
  [05 00 01]` - located by the `05 00 01` marker at +18 with dates at +4/+8 (fm21_save_reader.find_caps). Italy v5:
  Piap 288/288, Pigl 148/148, Puia 48/48, Puig 29/29 exact; 1,499 of 1,579 players located (80 without the marker).
  Totti 24/5/8/4 = FM21 editor. The u32 before is ff ff ff ff for players without a debut opponent (Totti,
  Albertini) - probably the debut/first-goal opponent; not mapped. The date at +4 is 1900 for everyone checked.
- Positions: the save stores an empty rating (FM21 editor 0) as 1 - person_builder.py writes 0.
- Phgc/Phgn rows in the patch carry `hgty` (home-grown type) - they are the editor's "Treinado no clube / no país"
  lists, not heritage. Save relation entries with extra byte 0 are the database rows (Montella: Empoli 1126 and
  Italy 776, level 1 = "3 anos entre os 15 e os 21"); extra 255 are game-generated at start (Totti: Roma levels 1/5,
  Italy 1/3/6 - none shown in the FM21 editor). Nationality info ("Declarado para o país") not located yet.
- Goalkeeper rating Pgoa (+26) follows the same rule (empty = 1 in the save, 0 in the editor; user test 2026-11-30).

### Relations, languages and staff in person_builder.py (2026-11-30)
- Save relation entry (12 bytes): `[u32 ref][u8 reason][u8 ?][u8 kind][u8 subtype][u8 level][u8 extra][u8 ?][ff]`.
  Checked on the 605 mod-created Italian persons against their patch rows: targets (club/nation id, person uid),
  `leve` / `hgty` = level, `rrea` (reason, Pfvc/Pfvp) = byte 4 (28/28), Pfvp `perm` true = extra 79 (19/19, false =
  0 13/13). Extra 255 = rows generated by the game (skipped). Where the patch simulation and the save differ, the
  save holds the full list (rows the mod added on top of base rows).
- Blank-row defaults (olvl of the first set after an add, from the mod): Pfvc leve 100 / club null / rrea 1; Pdsc
  leve 100 / club null; Pfvp leve 100 / pers null / perm false / rrea 1; Pdsp leve 100 / pers null / perm false;
  Phgc hgty 1 / club null; Phgn hgty 1 / nation null (column id `nati`); PElg lang null / prof 10 / csln false /
  proe 2. person_builder.py adds a row, sets the reference column, then each non-default column.
- Languages: found for ~1/3 of persons (e.g. none for Totti/Montella: native language implied by nationality).
  csln/proe are not in the save (defaults kept).
- Staff vs patch values (Italian staff): reputations Nhmr/Ncrr/Nwrr and Ncra/Npta ~93-97%, raw 1-20 attributes
  ~95%, NDph 14/14; CA-balanced NDde/NDja/NDjp/NDmm/NDmo/NDtk/NDth only ~50% exact (per-person offsets of -14..+8
  and non-constant ones - the game rescales them), written as round(v/5); the patch overlay restores the mod's
  values. Goalkeeping coaching (46/60/61) written only when all three are equal (offset order unknown).

### User test 2026-11-30 (Totti, Montella, Zaccheroni) and follow-ups
- OK in FM24: Totti caps/positions/relations, Montella relations + trained-in Empoli/Italy, Zaccheroni languages
  (Chinese/Japanese prof 1: FM21 base data - he coached Japan and China later) and favourite clubs (Udinese
  "Treinador" 75, Milan "Adepto" 75). Goalkeeper rating fixed after the test.
- **Nationality info = PnrI** (integer; 83 = "Declarado para o país", odvl 0). The mod sets it for 4,295 persons
  (Totti and Montella included). "País declarado para" is greyed in the FM21 editor - derived from the
  nationality; Pnai (Nnat ref, 67 records) is set only for other cases. Players: save byte 114 = PnrI
  (587/591 vs the patch); Italy save: 654 players 83, 925 players 0. person_builder.py writes it (not 0). The FM24
  value for 83 still has to be confirmed by an import.
- Totti's favourite person Giuseppe Giannini (perm, reason 5 "Colega de equipa") is a MOD row (Pfvp Pers 834988)
  that is not in the save. **Rule for the integration:** for list properties, start from the save rows and add the
  patch's final rows whose target is missing; scalar patch records overwrite. Never replay the patch's list ops on
  top of the save rows (they would duplicate them).
- Staff offsets from all 669 MASTER staff with ND values: NDht 41 and NDsr 42 raw (4/4, 3/3); NDfi 55 and NDda 59
  CA-shifted (3/3); goalkeeping NDgs 46, NDgh 60, NDgd 61 (x5; staff whose three values differ). Still unknown:
  NDca/NDdf/NDmn/NDtc (coaching attacking/defending/mental/tactical: 4-5 samples, candidates 53/54/56/58/62) and the
  tactical-style attributes the mod never sets (raw offsets 21, 24, 26, 27, 35-37 - property codes unknown).
- Trained-in rows the game generated (extra 255) are now kept for Phgc/Phgn (user wants them for Totti and others);
  their hgty values 3/5/6 still need an editor check.
- Re-import 2026-11-30: Totti's game-generated trained-in rows show in FM24 as Italy "3 anos entre os 0 e os 23",
  "4 anos entre os 0 e os 19", "3 Anos Entre os 15 e os 21"; Roma "3 anos entre os 15 e os 21 (ignorando os...)",
  "3 Anos Entre os 15 e os 21" (hgty 1 = 15-21; 3/5/6 = the others, exact pairing not checked).
- Zaccheroni in the FM21 EDITOR (database values): Ataque 19, Jogo Directo 12, Disciplina 16, Intensidade de
  Pressão 13, Aposta Jovens 20, Determinação 14, Fluidity 15, Hardness of training 10, Squad rotation 10,
  Avaliação 14, Avaliação de Potencial 13, Gestão de Recursos Humanos 16, Motivação 17, Tácticas 19; EVERY other
  staff attribute is 0 (unset) - coaching attacking/defending/fitness/mental/technical/tactical, GK coaching,
  Negócios, Paciência, Mind Games, Depth, Tempo, Width... The save holds a value for all of them: **the game
  generates unset staff attributes at start** (like the trained-in rows). The DB-set ones in the save: raw exact;
  CA-balanced ones off by up to +1 (NDde 15/14, NDja 15/14, NDjp 14/13; NDmm/NDmo/NDtk exact). A database-0 attribute
  cannot be told apart from a generated one in the save, so coaching attacking etc. cannot be located through him.

### Full Italy import test (user, 2026-12-04) and fixes
- **The FM24 editor renumbers created persons** in import order from its next free id (base FM24: 2002042189):
  editor 2002042189 = Mero, 2002042190 = Sívori, 2002042195 = Thuram, 2002042224 = Kolousek - our ids
  (NEW_ID_BASE) are not kept. Clubs/competitions keep their ids (nothing of ours creates clubs).
- Kolousek history (3 failures): first row stayed year 1900 - the save holds apps/goals 255 (= no data) on youth
  rows; the set of 255 failed in FM24 and every later set of that row with it. Now 255 is not written. Order (yror)
  is byte +27 of the pl_hist row (0 alone, 1/2 for two rows in a year, FM21 editor); was computed 0/1. Bytes +28/+32
  = join/leaving dates (day of year, real year; Kolousek 1/7/1995, Sparta 1/9/2000 as in the FM21 editor) - read
  but not written: the FM24 column id for them is unknown (no editor sample) and history dates must NOT get the
  +3 shift.
- Samuel's history was another player's (Lanús, Racing, Deportivo): the alignment assumed every block belongs to
  a flagged person; some owners are not flagged, so blocks drifted (Samuel's block 1254 sat 3 after his position).
  align_history is now a banded two-sided alignment (person without block: free; block without person: -1).
  Also the age check ignores year-1900 rows and allows rows from age 10 (Zambrotta at Bari aged 12). Result:
  5,841/6,251 blocks with club evidence (was 5,112); Italy rebuilt players matched by order only: 49 (was 172) -
  listed by convert_to_fm24.py for spot checks. Checked: Samuel, Montella, Totti, Zambrotta, Music, Schopp
  (Sturm Graz / Hamburg 1996-97).
- Thuram's favourite person row was empty (reason "Progenitor" = FM24 blank-row default): the target, Tigana
  2000066834, is in the 2,000,040,000-2,000,070,000 range - absent in FM24 and not re-created in this file. Rows to
  such persons (and to mod-created persons this file does not create) are now dropped (person_missing; Italy: 10).
- Sívori's second nation (PNRs) row stayed empty with info "Elegível para país": the FM24 blank PNRs row does not
  have info 0, so the mod's set (olvl info 0) cannot match. Same for every PNRs row the mod adds. Needs an FM24
  editor sample (add a second nation row, save as XML). In the save, PNRs relations hold the nation and the info
  code in "extra" (Samuel Spain 80, Sívori Argentina 0 = "Sem informação").

### Partial person-data sources (superseded 2026-11-29)
Moved verbatim from CLAUDE.md "Next steps" (2026-12-04):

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

## FM24 editor sample: second nation + history dates (Dybala, 2026-12-04)
`anexos-claude/dybala_segunda_pais_historial.xml` (user added a second nation and moved a leaving and a joining
date one day back):
- **PNRs**: add (lsop 0), then set column `nati` (Nnat + DBID). FM24 olvl = `<integer id="ntin" value="80"/>` +
  `<null id="nation"/>`: the FM21 tag `info` is `ntin` in FM24 and a blank FM24 row starts at 80 ("Elegível";
  FM21 blank = 0). The mod's sets carried olvl info 0 → all failed (Sívori). convert_to_fm24.py now renames
  info → ntin, blank 0 → 80. Second sample `dybala_segundo_pais_sem_info.xml`: info column = `ntin` (1853122926),
  `<integer id="value" value="0"/>`, set BEFORE the nation (olvl ntin 80 / null), then the nation set carries
  olvl ntin 0. The converter does the same for the mod's sets on blank rows (FM21 blank = 0 "Sem informação",
  kept: 58 rows of mod-created persons); re-created persons get ntin from the save (extra byte: 126 × 80,
  17 × 0, 2 × 85). User: for a player already declared for a nation the second-nation info hardly matters.
- **Plhs dates**: columns `join` (1785686382) and `leav` (1818583414), `<date id="value">` with the REAL date
  (Dybala 2022, FM24 base era); olvl lists `join` / `leaving`. The mod never sets them; person_builder.py
  writes them from the save (+28/+32), convert_to_fm24.py does not shift Plhs dates. Italy: 272 join / 248 leaving.
- PNRs of re-created persons now come from the save (195 persons) instead of replaying the mod's ops.
- "Itália criada com 25/25 erros" (user): the 25 changes to the Italy nation record all failed; nation ids are
  kept, so not investigated.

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

## FM24 editor sample: transfer fee and estimated value (Dybala, 2026-12-04)
`anexos-claude/dybala_valor_estimado_valor_transf.xml`:
- **Transfer fee**: Plhs column `cash` (1667330920), `<integer id="value">` = stored value (857,465 shown as
  €1,000,000, same rate as wages). person_builder.py writes the save's fee (+7) → 246 rows in Italy.
- **Valor estimado** = scalar `PbvE` (1348630085): cleared = new_value 0, odvl = the old value (Dybala 504).
  The MASTER never writes PbvE; re-created persons show ~610 in FM24 though we write nothing (set by FM24
  itself). Test file `output/fm24/italy_rebuilt_test_fm24_final.xml` (Totti, Montella, Batistuta):
  Batistuta PbvE 0 with odvl 0, Totti PbvE 0 without odvl, Montella control → user: all "Sucesso", Batistuta/Totti empty, Montella 610. convert_to_fm24.py now writes PbvE 0 (odvl 0) for every created player (ADDR dcty 2, re-created + mod-created; not promoted persons): 1,588 in Italy.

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

## FM17 save format (2026-12-05, Totti test; source `anexos-claude/Sem Título - Football Manager 17.fm`)
- Container: `02 01 fmf.` header, zlib streams (FM21: zstd). Trailer `02 01 fmf.` + zlib TOC: per file
  [name][ext][u32 off][u32 stored][u32 orig][16 bytes]; data at 18 + off, one zlib stream per file.
  game_db.dat 33 MB → 129 MB (cached in output/fm21/save_cache/fm17_game_db.dat).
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
  builds the re-created base persons. Fixed in convert_to_fm24.py (fm17_created_records). Roma: 5 of the 21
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

## FM21 save: staff record shift (2026-12-05)
- Type-1 records have `r[1]` = number of 3-byte entries (`[02][u16]`) between `r[2]` and the reputations; every
  staff offset (Nhmr 3 … NDgd 61) moves by 3 × r[1]. Before the fix those staff were read unshifted (Ancelotti
  CA 34 / PA 27, GK coaching 18, physio 19; Sarri CA 2). Patch values of the shifted staff: 22/22 right with
  the shift, 0/22 without. Italy: 11 staff fixed (Ancelotti, Sarri, Mazzarri, Terim, Donadoni, Alessio, Tesser,
  Maran, Cavasin...), Spain: 1 (Seirul.lo). r[1] = 255 (Stroppa): not decoded. FM17 staff records have no
  such block (fixed layout, 99.8% valid).
- Ancelotti's FM21 tactical-style values equal FM17's (Jogo Directo 6, Comprar 9, Profundidade 10, Dinâmica 14,
  Flexibilidade 13, Rotatividade 14, Ritmo 18, Largura 10): confirms the FM17 staff mapping (FM21 offset + 5).
- NDde is stored raw (1-20) for some staff (Ancelotti 12) and x5 for others (Zoff 100): still read as x5.
