"""Create team-seasons for the whole state. Only explicitly selected leagues gain entry."""

import argparse
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from conference import GENDERS, matchbook_teams


def plan(year, pilots=()):
    teams = matchbook_teams(year)
    codes = {t["league"].split()[0] for schools in teams.values() for t in schools.values()}
    unknown = set(pilots) - codes
    if unknown:
        raise ValueError(f"Unknown conference code(s): {sorted(unknown)}")
    return [(year, sid, gid, t["name"], t["league"], t["classification"],
             t["league"].split()[0] in pilots)
            for gid, gender in GENDERS.items() for sid, t in teams[gender].items()]


def seed(conn, rows):
    # Never assign claims or carry forward a roster. Existing administrator
    # choices survive a catalog refresh without a --pilot argument.
    with conn.cursor() as cur:
        cur.execute((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
        cur.executemany("""
            INSERT INTO team_season (year, school_id, gender_id, school_name,
                                     league, classification, entry_enabled)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (year, school_id, gender_id, is_jv) DO UPDATE SET
                school_name = EXCLUDED.school_name, league = EXCLUDED.league,
                classification = EXCLUDED.classification,
                entry_enabled = team_season.entry_enabled OR EXCLUDED.entry_enabled
        """, rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--pilot", action="append", default=[], help="Conference code. Repeat as needed.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    rows = plan(args.year, args.pilot)
    print(f"{len(rows)} team-seasons, {sum(r[-1] for r in rows)} selected for pilot entry")
    if not args.dry_run:
        import psycopg
        url = os.getenv("DATABASE_URL") or os.getenv("NETLIFY_DATABASE_URL")
        if not url:
            parser.error("DATABASE_URL is required to write")
        with psycopg.connect(url) as conn:
            seed(conn, rows)


if __name__ == "__main__":
    main()
