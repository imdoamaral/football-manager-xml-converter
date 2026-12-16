# Project status

Current state and open items. Dated findings and decisions go to the logs, newest at the end:
[log/retro2003.md](log/retro2003.md) (current work) and [log/retro2001.md](log/retro2001.md).
Keep this page short: update the state, move finished items to the log.

## 2003/04 retro DB → FM24 (current work)

**Italy (pilot):** `python -m retro2003.fm24_layer italy` → `output/2003/fm24/italy_fm24_final.xml`. Imported over the
default FM24 database, merged with the Empty Database, failed changes checked in the editor.

**Done:** the port's records in FM24 form, divisions, competition / club / player history, identity, finances,
records, legends / icons, captains, orphans, port duplicates merged, person check before import (both lists 0).
FM13 overlay: personality, positions, feet, hidden attributes, birth days, staff attributes, preferred moves,
club relations, achievements, future coaches (groups A / B / C / S; A needs FM13 staff CA / PA). Days in club / nation emptied. Last build
334,144 records (2026-12-16).

**2026-12-16:** FM13 / FM19 matches widened (birth year off by one or more, surname spellings, first-name
variants; review list `output/2003/fm24/italy_fm13_loose_matches.md`, rejections marked "REJECTED (user)" there:
Sereni, Lenzi); FM13 goalkeeper byte fixed (byte 2 = sweeper, was read as GK); after the user's import: FM13
staff values dropped for persons the file makes players (Valoti), FM13 level sets on FM24's club rows dropped
(Sicignano). Manual editor edits: `python -m retro2003.editor_edits` captures them into
reference/2003/manual_edits/<country>.csv, applied last by the layer (no csv at the moment).

**HIGH PRIORITY - manual work the file cannot do (user 2026-12-16):** persons the file puts at a club the FM24
database lacks - the club cell stays empty and their job / contract changes fail. Every build prints them (CLUB
CHECK) and writes `output/2003/fm24/<country>_absent_clubs.md`. Italy: 17 persons, all at Valenzana 6100166 (FM23
base club, absent from FM24; the port puts it in Serie C/A): Buglio (coach) and 16 players. Decide per club: create
the club in the editor, or move its persons to another club.

**Waiting for the user**
- Re-import of the 2026-12-16 Italy file: any failed change other than the known language deletes.
- Review `output/2003/fm24/fm19_loose_matches.md` (61 FM19 pairs by name + day / month; 2 marked 'check the year': Carmine Esposito, Roberto Bettega).
- Manual rule test (attribute calibration; discussed in its own session, XML fixes in another): the Roma edits in
  `anexos-claude/italy_fm24_final_roma_att.xml` were saved over an older build; to apply them, capture against
  the build being edited (`editor_edits`), or redo them over the current file.
- Earlier checks still open:
  - Totti: adaptability and empty positions 0.
  - Future coaches of group A (Aloisi, Davids): player / non-player with staff attributes.
  - FM13 achievements, including 37 rows that differ from an FM19 row by one year.
  - Pirlo: days in club / nation empty.
- Item 4 (mass check of the merged save, `python -m retro2003.merged_check`) still open:
  - check person type, club / contract, squads and club lists;
  - confirm duplicates = 0.
- `The 2007 08 DB.fmf` saved as XML in the editor: a 2007/08 overlay for positions (Mancini) and for the
  466 Italy players of 2003/04 without FM13 player data (Maldini, Montella...).

**Open items**

| Item | Priority |
|---|---|
| Legends / icons / club favourite persons: one rule for the three (FM24's Cfvp rows not decoded yet) | medium |
| National team history (Tchl) from FM24's rows; Italy 2023 history | medium |
| Mancini's FM19 history errors and similar checks | low |
| Vitiello rep / weight 0, retired numbers, disliked list (Cdsp), language / career-plan deletes (Igli Tare) | low |
| Port typos in names FM13 has right (Abruzzesse, Cacciagla, Gentillini) | low |
| Fields FM13 lacks (preferred number, second nationality, career plans): none from FM17 (user) | closed |
| Next countries: the same pipeline after Italy is validated | next |

## 2001/02 retro DB → FM24 (paused since 2026-12-06)

Italy and Spain finished and tested in game; England paused (National League North / South, next free person
id). Generation table and the remaining items: [log/retro2001.md](log/retro2001.md). The pipeline stays
reproducible with `FM_DB=2001`.

## Layout change (2026-12-15)

Scripts moved into packages (`fmretro/`, `retro2001/`, `retro2003/`, `tools/`); run them with `python -m`.
Italy 2003 and Spain 2001 rebuilt byte-identical with a fixed random seed. Docs moved from `reference/` to `docs/`.
