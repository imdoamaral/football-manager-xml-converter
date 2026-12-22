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
| Favourite / disliked clubs | Pfvc, Pdsc | same; a disliked club that is the person's retro club is left out — for every person, retro rows too (Cassano / Roma, Vieri / Inter) |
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

2026-12-18 (user): injury proneness from FM07-08 over FM13 (the other hidden attributes stay FM13's); persons in `POSITIONS_FROM_PORT` keep the port's positions (Mancini, Roma); a favourite / disliked club FM24 already holds for the person is not added again by the file.

## Rule of thirds v3 — the user's manual calibration (documentation only, not automated; user 2026-12-22)
Used by the user in the manual calibration rounds in the FM24 editor (Roma, Milan, Juventus, Inter so far). The code
does not apply it; the user's edits are captured in `reference/2003/manual_edits/` and applied last. Replaces the
two practices of 2026-12-20 and the user's v2 document. "Original" = the 2003/04 value, "reference" = the anchor FM's.

**1. Reference FM (anchor)**

| Attributes | Born up to 1983 | Born 1984 or later |
|---|---|---|
| General (all others) | FM13 | FM13 |
| Higher-value list (below) | FM07-08 | FM13 |

Real birth years. Born up to 1983 = 29 or older in 2012, when the physical decline starts. Player or attributes missing
in the indicated FM (e.g. retired by 2012: Maldini, Montella) → the other FM.

**Higher-value list:** physical - all eight (acceleration, pace, agility, stamina, strength, jumping, balance, natural
fitness); mental - work rate, off the ball, bravery, aggression, determination, leadership, flair; technical -
dribbling only (tackling left out: it falls only at the end of the career).

**2. Steps per attribute**
1. Original without a value (0) → the reference.
2. Higher-value list, original below the reference → the reference, at any age.
3. Flair above the reference: born 1979 or later → the reference; born up to 1978 → steps 4-6, like dribbling.
4. Thirds: move the original towards the reference by difference / 3 rounded UP; a difference of 1 is not adjusted
   (2-3 → 1, 4-6 → 2, 7-9 → 3, 10-12 → 4, 13-15 → 5, 16-18 → 6, 19 → 7).
5. ±1: move 1 more point towards the reference, unless the value is already within 1 point of it (so 1 point
   above stays, whatever the CA).
6. Cap: only if the value is still 4 or more points away → exactly 3 points from the reference.

Steps 4-6 in short, above or below: original difference 1-4 → ends 1 away; 5 → 2 away; 6 or more → 3 away.
Examples: 6 with reference 15 → 9 → 10 → 12; 20 with reference 12 → 17 → 16 → 15.

**3. CA:** no manual compensation; the game shifts the CA-weighted attributes to fit the CA when a save starts.

**Known limit:** those born up to 1978 were already 29 or older in 2007, so FM07-08 may show some decline too.

**Dropped from v2:** the 23-27 anchor window with its tie-break and long-peak cases, the separate volatile list, CA compensation,
the criteria and 3-attribute limit of the ±1 margin, the floor of 17 for identity attributes.

## CA / PA of young players — the user's rule (documentation only, not automated; user 2026-12-22)
Goal: keep high-PA youngsters from starting with very low attributes, developing out of character and never getting
near the player they became. Scope: ages 14 to 18 (14 = the game's minimum). Applied AFTER the rule of thirds.

Reference CA = PA - the age's gap:

| Age | 14 | 15 | 16 | 17 | 18 |
|---|---|---|---|---|---|
| Gap | 100 | 80 | 60 | 50 | 40 |

- Fixed PA: safe CA = maximum CA = PA - gap (18 years old, PA 145 → 105).
- Negative PA (the game draws the PA in a range): safe CA = lowest draw - gap, maximum CA = highest draw - gap.

Safe / maximum CA by negative PA (ranges given by the user 2026-12-22; "-" = the formula gives 0 or less):

| PA | Draw | 14 | 15 | 16 | 17 | 18 |
|---|---|---|---|---|---|---|
| -10 | 170-200 | 70 / 100 | 90 / 120 | 110 / 140 | 120 / 150 | 130 / 160 |
| -95 | 160-190 | 60 / 90 | 80 / 110 | 100 / 130 | 110 / 140 | 120 / 150 |
| -9 | 150-180 | 50 / 80 | 70 / 100 | 90 / 120 | 100 / 130 | 110 / 140 |
| -85 | 140-170 | 40 / 70 | 60 / 90 | 80 / 110 | 90 / 120 | 100 / 130 |
| -8 | 130-160 | 30 / 60 | 50 / 80 | 70 / 100 | 80 / 110 | 90 / 120 |
| -75 | 120-150 | 20 / 50 | 40 / 70 | 60 / 90 | 70 / 100 | 80 / 110 |
| -7 | 110-140 | 10 / 40 | 30 / 60 | 50 / 80 | 60 / 90 | 70 / 100 |
| -65 | 100-130 | - / 30 | 20 / 50 | 40 / 70 | 50 / 80 | 60 / 90 |
| -6 | 90-120 | - / 20 | 10 / 40 | 30 / 60 | 40 / 70 | 50 / 80 |
| -55 | 80-110 | - / 10 | - / 30 | 20 / 50 | 30 / 60 | 40 / 70 |
| -5 | 70-100 | - / - | - / 20 | 10 / 40 | 20 / 50 | 30 / 60 |
| -45 | 60-90 | - / - | - / 10 | - / 30 | 10 / 40 | 20 / 50 |
| -4 | 50-80 | - / - | - / - | - / 20 | - / 30 | 10 / 40 |

- The adjustment is always upwards: CA below the safe value → raise it to the safe value; at or above it → not reduced.
- Middle of the range (option for the big prospects the user most wants to preserve, negative PA only): safe CA + 15 = the
  average draw - gap (-9 at 18 → 125). It then takes the place of the safe value in the adjustment, still only
  upwards. The other players use the safe value. Reason: the safe value keeps the gap only in the worst draw.
- Formula at 0 or less (low PA at a low age, e.g. PA 100 at 14) → the CA stays as it is.
- The game corrects the attributes to fit the CA. When attributes are edited, technical and mental first, not physical.
- Answer format when the user asks for a CA: only the safe CA, the maximum CA and the adjustment (current → new).
