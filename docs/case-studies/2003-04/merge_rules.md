# Merge rules: how an overlay source combines with the retro values

One place for the user's decisions on what an overlay source (FM17 in the 2001/02 work; FM19 / FM24 / FM17 in the
2003/04 work) does to a person's values. Gathered 2026-12-06 from the working notes and the code
(person_builder.py, the 2001/02 converter). Decided with FM17 as the source (user, 2026-12-05); for the 2003/04
work the same mechanics apply to every source, the ORDER of sources per field is set separately (below).

## Two kinds of fields
**REPLACE** — the source's value wins outright; the retro value for that property is dropped (the 2001/02 converter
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

**Positions (user, 2026-12-24):** FM 2008's are not taken when none of its main positions (18 or more) is a main one of 2003: 189 players keep
2003's, the 34 the 2007/08 XML had changed before (Helguera, Kily González, Gilberto...) included.

**Order of the steps (user, 2026-12-24):** 1. FM13, then FM 2008; 2. base persons, fields still empty (`fill_lost_fields`: the merge loses them):
the FM19 and FM23 saves when they agree - one alone may hold a number the game drew -, then FM24's own database; 3. attribute repairs;
4. balancing (it reads the feet, so step 2 comes first). Reputations, caps and feet: the saves only. Visible and hidden attributes no
source has stay empty: the saves mostly hold drawn numbers (Spain: 66 of 333 equal in both).

FM 2008 overlay (user 2026-12-16; since 2026-12-24 `retro2003.fm08_db_reader`, `fm24_layer.fm08_fill`): source = the game's own database, patch 8.0.2, completed by the release database for players the patch retired. It replaced a 2007/08 retro XML built on it (90 % of the attributes and 91 % of the staff attributes equal, the XML 0.04 higher on average). It fills, per person, only the groups FM13 gives no value for: positions, feet, hidden attributes (taken as FM 2008 has them, aged 4 years - Maldini's injury proneness 17), preferred moves, personality (only when FM13 has none; a partial FM 2008 personality = those fields only), staff attributes / CA / PA (non-players in 2003/04). Fields FM 2008 does not name are not touched. Players, coaches and directors. Order (user 2026-12-16): FM23 port / FM19 → FM13 → FM 2008 (only the groups FM13 left empty; FM 2008 never replaces an FM13 value).

Positions (user 2026-12-18): a player the file gives positions gets all 14; a position no source names is 0 (`fm24_layer.positions_complete`). History of FM19 base stubs revived by the MadScientist: the FM19 XML's rows, not the FM19 save block (`fm19_lost_fields.stub_history`).

2026-12-20 (user): height / weight - for persons the file creates and writes no value for (FM19 / FM23 empty), FM 2008's value, else FM13's (2012); FM19 / FM23 / FM24 values never replaced. Exception to the order above: FM 2008 first here (2007/08 is closer to 2003/04 - more realism).

2026-12-18 (user): injury proneness from FM 2008 over FM13 (the other hidden attributes stay FM13's), only for persons born up to 1983 since 2026-12-23 (user: born 1984 or later → FM13; Messi 14 in FM 2008, 5 in FM13 and the retro DB); persons in `POSITIONS_FROM_PORT` keep the port's positions (Mancini, Roma); a favourite / disliked club FM24 already holds for the person is not added again by the file.

2026-12-24 (user), three additions:
- Favourite / disliked clubs of FM 2008 for a person FM13 gives none; a club FM24 lacks is left out.
- Birth date wrong in the retro database and in no other one: `fm24_layer.BIRTH_DATES`, one by one, with the source.
- Birth date: where FM 2008 and CM 03/04 have the same date for the same id and full name, it replaces the file's (Marques). FM13's
  date, when the pair has one, comes first.
- Career of CM 03/04 (`cm0304_history`, seasons before 2003, no competition) for a person the file creates whose history is empty. An existing
  history is never completed or changed. Pair proved by the id shared with FM 2008 / FM13, or by full name and birth date.
  With a career, the rule of the club legends (joined from 2000/01 on = deleted) reaches more persons; namesakes are told apart by the id.
- Alternative stadiums (`Calt`) cleared where the file changes the club's stadium. Affiliations (`Cafl`) only where the original clears them.
- Club legends / icons: deleted when the person came to the club from 2003 on by FM24's career, else FM13's, whether or not he is in the file.
- The club lists of persons (legends, icons, favourites, disliked) are written anew when any row changes: one clear, then the rows that stay,
  the persons found by id first, then by name. Coaches follow the same date rule (Cuca, 2011). A legend's namesake stays linked (user).
- Reputations left out for players of the national divisions with CA 110+, reputation below 80 and no wage.

## Attribute repairs (always on, `retro2003/attributes.py`)
They correct wrong or missing data and never change a possible value of the retro database. Anchor: FM13, else FM 2008.

| Case | Result |
|---|---|
| Attribute missing or 0 | the anchor's value (left alone, the game draws one: Piqué, Busquets) |
| 100 or more ('131', '1113') | typing error of the port → the anchor's value |
| 21 to 99 | 20, as the game reads it |
| PA missing, base person | the PA of the port's day-one save (Messi); a created person's stays empty |
| No anchor | unchanged |

Changing possible values is a matter of taste, so it is not a merge rule: see the optional
[player balancing](../../../extras/player_balancing/README.md) (rule of thirds, CA / PA of young players).
