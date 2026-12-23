# 2. Decoding a format

**Question:** how do I read (or write) a format that has no documentation?

## The editor's XML: compare two minimal files

1. Make the **same tiny change** in the old and the new editor (one person, one field) and save both as XML.
2. Compare them. The differences are the conversion rules: record version, how a reference is written, which extra fields a list row
   has.
3. Repeat for each kind of change: creating a person, adding a history row, editing it, deleting it, clearing a list.
4. Import a file built with those rules and read the editor's success column.

Property names are four letters stored as a number (`Pfna` = 1348890209), and they are mostly the same in every version. Once you
have one editor's list, you can read the others. Record details: [editor XML](../formats/editor_xml.md).

## Binary files: use a person you know

1. **Container first.** Look at the first bytes. FM files start with a short tag (`fmf.`, `tad.`, `afe.`) and then hold zlib or
   zstd streams plus a table of files. Flat, maximum entropy with no such stream means encryption: stop there and look for another
   source.
2. **Pick an anchor** whose values you can see in the editor: a famous player with extreme attributes.
3. **Find the anchor by something unique**, such as the birth date or the id, then look at the bytes around it.
4. **Propose an offset, then test it on thousands.** An offset that fits one player is a coincidence. Compare the
   whole population with values you already trust and demand 97-100%.
5. **Expect versions to be cousins.** The next version is often the same layout with a few bytes inserted. Let
   shared players vote on the shift instead of starting again.
6. **References are table positions, not ids.** Find the table (records with position, id, id) before you read clubs, nations
   or competitions.
7. **Write the evidence next to the reader:** how many matched, on whom, and what is still open.

## From the cases

- FM23's person record is FM21's with four more bytes after the header. 1,255 players present in two saves
  voted for each offset.
- Ability-weighted attributes in a save are `5 x editor value + a shift` per player: the game adjusts them to the current
  ability. The editor's values cannot be recovered from the save alone.
- **A signed byte read as unsigned** made a disliked club (-10) a favourite (246). The clue was a value outside the
  field's range: check ranges on everything a reader produces.
- **Aligning by order is fragile.** Career blocks have no pointer to the person in some versions. A shifted alignment gave
  Nesta another player's career; a second source now has to agree.
