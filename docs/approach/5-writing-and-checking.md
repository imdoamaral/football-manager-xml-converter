# 5. Writing and checking

**Question:** how do I produce a file the target editor accepts, and find the mistakes before the import?

## Writing

- **Split by country.** One file per country is small enough to open, and each person belongs to exactly one file. Decide the
  owner by a rule (club of the retro season, then nationality).
- **Order matters.** Create before you change; create a person before another one names them; clear a list before you
  rebuild it.
- **Lists are operations, not values:** add a row, set a column, delete a row, clear the list. A delete works only when it repeats the stored row exactly.
- **Header and footer** come from a file saved by the target editor.
- **Know what happens after the import.** If the base persons are removed by an "empty database" in a later merge, everything you did not write is lost, even if the editor showed it.

## Checking without the game

| Check | Catches |
|---|---|
| The XML is well formed | broken records |
| Every changed person exists in the target or is created by the file | changes that fail |
| Every club and competition named exists in the target | empty clubs |
| Clubs per division against the target's rules | a game that does not start |
| No attribute written twice, no value outside its range | reader and rule mistakes |
| **Replay**: apply the list operations to the target's lists in memory, with and without the base persons | what the merge would lose |
| **Difference from the previous build**, counted by property | side effects of a change |

The last one is the cheapest and the most useful: after a fix for three persons, only their records may change. It is also how a
refactoring proves that it changed nothing.

## Checking in the game

1. Import over the default database; read the failed changes, persons and clubs.
2. Merge, start a game, save it on day one.
3. Read that save with the same readers and compare it with the file.
4. Finish with a short [in-game checklist](../case-studies/2003-04/ingame_checklist.md).

## From the cases

- The editor showed Ronaldo's favourite clubs and the game did not: the rows were the base game's, not the file's.
  Replaying the lists in both situations found the same loss for hundreds of persons.
- A merge re-creates a base person with only the fields in the file: names, nationality and birth city went missing until they
  were written explicitly.
