# FM 2008: installed database

Same container as [FM13's](fm13_database.md): `data/db/800/*.dat` (game as released) and
`data/updates/update-802/db/802/*.dat` (patch 8.0.2) = `02 01 "tad."` + 3 bytes + one zlib stream, not encrypted. The
`pl_hist_*` files (players' careers) are not compressed: `pl_hist_index.dat` = u32 count at byte 9, then `[u32 person][u32 slot]`;
`pl_hist_id.dat` = from byte 9, `[u32 first][u32 last]` row offset per slot; `pl_hist_dt.dat` = from byte 9, rows of 22 bytes: u16 year, flag,
appearances, goals (u8 each), i32 fee, u32 club, u8, i32 and u32 order. Checked on Totti (Roma, 1992-2006). `non_pl_hist_*` (staff) not decoded.

Reader: `fmretro/readers/fm08.py` (`python -m fmretro.readers.fm08` writes every person, club and nation to `output/extract/fm08/`;
`retro2003/fm08_db_reader.py` pairs them with the 2003/04 case). Person ids are the ones later versions use.

## Names (`server_db.dat`)

Entries `[00][u32 n][n UTF-16 characters][00 00][extra][u32 position][u32 id]`; three tables: first names, surnames, common
names. The id comes once here, twice in FM13.

## Persons (`people_db.dat`)

`[u32 first][u32 surname][u32 common][u32 n][n UTF-16 characters + 00 00 when n > 0][00 00][u16 day][u16 year]`, day from 0; 1900 =
unknown. From the birth date: +7 nation, +15 caps, +28 club, +38 position in the personality table (u32 but for the caps). The
record ends with `[00][flag][u32 person position][u32 person id]`.

Before the names of a player: `[u32 person position][02][i16 x5: reputation current, home, world, CA, PA][u32 position in the
player table]`, weight at +40 and height at +42 (u16), preferred moves at +95 (u64, the bits of FM21's save). Of a non-player: `[u32 person position][01][u16 x5: reputations, CA, PA]`.
Relations, 80 to 200 bytes after the birth date: `[00 19][squad number][00 x5][01][u8 n]`, then n rows
`[table][kind][level][extra][u32 position]`: (1, 3) favourite club, (1, 4) disliked club, table 3 = persons. As FM13's without the reason
byte. The position is the club's: in `server_db.dat` every club record ends with `[u32 position][u32 club id]`, followed by the next
one's `[00][u32 nation, FFFFFFFF = none]`; the reader walks both ways from a known club (Roma 780 = 1100; 23,393 clubs).

A player the patch retired has no attributes in 802; the release database (800) still has them.

Three tables follow the persons, each `[u32 count]` + records + `[u32 position][u32 person id]` after each record:

| Table | Record | Content |
|---|---|---|
| Personality | 9 bytes | 1-8 as FM13 |
| Player | 81 bytes | below, 1-20, 0 = none |
| Staff | 41 bytes | the offsets of FM13's staff record; goalkeeping (28), 33 and 39 had no value to compare |

| Offset | Player field |
|---|---|
| 1, 13-25 | goalkeeper; DL, DC, DR, DM, ML, MC, MR, AML, AMC, AMR, ST, WBL, WBR |
| 2-12 | not identified; they look like positions and sides kept apart |
| 26-36 | crossing, dribbling, finishing, heading, long shots, marking, off the ball, passing, penalties, tackling, vision |
| 37-42, 46, 48, 58-60 | goalkeeping |
| 44, 45, 47, 49, 50 | anticipation, decisions, positioning, first touch, technique |
| 51, 52 | left foot, right foot |
| 53-57 | flair, corners, teamwork, work rate, long throws |
| 61-67 | acceleration, free kicks, strength, stamina, pace, jumping, leadership |
| 68, 71, 74, 75, 76 | dirtiness, consistency, important matches, injury proneness, versatility |
| 69, 70, 72, 73, 77-80 | balance, bravery, aggression, agility, natural fitness, determination, composure, concentration |

## How the fields were found

A retro database for 2007/08, saved as XML for FM24, has the same person ids. For each property, the byte that equals the XML's value
most often was taken: 81-97 % for the right one, far less for any other. The rest are the values that XML's author changed. This works
whenever a later file was built on the database being read.

## Names of clubs and nations, teams (`server_db.dat`)

Strings are `[u32 n][n UTF-16 characters][00 00]`; a name is followed by the short name. A record also names people, before its
own name, so the name is found by the bytes in front of it:

- **Club:** `ff 00 00 6c 07 00 00` + 2 bytes, then the name. Record: `[..][u32 position][u32 club id]`.
- **Nation:** `00 00 00 00 00 01 00 00`, then the name; `[u32 position][u32 nation id][00]` follows it. A person's nation is the
  position. All 223 ids found have the same name in FM13; Algeria, Angola, Guinea, Guinea-Bissau, Côte d'Ivoire and Kenya are not
  read.
- **Team:** `[u32 position][u32 team id]`. The person's "club" at +28 from the birth date is a team position; a first team has its
  club's id.
