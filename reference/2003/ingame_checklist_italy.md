# In-game checklist (minimum) — 2003/04 country file

Run after: import `output/2003/fm24/<country>_fm24_final.xml` over the default FM24 database → merge with
"Empty Database 24.3.0.fmf" → new game with the country's leagues loaded (top division down to the lowest one the
file covers). Note only what fails (one screenshot each). Values below are Italy's (pilot, 2026-12-13); for another
country swap in its own clubs / persons.

## 1. Game start
- [x] Game starts without a league-size error ("Requer 20 equipas…").
- [x] Top division = the 2003/04 clubs (`output/2003/fm24/<country>_divisions.md`). Italy: Ancona, Reggina,
      Siena, Chievo, Perugia, Modena, Empoli in Serie A; Atalanta, Napoli, Fiorentina, Genoa in Serie B.
- [x] Second division and the groups below have the expected sizes (Italy: Serie B 20, Serie C 3 × 20).
- [x] Extinct clubs (rosters json `extinct`) are in no competition. Italy: Reggina 1914 (2000294941); Reggina
      1165 plays Serie A.

## 2. Squads (3 big clubs + 1 small)
- [X] Created persons complete — height, birth city, declared for the nation. Italy: Buffon and Thuram at Juventus.
- [X] Ages as in 2003. Italy: Totti at Roma, 27.
- [COUTO 2X, REDONDO ONCE] Persons merged from duplicates appear once. Italy: Fernando Couto at his 2003 club; Redondo once.
- [X] Persons created from the port's save are players, not staff. Italy: Baldini, Battisti at Sora.
- [X] Post-2003 persons absent (person search). Italy: Donnarumma, Zaniolo, Mourinho.
- EXTRA: CHECK MONTELLA SALARY, STRANGELY HIGH, NEEDS VALIDATION; CHIVU AS WELL; CHECK MANCINI HISTORIAL, LOOKS STRANGE; 

## 3. Clubs
- [X] League history ends in the previous season. Italy: Roma's last row 2002/03.
- [?] Negative points kept. Italy: Mezzocorona 2017 = -2; last row 2003.
- [?] "Other income" has no rows dated after 2003. Italy: Napoli, Juventus.
- [MARCHISIO JUVE LEGEND DESPITE 17 YEARS AND ONLY 1 YEAR AT CLUB; IS THERE NO CHIELLINI IN THIS DB?; PIRLO, BONNUCI AND SERVERAL PLAYERS AS FAVOURITE FOR JUVE; CHECK FOR OTHER CLUBS AS WELL] Favourite / disliked persons of 2–3 clubs: no empty rows (if any, note the clubs — mass check, item 4).

## 4. Running
- [x] Advance to the first matchday: fixtures generated, matches play without a crash.
- [?] Transfer / wage budgets of the country's clubs plausible (nation tables, NTRv / NWGv).

## 5. Hand-over
- [x] Save the game and give Claude the `.fm` path → automatic mass check (every empty row, every squad, every
      history). PATH: "/anexos-claude/Sem Título - Football Manager 24 (Itália - teste de merge).fm"
