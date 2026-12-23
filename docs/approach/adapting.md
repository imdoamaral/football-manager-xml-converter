# Adapting to another version, database or task

This repository is a worked example, not a converter you can point at any file. What carries over:

| Reusable | Specific to the example |
|---|---|
| The approach (these pages) | `retro2003/fm24_layer.py`: the decisions of one database |
| The format notes and the save / database readers | matching exceptions and corrections of persons by id |
| Splitting by country, the profile, record building in `fmretro/` | `reference/2003/`: club lists, nation tables, manual edits |

## Another target version (for example a newer FM)

1. Make the minimal samples of [step 2](2-decoding.md) in the new editor and compare them with
   [editor XML](../formats/editor_xml.md).
2. Update: record version, header and footer, year shift of the dates, new or renamed columns.
3. Open a day-one save with the existing readers. If a value is out of range, find the inserted bytes with players you know.
4. Read the club list and the size of every division again.

## Another source database

1. Add a profile to `fmretro/db_profile.py`: source XML, save, season, year shift.
2. Create `reference/<profile>/rosters/<country>.json` with the clubs of each division.
3. Run the split and look at the records per property: which kinds of data did this author change?
4. Decide the [order of sources](4-combining.md) and write it down before the code.
5. Start a build package of your own. Copy the parts of `retro2003/` you need: most of its functions answer one named problem, described in
   their docstring.

## Another task

The readers are useful without a conversion:

- compare a player across versions;
- list young players with a high potential who are missing from a database;
- check a merged database against its source;
- extract club or competition history from a save.

For these you need steps 1 to 3 only.

## Before you start

- [ ] Every source open in its own editor, saved as XML
- [ ] A day-one save of the source and of the target
- [ ] The year shift of each version
- [ ] Ids of the nation, its top divisions and its cups, read in the editor
- [ ] One minimal file imported with success in the target editor
