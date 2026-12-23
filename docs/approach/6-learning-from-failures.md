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
