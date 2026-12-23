# IDs confirmed in the FM 2021 editor

Read this before generating or regenerating any country.
**NEVER guess IDs for competitions, nations, clubs, or any FM entity** — they come from the data or the editor.

## Minimum ID standard per nation (required before generating any new XML)

Since 2026-12-05 (user): `python -m retro2001.check_country_ids <country>` checks the configured ids against the MASTER
(Cdvi / Clhs / chst of the country's clubs) and the FM21 save (competition table, top-competition club lists),
with names from `reference/2001/comp_names.json` (sortitoutsi titles). The user confirms in the FM 2021 editor only
what it flags: MISSING (used by the country's clubs, not configured), NOT IN SAVE (configured id absent from the
save — the Serie C/A and Segunda B5 typos would have been caught), UNUSED (configured, referenced nowhere),
NATION ID (shares the integer with a nation). INTERNATIONAL / OTHER COUNTRY lines are information. Every item
below must be covered (configured, or explained) before splitting.

### REQUIRED
| Item | Reason |
|---|---|
| Nation ID (`NNAT_NATION`) | Nationality fallback for players without a mapped club |
| Division 1 (top league) | Captures all elite clubs |
| Division 2 | Captures professional second-tier clubs |
| Division 3 | Captures relevant semi-professional clubs; without this, third-tier clubs are missed |
| Main national cup | Captures players in cup history records |

### RECOMMENDED
| Item | Reason |
|---|---|
| Division 4 | Covers the full professional pyramid; common in European retro patches |
| All variants/groups of level 3 | e.g. Serie C1/A, C1/B, C1/C — the database uses different IDs per group |
| All variants/groups of level 4 | e.g. Segunda B1–B5, German regional divisions |
| Super cup / secondary cup | Captures extra competition history records |

### UNNECESSARY (unless there is a specific reason)
- Division 5 and below — semi-professional/amateur, rarely present in the retro patch.
  Including them increases the risk of capturing clubs with colliding IDs without practical benefit.

### Pending IDs by nation
| Country | What still needs confirmation in the editor |
|---|---|
| Greece | 3rd Division - North (level 3) — confirm whether it exists in the database |
| Italy | Serie C/A = **43127172** (2026-12-05: 23127172 was a typo — absent from the MASTER and from both saves' competition tables; 43127172 is in both and in 153 MASTER rows) |
| Other countries | All IDs — no new nation should be generated without confirming the minimum required |

---

## New person ids in FM24 (re-created FM21-base persons)
Confirmed 2026-11-29 in the FM24 editor: Totti = 2002042189, Montella = 2002042190, a new player created in the
editor gets **2002042191** (next free id). person_builder.py allocates from 2002042191 upward. The MASTER's
highest person id is 2000070947 and the remap formula ends at ~2000009693, so no overlap. The range is shared by
ALL countries: each country continues after the last id the previous one used (record it here). Next free id confirmed in the FM24 editor 2026-12-05 (database with the Italy file imported):
**2002044070** (corrected by the user 2026-12-05; 2002044084 was an earlier reading) → Spain starts there (the
editor renumbers created persons, so the next free id is read in the editor, not computed).

| Country | First id | Last id |
|---|---|---|
| Italy (`NEW_ID_BASE` in convert_to_fm24.py; 1,276 persons since 2026-12-05 (+59 by save nationality, −15 foreigners swallowed by a uid collision); earlier test files used 2002042191–193 too) | 2002042191 | 2002043466 |
| Spain (`NEW_ID_BASE`; 773 persons, run 2026-12-05) | 2002044070 | 2002044842 |

## Nations (Nnat field / NNAT_NATION)
| Nation | ID |
|---|---|
| Italy | 776 |
| Spain | 796 |
| England | 765 |
| Scotland | 793 |
| Portugal | 788 |
| Netherlands | 784 |
| Turkey | 799 |
| Denmark | 764 |
| Greece | 772 |
| Brazil | 1651 |
| Argentina | 1649 |
| Chile | 1652 |
| Colombia | 1653 |
| Uruguay | 1657 |
| Paraguay | 1655 |
| Peru | 156 |
| Bolivia | 1650 |
| Ecuador | 1654 |
| Venezuela | 1658 |
| Mexico | 379 |
| USA | 390 |
| Costa Rica | 366 |
| Honduras | 376 |
| Panama | 382 |
| Jamaica | 377 |
| Haiti | 375 |
| Trinidad and Tobago | 389 |
| Canada | 364 |
| Belgium | 757 | Switzerland | 798 | Austria | 755 |
| Russia | 791 | Poland | 787 | Sweden | 797 |
| Czech Republic | 763 | Slovakia | 794 | Hungary | 773 |
| Romania | 790 | Bulgaria | 760 | Croatia | 761 |
| Serbia | 802 | Slovenia | 795 | Bosnia | 759 |
| Ukraine | 800 | Belarus | 758 | Moldova | 783 |
| Ireland | 789 | Northern Ireland | 785 | Wales | 801 |
| Norway | 786 | Finland | 768 | Iceland | 774 |
| Faroe Islands | 767 | Albania | 752 | Kosovo | 217945 |
| Montenegro | 62002127 | North Macedonia | 781 | Cyprus | 762 |
| Malta | 782 | Gibraltar | 214394 | Crimea | 215446 |
| Georgia | 770 | Armenia | 754 | Azerbaijan | 756 |
| Kazakhstan | 119 | Estonia | 766 | Latvia | 777 |
| Lithuania | 779 | Israel | 775 | Andorra | 753 |
| Liechtenstein | 778 | Luxembourg | 780 | San Marino | 792 |
| Others | **not confirmed** — ask the user |

> **Recorded corrections:**
> - ID 1655 was labelled "uruguay" — confirmed as Paraguay. Uruguay = 1657.
> - ID 785 was labelled "norway" — confirmed as Northern Ireland. Norway = 786.
> - ID 789 was labelled "scotland" — confirmed as Ireland. Scotland = 793.
> - ID 781 was labelled "ireland" — confirmed as North Macedonia. Ireland = 789.

Nation codes in the FM21 export (ITA, ESP…) → `CONFIRMED_NATION_CODES` in convert_to_fm24.py, plus majority vote
from the patch's Pnti records (learned extras e.g. FRA 769, GER 771, MAR 34, AUS 1435).

---

## Clubs
| Club | ID |
|---|---|
| AS Roma | 1100 (confirmed via Totti and Batistuta Pcti) |
| Barcelona | 1708 (→ competition 67) |
| Real Madrid | 1736 (→ competition 67) |
| Arsenal | db_unique_id 2585570312794 |
| Cremonese | 1125 |
| Pisa | 2215 |
| Frosinone | 2199 |
| Südtirol | 829172 |
| Catanzaro | 1119 |
| Avellino | 1108 |
| Virtus Entella | does not exist in FM21 |
| Free agents (virtual team) | 1171 (`FREE_AGENT_TTEA`) — ignore in club lookups |

Full Italian club lists per division: `reference/2001/rosters/italy.json`.

---

## Competitions — Italy
| Competition | ID |
|---|---|
| Serie A | 32 |
| Serie B | 33 |
| Serie C1/A | 34 |
| Serie C1/B | 35 |
| Serie C2/A | 36 |
| Serie C2/B | 37 |
| Serie C2/C | 38 |
| Serie C1/C | 39 |
| Serie C1 | 145429 |
| Serie C2 | 145430 |
| Coppa Italia | 1301412 |
| Supercoppa Italiana | 1301414 |
| Serie C/A (v1) | 43127172 |
| Serie C/A (v2) | 43121712 |
| Serie C/B (v1) | 43121713 |
| Serie C/B (v2) | 43127173 |
| Serie C | 43127171 |
| Serie C/C | 43127174 |

Serie C Group A = 43127172, B = 43127173, C = 43127174 (confirmed in the editors); Serie D groups 1400400–1400408
(rosters in `reference/2001/rosters/italy.json`). 2003/04 DB (FM23 editor, user 2026-12-08): 1400403 = Serie D Girone D;
1301394 = UEFA Champions League, 1301397 = UEFA Super Cup.

## Competitions — France
| Competition | ID | Level |
|---|---|---|
| Ligue 1 | 16 | 1 |
| Ligue 2 | 17 | 2 |
| Championnat National (N1) | 18 | 3 |
| National 2 - A | 19 | 4 |
| National 2 (generic) | 145438 | 4 |
| National 2 - B | 914522 | 4 |
| National 2 - C | 914523 | 4 |
| National 2 - D | 914524 | 4 |
| Trophée des Champions | 109288 | cup |
| Coupe de France | 1301407 | cup |
| Coupe de la Ligue BKT | 1301408 | cup |

## Competitions — Scotland
| Competition | ID | Level |
|---|---|---|
| Scottish Premiership | 45 | 1 |
| Scottish Championship | 46 | 2 |
| Scottish League One | 47 | 3 |
| Scottish League Two | 48 | 4 |
| SPFL Trust Trophy | 120798 | cup |
| Scottish Cup | 1301430 | cup |
| Betfred Cup | 1301431 | cup |

*Scotland has no super cup in this database (confirmed in the editor).*

## Competitions — Germany
| Competition | ID |
|---|---|
| Bundesliga | 22 |
| 2. Bundesliga | 23 |
| Regionalliga North | 26 |
| Regionalliga Southeast | 27 |
| Regionalliga (generic) | 146957 |
| 3. Liga | 35010926 |
| DFB-Pokal | 1301410 |
| Regionalliga Northeast | 91107110 |
| Regionalliga Southwest | 91107111 |
| DFL-Supercup | 92030194 |

## Competitions — England
| Competition | ID |
|---|---|
| Premier League | 11 |
| Sky Bet Championship | 12 |
| Sky Bet League One | 13 |
| Sky Bet League Two | 14 |
| Vanarama National League | 109201 |
| FA Trophy | 109202 |
| FA Cup | 1301426 |
| Carabao Cup | 1301427 |
| FA Community Shield | 1301428 |
| Papa John's Trophy | 1301429 |

## Competitions — Argentina
| Competition | ID | Type |
|---|---|---|
| Primera División (generic) | 102421 | level 1 |
| Primera División - Apertura | 74 | level 1 |
| Primera División - Clausura | 75 | level 1 |
| Segunda División | 102422 | level 2 |
| Liga Metropolitana B | 108508 | level 3 |
| Third Division (generic) | 108573 | level 3 |
| Liga Interior A | 108509 | level 3/4 regional |
| Liga Interior B | 14037261 | level 4 regional |
| Copa Argentina | 14043892 | cup |
| Copa de la Superliga | 223470 | cup |
| Pre-Libertadores Argentina | 216347 | cup/qualifier |
| Supercopa Argentina | 14063636 | cup |

## Competitions — Brazil
| Competition | ID | Type |
|---|---|---|
| Brasileirão Série A | 102423 | level 1 |
| Brasileirão Série B | 107191 | level 2 |
| Brasileirão Série C | 107192 | level 3 |
| Brasileirão Série D | 19127222 | level 4 |
| Copa do Brasil | 102427 | cup |
| Supercopa do Brasil | 19106793 | cup |
| Campeonato Paulista | 102426 | state |
| Campeonato Carioca | 102424 | state |
| Campeonato Mineiro | 309682 | state |
| Campeonato Gaúcho | 302205 | state |
| Campeonato Baiano | 309678 | state |
| Campeonato Catarinense | 309688 | state |
| Copa do Nordeste | 309697 | regional |

*Remaining state championships (PE, CE, PR, GO, etc.) not confirmed — add on demand.*

## Competitions — Greece
| Competition | ID | Level |
|---|---|---|
| Super League Greece | 129650 | 1 |
| Football League (2nd div) | 129651 | 2 |
| Gamma Ethniki (generic) | 690094 | 3 |
| Gamma Ethniki - South | 694365 | 3 |
| Gamma Ethniki - North | **PENDING** | 3 — confirm whether it exists in the database |
| Greek Cup | 129649 | cup |

*Super cup and level 4 not confirmed — recommended, not required.*

## Competitions — Denmark
| Competition | ID | Level |
|---|---|---|
| SAS Ligaen | 6 | 1 |
| 1. Division | 7 | 2 |
| 2. Division | 8 | 3 |
| 3rd Division | 2000016262 | 4 |
| DBU Pokalen | 1301406 | cup |
| Danish Super Cup | 920953 | cup — defunct in database (included for historical records) |

## Competitions — Turkey
| Competition | ID | Level |
|---|---|---|
| Süper Lig | 130286 | 1 |
| PTT 1. League | 463479 | 2 |
| Spor Toto 2. League (generic) | 463481 | 3 |
| Spor Toto 2. League Group 1 | 463485 | 3 |
| Spor Toto 2. League Group 2 | 463486 | 3 |
| Ziraat Turkish Cup | 130284 | cup |
| TFF Super Cup | 155007 | cup |

*TFF 3. Lig (level 4) not confirmed — recommended, not required.*

## Competitions — Netherlands
| Competition | ID | Level |
|---|---|---|
| Eredivisie | 29 | 1 |
| Keuken Kampioen Divisie | 30 | 2 |
| Tweede Divisie | 37059991 | 3 |
| Derde Divisie - Saturday | 37059992 | 4 |
| Derde Divisie - Sunday | 37059993 | 4 |
| KNVB Cup | 1301411 | cup |
| Johan Cruyff Shield | 120861 | cup |

## Competitions — Portugal
| Competition | ID | Level |
|---|---|---|
| Primeira Liga | 60 | 1 |
| Segunda Liga | 61 | 2 |
| 3rd Division | 2000015975 | 3 |
| Taça de Portugal | 1301421 | cup |
| Taça da Liga | 55006606 | cup |
| Supertaça Cândido de Oliveira | 11505 | cup |

## Competitions — Spain
| Competition | ID |
|---|---|
| Primera División | 67 |
| Segunda División | 68 |
| Segunda B1 | 69 |
| Segunda B2 | 70 |
| Segunda B3 | 71 |
| Segunda B4 | 72 |
| Segunda B (generic) | 121091 |
| Copa del Rey | 1301422 |
| Supercopa de España | 1301423 |
| Segunda B5 | 2000032789 |
| Second Division Pro | 2000048840 |
| Second Division Pro A | 2000048844 |
| Second Division Pro B | 2000048846 |

(2026-12-05: the Segunda B5 and Second Division Pro ids were written with an extra zero (20000032789…); the corrected ids are in the MASTER (B5: Cdvi rows) and all four are in the FM21 save's competition table.)
