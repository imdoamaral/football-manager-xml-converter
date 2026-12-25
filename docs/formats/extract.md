# Output of the readers

`python -m fmretro.readers.<game>` (`fm13`, `fm08`, `cm0304`) opens the game's installed database and writes, with no country
chosen, three files in `output/extract/<game>/`. The form is the same for every game (`fmretro/readers/common.py`):

| File | Content |
|---|---|
| `persons.json` | `{person id: values}` |
| `clubs.json`, `nations.json` | `{id: {"name", "short_name"}}` |

## Person

Keys are the property names of the editor XML where there is one. `Pfna`, `Psna`, `Pcna` (names) and `dob` are always there
(null when empty); any other key is left out when the game does not give it.

| Key | Content | FM13 | FM 2008 | CM 03/04 |
|---|---|---|---|---|
| `nation`, `club` | ids, named in the two other files | yes | yes | yes |
| `team` | id of the contract's team; a reserve team has no `club` | yes | yes | - |
| `Pcjd`, `Pcex`, `Pcwg` | joined, contract end, wage | - | - | yes |
| `job` | job code of the contract (1 = player) | yes | - | - |
| `Pcab`, `Ppab` | current and potential ability; a negative potential is drawn by the game | yes | yes | yes |
| `PHRP`, `PCRP`, `PWRP` | reputations | - | - | yes |
| `Phes`, `Pwes` | height, weight | yes | yes | - |
| `personality`, `hidden`, `attributes`, `feet` | `{property: 1-20}`; a value not set is left out | yes | yes | yes |
| `positions` | 14 positions, 0 = cannot play there (the goalkeeper's lowest is 1) | yes | yes | yes, from role and side |
| `moves` | preferred moves | yes | yes | - |
| `staff` | staff attributes, `Ncra` / `Npta` | yes | yes | - |
| `history` | rows of `year`, `Ttea` (club id), `apps`, `goals`, `flag`, `competition` | yes | no competition | no competition |
| `relations` | favourite / disliked: `list`, `club` or `pers`, `leve` | yes | clubs only | - |
| `achievements` | `team`, `comp`, `plac`, `year`, `date` | yes | - | - |
| `type` | record type: 1 staff, 2 player, 3 both, 4 other | - | - | yes |
| `release` | taken from the release database (the patch retired the player) | - | yes | - |

`-` = not decoded or not in that game's records. Competitions are ids only. Values are as each game stores them: they are not
adjusted to one another.
