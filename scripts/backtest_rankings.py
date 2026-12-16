#!/usr/bin/env python3
"""Check how well the rankings predict duals they have not seen.

For each season, teams are ranked using only the duals played before a
cutoff date (April 15 by default). The script then counts how often the
higher-ranked team won the duals played on or after that date. Grading a
ranking on duals it was built from only shows how well it fits the past;
this shows how well it predicts.

Run it before and after any change to the formula in generate_site.py:

    python3 scripts/backtest_rankings.py
    python3 scripts/backtest_rankings.py --cutoff 04-01 --years 2023 2024 2025

Formula settings can be tried without editing generate_site.py:

    python3 scripts/backtest_rankings.py --set TOSS_APR_WEIGHT=0.5 \\
        --set TOSS_FQI_WEIGHT=0.35 --set TOSS_OGS_WEIGHT=0.15

Score the Projected rank column (last season blended in) with --projection.

Rules that start in a later season (such as LOSS_FORGIVE_START_YEAR) can be
applied to past seasons with --set LOSS_FORGIVE_START_YEAR=2021.
"""
import argparse
import contextlib
import glob
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import generate_site as gs  # noqa: E402

GENDERS = {1: 'Boys', 2: 'Girls'}


def later_duals(data_dir, cutoff):
    """Decisive duals on or after each season's cutoff: {(year, gender): [(winner, loser)]}."""
    out, seen = {}, set()
    for path in sorted(glob.glob(os.path.join(data_dir, '20*', 'school_*_gender_*.json'))):
        year = os.path.basename(os.path.dirname(path))
        gender = GENDERS.get(int(path.rsplit('_', 1)[1].split('.')[0]))
        with open(path) as f:
            meets = gs.dedupe_meets(json.load(f).get('meets', []))
        for m in meets:
            day = (m.get('meetDateTime') or '')[:10]
            if not gs.is_dual_match(m) or m.get('id') in seen or day < f'{year}-{cutoff}':
                continue
            seen.add(m.get('id'))
            w = m['schools']['winners'][0]['id']
            l = m['schools']['losers'][0]['id']
            if gs.get_meet_result(m, w) == 'win':
                out.setdefault((int(year), gender), []).append((w, l))
    return out


def rank_before(data_dir, master, cutoff):
    """Build the rankings from duals played before each season's cutoff."""
    original = gs.dedupe_meets

    def before_cutoff(meets):
        kept = []
        for m in original(meets):
            day = (m.get('meetDateTime') or '')[:10]
            if day and day < f'{day[:4]}-{cutoff}':
                kept.append(m)
        return kept

    gs.dedupe_meets = before_cutoff
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rankings, *_ = gs.build_rankings(data_dir, master)
    finally:
        gs.dedupe_meets = original
    return {(r['year'], r['gender'], r['school_id']): r for r in rankings}


def score(rankings, duals, years, key):
    """How often the better-placed team won. key: 'rank' or 'power_index'."""
    results = {}
    for (year, gender), pairs in duals.items():
        if years and year not in years:
            continue
        right = total = 0
        for w, l in pairs:
            a = rankings.get((year, gender, w), {}).get(key)
            b = rankings.get((year, gender, l), {}).get(key)
            if a is None or b is None:
                continue
            total += 1
            right += (a < b) if key.endswith('rank') else (a > b)
        if total:
            results[(year, gender)] = (right, total)
    return results


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--cutoff', default='04-15', help='month-day split, default 04-15')
    p.add_argument('--years', nargs='*', type=int, default=None, help='seasons to score (default: all but the first)')
    p.add_argument('--projection', action='store_true', help='also score Projected rank')
    p.add_argument('--set', action='append', default=[], metavar='NAME=VALUE',
                   help='override a generate_site.py constant for this run')
    args = p.parse_args(argv)

    for item in args.set:
        name, value = item.split('=', 1)
        if not hasattr(gs, name):
            p.error(f'generate_site.py has no constant {name}')
        setattr(gs, name, type(getattr(gs, name))(value))

    data_dir = os.path.join(ROOT, 'data')
    master = os.path.join(ROOT, 'master_school_list.csv')
    duals = later_duals(data_dir, args.cutoff)
    years = set(args.years) if args.years else {y for y, _ in duals} - {min(y for y, _ in duals)}
    rankings = rank_before(data_dir, master, args.cutoff)
    keys = [('rank', 'Published rank'), ('power_index', 'Power Index')]
    if args.projection:
        # Last season's rating comes from a full-season build, never a cutoff one.
        with contextlib.redirect_stdout(io.StringIO()):
            full, *_ = gs.build_rankings(data_dir, master)
        gs.attach_projection(list(rankings.values()), prior_rows=full)
        keys.append(('proj_rank', 'Projected rank'))

    for key, label in keys:
        res = score(rankings, duals, years, key)
        right = sum(r for r, _ in res.values())
        total = sum(t for _, t in res.values())
        by_year = {}
        for (y, _g), (r, t) in res.items():
            by_year.setdefault(y, [0, 0])
            by_year[y][0] += r
            by_year[y][1] += t
        per_year = '  '.join(f'{y}: {r / t:.1%}' for y, (r, t) in sorted(by_year.items()))
        print(f'{label}: higher-placed team won {right} of {total} later duals '
              f'({right / total:.1%})   {per_year}')


if __name__ == '__main__':
    main()
