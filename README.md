# FM Retro Databases → FM 2024

Python tools that turn community **retro databases** of Football Manager (real squads of an old season) into
change files that the **FM 2024 editor** can import, one XML per country. Two databases are covered:

| Database | Source | Package | State |
|---|---|---|---|
| **2003/04** | FM23 port (63 leagues) + the original FM19 release (validation) + FM13's database (late overlay) | `retro2003/` | current work: Italy is the pilot |
| **2001/02** | FM21 differential patch (`The 2001 02 DB MASTER.xml`) | `retro2001/` | Italy and Spain finished; paused |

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
   - for 2003/04, the FM13 database files as well.
2. **Combines them by field:** which source replaces, which adds, and which wins on a conflict. The rules are
   in [docs/rules/merge_rules.md](docs/rules/merge_rules.md).
3. **Writes FM24 records:**
   - record versions and the form of entity references;
   - dates shifted to FM24's 2023 start;
   - persons FM24 already has are re-created under new ids, because the editor merge refuses identity changes;
   - divisions set back to the retro season;
   - deletes of FM24-only rows (seasons after the retro year).
4. **Checks before import:** it lists the persons the merge would lose and the expected size of each league.

The user then imports the XML in the FM24 editor, merges it with the Empty Database and checks the failed changes.

## Layout

```
fmretro/      shared library
              db_profile (which database: FM_DB=2003 default, or 2001), readers of FM17/FM21/FM24 saves,
              save tables, person_builder (writes persons as patch records)
retro2003/    2003/04: fm24_layer (the build), readers of the FM19 / FM23 / FM24 saves and FM13's database,
              history and club checks, merged_check (mass check of the merged save)
retro2001/    2001/02: split_fm_xml, convert_to_fm24, check_country_ids, checklist and club sheets
tools/        one-off reports (FM17 overlay report, wonderkids candidates)
reference/    data the pipelines read: rosters per division, nation tables, competition names
              (2001/02 at the top, 2003/04 in reference/2003/)
docs/         status, rules, file formats, decision logs, in-game checklists
output/       generated (gitignored): output/2003/{src,fm24}, output/fm21, output/fm24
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

1. **Sources in `anexos-claude/`:**
   - the FM23 port XML and the FM19 original XML (saved from their editors);
   - day-one saves of both, and an FM24 save with every playable league;
   - FM13's installed database.
2. **Readers:** each writes a json in `output/2003/src/`:
   - persons of the FM19 save (`retro2003.fm19_save_reader`) and of the FM23 save (`retro2003.fm23_save_reader`);
   - the FM19 ↔ FM23 match (`retro2003.fm19_match`);
   - pre-2003 history (`retro2003.fm23_history`);
   - FM24 identities (`retro2003.fm24_identity`), club history and records (`retro2003.fm24_club_history`,
     `retro2003.fm24_club_records`);
   - FM24 relations and jobs (`retro2003.fm24_save_relations`);
   - FM13 data (`retro2003.fm13_db_reader`).
3. **Build:** `python -m retro2003.fm24_layer <country>` writes `output/2003/fm24/<country>_fm24_final.xml`.
4. **Import and merge in the FM24 editor**, then:
   - check the failed changes;
   - start a game and save it on day one;
   - run `python -m retro2003.merged_check "<save>" <country>`;
   - work through [docs/checklists/ingame_checklist_2003.md](docs/checklists/ingame_checklist_2003.md).

## 2001/02 pipeline (per country)

1. `python -m retro2001.check_country_ids <country>`: confirm only the flagged ids in the editor. Rules in
   [docs/rules/ids_confirmed.md](docs/rules/ids_confirmed.md).
2. `python -m retro2001.split_fm_xml <country>` → `fmretro.fm21_save_reader` (FM21 save) →
   `fmretro.fm21_club_history` (FM21 + FM24 saves).
3. `python -m retro2001.convert_to_fm24 <country>` → `python -m retro2001.build_checklist <country>`.
4. Import and merge in the FM24 editor, then work through `output/fm24/<country>_checklist.md`.

Details: [CLAUDE.md](CLAUDE.md) (2001/02 rules) and [docs/log/retro2001.md](docs/log/retro2001.md).

## Documentation

| Where | What |
|---|---|
| [docs/status.md](docs/status.md) | current state and open items |
| [docs/rules/](docs/rules/) | merge rules per field; confirmed ids and the minimum id standard |
| [docs/formats/](docs/formats/) | editor XML records, FM21 and FM17 save formats. FM13 / FM19 / FM23 / FM24 formats are in the docstrings of their readers |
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
