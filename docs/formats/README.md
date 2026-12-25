# File formats

What each Football Manager file holds and how to read it. How the formats were worked out:
[Decoding a format](../approach/2-decoding.md).

| File | Container | Readable | Notes | Reader |
|---|---|---|---|---|
| Editor changes saved as XML (FM19 to FM24) | text | yes | [editor_xml.md](editor_xml.md) | `fmretro/split_fm_xml.py`, `fmretro/fm21_club_history.py` (`records`) |
| Editor file `.fmf` | `afe.` inside `fmf.` | no, encrypted | [fmf.md](fmf.md) | - |
| Championship Manager 03/04 installed database | none | yes | [cm0304_database.md](cm0304_database.md) | `fmretro/readers/cm0304.py`; club values: `retro2003/cm0304_clubs.py` |
| FM 2008 installed database | `tad.` + zlib | yes | [fm08_database.md](fm08_database.md) | `fmretro/readers/fm08.py` |
| FM13 installed database | `tad.` + zlib | yes | [fm13_database.md](fm13_database.md) | `fmretro/readers/fm13.py` |
| FM13 save | `afe.` | no, encrypted | [fm13_database.md](fm13_database.md) | - |
| FM17 save | `fmf.` + zlib | yes | [fm17_save.md](fm17_save.md) | `fmretro/fm17_save_reader.py` |
| FM19 save | `fmf.` + zlib | yes | [fm19_save.md](fm19_save.md) | `retro2003/fm19_save_reader.py` |
| FM21 save | `fmf.` + zstd | yes | [fm21_save.md](fm21_save.md) | `fmretro/fm21_save_reader.py` |
| FM23 save | `fmf.` + zstd | yes | [fm23_save.md](fm23_save.md) | `retro2003/fm23_save_reader.py`, `fm23_history.py` |
| FM24 save and installed database | `fmf.` + zstd | yes, in part | [fm24_save.md](fm24_save.md) | `retro2003/fm24_identity.py`, `fm24_save_relations.py`, `fm24_club_history.py`, `fm24_club_records.py` |

FM21's save is the best described: read it first. The others are given as differences from it. FM17 and FM19 share the older
record ending.

The installed databases of FM13, FM 2008 and CM 03/04 are extracted in one common form: [extract.md](extract.md).

## Ideas common to every version

- A **reference inside a record is a position in a table**, not an id. Each table is a run of records with
  `[u32 position][u32 id][u32 id]`.
- An **original entity's unique id** is `id x (2^32 + 1)`. A created one has a random upper half.
- **Dates** are day of the year + year. The day counts from 0 in some files and from 1 in others.
- **Ability-weighted attributes** in a save are shifted to fit the current ability; the others are stored as they are (x5).
- An `extra` byte of 255 in a relation row means that the game drew it at start.
