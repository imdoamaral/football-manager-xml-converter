# FM19 save (.fm)

Container as [FM17](fm17_save.md) with 64-bit fields in the file table (version byte 07; FM17 is 06). `game_db.dat` holds the
database **with the editor file applied**.

- **Record ending:** `[u32 position][u32 id][u32 id]`, as FM17.
- **Person record:** the [FM21](fm21_save.md) layout, but weight / height at +116 / +118 (FM21: +119 / +121).
- **Checked** against the values the editor's XML sets: current ability 5,054 of 5,054, height 3,254 of 3,255, personality about
  99.6%, positions 97-99%. Bravery and leadership agree less (72% and 66%): open.
- **Player history:** rows carry real team and competition ids, but the blocks have no pointer to the person. They are aligned
  through persons whose career is known, which can be wrong: confirm with a second source.
- **Achievements:** the FM17 layout, with the kind (u16) at +51.

Reader and evidence: `retro2003/fm19_save_reader.py`.
