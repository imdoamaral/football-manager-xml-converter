# FM XML Converter

Python scripts that split a Football Manager XML patch file by country and convert it between FM versions. Built for the FM 2001/02 retro database (FM 2021 → FM 2024), but the approach generalises to any FM version pair.

This is not a plug-and-play tool — it is a **reference implementation**. The scripts are the contribution; adapting them to a different version pair requires rediscovering record formats, version numbers and IDs specific to your FM versions (see `CLAUDE.md`).

---

## Scripts

| Script | What it does |
|---|---|
| `split_fm_xml.py <country>` | Streams the FM 2021 master patch and writes `output/fm21/<country>.xml` with the records of that country's persons, clubs and competitions (including `ADDR` creation records). |
| `fm21_save_reader.py "<FM21 save>" <country>` | Reads the persons of the country file from an FM 2021 save (`.fm`, mod database loaded): base data + the mod's changes (attributes, personality, positions, contract, career history…) → `output/fm21/<country>_save_persons.json`. |
| `fm21_club_history.py "<FM21 save>" <country> ["<FM24 save>"]` | Club league history ("Historial") from the FM 2021 save; with an FM 2024 save, also each club's FM 2024-only rows → `output/fm21/<country>_save_club_history.json`. |
| `person_builder.py` | Writes FM 2021 base persons as new persons (FM 2021 patch format) from the save JSON; used by the converter. |
| `convert_to_fm24.py <country>` | Converts the country file to `output/fm24/<country>_fm24_final.xml` for the FM 2024 editor (see below). `--auto-deletes` also deletes some FM24-only competition-history/legend rows (off by default). |
| `build_checklist.py <country>` | `output/fm24/<country>_checklist.md`: what to check and delete by hand in the FM 2024 editor after importing. |
| `build_club_sheets.py <country>` | `output/fm24/<country>_club_sheets.md`: one sheet per club of the playable divisions (the mod's changes + expected squad) to compare the FM 2021 and FM 2024 editors side by side. |

## Workflow per country

1. Confirm in the FM 2021 editor the minimum IDs: nation + divisions 1–3 + main cup (never guess IDs). Pick a range of new person ids that is free in the FM 2024 editor (`reference/ids_confirmed.md`).
2. Saves (put them in `anexos-claude/`):
   - **FM 2021**: start a game with the retro database and save it on day one.
   - **FM 2024**: start a game on the standard FM 2024 database with the country's league loaded and save it on day one.
3. `python split_fm_xml.py <country>`
   → `python fm21_save_reader.py "<FM21 save>" <country> --uids-file output/fm21/unassigned_persons.txt` (nationality of persons the patch gives no club/nationality)
   → `python split_fm_xml.py <country>` again
   → `python fm21_save_reader.py "<FM21 save>" <country>`
   → `python fm21_club_history.py "<FM21 save>" <country> "<FM24 save>"`
   → `python convert_to_fm24.py <country>` → `python build_checklist.py <country>` (→ `build_club_sheets.py`).
4. Import `<country>_fm24_final.xml` in the FM 2024 editor (check the *Success* column), then merge as usual (Empty Database + the country `.fmf`), check the league sizes and a few squads, then work through the checklist.

## What the converter does (FM 2021 → FM 2024)

- **Record format**: version 3569, header/footer as saved by the FM 2024 editor; entity references become `<large>` uid + `DBID` (no `DBID` in old-value blocks); `is_client_field` kept only where FM 2024 keeps it (creation records, person deletes, legends/icons).
- **FM 2021 base persons → new persons**: FM 2024 editor merges reject identity changes (name, birth date, nationality) on persons that already exist, so every FM 2021 base person alive in the save is re-created under a new id with its full FM 2021 data (from the save) plus the mod's changes. Every reference to them is moved to the new id; a CSV maps old → new ids.
- **Mod-created persons**: copied with their `ADDR` creation record (players and staff such as managers); creation records go first in the file so relations between created persons resolve.
- **Person deletes**: applied for persons the mod really deletes (delete flag + deleted in the save); their other changes are dropped.
- **Player history**: FM 2024 list format (`trib` field); built from the save when the mod's own operations would not reproduce it; club set last in each row (an absent club then only blanks that cell).
- **Club league history**: the FM 2024 rows the FM 2021 history lacks (seasons 2021–2023, rows the mod cuts) are deleted exactly as FM 2024 stores them, read from the FM 2024 save — a few hundred changes per country instead of rebuilding the lists.
- **Divisions**: clubs the mod does not move are set back to their FM 2021 division (`reference/rosters/<country>.json`), so league sizes match the mod.
- **Nation transfer/wage tables**: converted to FM 2024's stored values (`reference/nation_tables/`).
- **Dates**: the mod shifts person dates +19 years so FM 2021's 2020 start represents 2001; the converter adds +3 years for FM 2024's 2023 start.
- **Club relations**: favourite/disliked person rows are applied as the mod writes them (no clear).

## Limitations

- **Manual deletes**: FM 2024-only content outside club league history (competition history 2021–2023, newer legends/icons, changed legend ratings) is listed in the checklist and deleted by hand.
- **Values generated at game start**: the FM 2021 save holds some values the game draws at start (e.g. personality attributes that are 0 in the database); they are copied as they are.
- **Not written**: hair length (numbering differs), game-generated wages and trained-in rows; estimated value is cleared for created players.
- **Relations to persons outside the country file**: rows naming a person another country's file creates are not resolved yet.
- **Competition record display**: some competition records (e.g. all-time top scorer) may show current-era players. Cosmetic.
- **Not automatic**: nation and competition IDs must be confirmed in the FM editor for each country.
- **Not handled yet**: award history shared by all countries (Ballon d'Or etc.), competition and cup history from the saves.

---

## Adapting for other FM versions

**From the source FM (FM X):** header lines, record version numbers, FourCC property IDs (Pcti, Pnti, Plhs, Cdvi…), free-agent team ID.

**From the target FM (FM Y):** create a minimal patch in both editors (one new player with name, date of birth, nationality, club contract, one attribute and one history row; one new manager) and diff them — this reveals the creation record, reference format and list formats. Then compare editor samples whenever something fails: the FM Y editor shows a *Success* column for every change.

**Nation and competition IDs:** must be confirmed in the FM X editor — never guess.

---

## Contributing

`CLAUDE.md` holds the full context behind design decisions: confirmed IDs for nations and competitions, record formats verified in both editors, test results and next steps. Read it before extending the scripts or adding a new country or FM version.

Bugs and improvements welcome via issues or PRs.
