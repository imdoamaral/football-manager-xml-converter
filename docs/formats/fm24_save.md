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
| `table_24.dat` | teams: `[u32 position][u32 id][u32 id]` |
| `table_25.dat` | competitions: same form |
| `table_37.dat` | league history of every team: 40 bytes per season |
| `table_45` | club records, legends and icons |

It has the club behind each history row, which a save of a new game has not: prefer it for club history.

Readers and evidence: `retro2003/fm24_identity.py`, `fm24_save_relations.py`, `fm24_club_history.py`, `fm24_club_records.py`.
