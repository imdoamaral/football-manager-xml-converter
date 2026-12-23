# Merge rules: how an overlay source combines with the retro values

One place for the user's decisions on what an overlay source (FM17 in the 2001/02 work; FM19 / FM24 / FM17 in the
2003/04 work) does to a person's values. Gathered 2026-12-06 from status.md, findings_2026-11.md and the code
(person_builder.py, convert_to_fm24.py). Decided with FM17 as the source (user, 2026-12-05); for the 2003/04
work the same mechanics apply to every source, the ORDER of sources per field is set separately (below).

## Two kinds of fields
**REPLACE** — the source's value wins outright; the retro value for that property is dropped (convert_to_fm24.py
`F17_REPLACED`: the mod's own records of the property are not written).
| Field | Props | Notes |
|---|---|---|
| Personality | Pada, Pamb, Pcvy, Ploy, Ppre, Ppro, Pspo, Ptem | |
| Positions | Pdls … Pwbr, Pgoa | stored 1 = empty → editor 0 (2001/02 work); FM13 pass writes 0 as 0 (user 2026-12-15: 1 showed as 1 in FM24) - personality 0 too (the game draws it at start) |
| Feet | PDlf, PDri | |
| Preferred number | Ppsq | |
| Birth date | Pdob | only on a surname + name + birth-year match where the day differs (Pelizzoli, E. Mancini) |
| Staff attributes / staff CA-PA | ND* | only persons who are non-players in the retro season; ambition kept for retired too (Maldini 20→8 accepted) |

**ADD (accumulate)** — the source's rows/flags join the retro ones; nothing the retro data has is removed.
| Field | Props | Conflict rule |
|---|---|---|
| Preferred moves | PM* (u64 bits) | union; bit 49 is a hidden flag, never written as a move (bicycle kick = PMok, bit 23) |
| Favourite / disliked persons | Pfvp, Pdsp | target already present → the SOURCE row wins (level, reason, permanent): a set on the existing row (user: "always the most recent FM", Cassano / Inter 100 → 75). Person targets only when the target is one of our persons |
| Favourite / disliked clubs | Pfvc, Pdsc | same; a disliked club that is the person's retro club is left out — for every person, retro rows too (Cassano / Roma, Vieri / Inter). For persons the Empty Database deletes, FM24's own clubs are written into the file too (the merge loses them; Ronaldo, Messi, user 2026-12-23) |
| Achievements ("Feitos") | Pacl | added, seasons up to the retro season only |
| Career plans | Pcpl | added; only the "wants to be / player / club" layout decoded; low priority (rarely filled) |
| Second nationality | PNRs | only pertinent cases (naturalised and capped: Camoranesi) |
| Job preference | PP* | value 20 for the source's job (future coaches, groups A/B/C/S); other preferences left as FM24 has them ; 2003/04: FM13 job (2012) first, else FM24 job (2023); group A cut born <= 1973 with FM13 staff attributes + CA/PA (user 2026-12-15) |

**NOT taken from an overlay**: career history (stays as the retro data; user 2026-12-05), hair length (Phln, dropped
for everyone), wage unless the retro data sets it, values the game generates at start (job preferences read from a
save, PbvE).

## Order of sources (2003/04 work) — confirmed by the user 2026-12-06
FM17 is left out of the first flow (user, 2026-12-06): a separate pass at the end, adjusted then.
FM13 replaces FM17 in that late pass (user, 2026-12-13: wider 2003/04 coverage), with every field of the tables above.
FM13 decisions (user, 2026-12-13): (a) FM13 REPLACES in every REPLACE field above (personality, positions, feet, preferred number, birth-date fix, staff attributes) - as planned for FM17; ADD fields as above. Hidden attributes (PDcy, PDdt, PDim, PDij, PDvs): FM13 value REPLACES the FM19 / FM23 one - those come from the original 2003/04 mod, taken from CM 03/04, where many values are inflated for FM. Persons absent from FM13 keep the current values. (b) FM13 favourite / disliked PERSONS are NOT taken (user, 2026-12-15): FM13 describes 2012 and its person relations clash with 2003/04 (Totti dislikes Cassano and Capello - his team-mate and coach in 2002/03; Spalletti, Chivu favourites come later). Person relations stay as FM24 / FM19 have them. FM13 favourite / disliked CLUBS are taken with the rule above (a club FM24 already holds → level set on FM24's row, read from an FM24 save by fm24_save_relations.py; own 2003/04 club never disliked). FM17 person relations also left out (user, 2026-12-15: shown on Totti / Cassano - FM17 is 2016/17 and clashes too: Capello disliked, Sampdoria block for Cassano). Person relations stay as FM24 / FM19 have them.
| Kind of field | Order |
|---|---|
| Retro (attributes, CA/PA, club, contract, wage, value, reputation) | FM19 patch (MadScientist) ↔ FM23 port, validation decides per category |
| Lost in the ports (history to 2003, weight, shirt number…) | FM19 patch / FM19 save |
| Achievements up to 2002/03 (user 2026-12-06, option 2) | FM19 save REPLACES (clear + rebuild) for FM23-base persons the port edits; ADDED for port-created persons; FM24-only pre-2003 rows lost |
| Player (preferred moves, feet, positions, hidden attributes) | FM19 → FM24 (FM17 later pass) |
| Real world (personality, relations, favourite clubs) | FM24 → FM19 (personality included: user 2026-12-06) |
| Future career (job preference, future coach) | FM24 → FM19 |
Base persons the layer does not touch keep FM24's values automatically.
The user's manual edits in the FM24 editor (reference/2003/manual_edits/<country>.csv, retro2003.editor_edits) are applied
LAST and win over every source (user 2026-12-16).
FM17 pass, fields required (user, 2026-12-10, seen on the Totti pilot): hidden attributes consistency (PDcy),
dirtiness (PDdt), important matches (PDim), injury proneness (PDij) and versatility (PDvs, user 2026-12-10) come from FM17. Replace vs fill-only-if-missing:
decided when the pass is done. fm17_save_reader.py does not decode them yet (2001/02 FM17 work skipped hidden
attributes).

## FM19 original vs FM23 port — approved by the user 2026-12-12
Principle (user): faithful to the original mod (FM19, the author's research) while using the port's compatibility
with FM24. The port copies many FM19 records unchanged (versions 2636-2959) without redoing them for the FM23
base, so their deletes / edits name rows that FM23 / FM24 do not hold.
| Kind of data | Wins | Why |
|---|---|---|
| What exists in 2003 (lists the author empties, other income, transfer / wage values, histories, captains) | FM19 | the author's research; the port's copies do not work on the new base (71 club lists, 2026-12-12) |
| Person data (attributes, positions, personality, height) | FM23 | the port copies them well, already on FM23's ability scale |

Roma (user 2026-12-16): every attribute of its players is written explicitly (`fm24_layer.attribute_reset`, FM23 save values, port-created persons matched by surname + birth date), before the FM13 pass - edits saved in the user's editor database would otherwise survive the import.
| Ids, structure (divisions, B teams), fields FM19 lacks (reserve teams to create) | FM23 | FM24 compatibility |
| What FM19 has and the port lacks | FM19 | port gap (nation NTRv / NWGv tables, 2026-12-12) |
| A port-own record (version above FM19's) contradicting FM19 | FM19 for facts, FM23 for game mechanics | case by case |
Standard steps per country: audit what the FM19 file has and the port lacks; reinterpret the intent of FM19
records aimed at FM19-base rows (deletes-only list → clear; edited base row kept → add of the edited row).

FM07-08 overlay (user 2026-12-16; `retro2003.fm0708_reader`, `fm24_layer.fm0708_fill`): source = the 2007/08 retro database for FM24 (editor change file, FM24 ids, birth years real + 16). It fills, per person, only the groups FM13 gives no value for: positions, feet, hidden attributes (taken as FM07-08 has them, aged 4 years - Maldini's injury proneness 17), preferred moves, personality (only when FM13 has none; a partial FM07-08 personality = those fields only), staff attributes / CA / PA (non-players in 2003/04). Fields FM07-08 does not name are not touched. Players, coaches and directors. Order (user 2026-12-16): FM23 port / FM19 → FM13 → FM07-08 (only the groups FM13 left empty; FM07-08 never replaces an FM13 value).

Positions (user 2026-12-18): a player the file gives positions gets all 14; a position no source names is 0 (`fm24_layer.positions_complete`). History of FM19 base stubs revived by the MadScientist: the FM19 XML's rows, not the FM19 save block (`fm19_lost_fields.stub_history`).

2026-12-20 (user): height / weight - for persons the file creates and writes no value for (FM19 / FM23 empty), FM07-08's value, else FM13's (2012); FM19 / FM23 / FM24 values never replaced. Exception to the order above: FM07-08 first here (2007/08 is closer to 2003/04 - more realism).

2026-12-18 (user): injury proneness from FM07-08 over FM13 (the other hidden attributes stay FM13's), only for persons born up to 1983 since 2026-12-23 (user: born 1984 or later → FM13; Messi 14 in FM07-08, 5 in FM13 and the retro DB); persons in `POSITIONS_FROM_PORT` keep the port's positions (Mancini, Roma); a favourite / disliked club FM24 already holds for the person is not added again by the file.

## Rule of thirds v4 — the user's calibration (user 2026-12-23; Spain's build applies it: `retro2003/calibration.py`; Italy's too)
Used by the user in the manual calibration rounds in the FM24 editor (Roma, Milan, Juventus, Inter so far). The code
applies it to the countries of calibration.COUNTRIES (Spain and Italy, all players, user 2026-12-23), before the user's edits; these are captured in `reference/2003/manual_edits/` and applied last. Replaces the
two practices of 2026-12-20, the user's v2 document and v3 (2026-12-22: FM07-08 was the reference of the higher-value list
for players born up to 1983). "Original" = the 2003/04 value, "reference" = the anchor FM's.

**1. Reference FM (anchor):** FM13, for every attribute and every age. Player or attribute missing in FM13 (e.g. retired by
2012: Maldini, Montella) → FM07-08. Read the values in the editor, not on the game's player screen: the game shifts the
CA-weighted attributes (Rüştü: most 1 higher on screen). Real birth years; born up to 1983 = 29 or older in 2012, when the physical decline starts.

**Higher-value list:** physical - all eight (acceleration, pace, agility, stamina, strength, jumping, balance, natural
fitness); mental - work rate, off the ball, bravery, aggression, determination, flair, teamwork; technical -
dribbling only (tackling left out: it falls only at the end of the career).

Teamwork (added by the user 2026-12-23) is slow to develop in game (community figures: the highest growth cost of those
listed, about 5.75x) and does not fall with age (Iniesta 11 → 17). Leadership left the list (user 2026-12-23): it rises with
age, so FM13's value is a veteran's → steps 4-6 (Puyol 16, FM13 19 → 18).

**Kept when above the reference** (FM13's lower value is mostly ageing; evidence in
[../discussions/player_attributes.md](../discussions/player_attributes.md)), born up to 1983:
- acceleration, pace, agility, stamina: only raised, never lowered (Puyol: pace 18, FM13 14 → 18);
- determination (Ronaldinho 17, FM13 14 → 17);
- goalkeepers' reflexes, only when the anchor shows him at 35 or older: born up to 1977 with FM13, up to 1972 with FM07-08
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

**Dropped from v2:** the 23-27 anchor window with its tie-break and long-peak cases, the separate volatile list, CA compensation,
the criteria and 3-attribute limit of the ±1 margin, the floor of 17 for identity attributes.

## CA / PA of young players — the user's rule (user 2026-12-22; applied by `retro2003/calibration.py`, Spain and Italy)
The editor's recommended CA is not in the file: the build estimates it and writes the downward exception only when the CA is
13 or more above the estimate; 7 to 12 above → listed in `output/2003/fm24/<country>_calibration.md` to be read in the editor.

Goal: keep high-PA youngsters from starting with very low attributes, developing out of character and never getting
near the player they became. Scope: ages 14 to 21 (14 = the game's minimum; 19-21
added by the user 2026-12-23). Older players: the CA is never edited, but for the 22-23 case below. Applied AFTER the rule of thirds.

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
  the safe CA. Otherwise the game raises the CA-weighted attributes to fit the CA and undoes the calibration. Saviola, 21:
  CA 180, PA 185, recommended 162, safe 160 → 162 (FM07-08 162, FM13 145). The PA is not changed.
- Middle of the range (option for the big prospects the user most wants to preserve, negative PA only): safe CA + 15 = the
  average draw - gap (-9 at 18 → 125). It then takes the place of the safe value in the adjustment, still only
  upwards. The other players use the safe value. Reason: the safe value keeps the gap only in the worst draw.
- Formula at 0 or less (low PA at a low age, e.g. PA 100 at 14) → the CA stays as it is.
- The game corrects the attributes to fit the CA. When attributes are edited, technical and mental first, not physical.
- Answer format when the user asks for a CA: only the safe CA, the maximum CA and the adjustment (current → new).
