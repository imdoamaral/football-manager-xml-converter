# 4. Combining sources

**Question:** several versions have a value for the same field. Which one goes in?

## Method

1. **Split the fields by nature**, not by source:

   | Kind | Usual rule |
   |---|---|
   | Facts of the season (club, contract, division) | the retro database wins |
   | Fields the retro database leaves empty | filled by the closest version that has them |
   | Fields the retro author inherited from an older scale | replaced or balanced by a trusted version |
   | Lists (relations, preferred moves, achievements) | rows are added; on a conflict one source is declared the winner |
   | Values the game draws at start | left empty |

2. **Choose an anchor version**: one with good research, near enough in time. Use the next one only where the anchor is silent.
3. **Move towards the anchor, do not copy it.** A version made ten years later describes an older player. Physical
   decline is ageing, not better research.
4. **Write the rule as steps with examples**, then as code with those examples as its test.
5. **Measure the rule on many players** and read the extremes: the biggest rises, the biggest falls, the players without an
   anchor.
6. **Keep the user's decisions apart** from the data, with a date and a reason.

## From the cases

- **Rule of thirds** (2003/04): each attribute moves a third of the distance to FM13's value, with a cap on the final
  distance and a list of attributes that ageing explains. The full rule, its evidence and its exceptions are in
  [merge_rules.md](../case-studies/2003-04/merge_rules.md).
- **Ability of young players** follows the potential minus a gap per age, so a future star does not start as an
  unknown and grow in the wrong direction.
- **Not everything from a good source is good.** FM13's personal relations describe 2012: Totti dislikes the coach he had
  in 2003. They were left out.
- An early attempt compared two databases that share an ancestor, and the comparison proved nothing. Check that sources are
  independent before using one to confirm the other.
