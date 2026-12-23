# FM Retro Databases → FM 2024

Python tools that turn community **retro databases** of Football Manager (real squads of an old season) into
change files that the **FM 2024 editor** can import, one XML per country. Two databases are covered:

| Database | Source | Package | State |
|---|---|---|---|
| **2003/04** | FM23 port (63 leagues) + the original FM19 release + overlays from FM13's database and a 2007/08 retro database | `retro2003/` | current work, see below |
| **2001/02** | FM21 differential patch (`The 2001 02 DB MASTER.xml`) | `retro2001/` | Italy and Spain finished; paused |

State of the 2003/04 countries (details and open items in [docs/status.md](docs/status.md)):

| Country | File | Imported in the FM24 editor |
|---|---|---|
| Italy (pilot) | 360,757 records | yes, only small known failures left |
| Spain | 294,343 records | yes, only small known failures left |
| Brazil | 163,614 records | yes (the build before a last small fix), no failed change in persons or clubs |

Still to do for the three: the mass check of a game started on the merged database.

This is not a plug-and-play tool. It is a **reference implementation**: the record formats, version numbers and ids
were worked out for these FM versions (see [docs/](docs/)), and another version pair needs the same work.

---

## How it works

The FM editor saves a database as a list of **changes** (`<record>`: entity, property, new value). FM24 accepts
another version's changes only when they match its own format and entities, so each pipeline:

1. **Reads the sources:**
   - the retro database's XML (saved from its editor);
   - **day-one saves** (`.fm`), which hold the values a game really uses: base data the patch does not repeat,
     club lists, histories;
   - for 2003/04, also the FM13 database files and the 2007/08 retro database's XML.
2. **Combines them by field:** which source replaces, which adds, and which wins on a conflict. The rules are
   in [docs/rules/merge_rules.md](docs/rules/merge_rules.md).
3. **Writes FM24 records:**
   - record versions and the form of entity references;
   - dates shifted to FM24's 2023 start;
   - 2001/02 only: persons FM24 already has are re-created under new ids, because the editor merge refuses identity changes;
   - divisions set back to the retro season;
   - deletes of FM24-only rows (seasons after the retro year).
4. **Checks before import:** it lists the persons the merge would lose and the expected size of each league.

The user then imports the XML in the FM24 editor, merges it with the Empty Database and checks the failed changes.

## Layout

```
fmretro/        shared by both databases
                db_profile (which database: FM_DB=2003 default, or 2001; every path comes from it),
                split_fm_xml (one XML per country), readers of FM17 / FM21 / FM24 saves, person_builder
retro2003/      2003/04: fm24_layer (the build), readers of the FM19 / FM23 / FM24 saves, FM13's database and the
                2007/08 XML, history and club data, editor_edits (captures manual edits), merged_check
retro2001/      2001/02: convert_to_fm24, check_country_ids, save_club_nations, checklist and club sheets
tools/          one-off reports (FM17 overlay report, wonderkids candidates)
reference/      data the pipelines read, one folder per database
  2003/         rosters per division, nation tables, competition history exports, manual edits, captains
  2001/         rosters per division, nation tables, competition names, reference checks
docs/           status, new_country (step by step), rules, file formats, decision logs, in-game checklist
output/         generated (gitignored), one folder per database: src/ (split and readers), fm24/ (files to import)
  2003/ 2001/
anexos-claude/  local sources: retro XMLs, .fmf, saves, editor samples (gitignored)
```

Every script documents its usage in its docstring. Run them from the repository root as modules, with UTF-8
console output:

```
$env:PYTHONIOENCODING = "utf-8"
python -m retro2003.fm24_layer italy
$env:FM_DB = "2001"; python -m retro2001.convert_to_fm24 spain
```

## 2003/04 pipeline (per country)

Full commands and order: **[docs/new_country.md](docs/new_country.md)**. In short:

1. **Sources in `anexos-claude/`:** the FM23 port and FM19 original XMLs (saved from their editors), day-one saves of
   both, an FM24 save with every league, FM13's installed database and the 2007/08 XML.
2. **Reference data:** the country's divisions in `reference/2003/rosters/`, plus what only the editor shows
   (transfer / wage values, last season's competition history).
3. **Split:** `python -m fmretro.split_fm_xml <country>` → `output/2003/src/<country>.xml`.
4. **Readers:** each writes a json in `output/2003/src/` (match with FM19, identities, histories, club records,
   FM13 and 2007/08 values).
5. **Build:** `python -m retro2003.fm24_layer <country>` → `output/2003/fm24/<country>_fm24_final.xml`. Some readers
   use the first build, so it runs at least twice.
6. **Import and merge in the FM24 editor**, check the failed changes, then
   `python -m retro2003.merged_check "<day-one save>" <country>` and the
   [in-game checklist](docs/checklists/ingame_checklist_2003.md).

## 2001/02 pipeline (per country)

Set `$env:FM_DB = "2001"` first.

1. `python -m retro2001.check_country_ids <country>`: confirm only the flagged ids in the editor. Rules in
   [docs/rules/ids_confirmed.md](docs/rules/ids_confirmed.md).
2. `python -m fmretro.split_fm_xml <country>` → `fmretro.fm21_save_reader` (FM21 save) →
   `fmretro.fm21_club_history` (FM21 + FM24 saves).
3. `python -m retro2001.convert_to_fm24 <country>` → `python -m retro2001.build_checklist <country>`.
4. Import and merge in the FM24 editor, then work through `output/2001/fm24/<country>_checklist.md`.

Details: [CLAUDE.md](CLAUDE.md) (2001/02 rules) and [docs/log/retro2001.md](docs/log/retro2001.md).

## Documentation

| Where | What |
|---|---|
| [docs/status.md](docs/status.md) | current state and open items |
| [docs/new_country.md](docs/new_country.md) | generating a 2003/04 country, step by step |
| [docs/rules/](docs/rules/) | merge rules per field; confirmed ids and the minimum id standard |
| [docs/formats/](docs/formats/) | editor XML records, FM21 and FM17 save formats. FM13 / FM19 / FM23 / FM24 formats are in the docstrings of their readers |
| [docs/discussions/](docs/discussions/) | discussions and evidence behind the calibration rules |
| [docs/log/](docs/log/) | dated findings and decisions per database |
| [docs/checklists/](docs/checklists/) | in-game checks after an import |

## Limitations

- **Encrypted files:** `.fmf` editor files and some saves are encrypted. Sources are read from XMLs saved in the
  editor, from saves the readers can decode, and from FM13's database files.
- **Manual work:** some FM24-only content is deleted by hand in the editor (listed in the checklists).
- **Ids are never guessed:** nation and competition ids come from the data or are confirmed in the editor, and so
  does the next free person id in FM24.
- **Values drawn at game start** (personality 0, days in nation) are left for the game to fill.

## Adapting to other FM versions

- **Source version:** header lines, record versions, property codes (Pcti, Pnti, Plhs, Cdvi…).
- **Target version:**
  - make a minimal change file in both editors and compare the two; it reveals the creation record, the reference
    format and the list formats;
  - whenever something fails, compare editor samples: the target editor shows a *Success* column per change.
- **Ids:** confirm them in the editors.
