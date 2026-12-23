"""
db_profile.py
Which retro database the pipeline works on. Every script imports this module instead of hard-coding
the source XML, the saves and the output folders.

One profile per source database: where its XML and saves are, the season it represents and how far its dates are
from FM24's. Select with the environment variable FM_DB (default "2003").

To work on another database, add a profile here (docs/approach/adapting.md): its folders are then
output/<name>/src, output/<name>/fm24 and reference/<name>/.

Profiles
  2003  The 2003/04 retro database: FM23 port by Ruh Roh / casualdevon (base of the conversion) and the
        original FM19 release by MadScientistFM. The worked example: docs/case-studies/2003-04/.
"""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANEXOS = os.path.join(BASE_DIR, "anexos-claude")


PROFILES = {
    "2003": dict(
        label="2003/04 retro DB (FM23 port, FM19 original for validation)",
        master=os.path.join(ANEXOS, "2003-04 Database (FM23).xml"),
        validation_xml=os.path.join(ANEXOS, "2003-04 Database (FM19).xml"),
        save=os.path.join(ANEXOS, "2003-04 Database (FM23) day one save 12 8 22 all 63 leagues savegame.fm"),
        validation_save=os.path.join(ANEXOS, "2003-04 Database (FM19) 2003 04 DB ARG 8 leagues saveame.fm"),
        src_dir=os.path.join(BASE_DIR, "output", "2003", "src"),
        out_dir=os.path.join(BASE_DIR, "output", "2003", "fm24"),
        ref_dir=os.path.join(BASE_DIR, "reference", "2003"),
        src_game="FM23",
        records_est=4_312_398,
        season_end_year=2004,
        # the mod's person dates are real + 19 (FM23 starts in 2022: Totti 27/09/1995); FM24 starts in 2023
        date_shift_years=1,
        # the FM23 file carries the versions of every port (2636-2640 FM19, 2773 FM20, 2959/2961 FM21,
        # 3029/3035 FM22, 3506/3509 FM23): all rewritten
        src_versions=None,   # None = any version number
        build_version="3509",
    ),
}

NAME = os.environ.get("FM_DB", "2003")
if NAME not in PROFILES:
    raise SystemExit(f"FM_DB={NAME!r}: unknown profile (choose {', '.join(PROFILES)})")
P = PROFILES[NAME]

MASTER = P["master"]
VALIDATION_XML = P["validation_xml"]
SAVE = P["save"]
SRC_DIR = P["src_dir"]
OUT_DIR = P["out_dir"]
REF_DIR = P["ref_dir"]
SRC_GAME = P["src_game"]
SEASON_END_YEAR = P["season_end_year"]
DATE_SHIFT_YEARS = P["date_shift_years"]
SRC_VERSIONS = P["src_versions"]
BUILD_VERSION = P["build_version"]
SAVE_CACHE = os.path.join(SRC_DIR, "save_cache")

for _d in (SRC_DIR, OUT_DIR):
    os.makedirs(_d, exist_ok=True)


def src(*parts):
    """Path of a source-side file (split output, save extracts): output/<profile>/src/<name>."""
    return os.path.join(SRC_DIR, *parts)


def out(*parts):
    """Path of an FM24-side file: output/<profile>/fm24/<name>."""
    return os.path.join(OUT_DIR, *parts)


def ref(*parts):
    """Path under the profile's reference folder (rosters/, nation_tables/, comp_names.json…)."""
    return os.path.join(REF_DIR, *parts)
