# The approach

How to bring data from one Football Manager version into another: a retro database, a patch, or any set of values you
want in a newer game. Each page has the question, the method, and what happened in the
[2003/04 case](../case-studies/2003-04/README.md) or in an earlier 2001/02 conversion (Git tag `retro2001-final`).

| Step | Question | Page |
|---|---|---|
| 1 | What do I have, and what does each file really hold? | [Sources](1-sources.md) |
| 2 | How do I read a format nobody documented? | [Decoding a format](2-decoding.md) |
| 3 | Who is this person in the other version? | [Matching entities](3-matching.md) |
| 4 | Optional, with more than one source: which one wins? | [Combining sources](4-combining.md) |
| 5 | How do I write it, and check it before the slow import? | [Writing and checking](5-writing-and-checking.md) |
| 6 | The editor refused some changes: now what? | [Learning from failures](6-learning-from-failures.md) |

To start your own conversion: [Adapting to another version, database or task](adapting.md).

## Principles

1. **Data before memory.** An id, a version number or an offset comes from a file or from the editor, never from a guess.
   Competition and nation ids even share the same number space (34 is a Serie C group and Morocco).
2. **The game is the judge.** The editor's success column and a new game decide whether a format is right. A file that
   looks right proves nothing.
3. **The smallest test that can fail.** One person, one field, one import. A full import and merge is the most expensive
   step, so everything that can be checked before it is.
4. **Know which source is speaking.** The same field can be the author's research, a value left from the base game, or a
   number the game drew at start. They look the same and mean different things.
5. **Fix the generator, not the output.** A correction made by hand is lost in the next build. The few that must stay by
   hand are captured in a file the build reads.
6. **Write down why.** Each rule has the case that created it, so it can be dropped when the case no longer applies.
