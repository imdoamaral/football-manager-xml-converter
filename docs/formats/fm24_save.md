# FM24: save and installed database

Used to know what the target already has: which persons, clubs and rows a change file will meet.

## Save (.fm)

Container as [FM21](fm21_save.md).

- **Identity:** `[u32 first name][00][u32 surname][00][u32 common name][00][u32 length][full name][u16 day][u16 year]`. From the birth date:
  +9 nation position, +17 to +24 personality, +25 birth city position. Checked on 754 persons against an FM21 save:
  nationality 752, birth city 741, names 733.
- **Relations:** at identity +33, `[01][u8 n]`, then 16 bytes per row: `[u32 position][u32 0][u16 reason][u8 table][u8 kind][u8 level][u8 extra][00][ff]`.
  Table 1 = clubs (kind 3 favourite, 4 disliked). The level is **signed**; extra 255 = drawn by the game.
- **Club job of non-players:** contract with the team position at +47 and the job code at +59 (`fmretro/fm24_save_reader.py`).
- Not decoded: ethnicity, hair and skin offsets; the link from a person to the achievements.

## Installed database (`data/database/db/<version>/`)

`server_db.dat` = 8 bytes + an `fmf.` container like a save's:

| Inner file | Content |
|---|---|
| `table_3.dat` | clubs: same form. Favourite / disliked persons inside the club's record, 16 bytes a row: `[i32 person position, -1 = not linked][4 bytes][u8 reason][00][03][u8 1 favourite, 2 disliked][u8 level][u8 0x4f permanent, 0 not][u8 may name something][ff]`; rival clubs `[u32 club position][4 x 00][2 bytes][01][05][u8 level][2 bytes][ff]` (equal to the editor's 25 + 12 rows of Barcelona; unlinked rows are not shown) |
| `table_22.dat` | stadium moves and temporary grounds: 79 bytes each from byte 13, `[00][u32 team position][u32 stadium][u32 new stadium][2 x (u16 day, u16 year)]`, +25 type, +26 u32 temporary ground |
| `table_24.dat` | teams: `[u32 position][u32 id][u32 id]` |
| `table_9.dat` | nations; before the nation's trailer: `[u8 20][20 x u32 transfer values][u8 20][20 x u32 weekly wages]` by reputation band (NTRv / NWGv, the values an `olvl` must name) |
| `table_21.dat` | stadiums: same form; then `[00][u32 capacity][u32 seats][u32 expanded capacity]` of the next one |
| `table_25.dat` | competitions: same form |
| `table_26.dat` | competition history, 69 bytes a row from byte 15: the 55 of the save, `[u32 position][u32 id][u32 id]`, 2 bytes (`retro2003/fm24_comp_history.py`) |
| `table_34.dat` | national team results: `[u32 competition][u32 team][u16 start year][u16 end year][u32 stage][u32 second stage][u8 won][u8 how][u32 competition qualified for][u8 group position][u32 opponent]`, positions, then `[u32 position][u32 id][u32 id]` (`retro2003/fm24_national_history.py`) |
| `table_extra_3.dat` | one record per club, in position order; retired numbers: `[u8 count]` + rows `[u8 number][u32 person position, ffffffff = none][u8 reason]`, sorted by number, which can repeat (Barcelona has two 4s) (`Cren` in the editor XML: `rsnn`, `rsnp`, `rsnr`) |
| `table_23.dat` | stages (`stgn`), 14 bytes a row from byte 15: `[u32 position][u32 id][u32 id]`, 2 bytes |
| `table_37.dat` | league history of every team: 40 bytes per season |
| `table_45` | club records, legends and icons |

After a team's trailer in `table_24` come the fields of the NEXT team: +12 `0a`, +14 last position, +15 u16 reputation, +17 division, +21 last
division, +29 stadium (table positions). Counted from the trailer's first byte. Checked on the 2022/23 table of the Italian clubs.

History of every person, by person id (`installed_history` in `retro2003/fm24_club_relations.py`): `pl_hist_*.dat` = seasons as a player,
`non_pl_hist_*.dat` = jobs. All start with 8 bytes; `_index` and `_dt` are then zstd (several frames), `_id` is raw.
- `_index`: `[u32 count]`, then `[u32 person id][u32 slot]`; slot -1 = none; a person can have several slots (one per job).
- `_id`: per slot `[u32 first][u32 last]`, byte offsets of the first and last row in `_dt`.
- `pl_hist_dt`, 44 bytes a row: `[u16 year][u16 year]`, apps at 5, goals at 6 (255 = unknown), `[u32 club id]` at 11.
- `non_pl_hist_dt`, 24 bytes a row: `[u32 club id][u16 day][u16 year]` start, `[u16 day][u16 year]` end (1900 = none), job, next offset.
Old players often have only their later jobs here: a missing season does not prove that he never played for the club.

`basic_people_db.dat` and `people_db.dat` are 8 bytes + one zstd stream. The first one gives person position → id (`[u32 position][u32 id][u32 id]`,
658,010 persons); the names are read from a save, by id.

It has the club behind each history row, which a save of a new game has not: prefer it for club history.

Readers and evidence: `retro2003/fm24_identity.py`, `fm24_save_relations.py`, `fm24_club_history.py`, `fm24_club_records.py`, `fm24_club_relations.py`.

## Installed database: `people_db.dat` (`retro2003/fm24_db_reader.py`, 2026-12-24)

8 bytes + zstd (several frames, about 400 MB). A person's record ends with `[u32 position][u32 id][u32 id]`; position = the one of `basic_people_db.dat`.

| Part | Layout |
|---|---|
| Player | `[u32 position][02]`..., marker `10 27 00 00 10 27`: weight u16 at +15, height u16 at +17 |
| Staff | `[u32 position][01][u16 n][n x 3 bytes][u16 x5: reputations, CA, PA]`; attributes in FM13's order, 22 + 3n + FM13's offset; goalkeeping coaching is split in three there and not identified |
| Identity | `[u32 first][00][u32 surname][00][u32 common][00][u32 n][UTF-8 full name][u16 day][u16 year]` = p; ethnicity p+5, hair colour p+6, hair length p+7, skin p+8 (255 = not set), personality p+17 to p+24 |
| Preferred number | after the relation rows (p+33 `[01][u8 n]`, n x 16 bytes): `[squad number][00][ff][01][preferred number, ff = none]` |

Hair colour has another scale than FM19's: FM24 = 2 x old + 5 (1-6 → 7-17).
