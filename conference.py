"""Matchbook and the public site use the same season and team identifiers."""

import csv
from pathlib import Path


def season_teams(year, master, directory=None):
    """Overlay tennis assignments for this year without changing earlier years."""
    path = Path(directory or Path(__file__).parent) / f"leagues_{year}.csv"
    teams = {gender: dict(master) for gender in ("Girls", "Boys")}
    if not path.exists():
        return teams
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if not row["school_id"].isdigit() or row["year"] != str(year):
                continue
            sid = int(row["school_id"])
            teams[row["gender"]][sid] = {
                **master.get(sid, {}),
                "school_id": sid, "name": row["school_name"],
                "classification": row["classification"], "league": row["league"],
            }
    return teams


def is_conference(meet, first_league, second_league):
    """Use the individual match decision, falling back for legacy results."""
    choice = meet.get("conference")
    if isinstance(choice, bool):
        return choice
    return bool(first_league and first_league == second_league)
