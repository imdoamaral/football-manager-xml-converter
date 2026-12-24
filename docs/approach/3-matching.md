# 3. Matching entities between versions

**Question:** who is this person, club or competition in the other version?

## Persons

Ids are stable between versions for most of the persons of the original game, but not for everyone: retired players come
back under a new id, and persons created in an editor get a random one. So match in layers, from safe to loose, and stop
at the first that gives **one** candidate:

1. Same id, and the surname agrees.
2. Surname and exact birth date (without accents, dates brought back to the real year).
3. First name and surname, and birth year.
4. Full name, and exact birth date.
5. Loose rules (spelling variants, a year off). These go to a **review list**; a rejection is stored and respected in
   the next run.

A common name is not evidence by itself: many players are just "Carlos" or "Fernando", and among tens of thousands of persons some share the
birth date. When the surnames differ, ask for a club in common in the two careers, taken from the source and not from your own output, which may
already hold data of the wrong pair.

Match against the data as it came, never against values an earlier run wrote: once a wrong pair has copied its birth date into your file, the
next run sees an exact match. Test it: a second run on the new output must give the same pairs.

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
- With the common name and the birth date alone, about 50 pairs in Spain and Brazil were another person (Moisés Teixeira dos Reis / Moisés
  Trujillo). Comparing two sources did not show it, because both were matched by the same rule; the careers did.
- Alessandro Servi was in the file twice, at two clubs. FM13's career data and a public career table agreed on
  the club of 2003/04.
- An id shared by a person and a club once removed a whole club from its division.
