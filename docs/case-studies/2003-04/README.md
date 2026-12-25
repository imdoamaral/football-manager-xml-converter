# Case study: a 2003/04 database in FM24

The worked example of [the approach](../../approach/README.md), with every decision and its reason.

**Goal:** play the 2003/04 season in FM24. **Result so far:** one change file per country for Italy, Spain and Brazil, imported in the
FM24 editor; the check of a full game started from them is still open.

| Question | Answer in this case |
|---|---|
| Base | the FM23 port of the retro database (63 leagues, 4.3 million records) |
| Squads, careers and club data | also Championship Manager 03/04's installed database |
| Second source | the original FM19 release: what the ports lost |
| Ability and hidden attributes | FM13's installed database as the anchor, then FM 2008's |
| Target | FM24's default database, merged with an "empty database" that removes modern persons |
| Hardest problems | duplicated persons, careers of the wrong player, values the merge loses |

Credits: original database by MadScientistFM; FM23 port by Ruh Roh / casualdevon; squads, careers and club data also from the
Championship Manager 03/04 database. None of them is included here.

## Read next

| Page | Content |
|---|---|
| [new_country.md](new_country.md) | the pipeline of a country, command by command |
| [merge_rules.md](merge_rules.md) | which source wins per field; attribute repairs |
| [ids_confirmed.md](ids_confirmed.md) | competition, nation and club ids confirmed in the editor |
| [ingame_checklist.md](ingame_checklist.md) | the minimum check in a new game |
| [status.md](status.md) | current state and open items |
| [log.md](log.md) | working diary: findings, failures and decisions by date |

Optional, not part of the conversion: [player balancing](../../../extras/player_balancing/README.md) (rule of thirds, ability of
young players).

Code: `retro2003/` (main file: `fm24_layer.py`), with shared functions in `fmretro/`. Data: `reference/2003/`.
