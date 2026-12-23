# Discussion: player attributes

Open discussion on the manual calibration of player attributes. **Nothing here is a rule yet**: the rule in force is the
rule of thirds v3 in [../rules/merge_rules.md](../rules/merge_rules.md), and the build applies neither.

## 2026-12-23: values the thirds should not pull down (Ronaldinho, Barcelona)

The user calibrated Ronaldinho by hand (born 1980) with FM13 as the reference, and on purpose kept acceleration,
agility, pace and determination as they were. Question: can that be a rule?

| Attribute | Original | FM13 (age 32) | FM07-08 (age 27) | Thirds towards FM13 | User |
|---|---|---|---|---|---|
| Acceleration | 17 | 12 | 17 | 14 | **17 (kept)** |
| Agility | 18 | 13 | 19 | 15 | **18 (kept)** |
| Pace | 16 | 12 | 17 | 13 | **16 (kept)** |
| Determination | 17 | 14 | 20 | 15 | **17 (kept)** |
| Natural fitness | 7 | 13 | 16 | 13 (step 2) | 13 |
| Balance | 12 | 13 | 15 | 13 (step 2) | 13 |
| Jumping | 12 | 11 | 10 | 12 | 12 |
| Stamina | 13 | 13 | 17 | 13 | 13 |
| Strength | 11 | 11 | 16 | 11 | 11 |

Original = the value in the generated Spain file.

### Evidence: what falls with age

Mean FM13 minus FM07-08 value of the same player (7,722 players in both, matched by surname + birth date or id):

| Attribute | Born 1970-75 | 1976-79 | 1980-83 | 1984-86 |
|---|---|---|---|---|
| Acceleration | -2.9 | -2.1 | -1.3 | -0.5 |
| Pace | -2.8 | -2.1 | -1.3 | -0.6 |
| Stamina | -3.0 | -1.9 | -0.7 | 0.0 |
| Agility | -2.1 | -1.2 | -0.7 | -0.1 |
| Work rate | -1.3 | -0.8 | -0.5 | -0.1 |
| Strength | -1.3 | -0.7 | -0.2 | +0.1 |
| Jumping | -1.1 | -0.7 | -0.6 | -0.4 |
| Natural fitness | -0.9 | -1.0 | -0.8 | -0.6 |
| Balance | -0.6 | -0.2 | 0.0 | +0.2 |
| Determination | -0.1 | -0.2 | -0.5 | -0.5 |

- Acceleration, pace, stamina and agility are the ones that clearly fall with age. FM13's lower value for a veteran is
  mostly ageing, not a correction of the 2003/04 value. Stamina belongs with the three the user kept; Ronaldinho does
  not show it because his is 13 in both.
- Determination does not fall with age (the oldest group changes least). Keeping it has another reason: it is a trait
  of the player, and the user prefers the retro database's value. That is a choice, not something the data proves.
- Limits: the 2007/08 database is a community change file, so part of its values are its author's. Both sides are FM
  databases; the 2003/04 values are not used as evidence here.

### Suggested change to rule v3 (pending; recorded at the user's request, 2026-12-23)

For players born up to 1983:

1. **Physical attributes** (the eight of v3's list): FM13 is the reference, not FM07-08, and they are only raised. FM13
   above the original → raise it to FM13's value (v3 step 2: Ronaldinho's natural fitness 7 → 13); FM13 equal or below →
   the original stays (pace, stamina 13, strength 11).
2. **Determination**: an original above the reference stays (Ronaldinho 17, FM13 14).
3. Everything else: v3 unchanged.

Players born in 1984 or later keep v3: they were 28 or younger in FM13, so its value is not aged.

Risk: an original that is simply too high also stays. Carew: acceleration 15 in the original, 10 in FM13, 7 in FM07-08.
Check by eye when the original is far above FM13, or against FM07-08 when it has the player.

Reach in the Spain file, players born up to 1983 with both values: original 2 or more above FM13 in acceleration 331 of
701, pace 319 of 717, agility 324 of 651, stamina 277 of 695, determination 75 of 365.

Settled the same day: leadership, work rate and decisions had been moved differently from v3 by mistake (corrected by
the user in the editor). Concentration 12 → 13 and teamwork 11 → 12 were right: the ±1 step also applies when it reaches
the reference from below, and v3's step 5 now says so. By that text decisions 14 with reference 16 give 16, not 15.

Still to settle before it becomes a rule: the reference for the other attributes of v3's list (work rate, off the ball,
bravery, aggression, determination, leadership, flair, dribbling), which v3 takes from FM07-08 for these players.
Ronaldinho was done with FM13.

### Technical note: FM13 attribute bytes

Found for this comparison in the 70-byte player record of `people_db.dat` (see `retro2003/fm13_db_reader.py`), by correlation
with FM07-08; the mental and physical ones also equal Ronaldinho's FM13 editor screens. Not read by the code yet.

- Technical: 16 crossing, 17 dribbling, 18 finishing, 19 heading, 20 long shots, 21 marking, 23 passing, 24 penalties,
  25 tackling, 38 first touch, 39 technique, 43 corners, 46 long throws, 51 free kicks.
- Mental: 22 off the ball, 26 vision, 33 anticipation, 34 decisions, 36 positioning, 42 flair, 44 teamwork,
  45 work rate, 56 leadership, 59 bravery, 61 aggression, 67 determination, 68 composure, 69 concentration.
- Physical: 50 acceleration, 52 strength, 53 stamina, 54 pace, 55 jumping, 58 balance, 62 agility, 66 natural fitness.
- Current / potential ability: player block found by `heights_weights` ([u32 person index][02]...): +11 i16 CA, +13 i16 PA
  (negative PA as is; +5 / +7 / +9 = u16 reputations or similar, not checked). Iniesta 185 / 187 = the user's FM13 editor.
