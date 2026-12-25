# 4. Combining sources (optional)

A conversion can be done with one source. Read this step when you use another version to fill, correct, update or balance
values.

**Question:** several versions have a value for the same field. Which one goes in?

## Method

1. **Split the fields by nature**, not by source:

   | Kind | Usual rule |
   |---|---|
   | Facts of the season (club, contract, division) | the retro database wins |
   | Fields the retro database leaves empty | filled by the closest version that has them |
   | Impossible values (typing errors, out of range) | repaired from the closest version that has them |
   | Lists (relations, preferred moves, achievements) | rows are added; on a conflict one source is declared the winner |
   | Values the game draws at start | left empty |

2. **Choose an anchor version**: one with good research, near enough in time. Use the next one only where the anchor is silent.
3. **Separate repair from taste.** A missing or impossible value is an error, and a conversion fixes it. A possible value you
   disagree with is a choice: keep it out of the conversion, as an option that is off by default.
4. **Write the rule as steps with examples**, then as code with those examples as its test.
5. **Measure the rule on many players** and read the extremes: the biggest rises, the biggest falls, the players without an
   anchor.
6. **Keep the user's decisions apart** from the data, with a date and a reason.

## From the cases

- **Repairs** (2003/04): an attribute of 131 is a typing error and a missing one would be drawn by the game. Both take the value of
  FM13, or of FM 2008 when FM13 lacks the player ([merge_rules.md](../case-studies/2003-04/merge_rules.md)).
- **Taste, kept apart:** the [player balancing](../../extras/player_balancing/README.md) extra changes attributes and the ability of
  young players. It began inside the conversion and was moved out, because the conversion is complete without it.
- **Not everything from a good source is good.** FM13's personal relations describe 2012: Totti dislikes the coach he had
  in 2003. They were left out.
- An early attempt compared two databases that share an ancestor, and the comparison proved nothing. Check that sources are
  independent before using one to confirm the other.
