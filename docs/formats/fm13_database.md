# FM13: installed database

The FM13 save is encrypted (container `afe.`), but the game's own database is not: `data/db/<version>/*.dat` =
`02 01 "tad."` + 3 bytes + one zlib stream. It holds every person, with no pruning.

Found on Totti, Pirlo and Del Piero, then checked against the FM19 save over 1,900 to 3,100 matched persons and confirmed in the FM13
editor.

## Names (`server_db.dat`)

Entries `[00][u32 n][n UTF-16 characters][00 00][extra]` followed by `[u32 position][u32 id][u32 id]`. Three tables in this
order: first names, surnames, common names. Persons point at the position.

## Persons (`people_db.dat`)

`[u32 first][u32 surname][u32 common][u32 L][L UTF-16 characters + 00 00][u16 day][u16 year]`; the day counts from 0. After the birth
date: +7 nation (u32), +11 position in the personality table (u32).

- **Personality:** 9 bytes, then the person's id: `[0]` adaptability, ambition, loyalty, pressure, professionalism,
  sportsmanship, temperament, controversy.
- **Player:** 70 bytes, then the person's id. Scale 1-20, 0 = none.

  | Offset | Field |
  |---|---|
  | 1 | goalkeeper |
  | 2 | sweeper (no FM24 position) |
  | 3-15 | DL, DC, DR, DM, ML, MC, MR, AML, AMC, AMR, ST, WBL, WBR |
  | 40, 41 | left foot, right foot |
  | 57, 60, 63, 64, 65 | dirtiness, consistency, important matches, injury proneness, versatility |

The other attributes, height, weight, ability, staff attributes and career (`pl_hist_*.dat`) are described in the functions of
`fmretro/readers/fm13.py`. `python -m fmretro.readers.fm13` writes every
person to `output/extract/fm13/persons.json` (about 410,000 persons, 380 MB). A negative PA is one the game draws.

Trap: byte 2 (sweeper) was first read as goalkeeper. Bonucci with 19 and Nesta with 14 gave it away.

## Names of clubs and nations, teams (`server_db.dat`)

Strings are `[u32 n][n UTF-16 characters][00 00]`; a name is followed by the short name. Clubs and nations are tables with the
usual trailer `[u32 position][u32 id][u32 id]`; a person's nation is the position in the nation table, and a nation's name comes
after `00 00 00 00 01 00 00 00` (people of the nation come first). The contract's team position
(`[u32 person position][u32 team position][u8 job]`) points at a team table; a first team has its club's id. Competition names are
not in the `tad.` + zlib files; `lang_db.dat` is not decoded.
