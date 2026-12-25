# Converting data between Football Manager versions

A model that demonstrates how to approach data conversion between Football Manager versions: editor XML, save games and
database files.

Football Manager has no official way to take a database from one version to another. A retro season made for FM19 or FM21
does not open correctly in FM24: record formats, ids, dates and league structures change. This repository shows **how to work that
out**, step by step, with a real conversion as the example.

It is not a converter ready to run on any file. It is a method, a set of format notes and the code of a case that you can
follow and adapt.

## The approach

| Step | Question |
|---|---|
| [1. Sources](docs/approach/1-sources.md) | What does each file really hold? |
| [2. Decoding](docs/approach/2-decoding.md) | How do I read a format nobody documented? |
| [3. Matching](docs/approach/3-matching.md) | Who is this person in the other version? |
| [4. Combining](docs/approach/4-combining.md) | Optional, with more than one source: which one wins? |
| [5. Writing and checking](docs/approach/5-writing-and-checking.md) | How do I find mistakes before the slow import? |
| [6. Learning from failures](docs/approach/6-learning-from-failures.md) | The editor refused a change: what does that say? |

**Want to do your own?** Start with [Adapting to another version, database or task](docs/approach/adapting.md).

## What can be read

| Game | Editor changes as XML | Save | Installed database |
|---|---|---|---|
| Championship Manager 03/04 | - | - | yes |
| FM 2008 | - | - | yes |
| FM13 | - | encrypted | yes |
| FM17 | - | yes | - |
| FM19 | yes | yes | - |
| FM21 | yes | yes | - |
| FM23 | yes | yes | - |
| FM24 | yes, and written | yes | in part |

`-` = not tried. Editor files (`.fmf`) are encrypted: save them as XML in their editor. Details:
[file formats](docs/formats/README.md).

## Optional extras

Not part of a conversion and off by default: suggestions you may like for your own save.

| Extra | What it does |
|---|---|
| [Player balancing](extras/player_balancing/README.md) | brings attributes closer to a trusted version (rule of thirds) and adjusts the ability of young players |

## Case studies

| Case | What it is |
|---|---|
| [2003/04 in FM24](docs/case-studies/2003-04/README.md) | built on the FM23 port of a database made for FM19, completed with the FM19 original; with code and diary |

An earlier conversion, 2001/02 from FM21 to FM24, is kept in the Git tag `retro2001-final`.

## Repository

```
docs/approach/       the method
docs/formats/        file formats, version by version
docs/case-studies/   the examples
fmretro/             shared code: profile, split by country, save readers, record building
fmretro/readers/     open a game's database and extract everything (FM13, FM 2008, CM 03/04)
retro2003/           code of the 2003/04 case
reference/2003/      its data: club lists, nation tables, manual edits
extras/              optional extras
```

`retro2003/fm24_layer.py` is specific to its database: read it as an example of solved problems. What is reusable and what is not is
listed in [adapting.md](docs/approach/adapting.md).

Every script explains its use at the top of the file. They run from the repository root with Python 3 and `zstandard`
(`pip install zstandard`):

```
$env:PYTHONIOENCODING = "utf-8"
python -m fmretro.split_fm_xml italy
python -m retro2003.fm24_layer italy
```

The source databases, saves and generated files are not included. Scripts expect the sources in `anexos-claude/` and write to
`output/`, both ignored by Git.

## Credits and license

The retro databases belong to their authors (2003/04: MadScientistFM, FM23 port by Ruh Roh / casualdevon). Championship Manager 03/04,
whose database completes squads, careers and club data, belongs to its owners. Football Manager and Championship Manager are
trademarks of their owners; this project is not affiliated with them. The code and the documentation are under the [MIT license](LICENSE).
