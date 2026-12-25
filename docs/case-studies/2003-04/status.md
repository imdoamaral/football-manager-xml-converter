# Status: 2003/04

Current state and open items of the 2003/04 work. Dated findings and decisions go to the end of [log.md](log.md).
Keep this page short: update the state, move finished items to the log. Steps of a country: [new_country.md](new_country.md).

**Countries built:** Italy (pilot), Spain, Brazil. `python -m retro2003.fm24_layer <country>` →
`output/2003/fm24/<country>_fm24_final.xml`.

**Current files of the three countries (2026-12-25, last build; Brazil imported before the retired numbers, no failed change; Italy imported with them, only the 15 known reserve-team changes fail, then two numbers given back; Spain imported, only the 4 known changes of Malaga fail in the Clubs tab, then four more numbers deleted; none merged):** Spain 374,809, Italy 435,952, Brazil 213,909 records, checks 0. Retired numbers not valid in 2003/04 deleted (68). Brazil: 85 young players of FM13, 6 duplicates merged, competition history without future seasons (log, end). New in all three: careers of CM 03/04, favourite clubs
and birth dates of FM 2008, late legends deleted, alternative stadiums cleared; club lists of persons written anew; low reputations left out (log, end).
Players from CM 03/04 need 20 or more attributes and keep its CA and PA: Italy 72, Spain 67. Brazil has the CM 03/04 step: 92 players (20 or more attributes, CM 03/04's CA and PA; 634 before the user's review) and the clubs' data, 13 stadiums among them (`reference/2003/clubs/brazil.json`); its file before is
`brazil_fm24_final_before_cm0304_2026-12-24.xml`. The changes the editor refused in Spain are no longer written (`refused_records`). FM 2008's own
database is the third source of attributes; fields the merge loses are written for base persons (`fill_lost_fields`); 2003 positions kept for the
189 players whose main one FM 2008 changes. Open: possible duplicates in the retro database, not touched: Vaschuk / Vashchuk 106993, David Castedo
9350, Mohamed Sars / Sarr 837276, Alan Possado / Possato.

**Rules in force**
- Persons at a club the FM24 database lacks become free agents (`free_absent_club_persons`); CLUB CHECK must be 0
  (user 2026-12-16). Italy: 2 of the Valenzana persons have no name in the file (3266182137932848476,
  4110142666136002064), to investigate.
- Manual editor edits are captured by `python -m retro2003.editor_edits` into
  `reference/2003/manual_edits/<country>.csv` and applied last; `--no-manual-edits` leaves them out.

**Waiting for the user**
- Spain: import the current file (Barcelona should show only two retired 4s: Koeman, Guardiola), check that the 7 persons with failed changes are gone, start a new game.
- Italy: look at the stadiums of Chievo, Torino and AlbinoLeffe. The game under way is from an older file (2026-12-24):
  [in-game checklist](ingame_checklist.md) and a day-one save.
- Brazil: merge with the Empty Database and start a new game (postponed by the user). To see there: the Serie D (73 clubs
  in the file, 64 in FM24), clubs with a new stadium, legends / icons / favourites of Atletico Mineiro.
- Italy and Spain: failed changes in the Nations tab. All three: the national team's history (nothing after 2003;
  least certain: Spain's World Cup of 2022).

**Checks still open**
- Future coaches of group A: Aloisi.
- FM13 achievements, including 37 rows that differ from an FM19 row by one year.
- Mass check of the merged save (`python -m retro2003.merged_check`): person type, club / contract, squads, club lists,
  duplicates = 0.

**Open items**

| Item | Priority |
|---|---|
| Current rules on young / top players (Messi, Xavi, Iniesta): are they enough for their main attributes? (user 2026-12-22) | user |
| Attributes the port never names keep FM24's value (mostly young players it did not edit: Pique, Busquets, Alba); Messi written as a test | to decide |
| Mancini's FM19 history errors and similar checks | low |
| Vitiello rep / weight 0, disliked list (Cdsp), language / career-plan deletes (Igli Tare) | low |
| Port typos in names FM13 has right (Abruzzesse, Cacciagla, Gentillini) | low |
| Fields FM13 lacks (preferred number, second nationality, career plans): none from FM17 (user) | closed |
| FM 2008 ([format](../../formats/fm08_database.md)): check values against its editor (Totti, Delvecchio, Marcelinho Carioca) and the rows 'not used' in `output/2003/fm24/<country>_fm08_matches.md` | open |
| Young players absent from the port: Italy 12, Spain 38, Brazil 87 (`output/2003/fm24/young_absent_players.md`; user 2026-12-23: later, perhaps with their clubs created from FM 2008). To decide: who, each one's real 2003 club (FM13's first row can be a year or more late: Dede), attributes for the age. Aged 13: real birth date (Pato shows up in the game, user 2026-12-25) | after FM 2008 |
| Next countries: the same pipeline after Italy is validated | next |
| "Rest of the world" file of 2003/04, persons only, for those at clubs of countries without a file (user 2026-12-23). Today they are in no file: 4,508 base persons without an owner (`output/2003/src/unassigned_persons.txt`: Guardiola, Hierro, Batistuta, Blanco, Leboeuf...), and the Empty Database deletes at least Guardiola (1120). Part of them get an owner when their club's country is built. Needs first: the club → nation table of the 2003/04 save (`save_club_nations.json` is written by `fmretro.save_club_nations`, so far only run for 2001/02). fm24_layer never ran for `rest_of_world` | after the main countries |

**Readers (`fmretro/readers/`), left for later** (user, 2026-12-25):
- Competition names: not decoded in any of the three (FM13's `lang_db.dat` is not read).
- Not read: Algeria in CM 03/04 (the case would give such a player nation id 1; none of the chosen players has it); Algeria,
  Angola, Guinea, Guinea-Bissau, Côte d'Ivoire and Kenya in FM 2008; the club of a reserve team.

## Project goals beyond this case (user, 2026-12-25)

| Goal | Kind |
|---|---|
| Extend what can be read: the other FM versions, then the CM ones (each may have its own format; some files are encrypted) | main goal |
| Focus (user): open a version's database and extract its data, and convert it. Using another FM to correct, update or balance values is secondary and optional | direction |
| Tools on top of the readers (compare a player across versions, find missing young players) and perhaps an app over the user's own installed files | optional, future |
