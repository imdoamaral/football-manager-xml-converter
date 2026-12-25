# FM editor XML: record format notes (FM21 / FM24)

Working notes of the 2001/02 conversion (Git tag `retro2001-final`), where this format was decoded.

## Minimal editor samples (`xml_minimo_fm21.xml` / `_fm24.xml`, `xml_minimo_fm2x_v2.xml`)
- ADDR format identical in FM21 and FM24 (outer type 55, inner type 1). The Retro-FM-Workbench repo said nested rtype 7 — wrong, it is 1.
- Same property FourCCs in both versions: Pfna 1348890209, Psna 1349742177, Pdob 1348759394, Pnti 1349416041,
  Pcti 1348695145, PDtc 1346663523, DELE 1145392197.
- FM24 footer: `EDvb`, `EDfb`, version 3569, rule_group_version 1536, orvs/svvs 2430.
- Player history (Plhs) is verified with Candela (`teste_candela_fm24_v4.xml`): creation, name, DOB, nationality,
  contract, attributes, birth city (Pcbi `city`), favourite/disliked clubs (Pfvc/Pdsc) and full history.
  Getting the olvl rules wrong (DBID inside olvl, missing `trib`) made every season show as 1990 with blank clubs.
  Years must NOT be shifted (a −1 shift made every season display one year too high).
- `<unsigned id="id" value="nwvl"/"odvl">` tags inside new_value/odvl are optional.

## Editor behaviour
- The FM24 editor lists every change with a "Sucesso" column (Sim/Não) — the way to see which changes failed.
  The entity list cannot be sorted/filtered or copied.
- "Save as" in the FM24 editor keeps ALL records, failed ones included (only adds `<unsigned id="id">` markers and
  drops some odvl) → cannot be used to detect failures.
- The old header (svvs 2400, empty orvs, verf 24.0.0, XSvC/EdBr/EdDt) caused the "base de dados antiga" warning;
  header and footer now copied from editor-saved FM24 files.

## FM24 editor sample: second nation + history dates (Dybala, 2026-12-04)
`anexos-claude/dybala_segunda_pais_historial.xml` (user added a second nation and moved a leaving and a joining
date one day back):
- **PNRs**: add (lsop 0), then set column `nati` (Nnat + DBID). FM24 olvl = `<integer id="ntin" value="80"/>` +
  `<null id="nation"/>`: the FM21 tag `info` is `ntin` in FM24 and a blank FM24 row starts at 80 ("Elegível";
  FM21 blank = 0). The mod's sets carried olvl info 0 → all failed (Sívori). the 2001/02 converter now renames
  info → ntin, blank 0 → 80. Second sample `dybala_segundo_pais_sem_info.xml`: info column = `ntin` (1853122926),
  `<integer id="value" value="0"/>`, set BEFORE the nation (olvl ntin 80 / null), then the nation set carries
  olvl ntin 0. The converter does the same for the mod's sets on blank rows (FM21 blank = 0 "Sem informação",
  kept: 58 rows of mod-created persons); re-created persons get ntin from the save (extra byte: 126 × 80,
  17 × 0, 2 × 85). User: for a player already declared for a nation the second-nation info hardly matters.
- **Plhs dates**: columns `join` (1785686382) and `leav` (1818583414), `<date id="value">` with the REAL date
  (Dybala 2022, FM24 base era); olvl lists `join` / `leaving`. The mod never sets them; person_builder.py
  writes them from the save (+28/+32), the 2001/02 converter does not shift Plhs dates. Italy: 272 join / 248 leaving.
- PNRs of re-created persons now come from the save (195 persons) instead of replaying the mod's ops.
- "Itália criada com 25/25 erros" (user): the 25 changes to the Italy nation record all failed; nation ids are
  kept, so not investigated.

## FM24 editor sample: transfer fee and estimated value (Dybala, 2026-12-04)
`anexos-claude/dybala_valor_estimado_valor_transf.xml`:
- **Transfer fee**: Plhs column `cash` (1667330920), `<integer id="value">` = stored value (857,465 shown as
  €1,000,000, same rate as wages). person_builder.py writes the save's fee (+7) → 246 rows in Italy.
- **Valor estimado** = scalar `PbvE` (1348630085): cleared = new_value 0, odvl = the old value (Dybala 504).
  The MASTER never writes PbvE; re-created persons show ~610 in FM24 though we write nothing (set by FM24
  itself). Test file `italy_rebuilt_test_fm24_final.xml` (Totti, Montella, Batistuta):
  Batistuta PbvE 0 with odvl 0, Totti PbvE 0 without odvl, Montella control → user: all "Sucesso", Batistuta/Totti empty, Montella 610. the 2001/02 converter now writes PbvE 0 (odvl 0) for every created player (ADDR dcty 2, re-created + mod-created; not promoted persons): 1,588 in Italy.
- **Order of the records**: a row of another entity that names a person (club favourites `Cfvp` / `Cdsp`) loses him when the file deletes the person or changes his type from non-player to player. Delete such a row before those records and add it again after them; a set (lsop 1) with the old person in its `olvl` fails. That holds inside one file; after a merge with a database that deletes the persons, such deletes had no effect in the game (2026-12-24). Safer: clear the list (lsop 3) and write every row that stays, at the end of the file.
