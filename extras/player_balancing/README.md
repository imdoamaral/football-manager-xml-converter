# Extra: player balancing

**Optional, off by default.** A conversion does not need it: without it, players keep the values of the retro database, with only
wrong or missing data [repaired](../../docs/case-studies/2003-04/merge_rules.md). These two rules are one user's suggestion of how
players should *feel* in a 2003/04 save. Take them, change them or ignore them.

| Rule | Problem it answers |
|---|---|
| [1. Rule of thirds](#1-rule-of-thirds-version-4) | the retro database's attributes differ from what later research says of the player |
| [2. CA / PA of young players](#2-ca--pa-of-young-players) | a future star starts too weak and grows into another kind of player |

```
python -m retro2003.fm24_layer spain --balance-players
python -m extras.player_balancing.balance        # self-test of the rules
```

The first command writes the country file with the rules applied, plus `<country>_balancing.csv` (every change) and
`<country>_balancing.md` (ability changes). The code is [balance.py](balance.py); the reasoning is in [evidence.md](evidence.md).

To use the idea with another database, change the anchor versions, the birth years and the attribute lists first: they fit a
season of 2003 compared with a game of 2012.

"User" in the text below is the author of the 2003/04 case; the dates are those of each decision.

## 1. Rule of thirds (version 4)
Moves each attribute part of the way to the value of a trusted version. "Original" = the 2003/04 value, "reference" = the
anchor FM's.

**1. Reference FM (anchor):** FM13, for every attribute and every age. Player or attribute missing in FM13 (e.g. retired by
2012: Maldini, Montella) → FM 2008's own database, attributes only
(no CA change is derived from it). Read the values in the editor, not on the game's player screen: the game shifts the
CA-weighted attributes (Rüştü: most 1 higher on screen). Real birth years; born up to 1983 = 29 or older in 2012, when the physical decline starts.

**Higher-value list:** physical - all eight (acceleration, pace, agility, stamina, strength, jumping, balance, natural
fitness); mental - work rate, off the ball, bravery, aggression, determination, flair, teamwork; technical -
dribbling only (tackling left out: it falls only at the end of the career).

Teamwork (added by the user 2026-12-23) is slow to develop in game (community figures: the highest growth cost of those
listed, about 5.75x) and does not fall with age (Iniesta 11 → 17). Leadership left the list (user 2026-12-23): it rises with
age, so FM13's value is a veteran's → steps 4-6 (Puyol 16, FM13 19 → 18).

**Kept when above the reference** (FM13's lower value is mostly ageing; evidence in
[evidence.md](evidence.md)), born up to 1983:
- acceleration, pace, agility, stamina: only raised, never lowered (Puyol: pace 18, FM13 14 → 18);
- determination (Ronaldinho 17, FM13 14 → 17);
- goalkeepers' reflexes, only when the anchor shows him at 35 or older: born up to 1977 with FM13, up to 1972 with FM 2008
  (below the anchor, and all other goalkeeping attributes: steps 4-6).

Strength, jumping, balance and natural fitness above the reference → steps 4-6 at any age (user 2026-12-23): they fall little
with age (natural fitness is lower in FM13 for young players too: Riquelme 14, FM13 11 → 12), so a
higher original is not explained by ageing (Riquelme's strength 14, FM13 10 → 11; Puyol's 18, FM13 16 → 17).

**2. Steps per attribute**
1. Original without a value (0) → the reference.
2. Higher-value list, original below the reference → the reference, at any age. At or above the
   reference, the attributes of "Kept when above" (with their birth years) → the original, no further step.
3. Flair above the reference: born 1979 or later → the reference; born up to 1978 → steps 4-6, like dribbling.
4. Thirds: move the original towards the reference by difference / 3 rounded UP; a difference of 1 skips this step
   (2-3 → 1, 4-6 → 2, 7-9 → 3, 10-12 → 4, 13-15 → 5, 16-18 → 6, 19 → 7).
5. ±1, once: move 1 more point towards the reference. Below it, always, also when that reaches the reference (user
   2026-12-23: Messi's first touch 19 after the thirds, reference 20 → 20; an original 1 below → the reference).
   Above it, a value within 1 point stays (so 1 point above stays, whatever the CA).
6. Cap: only if the value is still 4 or more points away → exactly 3 points from the reference.

Steps 4-6 in short. Below the reference: original difference 1-2 → the reference; 3-4 → ends 1 away; 5 → 2 away; 6 or
more → 3 away. Above: 1-4 → 1 away; 5 → 2 away; 6 or more → 3 away.
Examples: 6 with reference 15 → 9 → 10 → 12; 20 with reference 12 → 17 → 16 → 15.

**3. CA:** no manual compensation; the game shifts the CA-weighted attributes to fit the CA when a save starts. Ages 14-21:
see the downward exception in the next section.

**Known risk:** an original that is simply too high also stays (Carew: acceleration 15, FM13 10, FM07-08 7) - check by eye.

## 2. CA / PA of young players
The editor's recommended CA is not in the file: the build estimates it and writes the downward exception only when the CA is
13 or more above the estimate; 7 to 12 above → listed in `output/2003/fm24/<country>_balancing.md` to be read in the editor.

Goal: keep high-PA youngsters from starting with very low attributes, developing out of character and never getting
near the player they became. Scope: ages 14 to 21 (14 = the game's minimum; 19-21
added by the user 2026-12-23). Older players: the CA is never edited, but for the 22-23 case below. Applied AFTER the rule of thirds.

**Minimum profile (user 2026-12-24):** the rule takes the PA as true, so it needs a profile that supports it. A player with fewer than
20 of the 50 attributes (hidden and goalkeeping ones included; a complete outfield player has about 39) keeps the original CA and PA. The
players added from CM 03/04 keep its CA and PA too, in every country. The last tables of `<country>_balancing.md` list the largest raises and the
high PAs on almost empty profiles: look at them before the file is delivered.

**Fixed PA from FM13 (user 2026-12-23), before the CA:** a negative PA is replaced by FM13's when FM13's is fixed, 170 or
more, and inside the negative PA's draw range (Iniesta: -10 = 170-200, FM13 187 → 187). Below the range the negative PA
stays: a prospect who did not make it can still make it in the game. The CA then follows the fixed-PA formula (Iniesta,
19: 187 - 35 → 124 → 152). Players it reaches in the files of 2026-12-23: Spain - Iniesta 187, Eto'o 184, Torres 184,
David Silva 178, Valdes 175, Reina 175, Pique 174, Jesus Navas 174, Daniel Alves 173, Sergio Ramos 172, Busquets 172,
Mata 170, Vicente 170; Brazil - Thiago Silva 183, Marcelo 175, Willian 172, Hulk 172; Italy - Marchisio 175.

Reference CA = PA - the age's gap:

| Age | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 |
|---|---|---|---|---|---|---|---|---|
| Gap | 100 | 80 | 60 | 50 | 40 | 35 | 30 | 25 |

19-21: about the most developed quarter of the 2003/04 database's players with PA 165+ (gap 35 / 29 / 20; medians 46 / 37 / 26).

**Ages 22-23 (user 2026-12-23):** CA = PA - 20, only upwards, and only when the player's CA in FM13 is 170 or more (he did
become a top player; many 2003/04 PAs of that age are inflated: Brighi 181, FM13 CA 135). Xavi, 23: 184 - 20 → 150 → 164
(FM13 CA 182). Of the players aged 22-23 with fixed PA 170+ in Spain, Italy and Brazil found in FM13, only Xavi and Casillas
(already 175) pass. Not found in FM13 → not edited.

- Fixed PA: safe CA = maximum CA = PA - gap (18 years old, PA 145 → 105).
- Negative PA (the game draws the PA in a range): safe CA = lowest draw - gap, maximum CA = highest draw - gap.

Safe / maximum CA by negative PA (ranges given by the user 2026-12-22; "-" = the formula gives 0 or less):

| PA | Draw | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 |
|---|---|---|---|---|---|---|---|---|---|
| -10 | 170-200 | 70 / 100 | 90 / 120 | 110 / 140 | 120 / 150 | 130 / 160 | 135 / 165 | 140 / 170 | 145 / 175 |
| -95 | 160-190 | 60 / 90 | 80 / 110 | 100 / 130 | 110 / 140 | 120 / 150 | 125 / 155 | 130 / 160 | 135 / 165 |
| -9 | 150-180 | 50 / 80 | 70 / 100 | 90 / 120 | 100 / 130 | 110 / 140 | 115 / 145 | 120 / 150 | 125 / 155 |
| -85 | 140-170 | 40 / 70 | 60 / 90 | 80 / 110 | 90 / 120 | 100 / 130 | 105 / 135 | 110 / 140 | 115 / 145 |
| -8 | 130-160 | 30 / 60 | 50 / 80 | 70 / 100 | 80 / 110 | 90 / 120 | 95 / 125 | 100 / 130 | 105 / 135 |
| -75 | 120-150 | 20 / 50 | 40 / 70 | 60 / 90 | 70 / 100 | 80 / 110 | 85 / 115 | 90 / 120 | 95 / 125 |
| -7 | 110-140 | 10 / 40 | 30 / 60 | 50 / 80 | 60 / 90 | 70 / 100 | 75 / 105 | 80 / 110 | 85 / 115 |
| -65 | 100-130 | - / 30 | 20 / 50 | 40 / 70 | 50 / 80 | 60 / 90 | 65 / 95 | 70 / 100 | 75 / 105 |
| -6 | 90-120 | - / 20 | 10 / 40 | 30 / 60 | 40 / 70 | 50 / 80 | 55 / 85 | 60 / 90 | 65 / 95 |
| -55 | 80-110 | - / 10 | - / 30 | 20 / 50 | 30 / 60 | 40 / 70 | 45 / 75 | 50 / 80 | 55 / 85 |
| -5 | 70-100 | - / - | - / 20 | 10 / 40 | 20 / 50 | 30 / 60 | 35 / 65 | 40 / 70 | 45 / 75 |
| -45 | 60-90 | - / - | - / 10 | - / 30 | 10 / 40 | 20 / 50 | 25 / 55 | 30 / 60 | 35 / 65 |
| -4 | 50-80 | - / - | - / - | - / 20 | - / 30 | 10 / 40 | 15 / 45 | 20 / 50 | 25 / 55 |

- The adjustment is upwards: CA below the safe value → raise it to the safe value; at or above it → not reduced, but for
  the exception below.
- **Downward exception, ages 14-21 only (user 2026-12-23):** after the rule of thirds, with every attribute edited, the CA is
  10 or more above the editor's recommended CA ("Capacidade Actual Recomendada") → CA = the higher of the recommended CA and
  the safe CA. Otherwise the game raises the CA-weighted attributes to fit the CA and undoes the balancing. Saviola, 21:
  CA 180, PA 185, recommended 162, safe 160 → 162 (FM07-08 162, FM13 145). The PA is not changed.
- Middle of the range (option for the big prospects the user most wants to preserve, negative PA only): safe CA + 15 = the
  average draw - gap (-9 at 18 → 125). It then takes the place of the safe value in the adjustment, still only
  upwards. The other players use the safe value. Reason: the safe value keeps the gap only in the worst draw.
- Under 14: not covered. One player set by hand (user 2026-12-23, `DECIDED` in balance.py): Alexandre Pato, 13, turns 14 in
  September 2003; CA 19 and no PA in the database → PA 172 (FM13's), CA 172 - 100 = 72.
- Formula at 0 or less (low PA at a low age, e.g. PA 100 at 14) → the CA stays as it is.
- The game corrects the attributes to fit the CA. When attributes are edited, technical and mental first, not physical.
