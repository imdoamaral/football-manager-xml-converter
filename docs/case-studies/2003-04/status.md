# Status: 2003/04

Current state and open items of the 2003/04 work. Dated findings and decisions go to the end of [log.md](log.md).
Keep this page short: update the state, move finished items to the log. Steps of a country: [new_country.md](new_country.md).

**Italy (pilot):** `python -m retro2003.fm24_layer italy` → `output/2003/fm24/italy_fm24_final.xml`. Imported over the
default FM24 database, merged with the Empty Database, failed changes checked in the editor.

**Done:** the port's records in FM24 form, divisions, competition / club / player history, identity, finances,
records, legends / icons, captains, orphans, port duplicates merged, person check before import (both lists 0).
FM13 overlay: personality, positions, feet, hidden attributes, birth days, staff attributes, preferred moves,
club relations, achievements, future coaches (groups A / B / C / S; A needs FM13 staff CA / PA). FM07-08 overlay
for the groups FM13 lacks (Maldini, Nedved, Panucci...). Height / weight of created persons without one: FM07-08, else
FM13. Days in club / nation emptied. Last build 360,757 records (2026-12-22), with `--no-manual-edits` (user: the
original database's values only): the 2,814 values captured from the editor are not applied; the 6 hand-checked
weights and the FM13 / FM07-08 overlays are.

**Italy, balanced build (`--no-manual-edits --balance-players`; 2026-12-23; merged with the Empty Database and a game started by the user 2026-12-24, no new failure in persons; next: [in-game checklist](ingame_checklist.md)):** same pipeline as Spain (rule of thirds v4, CA / PA rules, full-name matches,
FM24's favourite clubs written), `--no-manual-edits`, 384,933 records, checks 0; previous file:
`italy_fm24_final_before_calibration_2026-12-23.xml`.

**Spain (2026-12-23):** calibrated build, rule of thirds v4 + CA / PA rules on every player (`--balance-players`, the optional
[player balancing](../../../extras/player_balancing/README.md); changes in `output/2003/fm24/spain_balancing.csv` / `.md`), 308,570 records (sixth balanced build, 34 more persons matched to FM13 one by one; since the fourth: drawn PA of 6 created persons left empty, Arrieta CA 45, attributes missing in the file from the anchor; FM13 / FM07-08 matched by full name too; FM24's favourite / disliked clubs written for the persons the Empty Database deletes), original values only (the user's manual edits not
used, user), not imported yet. Before it (2026-12-22): `spain_fm24_final_before_calibration_2026-12-23.xml`, 294,343 records, PERSON / CLUB CHECK 0, division sizes
20 / 22 / 20x2 / 18x5. Imported by the user but for the last fix (see "Waiting for the user").

**Brazil (eighth build, Pato's CA / PA set; the seventh: 40 more persons matched to FM13 one by one, 2026-12-23; `--balance-players`):** `output/2003/fm24/brazil_fm24_final.xml`, 175,650 records, PERSON / CLUB CHECK 0, divisions
20 / 20 / 20; attribute repairs and player balancing (12,216 values; `brazil_balancing.md`); not imported yet. Previous file:
`brazil_fm24_final_before_pato_2026-12-23.xml`; the second build was imported by the user with no failed change. Division list for review: `output/2003/fm24/brazil_divisions.md` (PROVISIONAL: 5 clubs of the Serie C are filled in).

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
- Brazil: merge with the Empty Database and a new game; the 5 filled Serie C clubs to confirm; 8 possible
  duplicate pairs (log); nation 1651's transfer / wage values from the editor (reference/2003/nation_tables/brazil.json -
  without it the nation tables and the Tchl deletes are skipped); export of the 2022/23 competition history; Serie D
  and state championship sizes (not readable from the saves).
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
- FM07-08 overlay done (`python -m retro2003.fm0708_reader <country>`, then the build): fills the groups FM13 has
  no value for; Italy 278 persons (positions 264, feet 258, hidden 260, moves 157, personality 45, staff 3).
  Its 98 pairs by surname + birth date (`output/2003/fm24/italy_fm0708_matches.md`) accepted by the user
  2026-12-16; a wrong one found later: mark it REJECTED there and rerun the reader.
- Earlier checks still open:
  - Future coaches of group A: Aloisi (Totti, Pirlo and Davids ok, user 2026-12-22).
  - FM13 achievements, including 37 rows that differ from an FM19 row by one year.
- Item 4 (mass check of the merged save, `python -m retro2003.merged_check`) still open:
  - check person type, club / contract, squads and club lists;
  - confirm duplicates = 0.

**Open items**

| Item | Priority |
|---|---|
| Current rules on young / top players (Messi, Xavi, Iniesta): are they enough for their main attributes? (user 2026-12-22) | user |
| Attributes the port never names keep FM24's value (mostly young players it did not edit: Pique, Busquets, Alba); Messi written as a test | to decide |
| Legends / icons / club favourite persons: one rule for the three (FM24's Cfvp rows not decoded yet) | medium |
| National team history (Tchl): 2004-2018 deletes written, check them in the next import; later tournaments; Italy 2023 history | medium |
| Mancini's FM19 history errors and similar checks | low |
| Vitiello rep / weight 0, retired numbers, disliked list (Cdsp), language / career-plan deletes (Igli Tare) | low |
| Port typos in names FM13 has right (Abruzzesse, Cacciagla, Gentillini) | low |
| Fields FM13 lacks (preferred number, second nationality, career plans): none from FM17 (user) | closed |
| **FM 2008 (original game), complete database** ([format](../../formats/fm08_database.md)): since 2026-12-23 third source of attributes, for players neither FM13 nor the 2007/08 XML has, with 10 or more of the 36: Italy 505, Spain 527, Brazil 287; attributes only, not CA / PA. The three files were rebuilt with it and with the corrected pairs: Italy imported, merged and in a game (user 2026-12-24); **import Spain and Brazil** (the previous Spain and Brazil files hold data of other persons; Italy's of four). Still open: values against the FM 2008 editor (Totti, Delvecchio, Marcelinho Carioca), rows 'not used' in `output/2003/fm24/<country>_fm08_matches.md` | **next step: import Spain, Brazil** |
| Young players absent from the port: Italy 12, Spain 38, Brazil 87 (`output/2003/fm24/young_absent_players.md`; user 2026-12-23: later, perhaps with their clubs created from FM 2008). To decide: who, each one's real 2003 club (FM13's first row can be a year or more late: Dede), attributes for the age. Aged 13: real birth date if Pato shows up in the game, else 1989-06-30 | after FM 2008 |
| Next countries: the same pipeline after Italy is validated | next |
| "Rest of the world" file of 2003/04, persons only, for those at clubs of countries without a file (user 2026-12-23). Today they are in no file: 4,508 base persons without an owner (`output/2003/src/unassigned_persons.txt`: Guardiola, Hierro, Batistuta, Blanco, Leboeuf...), and the Empty Database deletes at least Guardiola (1120). Part of them get an owner when their club's country is built. Needs first: the club → nation table of the 2003/04 save (`save_club_nations.json` is written by `fmretro.save_club_nations`, so far only run for 2001/02). fm24_layer never ran for `rest_of_world` | after the main countries |
