"""Generate the offline Matchbook directory from the same catalog as the database."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from conference import matchbook_teams


def build(year=2027):
    directory = {}
    for gender, teams in matchbook_teams(year).items():
        groups = directory.setdefault(gender, {})
        for sid, team in teams.items():
            groups.setdefault(team["league"], []).append([sid, team["name"]])
    path = ROOT / "public" / "data" / f"leagues-{year}.json"
    path.write_text(json.dumps(directory, ensure_ascii=False, separators=(",", ":")) + "\n",
                    encoding="utf-8")


if __name__ == "__main__":
    build()
