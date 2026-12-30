"""Oregon Tennis publication boundary for Matchbook and supplemental results."""
from copy import deepcopy
import csv
from datetime import date
from pathlib import Path

from conference import GENDERS, matchbook_teams, publication_links
from entered_shape import dual_title


def for_publication(meet, gid, links):
    """Translate only school references in a copy. Never remap players or matches."""
    lookup = links[GENDERS[gid]]

    def school(sid):
        return lookup.get(sid, sid)

    result = deepcopy(meet)
    result["winnerSchoolId"] = school(result.get("winnerSchoolId"))
    for side in ("winners", "losers"):
        for team in result["schools"][side]:
            team["id"] = school(team["id"])
    for lines in result["matches"].values():
        for line in lines or []:
            for team in line.get("matchTeams", []):
                if "schoolId" in team:
                    team["schoolId"] = school(team["schoolId"])
                for player in team.get("players", []):
                    player["schoolId"] = school(player["schoolId"])
    return result


def _batch_row(row, year, directory):
    """One dual, with optional individual flight outcomes but no invented players."""
    day = date.fromisoformat(row["date"])
    number = int(row["match_id"])
    if day.year != year or not 1 <= number <= 999999:
        raise ValueError("date outside season or match_id outside 1..999999")
    gid = {"Boys": 1, "Girls": 2}[row["gender"]]
    level = row["level"].lower()
    if level not in ("varsity", "jv"):
        raise ValueError("level must be varsity or jv")
    teams = directory[row["gender"]]
    h, a = int(row["home_id"]), int(row["away_id"])
    home, away = teams[h], teams[a]
    hw, aw = int(row["home_wins"]), int(row["away_wins"])
    if h == a or min(hw, aw) < 0 or not 1 <= hw + aw <= 8:
        raise ValueError("invalid pairing or score")
    tie = (row.get("tiebreak_winner") or "").lower()
    if tie and hw != aw:
        raise ValueError("a tiebreak winner requires a tied flight score")
    winner = {"home": h, "away": a, "": None}[tie]
    conference = {"": None, "yes": True, "no": False}[(row.get("conference") or "").lower()]
    sides = [{"id": h, "name": home["name"], "score": hw},
             {"id": a, "name": away["name"], "score": aw}]
    if aw > hw or winner == a:
        sides.reverse()
    matches = {"Singles": [], "Doubles": []}
    first, second = [(row.get(key) or "").upper() for key in ("singles", "doubles")]
    if first or second:
        if max(len(first), len(second)) > 4 or set(first + second) - set("WL-"):
            raise ValueError("use up to four W, L or - outcomes per flight group")
        if (first + second).count("W") != hw or (first + second).count("L") != aw:
            raise ValueError("flight results disagree with totals")
        for group, results in enumerate((first, second)):
            kind = ("Singles", "Doubles")[group]
            for i, outcome in enumerate(results):
                if outcome == "-":
                    continue
                slot = number * 8 + 4 * group + i
                tid = 300_000_000 + 2 * slot
                matches[kind].append({
                    "id": 350_000_000 + slot, "flight": str(i + 1), "matchType": kind,
                    "genderId": gid, "isNotVarsity": level == "jv", "sets": [],
                    "winnerTeamId": tid if outcome == "W" else tid + 1,
                    "matchTeams": [
                        {"id": tid, "schoolId": h, "isWinner": outcome == "W", "players": []},
                        {"id": tid + 1, "schoolId": a, "isWinner": outcome == "L", "players": []},
                    ],
                })
    return gid, {
        "id": 400_000_000 + number, "source": "batch", "level": level,
        "title": dual_title(home["name"], away["name"]),
        "meetDateTime": f"{day.isoformat()}T12:00:00.000Z", "postSeason": False,
        "conference": conference, "winnerSchoolId": winner,
        "schools": {"winners": sides[:1], "losers": sides[1:]}, "matches": matches,
    }


def read_batches(year, base):
    files = sorted((Path(base) / str(year)).glob("*.csv"))
    if not files:
        return []
    directory = matchbook_teams(year)
    ids, keys, rows = set(), set(), []
    for path in files:
        with path.open(encoding="utf-8-sig", newline="") as f:
            for n, raw in enumerate(csv.DictReader(f), 2):
                try:
                    if None in raw or None in raw.values():
                        raise ValueError("inconsistent column count")
                    row = {k: v.strip() for k, v in raw.items()}
                    gid, meet = _batch_row(row, year, directory)
                    key = (gid, meet["level"], meet["meetDateTime"],
                           frozenset((int(row["home_id"]), int(row["away_id"]))))
                    if meet["id"] in ids or key in keys:
                        raise ValueError("duplicate batch id or match")
                    ids.add(meet["id"])
                    keys.add(key)
                    rows.append((gid, meet))
                except (KeyError, ValueError) as exc:
                    raise ValueError(f"{path}:{n}: invalid batch row ({exc})") from exc
    return rows
