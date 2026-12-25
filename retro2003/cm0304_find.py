"""
cm0304_find.py
Which players of the Championship Manager 03/04 database a country's file lacks, for any country: the list that
retro2003.cm0304_reader turns into records. Nothing is added when a player may already exist (user, 2026-12-24: no
duplicates, no list to review name by name).

A player is proposed when he is 17 or older in 2003, has CA 60 or more and a contract at a club of the rosters json, and no
living person of the retro database can be him:
  - living = in a country's file, in either XML without a delete, or in the FM19 save and not deleted by the port;
  - can be him = the same id; the same date and a name in common; two names in common, one of them a surname, with a birth
    year up to two years off or no date; the surname and the club in common, up to one year off;
    the same name with any birth date, when the club, the birthday or the birth year is the
    same (Peccarisi 1978 / 1972).
Clubs with another id in FM24 (refounded): the CM club where most of the players of ours are; at least 5 of them and 60 %.

Usage:
    python -m retro2003.cm0304_find <country>       (after fmretro.split_fm_xml and the first retro2003.fm24_layer)
        writes output/2003/fm24/<country>_cm0304_missing.csv   - proposed, in the form of reference/2003/cm0304_players/
               output/2003/fm24/<country>_cm0304_doubtful.csv  - left out, and the person who may be the same
"""

import collections
import concurrent.futures
import csv
import json
import os
import pickle
import re
import struct
import sys

from fmretro import db_profile as DB
from retro2003 import cm0304_clubs as C
from retro2003 import cm0304_reader as P
from retro2003 import fm13_db_reader as X
from retro2003.fm24_layer import revived_persons

MULT, NONE = P.MULT, P.NONE
MIN_CA, LAST_BIRTH_YEAR = 60, 1986
COUNTRIES = ("italy", "spain", "brazil")
XMLS = {"fm19": (DB.VALIDATION_XML, 15), "fm23": (DB.MASTER, 19)}            # file, years added to the real birth date


def cached(name, make):
    path = os.path.join(DB.SAVE_CACHE, name)
    if os.path.exists(path):
        with open(path, "rb") as f:
            return pickle.load(f)
    value = make()
    with open(path, "wb") as f:
        pickle.dump(value, f)
    return value


def cm_players():
    """{id: player} of the whole database, record after record (docs/formats/cm0304_database.md)."""
    p, names = P.load("people_db.dat"), P.name_tables(P.load("server_db.dat"))
    u32, limits, out = P.u32, [max(t) for t in names], {}

    def identity(o):
        if u32(p, o) >= 237_213 or p[o + 4] not in P.IDENT_AT:
            return None
        if p[o + 4] in (2, 3) and p[o + 29:o + 35] != b"\x10\x27\0\0\x10\x27":
            return None
        for d in P.IDENT_AT[p[o + 4]]:
            q = o + d
            a, (day, year) = struct.unpack_from("<III", p, q), struct.unpack_from("<HH", p, q + 12)
            if all(i == NONE or i <= n for i, n in zip(a, limits)) and any(i != NONE for i in a) and day <= 366 \
                    and 1880 <= year <= 2004 and (u32(p, q + 16) < 400 or u32(p, q + 16) == NONE) \
                    and (u32(p, q + 43) < 234_250 or u32(p, q + 43) == NONE):
                return q
        return None
    o, limit = 28, 50_186_000
    while o < limit - 50:
        q = identity(o)
        if q is None:
            break
        e, position = q + 40, p[o:o + 4]
        while True:                                     # the record's end: its position again, then a record that reads well
            e = p.find(position, e, q + 20_000)
            if e < 0 or e + 60 >= limit:
                gap = 0
                break
            gap = next((g for g in (0, 2) if p[e + 8 + g:e + 12 + g] != position and identity(e + 8 + g) is not None), None)
            if gap is not None:
                break
            e += 1
        if e < 0:
            break
        if p[o + 4] in (2, 3):
            a, contract = struct.unpack_from("<III", p, q), p[q + 60]
            born = P.day(*struct.unpack_from("<HH", p, q + 12))
            out[u32(p, e + 4)] = {
                "ca": struct.unpack_from("<h", p, o + 11)[0], "nation": u32(p, q + 16), "birth": born.isoformat() if born else None,
                "names": tuple(t.get(i) for t, i in zip(names, a)),
                "club": u32(p, q + 91) if contract in (1, 2) else None}
        o = e + 8 + gap
    if len(out) < 189_000:
        raise SystemExit(f"CM 03/04: only {len(out)} players read")
    return out


def xml_persons(path):
    """{uid: names, birth date, clubs, deleted} of a source XML."""
    ids = {str(int.from_bytes(p.encode(), "big")).encode(): p for p in ("Pfna", "Psna", "Pcna", "Pdob", "Pcti", "Plhs", "DELE")}
    key = re.compile(rb'"database_table_type" value="1"/>\s*<large id="db_unique_id" value="(\d+)"/>\s*<unsigned id="property" value="(\d+)"')
    text = re.compile(rb'<string id="new_value" value="([^"]*)"')
    date = re.compile(rb'<date id="new_value" day="(\d+)" month="(\d+)" year="(\d+)"')
    team = re.compile(rb'id="Ttea" value="(\d+)"')
    out, rest = collections.defaultdict(dict), b""
    with open(path, "rb") as f:
        while True:
            block = f.read(1 << 26)
            data = rest + block
            cut = data.rfind(b"<record>\r\n\t\t\t<integer id=\"database_table_type\"") if block else len(data)
            cut = cut if cut > 0 else len(data)
            for r in data[:cut].split(b"<record>"):
                m = key.search(r[:400])
                if not m or m.group(2) not in ids:
                    continue
                prop, d = ids[m.group(2)], out[int(m.group(1))]
                if prop == "DELE":
                    d["deleted"] = True
                elif prop == "Pdob":
                    v = date.search(r)
                    if v:
                        d["birth"] = tuple(int(x) for x in reversed(v.groups()))
                elif prop in ("Pcti", "Plhs"):
                    v = team.search(r)
                    if v:
                        d.setdefault("clubs", set()).add(int(v.group(1)) & NONE)
                else:
                    v = text.search(r)
                    if v:
                        d[prop] = v.group(1).decode("utf-8", "replace")
            rest = data[cut:]
            if not block:
                return dict(out)


def xml_cached(tag):
    return cached(f"persons_{tag}.pkl", lambda: xml_persons(XMLS[tag][0]))


def living():
    """[(where, uid, names, birth dates, clubs)] of every person of the retro database who is not deleted."""
    with concurrent.futures.ProcessPoolExecutor(2) as pool:
        xml = dict(zip(XMLS, pool.map(xml_cached, XMLS)))
    out = []
    for tag, (_, shift) in XMLS.items():
        for u, d in xml[tag].items():
            if d.get("deleted") or not (d.get("Psna") or d.get("Pcna")):
                continue
            b = d.get("birth")
            out.append((tag, u, (d.get("Pfna"), d.get("Psna"), d.get("Pcna")),
                        {f"{b[0] - shift}-{b[1]:02}-{b[2]:02}"} if b else set(), d.get("clubs", set())))
    with open(DB.src("fm19_save_persons.json"), encoding="utf-8") as f:
        save = json.load(f)
    for k, v in save.items():
        u = int(k) * MULT if int(k) < 2 ** 32 else int(k)
        port, b = xml["fm23"].get(u, {}), v.get("Pdob")
        if v.get("rtype") != 16 and not port.get("deleted"):               # 16 = deleted
            out.append(("fm19 save", u, (v.get("Pfna"), v.get("Psna"), v.get("Pcna")),
                        {b, f"{int(b[:4]) - 15}{b[4:]}"} if b else set(), port.get("clubs", set())))
    for country in COUNTRIES:
        for u in revived_persons(country):              # deleted in the source file, brought back by the layer
            d = xml["fm23"].get(u * MULT, {})
            b = d.get("birth")
            out.append((country, u * MULT, (d.get("Pfna"), d.get("Psna"), d.get("Pcna")),
                        {f"{b[0] - 19}-{b[1]:02}-{b[2]:02}"} if b else set(), d.get("clubs", set())))
        path, added = DB.ref("cm0304_players", f"{country}.csv"), set()       # what this list gave before is not the retro's
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                added = {int(r["cm_id"]) * MULT for r in csv.DictReader(f)}
        path = DB.ref("young_players", f"{country}.csv")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                added |= {int(r["fm13_id"]) * MULT for r in csv.DictReader(f)}
        for u, (first, sur, common, born) in X.file_persons(country).items():
            if u in added:
                continue
            clubs = xml["fm23"].get(u, {}).get("clubs", set()) | xml["fm19"].get(u, {}).get("clubs", set())
            out.append((country, u, (first, sur, common), {born.isoformat()} if born else set(), clubs))
    return out


def words(names):
    out = set()
    for n in names:
        parts = X.norm(n or "").split()
        out.update([w for w in parts if len(w) > 2] or parts)           # a name of short words only counts whole (Ze)
    return out


class Finder:
    def __init__(self, people):
        self.people, self.by_day, self.by_word = people, collections.defaultdict(list), collections.defaultdict(list)
        self.by_id = collections.defaultdict(list)
        for i, (_, u, names, dates, _) in enumerate(people):
            self.by_id[u].append(i)
            for d in dates:
                self.by_day[d[5:]].append(i)
            for w in words(names):
                self.by_word[w].append(i)

    def same(self, uid, v, club):
        """[(certain, why, person)]: the persons who are or may be the player."""
        out, names, born = [], v["names"], v["birth"]
        mine, surname = words(names), words(names[1:])
        near = lambda dates, years: any(abs(int(d[:4]) - int(born[:4])) <= years for d in dates)
        around = set(self.by_id.get(uid * MULT, []))
        for w in mine:
            around.update(self.by_word.get(w, []))
        around.update(self.by_day.get(born[5:], []))
        around.update(self.by_day.get(f"{born[8:]}-{born[5:7]}", []))
        for i in around:
            person = self.people[i]
            _, u, other, dates, clubs = person
            theirs, last = words(other), words(other[1:])
            variant = any(X.similar(a, b) for a in surname for b in last)
            if u == uid * MULT and (mine & theirs or variant or not theirs):
                out.append((True, "same id", person))
            elif born in dates and X.names_agree(names, other):
                out.append((True, "same date and name", person))
            elif born in dates and (mine & theirs or variant):
                out.append((False, "same date, a name in common", person))
            elif len(mine & theirs) >= 2 and surname & last and (not dates or near(dates, 2)):
                out.append((bool(dates) and any(d[5:] == born[5:] or d[:4] == born[:4] for d in dates) and X.names_agree(names, other),
                            "two names in common", person))
            elif surname & last and club in clubs and (not dates or near(dates, 1)):
                out.append((False, "surname and club in common", person))
            elif variant and (club in clubs or any(d[5:] == born[5:] or d[:4] == born[:4] for d in dates)) and X.names_agree(names, other) \
                    and (words(names[:1]) or words(other[:1])):
                out.append((False, "same name, another birth date; club, birthday or birth year in common", person))
        return sorted(out, key=lambda x: (not x[0], x[2][0] not in COUNTRIES))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    country = sys.argv[1].lower()
    with open(DB.ref("rosters", f"{country}.json"), encoding="utf-8") as f:
        rosters = json.load(f)
    clubs = {int(c): d for d, l in rosters["target"].items() for c in l}
    chain = {pos: uid for pos, uid, _, _ in C.club_chain(P.load("server_db.dat"))}
    players = {u: v for u, v in cached("cm0304_players.pkl", cm_players).items() if v["club"] in chain and v["birth"]}
    finder = Finder(living())

    # clubs of FM24 that CM 03/04 has under another id
    our_club = {}
    from retro2003 import merged_check as MC
    for u, d in MC.file_persons(country)[0].items():
        if d.get("club"):
            our_club[u] = d["club"]
    votes, ours = collections.defaultdict(collections.Counter), {}
    absent = set(clubs) - set(chain.values())
    wanted = {u for u, c in our_club.items() if c in absent}
    for uid, v in players.items():
        around = {i for i in finder.by_day.get(v["birth"][5:], []) if finder.people[i][1] in wanted}
        for i in around:
            _, u, names, dates, _ = finder.people[i]
            if v["birth"] in dates and X.names_agree(v["names"], names):
                ours[u] = chain[v["club"]]
    for u, c in ours.items():
        votes[our_club[u]][c] += 1
    successor = {}
    for c, n in votes.items():
        old, best = n.most_common(1)[0]
        good = best >= 5 and best >= 0.6 * sum(n.values()) and old not in clubs
        print(f"club {c} {rosters['names'].get(str(c), '')}: CM 03/04 {old}, {best} of {sum(n.values())} players", "" if good else "- not used")
        if good:
            successor[old] = c

    stats, missing, doubtful = collections.Counter(), [], []
    for uid, v in sorted(players.items(), key=lambda x: -x[1]["ca"]):
        club = successor.get(chain[v["club"]], chain[v["club"]])
        if club not in clubs:
            continue
        stats["players of the clubs"] += 1
        if v["ca"] < MIN_CA or int(v["birth"][:4]) > LAST_BIRTH_YEAR:
            stats["under CA 60 or under 17"] += 1
            continue
        same, full = finder.same(uid, v, club), " ".join(n for n in v["names"][:2] if n)
        full += f" ({v['names'][2]})" if v["names"][2] else ""
        row = [uid, full, v["birth"], club, rosters["names"].get(str(club), "")]
        if any(x[0] and x[2][0] == country for x in same):
            stats["in the file"] += 1
        elif same:
            sure, why, (where, u, names, dates, _) = same[0]
            stats["in the retro, outside this file" if sure else "doubtful"] += 1
            doubtful.append([*row, v["ca"], "yes" if sure else "maybe", why, where, u, " ".join(n for n in names if n), " ".join(sorted(dates))])
        else:
            stats["missing"] += 1
            missing.append([*row, "contract in CM 03/04; no person of the retro can be him", v["ca"], clubs[club]])
    for name, head, rows in (("missing", ["basis", "ca", "division"], missing),
                             ("doubtful", ["ca", "same", "why", "where", "uid", "person_there", "birth_there"], doubtful)):
        with open(DB.out(f"{country}_cm0304_{name}.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["cm_id", "person", "birth", "club", "club_name", *head])
            w.writerows(rows)
    for k, n in sorted(stats.items()):
        print(f"  {k}: {n}")


if __name__ == "__main__":
    main()
