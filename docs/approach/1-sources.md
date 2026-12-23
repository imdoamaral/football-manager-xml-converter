# 1. Sources: what each file really holds

**Question:** which files can I use, and what can each one tell me?

A Football Manager database reaches you in several forms. None is complete.

| Source | Holds | Does not hold |
|---|---|---|
| **Editor file as XML** (saved from the editor) | The *changes* to the base database, one record per entity and property | Anything the author left as the base game has it |
| **Day-one save** (`.fm` of a new game, not advanced) | The whole live database: base + changes, club lists, histories | Persons pruned at start; and some values are drawn by the game, not database values |
| **Installed database** (the game's own files) | Every person of that version, no pruning, no drawn values | The retro author's work |
| **Editor file** (`.fmf`) | The same as the XML | Encrypted: open it in its editor and save as XML |

What can be read, version by version: [formats](../formats/README.md).

## Method

1. **List the questions first.** For each kind of field (identity, ability, history, relations...), which file could answer?
2. **Save every editor file as XML** in its own version's editor. This is the one step only the user can do.
3. **Make a day-one save** of each version involved, with every league you care about loaded. Leagues that are not loaded
   lose persons.
4. **Look at the record versions** inside the XML. A port of a port keeps the layers of every author; the last record of
   an (entity, property) pair wins, and a null value means "back to the base".
5. **Check the direction of time.** Retro databases move person dates so that the game's start year stands for the retro
   season. Find the shift per version; career history usually keeps real years.
6. **Keep sources read-only** and out of the repository. The work happens on extracts.

## From the cases

- **2003/04** has two ancestors: the original FM19 release and its FM23 port. The port is easier to convert, but it lost
  weights, contract dates and careers. Those come back from the FM19 save.
- **FM13's save is encrypted, its installed database is not.** The database turned out to be the better source: it holds
  every person.
- **A drawn value looked real.** Players without a potential in the file have one in the save, because the game drew it. Used
  as if it were research, it gave an ordinary player 187. It is real only for persons who already existed in the
  base database.
- **The change file is not the database.** In 2001/02 about 36,000 persons of the base game appear with only the fields the author touched;
  their abilities had to come from a save.
