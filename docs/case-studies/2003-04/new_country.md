# Generating a country (2003/04)

Step by step for a new country, as done for Spain and Brazil (Italy was the pilot). Run from the repository root,
PowerShell, with `$env:PYTHONIOENCODING = "utf-8"`; `FM_DB=2003` is the default. `<FM24 save>` = a new game on the
default FM24 database with every league loaded; `<FM23 save>` = the port's day-one save. Commands on the same line do
not depend on each other and can run in parallel.

## Before

| What | Where | Without it |
|---|---|---|
| Competition and nation ids, confirmed in the editor | `COMP_NATION` / `NNAT_NATION` in `fmretro/split_fm_xml.py`; [ids_confirmed.md](ids_confirmed.md) | the split cannot run |
| Club list per division (`fm24`, `target`, `dropped`, `names`...) | `reference/2003/rosters/<country>.json` | divisions are not reconciled and several readers stop |
| The nation's id, its reputation when it is to change | `reference/2003/nations/<country>.json` | the build stops |
| 2022/23 competition history exported from the editor | `reference/2003/comp_history/<country>_2022-23.xml` | not needed with `retro2003.fm24_comp_history` (below); else the last season's rows stay, to delete by hand |

Rosters: the top divisions come from the saves' club lists, the ones below from the port's `Cdvi` records. A vacancy
is filled by a decision the json records in `_rule`, provisional until the user reviews it. Countries whose season is
the calendar year (Brazil) also need `"next_division": true`.

The competition history deletes read `output/2003/src/<country>_save_comp_history.json`, written by
`python -m fmretro.fm21_club_history "<FM21-format save>" <country> "<FM24 save>"` (Italy and Spain have it from the 2001/02
work). Without an FM21-format save: `python -m retro2003.fm24_comp_history <country>`, after the split, reads the rows from the installed
FM24 database, 2022/23 included, so that neither a save nor the editor export is needed (Brazil).

The national team's results after 2003 are read the same way, for every country and before the layer:
`python -m retro2003.fm24_national_history <country>`.

## Build

0. Optional, squads completed from the [CM 03/04 database](../../formats/cm0304_database.md), once the country has been split:
   `python -m retro2003.cm0304_find <country>` proposes the players no person of the retro can be (`output/2003/fm24/<country>_cm0304_missing.csv`;
   the doubtful ones stay out; where they are many, a similar retro person who is another player of CM 03/04, by id or birth date + name, is
   proved to be someone else: Brazil, log 2026-12-24; leave out profiles with fewer than 20 attributes in all sources) → copy the rows wanted to `reference/2003/cm0304_players/<country>.csv` →
   `python -m retro2003.cm0304_reader <country>`, then from step 1 again
   (players taken off the list: delete them from `<country>_fm13.json`, `_fm08.json` and `_fm24_relations.json` too, or they come back)
   Young players of later versions no retro database has: list them in `reference/2003/young_players/<country>.csv` (FM13 id, first club known from 2003 on,
   CA = PA - the age's gap) → `python -m retro2003.young_reader <country>`, then from step 1 again
1. `python -m fmretro.split_fm_xml <country>` (again whenever the rosters json, the CM 03/04 or young players or the splitter's rules change)
2. `python -m retro2003.fm19_match` (needs `fm19_save_persons.json`, written once by `retro2003.fm19_save_reader`)
3. `python -m retro2003.fm19_lost_fields <country>` · `python -m retro2003.fm24_identity "<FM24 save>" <country>` ·
   `python -m retro2003.fm24_identity --fm23-names <country>` · `python -m retro2003.fm24_club_history <country>` ·
   `python -m retro2003.fm24_club_records <country>`, `python -m retro2003.fm24_club_relations "<FM24 save.fm>" <country>` (in this order)
4. `python -m retro2003.fm23_save_reader <country>`
5. `python -m retro2003.fm24_layer <country>` (first build: the readers below read it)
6. `python -m retro2003.fm23_history "<FM23 save>" <country>` · `python -m retro2003.fm13_db_reader <country>`
7. `python -m retro2003.fm24_save_relations "<FM24 save>" <country>`
   (both read the FM13 json)
   FM24 save = the one with every league loaded ('Todas as ligas', 47,226 clubs), not 'Ligas Jogaveis'
   · then `python -m retro2003.fm08_db_reader <country>` (FM 2008 install; reads the FM13 json) · `python -m retro2003.fm24_db_reader` (every country at once; after the first build)
   · `python -m retro2003.fm24_club_relations --fm13 <country>` (careers of the persons in the club lists; after its first run with the save)
   · then `python -m retro2003.cm0304_history <country>` (careers of CM 03/04 for the players without a history; reads the two jsons before)
   Only with a `reference/2003/clubs/<country>.json` (stadiums, corrections): `python -m retro2003.cm0304_clubs <country>`
8. `python -m retro2003.fm24_layer <country>` (attribute repairs always; `--balance-players` adds the optional
   [player balancing](../../../extras/player_balancing/README.md))
9. When a reader (`fm13_db_reader`, `fm24_save_relations`, `fm08_db_reader`, `cm0304_history`, `fm24_db_reader`) changes, run it again for EVERY country before the next
   build: the layer reads its json and does not notice that it is old (Brazil, 2026-12-23).
10. Persons the FM13 rules leave out although FM13 has them (birth date some days or years off, two candidates): confirm each
   by full name + career (same club in the same season) and add the pair to `reference/2003/fm13_matches/<country>.csv`; then
   repeat `fm13_db_reader`, step 7 and step 8. The file's birth date stays for these persons.
11. When step 8 merges or drops persons, the FM13 data is stale and the PERSON CHECK is not 0: repeat
   `fm13_db_reader`, step 7 and step 8.

The user's own files: Italy with `--no-manual-edits --balance-players`, Spain and Brazil with `--balance-players`.

## Check before the import

- PERSON CHECK (two lists) and CLUB CHECK: 0.
- "expected clubs per division": the sizes FM24's rules ask for.
- No person shared with another country's file; review lists in `output/2003/fm24/<country>_*.md`.

## Import

1. In the FM24 editor, import `output/2003/fm24/<country>_fm24_final.xml` over the **default** database.
2. Filter Persons and Clubs by failed changes; causes seen so far are in [log.md](log.md).
3. Merge with the Empty Database, start a game, save it on day one and run
   `python -m retro2003.merged_check "<save>" <country>`.
4. Work through [ingame_checklist.md](ingame_checklist.md).
