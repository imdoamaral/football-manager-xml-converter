# Championship Manager 03/04: installed database

The original database (files of 2003-11-21, after the summer transfer window). Not compressed and not encrypted; every file starts
with a 12-byte header, then `[u32 count]`. Person and club ids are the ones later Football Manager versions use.

Reader: `fmretro/readers/cm0304.py` (`python -m fmretro.readers.cm0304` writes every person, club and nation to
`output/extract/cm0304/`). The 2003/04 case uses it in `retro2003/cm0304_find.py` (which players a country lacks) and
`retro2003/cm0304_reader.py` (players chosen in `reference/2003/cm0304_players/<country>.csv`).

## Persons (`people_db.dat`)

Five u32 counts at byte 12, persons from byte 28 (237,204 of 237,213 read). A record starts with `[u32 position][type]` and ends with
`[u32 position][u32 person id]`, sometimes followed by 2 bytes. Type: 1 staff, 2 player, 3 both, 4 other.

| From the start | Content |
|---|---|
| +5 | i16 x5: reputation home, current, world; CA; PA (-1 / -2 = drawn by the game) |
| +15 | u32 position in the player table |
| +20 (type 1), +97 or +113 (2), +112 or +128 (3), +29 (4) | identity block |

Identity block: `[u32 first name][u32 surname][u32 common name][u16 day, from 0][u16 year][u32 nation][caps][goals]`, second nation at +24,
position in the personality table at +43. The nation number is the position in the nation table of `server_db.dat`, whose records end with
`[u32 position][u32 nation id][00]` (150 → 776 Italy). From the nation (+16 of the
block): joined at +22 (day, year), contract flag at +44 (1 = one contract, 2 = co-ownership), club position at +75, wage at +79, contract
end at +83 (1900 = none).

Tables of fixed records, each followed by `[u32 position][u32 id]`: personality 9 bytes (1-8: adaptability, ambition, loyalty,
pressure, professionalism, sportsmanship, temperament, controversy), player 67, staff 29 (not decoded).

| Offset | Player field (1-20, 0 = not set) |
|---|---|
| 0 | not identified |
| 1-8 | goalkeeper, sweeper, defender, defensive midfielder, midfielder, attacking midfielder, striker, wing back |
| 9 | free role |
| 10-12 | right, left, centre |
| 13-23 | crossing, dribbling, finishing, heading, long shots, marking, off the ball, passing, penalties, tackling, vision |
| 24-29 | handling, aerial reach, command of area, communication, kicking, throwing |
| 30-34 | anticipation, decisions, one on ones, positioning, reflexes |
| 36-44 | first touch, technique, left foot, right foot, flair, corners, teamwork, work rate, long throws |
| 45-47 | eccentricity, rushing out, punching |
| 48-60 | acceleration, free kicks, strength, stamina, pace, jumping, leadership, dirtiness, balance, bravery, consistency, aggression, agility |
| 61-65 | important matches, injury proneness, versatility, natural fitness, determination |

Position and side are apart; FM's 14 positions are the lower of the two. Height was not found.

## Careers and clubs

- `pl_hist_index.dat` `[u32 person][u32 slot]`, `pl_hist_id.dat` `[u32 first][u32 last]` offset, `pl_hist_dt.dat` rows of 13 bytes: u16
  year (start of the season), flag, games, goals, u32 club id, u32 next. No competition.
- `server_db.dat`: names (`[u32 n][UTF-16][00 00]...[u32 position][u32 id]`; three tables: first names, surnames, common names) and
  clubs, whose records end with `[club position][team position][club id]`.

A record names people before its own names, so the names are found by the bytes in front of them (the LAST match counts):
a club's two names follow `d` (0x64) + 4 bytes + `00` + 2 bytes; a nation's follow `00 00 00 00 01 00` + 1 byte. Clubs named:
16,063 of 16,066. Algeria is not read (the first position of the nation table gets a wrong id).

## How far it agrees with the retro databases

They come from it: on 2,700 players present in both, 76 % of the attributes, about 80 % of the personality and, for CA of 130 or
more, 81 % of the CA are equal. Clubs: with no career row to compare, 165 of 177 are the same; where the career names another club for
2003, the retro follows this database in 67 % and the career in 28 %.

## Club values (`server_db.dat`)

Reader: `retro2003/cm0304_clubs.py`. Records are closed by their trailer, so the bytes after a trailer belong to the NEXT record.

- General block, before the club's two names: `[00][u32 nation]`, twice `[u8][u32 n][nickname + 00 00]` (n = 0: no text), `[u8 youth facilities][u8 youth recruitment][u8 professional status]
  [u32 average][u32 minimum][u32 maximum attendance][u8 training]`, staff lists, `[i32 balance] 00 x6 01 00 09`. Facilities 1-20, 0 = not
  known. The two youth values are FM24's Cyfb and Crcb: equal to the FM19 retro in 9 of 11 and 12 of 13 clubs. The retro databases hold the same balance in 37 of 43 Italian clubs and most attendances of Serie A and B.
- Team fields, after the previous team's `[position][team position][club id]`: `0a`, u8 last position, u16 reputation, u32 division, u32 last
  division, u32 -1, u32 stadium position.
- Stadiums: `[position][stadium id][00][u32][u32]`, two capacities that do not always agree (total and seats, or the reverse). The ids are
  FM24's.
- Not decoded: competitions, colours, rivals.
