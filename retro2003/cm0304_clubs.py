"""
cm0304_clubs.py
Club data of the playable clubs completed from the Championship Manager 03/04 original database (2003-11-21), whose values
the retro databases already use for most clubs, and from FM24's own league table of 2002/03.

Written (reference/2003/clubs/<country>.json holds the decisions; without it the step is skipped):
  - stadium of 2003 and the attendance values the retro mistyped: from the json;
  - average / minimum / maximum attendance, training facilities, youth facilities, youth recruitment, balance: CM 03/04's value, only where the
    file has none (FM24's present-day value would stay). An attendance that would break minimum <= average <= maximum is not
    written; 0 in CM 03/04 (a balance of 1) = not known;
  - last position and last division: FM24's table of the season that ended in 2003, wherever file or FM24 differ from it.
  - planned stadium moves and temporary grounds of FM24 (table_22.dat; Barcelona back to the Camp Nou in December 2024):
    the list is cleared, the club stays on its own ground.
Reputation, league rules and stadium capacity are not touched. Formats: docs/formats/cm0304_database.md, fm24_save.md.

Usage:
    python -m retro2003.cm0304_clubs <country>        (after the rosters json; before retro2003.fm24_layer, which applies it)
        writes output/2003/src/<country>_cm0304_clubs.json
"""

import collections
import json
import os
import random
import re
import struct
import sys

from fmretro import db_profile as DB

SOURCE = os.path.join(DB.BASE_DIR, "anexos-claude", "CM 03-04 - Original database (2003-11-21)")
MULT, VERSION = 2 ** 32 + 1, 3569
FILL = {"Catd": "average", "Cmna": "minimum", "Cmxa": "maximum", "Ctlv": "training", "Cyfb": "youth", "Crcb": "recruitment",
        "Ccba": "balance"}
KEY = re.compile(r'"database_table_type" value="3"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]
prop_id = lambda p: str(int.from_bytes(p.encode(), "big"))


def general_block(w, nation):
    """Values of a club from the bytes before its names: [00][u32 nation], twice [u8][u32 n][nickname + 00 00] (n = 0: no text), [youth facilities][youth recruitment]
    [status 1-3][u32 average, minimum, maximum attendance][training] ... [i32 balance] 00 x6 01 00 09 ..."""
    money = list(re.finditer(rb"(?s)(?=(.{4})\0{6}\x01\0\x09)", w))
    for m in reversed(list(re.finditer(b"(?=" + re.escape(b"\0" + struct.pack("<I", nation)) + b")", w))):
        o = m.start() + 5
        for _ in range(2):
            n = u32(w, o + 1) if 0 < o <= len(w) - 5 else 99
            o = o + 5 + (2 * n + 2 if n else 0) if n <= 30 else -1
        j = o + 1
        if o < 0 or j + 15 > len(w) or w[j + 1] not in (1, 2, 3) or max(w[j - 1], w[j], w[j + 14]) > 20 or not any(x.start() > j for x in money):
            continue
        average, low, high = struct.unpack_from("<3I", w, j + 2)
        if high < 150_000:
            return {"youth": w[j - 1], "recruitment": w[j], "average": average, "minimum": low, "maximum": high, "training": w[j + 14],
                    "balance": struct.unpack("<i", next(x for x in money if x.start() > j).group(1))[0]}
    return None


def club_chain(s):
    """[(position, club id, start of its record, end)]: every club record is closed by [u32 position][u32 id], and the next one
    starts with [00][u32 nation, FFFFFFFF = none]. The positions go up by one: the longest unbroken series is the table."""
    found, at = [], collections.defaultdict(list)       # (offset, id, length of the series that ends here, previous)
    for m in re.finditer(rb"(?s)(?=(.{2}\0\0)(.{4})\0(.\0\0\0|\xff{4}))", s[:7_000_000]):
        pos, uid = u32(m.group(1), 0), u32(m.group(2), 0)
        if 0 < pos < 16_300 and 0 < uid < 2 ** 31:
            before = max((i for i in at[pos - 1] if 60 < m.start() - found[i][0] < 9000), key=lambda i: found[i][2], default=None)
            at[pos].append(len(found))
            found.append((m.start(), uid, 1 + (found[before][2] if before is not None else 0), before, pos))
    out, i = [], max(range(len(found)), key=lambda i: found[i][2])
    while found[i][3] is not None:
        out.append((found[i][4], found[i][1], found[found[i][3]][0] + 8, found[i][0]))
        i = found[i][3]
    return out[::-1]


def cm_clubs(s, wanted, nation):
    """{club id: values}: the names of a club stand between its general block and the lists that its [position][id] closes."""
    out = {}
    for _, uid, start, end in club_chain(s):
        if uid in wanted:
            names = re.search(rb"(?s)\x64.{4}\0\0\0(?=[\x01-\x40]\0\0\0)", s[start:end])
            v = general_block(s[start:start + names.start()] if names else s[start:end], nation)
            if v:
                out[uid] = v
    return out


def team_values(x):
    """{club id: (last position, division index, last division index, stadium index)} of FM24's table_24: the fields of a first
    team follow the previous team's [u32 index][u32 id][u32 id]."""
    at = collections.defaultdict(list)
    for m in re.finditer(rb"(?s)(?=(.{4})(.{4})(\2)\x0a)", x):
        if u32(m.group(1), 0) < 90_000 and u32(m.group(2), 0):
            at[u32(m.group(1), 0)].append((m.start(), u32(m.group(2), 0)))
    out = {}
    for i, rows in at.items():
        for o, _ in rows:
            nxt = min((r for r in at.get(i + 1, []) if 0 < r[0] - o < 4000), default=None)
            if nxt:
                q = o + 12
                out.setdefault(nxt[1], (x[q + 2], *struct.unpack_from("<ii", x, q + 5), struct.unpack_from("<i", x, q + 17)[0]))
    return out


def stadium_moves(x, teams):
    """Clubs with rows in FM24's table_22 (79 bytes each from byte 13: [00][u32 team position][u32 stadium][u32 new stadium]
    [2 x u16 day, year][type][u32 temporary ground]... [u32 position][u32 id][u32 id])."""
    return {teams.get(u32(x, o + 1)) for o in range(13, len(x) - 78, 79)}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    from retro2003 import fm24_club_history as H
    country = sys.argv[1].lower()
    ref = json.load(open(DB.ref("clubs", f"{country}.json"), encoding="utf-8"))
    rosters = json.load(open(DB.ref("rosters", f"{country}.json"), encoding="utf-8"))["target"]
    clubs = [int(c) for d in ref["divisions"] for c in rosters[d]]
    cm_id = {c: ref["cm_id"].get(str(c), c) for c in clubs}
    with open(os.path.join(SOURCE, "server_db.dat"), "rb") as f:
        cm = cm_clubs(f.read(), set(cm_id.values()), ref["cm_nation"])
    t = H.server_tables(H.FM24_DB, ["table_22.dat", "table_24.dat", "table_25.dat", "table_37.dat"])
    t24, t25, t37 = (t[f"table_{n}.dat"] for n in (24, 25, 37))
    teams, comps, base = H.index_table(t24), H.index_table(t25), team_values(t24)
    moves, season = stadium_moves(t["table_22.dat"], teams), {}
    # where cups and state championships have tables too (Brazil), only these count as the club's division
    leagues = {c: ref["leagues"] for c in clubs} if ref.get("leagues") else {}
    for r in H.history_rows(t37):
        if r["year"] == DB.SEASON_END_YEAR - 1 and r["posi"] and comps.get(r["comp_index"]) in leagues.get(teams.get(r["team_index"]), [comps.get(r["comp_index"])]):
            season.setdefault(teams.get(r["team_index"]), (comps.get(r["comp_index"]), r["posi"]))
    out = {}
    for c in clubs:
        b = base.get(c)
        out[c] = {"cm": cm.get(cm_id[c]), "season_2003": season.get(c), "stadium_moves": c in moves,
                  "fm24": {"last_position": b[0], "last_division": comps.get(b[2])} if b else None}
    for c in {int(k) for d in rosters.values() for k in d} - set(out):       # the divisions left alone: stadium moves only
        if c in moves:
            out[c] = {"cm": None, "season_2003": None, "fm24": None, "stadium_moves": True}
    json.dump(out, open(DB.src(f"{country}_cm0304_clubs.json"), "w", encoding="utf-8"), indent=1)
    print(f"{len(clubs)} clubs: {sum(1 for v in out.values() if v['cm'])} in CM 03/04, "
          f"{sum(1 for v in out.values() if v['season_2003'])} with a 2002/03 table, {sum(1 for v in out.values() if v['fm24'])} in FM24")


def record(club, prop, value, old=None):
    """value: int, (field, id) for a reference to a competition / stadium, or "clear" for a list. old: the value in FM24, when known."""
    def cell(tag, v):
        if v == "clear":
            return [f'\t\t\t<record id="{tag}">', '\t\t\t\t<integer id="lsop" value="3"/>', "\t\t\t</record>"]
        if v is None:
            return [f'\t\t\t<null id="{tag}"/>']
        if isinstance(v, tuple):
            dbid = [f'\t\t\t\t<integer id="DBID" value="{v[1]}"/>'] if tag == "new_value" else []
            return [f'\t\t\t<record id="{tag}">', f'\t\t\t\t<large id="{v[0]}" value="{v[1] * MULT}"/>', *dbid, "\t\t\t</record>"]
        return [f'\t\t\t<integer id="{tag}" value="{v}"/>']
    return "\n".join(["\t\t<record>", '\t\t\t<integer id="database_table_type" value="3"/>',
                      f'\t\t\t<large id="db_unique_id" value="{club * MULT}"/>',
                      f'\t\t\t<unsigned id="property" value="{prop_id(prop)}"/>', *cell("new_value", value),
                      f'\t\t\t<integer id="version" value="{VERSION}"/>',
                      f'\t\t\t<integer id="db_random_id" value="{random.randint(1, 999_999_999)}"/>',
                      *(cell("odvl", old) if old is not None else []), "\t\t</record>"])


def complete(country, out, stats):
    """The build step: the file's records with the values above; the records they replace are dropped."""
    path, src = DB.ref("clubs", f"{country}.json"), DB.src(f"{country}_cm0304_clubs.json")
    if not os.path.exists(path):
        return out
    if not os.path.exists(src):
        sys.exit(f"{src} missing: run python -m retro2003.cm0304_clubs {country}")
    ref, data = json.load(open(path, encoding="utf-8")), json.load(open(src, encoding="utf-8"))
    props = {prop_id(p): p for p in [*FILL, "Csti", "Clps", "Cldi", "Cyim"]}
    have = {}                                                  # (club, property) → the file's last value
    for r in out:
        m = KEY.search(r[:300])
        if m and m.group(2) in props and int(m.group(1)) % MULT == 0:
            new = r[r.index('id="new_value"'):].split('id="version"')[0]
            v = re.findall(r'value="(-?\d+)"', new)
            v = int(v[-1]) if v else None
            have[int(m.group(1)) // MULT, props[m.group(2)]] = v // MULT if v and v > 2 ** 40 else v
    new, moves = {}, []
    for c, d in data.items():
        c, cm = int(c), d["cm"] or {}
        if str(c) in ref["stadium"]:
            new[c, "Csti"] = record(c, "Csti", ("stad", ref["stadium"][str(c)]))
        crowd = [have.get((c, p)) for p in ("Catd", "Cmna", "Cmxa")]
        if str(c) in ref["attendance"]:
            for p, v, old in zip(("Catd", "Cmna", "Cmxa"), ref["attendance"][str(c)], crowd):
                if v != old:
                    new[c, p] = record(c, p, v)
        else:
            full = [v if v is not None else cm.get(k) or None for v, k in zip(crowd, ("average", "minimum", "maximum"))]
            for n, p in enumerate(("Catd", "Cmna", "Cmxa")):
                known = [v for i, v in enumerate((full[1], full[0], full[2])) if v]
                if crowd[n] is None and full[n]:
                    if known == sorted(known):
                        new[c, p] = record(c, p, full[n])
                    else:
                        stats["clubs: CM 03/04 attendance left out (minimum / average / maximum disagree)"] += 1
        if d["stadium_moves"]:
            moves.append(record(c, "Cstc", "clear"))
        for p, v in ref.get("chosen", {}).get(str(c), {}).items():
            new[c, p] = record(c, p, v)
        for p in ("Ctlv", "Cyfb", "Crcb", "Ccba"):
            if p in ref["corrected"].get(str(c), {}):
                new[c, p] = record(c, p, ref["corrected"][str(c)][p])
                continue
            if have.get((c, p)) is None and (cm.get(FILL[p]) or 0) > (1 if p == "Ccba" else 0):
                new[c, p] = record(c, p, cm[FILL[p]])
        if not d["season_2003"]:
            continue
        (comp, posi), fm24 = d["season_2003"], d["fm24"] or {"last_position": None, "last_division": None}
        if have.get((c, "Clps"), fm24["last_position"]) != posi:
            new[c, "Clps"] = record(c, "Clps", posi, fm24["last_position"])
        target, now = ref["last_division"].get(str(comp), comp), have.get((c, "Cldi"), fm24["last_division"])
        if now != target and not {now, target} <= set(ref["same_level"]):
            old = fm24["last_division"]
            new[c, "Cldi"] = record(c, "Cldi", ("competition", target), ("competition", old) if old else None)
    kept = []
    for r in out:
        m = KEY.search(r[:300])
        if m and m.group(2) in props and int(m.group(1)) % MULT == 0 and (int(m.group(1)) // MULT, props[m.group(2)]) in new:
            stats["clubs: records replaced (CM 03/04 step)"] += 1
        else:
            kept.append(r)
    # FM24's alternative stadiums of a club whose stadium the file changes (Mineirao, now the main one of Atletico Mineiro; user
    # 2026-12-24, sample brazil_fm24_atm_alt_stadium_delete.xml)
    changed = {c for c, p in new if p == "Csti"} | {c for c, p in have if p == "Csti"}
    moves += [record(c, "Calt", "clear") for c in sorted(changed)]
    stats["clubs: alternative stadiums cleared"] = len(changed)
    for (_, p) in new:
        stats[f"clubs: {p} written (CM 03/04 / 2002/03 table)"] += 1
    stats["clubs: stadium moves of FM24 cleared"] += len(moves) - len(changed)
    return kept + list(new.values()) + moves


if __name__ == "__main__":
    main()
