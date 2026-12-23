# Discussion: player attributes

Discussion behind the rule of thirds v4 in [../rules/merge_rules.md](../rules/merge_rules.md), the rule in force (manual
calibration; `retro2003/calibration.py` applies it in Spain's build). Mentions of v3 below are the rule of that moment.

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

### Change to rule v3 (adopted as v4 by the user, 2026-12-23)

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

The reference of the other attributes of the higher-value list is FM13 too (user, on Puyol): v4 has one reference.

### Strength, jumping, balance (Riquelme, adopted in v4 the same day)

Riquelme (born 1978): strength 14 in the original, 12 in FM07-08, 10 in FM13. Mean FM07-08 → FM13 change of players born
1976-79: strength -0.7, jumping -0.7, balance -0.2, against -2.1 for acceleration and pace; only 9% lost 4 or more points of
strength. Above the reference these three go back to the thirds and ±1; the other five physical attributes are still kept.

### Review of the whole rule: decline and difficulty to develop (user, 2026-12-23)

Decline, FM07-08 → FM13, mean change by age in 2012 (outfield, 7,722 pairs less goalkeepers):

| Attribute | 27-29 | 30-32 | 33-35 | 36-38 |
|---|---|---|---|---|
| Acceleration | -0.7 | -1.4 | -2.2 | -2.8 |
| Pace | -0.8 | -1.4 | -2.1 | -2.8 |
| Stamina | -0.2 | -0.9 | -1.9 | -2.8 |
| Agility | -0.2 | -0.8 | -1.1 | -1.7 |
| Natural fitness | -0.7 | -0.9 | -1.1 | -0.9 |
| Jumping | -0.4 | -0.6 | -0.8 | -1.0 |
| Strength | +0.1 | -0.3 | -0.6 | -1.2 |
| Balance | +0.2 | 0.0 | -0.2 | -0.4 |
| Dribbling | -0.4 | -0.8 | -0.8 | -1.0 |
| Work rate | -0.1 | -0.6 | -0.8 | -1.0 |
| Off the ball | +0.1 | -0.5 | -0.7 | -1.0 |
| Leadership | +0.6 | +0.8 | +1.2 | +1.4 |

Other technical attributes 0 to -0.7 at 33-35, other mental ones about 0 (flair -0.6).

Goalkeepers (806 pairs): 31-34 almost nothing; 35-38 reflexes -1.5, agility -1.5, the rest -0.8 to +0.1; 39+ (about 40
keepers, survivors only) agility -3.1, reflexes -2.6, aerial reach -1.9, rushing out -1.8, handling -1.6, one on ones -1.2,
command of area -0.5, throwing -0.4, communication +0.2.

Community analysis of FM24's development code (one FM-Arena user, partly tested; not official):
- [decline](https://fm-arena.com/threads/fm24-play-decline-when-and-why.941/): acceleration, pace, agility, strength, stamina fall
  from 29-33, balance at half that speed or less, jumping not; dribbling slips from 28; reflexes drop fast late in the career;
  work rate only in the late 30s; other mental attributes, passing, technique, first touch hardly; teamwork and leadership never.
- [growth cost](https://fm-arena.com/threads/summary-of-recent-findings-for-optimal-play-in-fm24.152/page-10): teamwork 5.75x, marking
  about 4x, composure / concentration / vision / flair 2.5-3x; from a summary of page 3 only: strength 3.35-4.25x, natural fitness
  2.15x. Dribbling, jumping, work rate, natural fitness and concentration are called hard to train. No figure found for bravery,
  aggression, leadership.

Limits: the sources disagree on strength (the code drops it with pace, the databases little). Marking, composure and concentration
stay out of the higher-value list although costly: in the 55 young players with CA +20 or more between the two databases they rose
1.6-2.0 on average (small sample).

Adopted: leadership out of the higher-value list; natural fitness above the reference → thirds (the weakest evidence of the three:
its gap exists at 27-29 already); goalkeepers' reflexes kept when the anchor shows him at 35 or older.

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
