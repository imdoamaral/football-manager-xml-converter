# 3. Matching entities between versions

**Question:** who is this person, club or competition in the other version?

## Persons

Ids are stable between versions for most of the persons of the original game, but not for everyone: retired players come
back under a new id, and persons created in an editor get a random one. So match in layers, from safe to loose, and stop
at the first that gives **one** candidate:

1. Same id, and the surname agrees.
2. Surname and exact birth date (without accents, dates brought back to the real year).
3. First name and surname, and birth year.
4. Full name or common name, and exact birth date.
5. Loose rules (spelling variants, a year off). These go to a **review list**; a rejection is stored and respected in
   the next run.

Two candidates means no match. A wrong match does more damage than a missing one.

## Duplicates

A database that went through several authors has persons twice. Look for the same name and birth date in your own output, not only
between sources. When the records differ (another club, another ability), it takes research to say which is right: the career in
other versions, then public sources.

## Clubs and competitions

- Club ids are stable, but clubs die and are re-founded: the history can be under the successor's id.
- Division sizes are rules in the game. Compare your club list with the size the target version asks for *before* the
  import, or the game does not start.
- The same integer can be a person, a club and a nation. Always match with the record type.

## From the cases

- Totti has a different id in FM19, FM21 and FM24. Name and birth date find him in all of them.
- Matching by surname only missed "Fábio Aurélio", registered under his full name; the full-name rule found him, and nine more persons in
  Italy.
- Alessandro Servi was in the file twice, at two clubs. FM13's career data and a public career table agreed on
  the club of 2003/04.
- An id shared by a person and a club once removed a whole club from its division.
