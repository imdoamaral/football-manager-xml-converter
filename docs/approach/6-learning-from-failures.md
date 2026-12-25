# 6. Learning from failures

**Question:** the editor refused some changes. What do they say?

## Method

1. **Filter by failures** in the target editor: persons first, then clubs. Take the entity and the exact lines.
2. **Find the records** of that entity in the file. Which one does not fit?
3. **Look for the cause, not the case.** Ask how many other entities have the same pattern. One known failure can stand for hundreds.
4. **Fix it in the generator**, build again, and compare with the previous build.
5. **Accept what is harmless**, and write it down, so that nobody investigates it twice.

## Usual causes

| What you see | Likely cause |
|---|---|
| A delete fails | the row does not exist in the target, or one of its columns differs |
| An edit fails | the list was cleared before it, or the old value is another one |
| Every column of a new row fails | the first column was refused, so the later ones do not find the row |
| A reference fails | the entity is absent from the target, or is created further down the file |
| Everything of one person fails | the creation record is missing |
| It worked in the editor and is not in the game | the value belonged to the base database and the merge removed it |

## From the cases

- An achievement without a year: the year was not stored, so the competition and the team that named the row failed too. Two
  failures, one cause.
- A favourite person created thousands of records later in the file: refused in the 2001/02 case (Batistuta and Rui Costa). The same
  pattern came back in 2003/04 (the Baggio brothers), so such lists now go to the end, and the failures are gone.
- "The mod has no coaches" was an early, wrong conclusion. The converter was not copying their creation records. When a whole
  group is missing, doubt your own pipeline first.

## Lessons of the first conversion

A 2001/02 database made for FM21, converted to FM24 before this case (code and logs: Git tag `retro2001-final`).

| Lesson | What happened |
|---|---|
| Copy the creation records | Players and coaches were "missing from the mod"; the converter had dropped their creation. The first conclusion blamed the mod |
| The merge does not change identity | Names, birth date and nationality of a person FM24 already has are refused, so aged persons were re-created under new ids |
| Old value must match | A shifted old date made about 4,400 changes fail |
| An id needs its type | Club 1114 and person 1114 share the unique id: 1,059 club and competition records were lost, and leagues had the wrong size |
| Deletes need the exact row | FM24 had corrected some rows, so the deletes of the FM21 rows failed. Reading FM24's rows from a save solved it |
| Clearing a list has a price | It is the simple fix, and it once removed real careers before 2001 |
| Put the uncertain column last | A club absent from FM24 used to spoil the whole history row |
| Drawn values look real | Wages, some personality values and some "trained at" rows are drawn by the game |
| Some things stay manual | Content only FM24 has was deleted by hand, from a generated checklist |
| Hair length | Its numbering differs between FM21 and FM24; it was left as unknown for everyone |
