"""Matchbook owns its catalog. Only Oregon Tennis uses the publication links."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GENDERS = {1: "Boys", 2: "Girls"}


def matchbook_teams(year, directory=ROOT):
    """Read stable, explicitly assigned IDs. A renamed school keeps its ID."""
    teams = {g: {} for g in GENDERS.values()}
    names = {}
    with (Path(directory) / f"leagues_{year}.csv").open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            sid = int(row["school_id"])
            gender = row["gender"]
            name = row["school_name"].strip()
            if (not 500_000_000 <= sid < 600_000_000 or row["year"] != str(year)
                    or not name or not row["league"] or not row["classification"]
                    or sid in teams[gender] or names.setdefault(sid, name) != name):
                raise ValueError(f"Invalid or duplicate Matchbook school: {row}")
            teams[gender][sid] = dict(school_id=sid, name=name,
                                      classification=row["classification"], league=row["league"])
    return teams


def publication_links(year, directory=ROOT):
    """Keep established Oregon Tennis URLs without requiring a legacy ID."""
    links = {g: {} for g in GENDERS.values()}
    path = Path(directory) / f"oregon_school_links_{year}.csv"
    if not path.exists():
        return links
    schools = matchbook_teams(year, directory)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            gender = row["gender"]
            sid, public = int(row["matchbook_id"]), int(row["oregon_id"])
            group = links[gender]
            if (sid not in schools[gender] or sid in group or public in group.values()
                    or not 0 < public < 500_000_000):
                raise ValueError(f"Invalid or ambiguous Oregon Tennis school link: {row}")
            group[sid] = public
    return links


def season_teams(year, master, directory=ROOT):
    """The public directory includes all schools, even when they are outside the pilot."""
    teams = {g: dict(master) for g in GENDERS.values()}
    if not (Path(directory) / f"leagues_{year}.csv").exists():
        return teams
    links = publication_links(year, directory)
    for gender, schools in matchbook_teams(year, directory).items():
        for sid, school in schools.items():
            public = links[gender].get(sid, sid)
            teams[gender][public] = {**master.get(public, {}), **school, "school_id": public}
    return teams


def is_conference(meet, first_league, second_league):
    choice = meet.get("conference")
    if isinstance(choice, bool):
        return choice
    return bool(first_league and first_league == second_league)
