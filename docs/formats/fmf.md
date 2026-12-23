# Editor file (.fmf)

**Result: not readable.** The contents are encrypted. Open the file in the editor of its version and save it as XML.

Analysis of an FM21 editor file (13 MB, 2026-11-29):

- The container can be parsed: `02 01 "afe."` with the data, then `02 01 "fmf."` with u32 length and a zstd stream that holds the
  table of files (names, offsets, sizes, dates). The changes are in a `.dbc` file.
- Each stored file is the original size + 40 bytes: two u32 with the value 16, two 16-byte fields (by their size, an initial vector
  and an authentication tag) and the encrypted data, with no padding.
- 8.00 bits of entropy per byte and no repeated blocks. An image in the package does not start with the image signature. It
  is encrypted, not only compressed.

Reading it would need the key inside the game's program. That was not pursued, and it is not needed: the editor exports
the same content as XML.

Saves (`.fm`) of FM17, FM19, FM21, FM23 and FM24 use the same `fmf.` container **without** the encrypted layer. The FM13 save examined does
have it.

Graphics packages also use the `.fmf` extension; those can be opened by the official resource archiver.
