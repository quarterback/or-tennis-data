#!/usr/bin/env python3
"""
Generate weekly rankings for Oregon HS tennis.
Combines existing Power Index with 5 computer ranking algorithms.
Produces per-week HTML pages and an archive index.

Usage:
    python scripts/generate_weekly_rankings.py                  # current week only
    python scripts/generate_weekly_rankings.py --all            # all weeks through today
    python scripts/generate_weekly_rankings.py --week 2026-04-04  # specific week
"""

import json
import csv
import os
import sys
import shutil
import argparse
from datetime import datetime, timedelta
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from site_meta import social_tags
from computer_rankings import run_all, ratings_to_ranks, composite_ranks

MIN_MATCHES = 3
YEAR = 2026
SEASON_START = datetime(2026, 3, 30)
SEASON_END = datetime(2026, 5, 16)

# Cadence transition: we shipped weeks 1-3 on Saturdays (2026-04-04, 04-11,
# 04-18). Starting week 4 we publish on Sundays so Saturday match results
# are included in that week's snapshot.
SATURDAY_LAST_PUBLISH = datetime(2026, 4, 18)
SUNDAY_FIRST_PUBLISH = datetime(2026, 4, 26)


def short_record(record):
    """A W-L-T record without a zero tie: 5-4-1 stays, 5-4-0 becomes 5-4."""
    w, l, *t = record.split('-')
    return f'{w}-{l}-{t[0]}' if t and t[0] != '0' else f'{w}-{l}'


def first_saturday():
    d = SEASON_START
    while d.weekday() != 5:
        d += timedelta(days=1)
    return d


def get_week_publish_date(date_str=None):
    """Return the publish date for the given calendar date (or today).

    Saturday cadence runs through SATURDAY_LAST_PUBLISH; Sunday cadence
    starts at SUNDAY_FIRST_PUBLISH. For dates in the cadence transition
    window (after the last Saturday publish, before the first Sunday
    publish), the no-arg form rolls *forward* to the upcoming Sunday so
    a mid-week invocation produces the correct upcoming snapshot rather
    than overwriting the prior Saturday's file. An explicit date_str is
    always honored as the snapshot date.
    """
    if date_str:
        return datetime.strptime(date_str, '%Y-%m-%d')

    dt = datetime.now()

    # In-window rollforward: between Apr 19 and Apr 25 inclusive, default
    # to Apr 26 (the first Sunday cadence publish).
    if SATURDAY_LAST_PUBLISH < dt < SUNDAY_FIRST_PUBLISH:
        return SUNDAY_FIRST_PUBLISH

    if dt < SUNDAY_FIRST_PUBLISH:
        # Saturday cadence: most recent past Saturday (or today if Saturday).
        days_back = (dt.weekday() + 2) % 7
        return dt if days_back == 0 else dt - timedelta(days=days_back)
    # Sunday cadence: most recent past Sunday (or today if Sunday).
    days_back = (dt.weekday() + 1) % 7
    return dt - timedelta(days=days_back)


# Backward-compat alias — older callers used the Saturday-only helper.
get_week_saturday = get_week_publish_date


def get_week_num(publish_date):
    """Continuous week numbering across the Saturday→Sunday cadence shift."""
    pd = publish_date if isinstance(publish_date, datetime) else datetime.combine(publish_date, datetime.min.time())
    if pd <= SATURDAY_LAST_PUBLISH:
        return max(1, ((pd - first_saturday()).days // 7) + 1)
    sat_weeks = ((SATURDAY_LAST_PUBLISH - first_saturday()).days // 7) + 1
    sunday_offset = (pd - SUNDAY_FIRST_PUBLISH).days // 7
    return sat_weeks + 1 + sunday_offset


def get_prior_publish_date(publish_date):
    """Date of the published snapshot immediately before the given date.

    Bridges the cadence transition: the Sunday of week 4 (2026-04-26)
    looks back to the Saturday of week 3 (2026-04-18), not 2026-04-19.
    """
    pd = publish_date if isinstance(publish_date, datetime) else datetime.combine(publish_date, datetime.min.time())
    if pd == SUNDAY_FIRST_PUBLISH:
        return SATURDAY_LAST_PUBLISH
    return pd - timedelta(days=7)


def load_published_week(project_root, week_date):
    """Load a previously published weekly snapshot from disk.

    Returns (boys_list, girls_list) or (None, None) if no snapshot exists.
    Published weekly rankings are the canonical source of prior-week ranks
    for quality-win calculations — using them keeps historical quality-win
    totals stable even as raw match data evolves.
    """
    path = os.path.join(project_root, 'public', 'data', 'weekly',
                        f"{week_date.strftime('%Y-%m-%d')}.json")
    if not os.path.exists(path):
        return None, None
    with open(path) as f:
        data = json.load(f)
    return data.get('boys', []), data.get('girls', [])


def all_week_publish_dates():
    """All published snapshot dates from season start through today.

    Saturdays through SATURDAY_LAST_PUBLISH, then Sundays from
    SUNDAY_FIRST_PUBLISH onward.
    """
    dates = []
    today = datetime.now()
    d = first_saturday()
    while d <= today and d <= SEASON_END and d <= SATURDAY_LAST_PUBLISH:
        dates.append(d)
        d += timedelta(days=7)
    d = SUNDAY_FIRST_PUBLISH
    while d <= today and d <= SEASON_END:
        dates.append(d)
        d += timedelta(days=7)
    return dates


# Backward-compat alias.
all_week_saturdays = all_week_publish_dates


def is_dual_match(meet):
    title = meet.get('title', '')
    if any(x in title for x in ['State Championship', 'District']):
        return False
    if 'Event' in title and '.' in title:
        return False
    schools = meet.get('schools', {})
    return len(schools.get('winners', [])) == 1 and len(schools.get('losers', [])) == 1


def dedupe_meets(meets):
    """Drop duplicate dual-match entries created when both coaches post the same match.

    Keyed on (date, sorted pair of school ids). Keeps the entry with the most
    completed flight match data; ties broken by lowest meet id.
    """
    if not meets:
        return meets

    def flight_count(meet):
        n = 0
        matches = meet.get('matches', {}) or {}
        for mt in ('Singles', 'Doubles'):
            for m in (matches.get(mt, []) or []):
                if m.get('matchTeams'):
                    n += 1
        return n

    seen = {}
    result = []
    for meet in meets:
        schools = meet.get('schools', {}) or {}
        winners = schools.get('winners', []) or []
        losers = schools.get('losers', []) or []
        if len(winners) != 1 or len(losers) != 1:
            result.append(meet)
            continue
        date = (meet.get('meetDateTime') or '')[:10]
        a, b = winners[0].get('id'), losers[0].get('id')
        if a is None or b is None:
            result.append(meet)
            continue
        key = (date, min(a, b), max(a, b))
        if key in seen:
            idx = seen[key]
            kept = result[idx]
            new_score = (flight_count(meet), -(meet.get('id') or 0))
            old_score = (flight_count(kept), -(kept.get('id') or 0))
            if new_score > old_score:
                result[idx] = meet
        else:
            seen[key] = len(result)
            result.append(meet)
    return result


def get_meet_result(meet, school_id):
    """Return ('win'|'loss'|'tie', margin) for a dual match from school_id's view.

    Mirrors generate_site.py's get_meet_result: when flight scores are equal,
    falls back to winnerSchoolId, which tennisreporting.com sets based on the
    Oregon tiebreaker (sets won, then games won). Only when scores are equal
    and no winnerSchoolId is present is the meet a true tie.
    """
    schools = meet.get('schools', {})
    my_score = opp_score = None
    for w in schools.get('winners', []):
        if w['id'] == school_id:
            my_score = w.get('score', 0)
        else:
            opp_score = w.get('score', 0)
    for l in schools.get('losers', []):
        if l['id'] == school_id:
            my_score = l.get('score', 0)
        else:
            opp_score = l.get('score', 0)
    if my_score is None or opp_score is None:
        return None, None
    margin = my_score - opp_score
    if margin > 0:
        return 'win', margin
    if margin < 0:
        return 'loss', margin
    winner_school_id = meet.get('winnerSchoolId')
    if winner_school_id == school_id:
        return 'win', 0
    if winner_school_id is not None:
        return 'loss', 0
    return 'tie', 0


def load_school_info(project_root):
    info = {}
    path = os.path.join(project_root, 'master_school_list.csv')
    with open(path, 'r') as f:
        for row in csv.DictReader(f):
            if row['id']:
                info[int(row['id'])] = {
                    'name': row['name'],
                    'city': row['city'],
                    'classification': row.get('Classification', ''),
                    'league': row.get('League', ''),
                }
    return info


def load_2026_data(project_root):
    data = {}
    data_dir = os.path.join(project_root, 'data', '2026')
    for f in os.listdir(data_dir):
        if not f.endswith('.json'):
            continue
        parts = f.replace('.json', '').split('_')
        school_id = int(parts[1])
        gender_id = int(parts[3])
        with open(os.path.join(data_dir, f)) as fh:
            school_data = json.load(fh)
        school_data['meets'] = dedupe_meets(school_data.get('meets', []))
        data[(school_id, gender_id)] = school_data
    return data


def extract_flight_results(meet, school_id):
    """Extract S1 and D1 win/loss from a meet for top-flight strength."""
    s1_won = s1_played = d1_won = d1_played = 0
    matches = meet.get('matches', {})
    for match_type in ['Singles', 'Doubles']:
        for match in (matches.get(match_type, []) or []):
            flight = match.get('flight', '1')
            if flight != '1':
                continue
            for team in match.get('matchTeams', []):
                for player in team.get('players', []):
                    if player.get('schoolId') == school_id:
                        if match_type == 'Singles':
                            s1_played += 1
                            if team.get('isWinner', False):
                                s1_won += 1
                        else:
                            d1_played += 1
                            if team.get('isWinner', False):
                                d1_won += 1
                        break
    return s1_won, s1_played, d1_won, d1_played


def extract_matches(raw_data, gender_id, cutoff_date=None):
    """
    Extract dual match results, optionally filtering by date.
    cutoff_date: datetime - only include matches on or before this date.
    Also extracts per-team top-flight (S1+D1) stats and per-match opponent+date for Top-25 tracking.
    """
    match_graph = defaultdict(list)
    match_list = []
    team_records = {}
    team_top_flight = defaultdict(lambda: {'won': 0, 'played': 0})
    team_match_log = defaultdict(list)  # {team_id: [(date_str, opp_id, won), ...]}
    seen = set()

    cutoff_str = cutoff_date.strftime('%Y-%m-%d') if cutoff_date else None

    for (school_id, gid), data in raw_data.items():
        if gid != gender_id:
            continue

        school_name = data.get('school', {}).get('name', f'School {school_id}')
        if school_id not in team_records:
            team_records[school_id] = {'wins': 0, 'losses': 0, 'ties': 0, 'name': school_name}

        for meet in data.get('meets', []):
            if not is_dual_match(meet):
                continue

            date_str = meet.get('meetDateTime', '')[:10]
            if cutoff_str and date_str > cutoff_str:
                continue

            schools = meet.get('schools', {})
            opp_id = None
            for w in schools.get('winners', []):
                if w['id'] != school_id:
                    opp_id = w['id']
            for l in schools.get('losers', []):
                if l['id'] != school_id:
                    opp_id = l['id']

            result, margin = get_meet_result(meet, school_id)
            if opp_id is None or result is None:
                continue

            # Tri-state won: True=win, False=loss, None=true tie (no tiebreaker).
            won = {'win': True, 'loss': False, 'tie': None}[result]
            match_graph[school_id].append((opp_id, won, margin))

            # Top-flight stats
            s1w, s1p, d1w, d1p = extract_flight_results(meet, school_id)
            tf = team_top_flight[school_id]
            tf['won'] += s1w + d1w
            tf['played'] += s1p + d1p

            # Match log for Top-25 tracking
            team_match_log[school_id].append((date_str, opp_id, won))

            key = (date_str, min(school_id, opp_id), max(school_id, opp_id))
            if key not in seen:
                seen.add(key)
                match_list.append((date_str, school_id, opp_id, won, margin))

    for tid, matches in match_graph.items():
        rec = team_records.get(tid, {'wins': 0, 'losses': 0, 'ties': 0, 'name': ''})
        rec['wins'] = sum(1 for _, w, _ in matches if w is True)
        rec['losses'] = sum(1 for _, w, _ in matches if w is False)
        rec['ties'] = sum(1 for _, w, _ in matches if w is None)
        team_records[tid] = rec

    match_list.sort(key=lambda x: x[0])
    return match_graph, match_list, team_records, team_top_flight, team_match_log


def compute_class_ranks(prev_week_rankings, school_info):
    """
    Derive each team's classification rank from overall composite rankings.
    Returns {team_id: class_rank} where class_rank is the team's position
    within its own classification.
    """
    by_class = defaultdict(list)
    for tid, overall_rank in prev_week_rankings.items():
        cls = school_info.get(tid, {}).get('classification', '')
        if cls:
            by_class[cls].append((tid, overall_rank))

    class_ranks = {}
    for cls, teams in by_class.items():
        teams.sort(key=lambda x: x[1])
        for i, (tid, _) in enumerate(teams, 1):
            class_ranks[tid] = i
    return class_ranks


def compute_quality_wins(team_match_log, prev_week_rankings, school_info):
    """
    Count wins against "quality" opponents — opponents who were either
    top-25 overall OR top-10 in their own classification at the time
    the match was played. A single match against an opponent meeting
    both criteria still counts as one quality win.
    """
    quality_wins = defaultdict(int)
    if not prev_week_rankings:
        return quality_wins
    class_ranks = compute_class_ranks(prev_week_rankings, school_info)
    for tid, matches in team_match_log.items():
        for date_str, opp_id, won in matches:
            if not won:
                continue
            overall_rank = prev_week_rankings.get(opp_id, 999)
            class_rank = class_ranks.get(opp_id, 999)
            if overall_rank <= 25 or class_rank <= 10:
                quality_wins[tid] += 1
    return quality_wins


def build_weekly_rankings(raw_data, gender_id, school_info, pi_data, cutoff_date=None, prev_rankings=None):
    """
    Build weekly rankings for one gender.
    prev_rankings: {team_id: rank} from previous week, used for Top-25 wins calculation.
    """
    match_graph, match_list, team_records, team_top_flight, team_match_log = extract_matches(raw_data, gender_id, cutoff_date)

    eligible = {tid for tid, matches in match_graph.items() if len(matches) >= MIN_MATCHES}
    if not eligible:
        return []

    all_ratings = run_all(match_graph, match_list)
    all_ranks = {name: ratings_to_ranks(ratings) for name, ratings in all_ratings.items()}
    comp = composite_ranks(all_ranks, eligible)

    # For Top-25 wins: use previous week's rankings, or this week's if Week 1
    rank_lookup = prev_rankings or {}
    if not rank_lookup:
        # Week 1: use this week's composite as baseline
        for tid in eligible:
            c = comp.get(tid, {})
            rank_lookup[tid] = int(round(c.get('composite', 999)))
    quality = compute_quality_wins(team_match_log, rank_lookup, school_info)

    gender_label = 'Boys' if gender_id == 1 else 'Girls'
    pi_lookup = {}
    for r in pi_data:
        if r['year'] == YEAR and r['gender'] == gender_label:
            pi_lookup[r['school_id']] = r

    results = []
    for tid in eligible:
        pi = pi_lookup.get(tid, {})
        info = school_info.get(tid, {})
        rec = team_records.get(tid, {})
        c = comp.get(tid, {})
        w, l, t = rec.get('wins', 0), rec.get('losses', 0), rec.get('ties', 0)
        tf = team_top_flight.get(tid, {'won': 0, 'played': 0})
        tf_pct = (tf['won'] / tf['played'] * 100) if tf['played'] > 0 else 0

        results.append({
            'school_id': tid,
            'school_name': rec.get('name', info.get('name', f'School {tid}')),
            'city': info.get('city', pi.get('city', '')),
            'classification': info.get('classification', pi.get('classification', '')),
            'league': info.get('league', pi.get('league', '')),
            'record': f"{w}-{l}-{t}",
            'wins': w, 'losses': l, 'ties': t,
            'matches': len(match_graph.get(tid, [])),
            'power_index': pi.get('power_index', 0),
            'composite_rank': c.get('composite', 999),
            'median_rank': c.get('median', 999),
            'std_dev': c.get('std', 0),
            'system_ranks': c.get('ranks', {}),
            'top_flight_pct': round(tf_pct, 1),
            'quality_wins': quality.get(tid, 0),
        })

    # Composite ties get tiebroken by: median rank (ascending — more
    # consistent placement wins), then main-site Power Index (descending),
    # then school_id (deterministic fallback). Without this the order of
    # tied teams was just dict insertion order.
    results.sort(key=lambda x: (
        x['composite_rank'],
        x['median_rank'],
        -x['power_index'],
        x['school_id'],
    ))
    for i, r in enumerate(results):
        r['rank'] = i + 1
    return results


def _clean_name_standalone(name):
    """Standalone version of name cleaner for use outside HTML generation."""
    overrides = {'Ida B. Wells-Barnett High School': 'Wells'}
    name = name.strip()
    if name in overrides:
        return overrides[name]
    if name == name.upper() and len(name) > 2:
        name = name.title()
    for suffix in [' High School', ' School']:
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name


def generate_narrative(teams, prev_teams, gender_label, week_num):
    """Generate OSAA-style positive narrative for one gender's rankings.
    Focus: top-10 spotlight, risers, undefeated teams, classification leaders, quality wins.
    Never mentions teams falling or dropping out."""
    if not teams:
        return ''

    cn = _clean_name_standalone
    prev_lookup = {t['school_id']: t for t in prev_teams} if prev_teams else {}
    lines = []

    # --- Lead: #1 team ---
    top = teams[0]
    top_name = cn(top['school_name'])
    if week_num == 1 or not prev_teams:
        lines.append(f"<strong>{top_name}</strong> ({short_record(top['record'])}) opens the season at No. 1 in the "
                     f"inaugural {gender_label} computer composite, a {top['classification']} program "
                     f"out of {top['league']}.")
    else:
        prev = prev_lookup.get(top['school_id'])
        if prev and prev['rank'] == 1:
            lines.append(f"<strong>{top_name}</strong> ({short_record(top['record'])}) holds at No. 1 in the "
                         f"{gender_label} composite for a second straight week.")
        else:
            old_rank = prev['rank'] if prev else None
            from_text = f" after entering the week at No. {old_rank}" if old_rank else ""
            lines.append(f"<strong>{top_name}</strong> ({short_record(top['record'])}) takes over the top spot in the "
                         f"{gender_label} composite{from_text}.")

    # --- Top-10 spotlight ---
    top10 = teams[:10]
    if len(top10) >= 5:
        spotlight_parts = []
        for t in top10[1:6]:  # #2-#6
            spotlight_parts.append(f"No. {t['rank']} {cn(t['school_name'])} ({short_record(t['record'])})")
        lines.append(f"Rounding out the top of the rankings: {', '.join(spotlight_parts)}.")

        if len(top10) >= 10:
            tail_parts = []
            for t in top10[6:10]:  # #7-#10
                tail_parts.append(f"No. {t['rank']} {cn(t['school_name'])} ({short_record(t['record'])})")
            lines.append(f"Also inside the top 10: {', '.join(tail_parts)}.")

    # --- Undefeated teams ---
    undefeated = [t for t in teams if t['losses'] == 0 and t['ties'] == 0 and t['wins'] >= MIN_MATCHES]
    if len(undefeated) >= 3:
        names = [cn(t['school_name']) for t in undefeated[:8]]
        more = f" plus {len(undefeated) - 8} more" if len(undefeated) > 8 else ""
        lines.append(f"<strong>Still unbeaten ({len(undefeated)}):</strong> {', '.join(names)}{more}.")

    # --- Risers (positive only, focus on teams now in top 25) ---
    if prev_lookup:
        risers = []
        for t in teams[:25]:  # Only spotlight teams that climbed INTO the top 25
            prev = prev_lookup.get(t['school_id'])
            if prev:
                delta = prev['rank'] - t['rank']
                if delta >= 5:
                    risers.append((t, delta, prev['rank']))
        risers.sort(key=lambda x: -x[1])
        if risers:
            top_risers = risers[:3]
            parts = [f"{cn(t['school_name'])} (No. {old_rank} → No. {t['rank']})"
                     for t, delta, old_rank in top_risers]
            lines.append(f"<strong>On the rise:</strong> {'; '.join(parts)}.")

        # --- New entries to top 25 ---
        new_entries = [t for t in teams[:25] if t['school_id'] not in prev_lookup]
        if new_entries:
            parts = [f"No. {t['rank']} {cn(t['school_name'])} ({short_record(t['record'])})" for t in new_entries[:3]]
            lines.append(f"<strong>New to the top 25:</strong> {', '.join(parts)}.")

    # --- Classification leaders ---
    class_leaders = {}
    for t in teams:
        c = t['classification']
        if c not in class_leaders:
            class_leaders[c] = t
    if len(class_leaders) > 1:
        parts = []
        for cls in ['6A', '5A', '4A/3A/2A/1A']:
            leader = class_leaders.get(cls)
            if leader:
                parts.append(f"{cls} {cn(leader['school_name'])} (No. {leader['rank']}, {short_record(leader['record'])})")
        lines.append(f"<strong>Classification leaders:</strong> {', '.join(parts)}.")

    # --- Top-25 quality wins ---
    qw_leaders = sorted([t for t in teams if t['quality_wins'] > 0], key=lambda t: -t['quality_wins'])[:4]
    if qw_leaders:
        parts = [f"{cn(t['school_name'])} ({t['quality_wins']})" for t in qw_leaders]
        lines.append(f"<strong>Quality-win leaders:</strong> {', '.join(parts)}.")

    return ' '.join(lines)


def generate_week_html(boys, girls, week_date, week_num, systems, all_weeks=None, is_latest=False,
                       prev_boys=None, prev_girls=None):
    """Generate HTML for a single week. all_weeks is list of (week_num, date_str) for archive nav.
    prev_boys/prev_girls: previous week's results lists for week-over-week narrative.

    The page uses the site stylesheet (public/css/site.css, page-data) with the
    site masthead and footer. Copy follows AP style."""
    # AP date: "April 4, 2026", no leading zero.
    week_label = f"{week_date.strftime('%B')} {week_date.day}, {week_date.year}"
    # AP: spell out one through nine in prose.
    min_matches_word = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight',
                        'nine'][MIN_MATCHES] if MIN_MATCHES < 10 else str(MIN_MATCHES)

    def clean_name(name):
        return _clean_name_standalone(name)

    def team_rows(teams):
        rows = []
        for t in teams:
            rank = t['rank']
            sys_cells = ''.join(f'<td class="num">{t["system_ranks"].get(s, "-")}</td>' for s in systems)
            qw = t['quality_wins'] if t['quality_wins'] > 0 else '-'
            display_name = clean_name(t['school_name'])
            rank_cls = f' rank-{rank}' if rank in (1, 2, 3) else ''
            class_cls = f'class-{t["classification"][:2].lower()}'
            rows.append(f'<tr><td class="num rk{rank_cls}">{rank}</td>'
                        f'<td><span class="school-name">{display_name}</span> <span class="tag {class_cls}">{t["classification"]}</span></td>'
                        f'<td class="num">({short_record(t["record"])})</td><td class="num pi">{t["power_index"]:.4f}</td>'
                        f'<td class="num">{t["composite_rank"]:.1f}</td><td class="num">{t["median_rank"]:.0f}</td><td class="num">{t["std_dev"]:.1f}</td>'
                        f'<td class="num">{qw}</td>'
                        f'{sys_cells}<td>{t["league"]}</td></tr>')
        return '\n'.join(rows)

    # Short headers; each system's definition is in an <abbr title>.
    sys_defs = {
        'Elo': 'Elo rank: game-by-game rating updates, weighted by flight margin',
        'Colley': 'Colley rank: wins and losses only, adjusted for opponents, no margins',
        'Massey': 'Massey rank: least squares on flight margins, capped at ±6',
        'PageRank': 'PageRank rank: authority in the win-loss graph',
        'Win-Score': "Win-Score rank: each win earns the opponent's winning percentage",
    }
    sys_headers = ''.join(f'<th class="num"><abbr title="{sys_defs.get(s, s + " rank")}">{s}</abbr></th>' for s in systems)
    extra_headers = ('<th class="num"><abbr title="Wins over opponents ranked in the top 25 overall or the top 10 in '
                     'their classification when the match was played. A win counts once.">Quality wins</abbr></th>')
    boys_rows = team_rows(boys)
    girls_rows = team_rows(girls)

    # Generate narrative intros
    boys_narrative = generate_narrative(boys, prev_boys, 'boys', week_num)
    girls_narrative = generate_narrative(girls, prev_girls, 'girls', week_num)

    # For archive pages, the relative path to root is ../
    # For the main weekly-rankings.html, it's ./
    prefix = '' if is_latest else '../'

    # Week navigation links
    week_nav = ''
    if all_weeks:
        links = []
        link_prefix = 'weekly/' if is_latest else ''
        for wn, wdate in all_weeks:
            if wn == week_num:
                links.append(f'<span aria-current="page">Week {wn}</span>')
            else:
                links.append(f'<a href="{link_prefix}week-{wn}.html">Week {wn}</a>')
        week_nav = '<nav class="weeks" aria-label="Weeks">' + ''.join(links) + '</nav>'

    def gender_section(g, label, rows, narrative, active):
        narrative_html = (f'<div class="report"><h2>{label} week {week_num} report</h2><p>{narrative}</p></div>'
                          if narrative else '')
        # Weights differ by season; generate_site is the one place they live.
        from generate_site import power_index_formula
        pi_title = power_index_formula(YEAR)['note'].rstrip('.') + ', from the rankings'
        return f"""<section id="{g}-tab" class="gender-tab{' active' if active else ''}" aria-label="{label}">
{narrative_html}
<div class="controls">
    <label>Classification
    <select id="{g}-cf" onchange="filterRows('{g}')">
        <option value="">All</option><option value="6A">6A</option><option value="5A">5A</option><option value="4A/3A/2A/1A">4A/3A/2A/1A</option>
    </select></label>
</div>
<div class="scroll">
<table class="table striped sortable" id="{g}-table">
<thead><tr>
    <th class="num">Rank</th><th>School</th><th class="num">Record</th><th class="num"><abbr title="{pi_title}">PI</abbr></th>
    <th class="num"><abbr title="Average rank across the five systems (lower is better)">Composite</abbr></th>
    <th class="num"><abbr title="Median rank across the systems">Median</abbr></th>
    <th class="num"><abbr title="Standard deviation of the systems' ranks: low means they agree">Spread</abbr></th>
    {extra_headers}
    {sys_headers}
    <th>League</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>
</div>
</section>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Weekly rankings, Week {week_num} — ORMatchbook</title>
{social_tags(f'Oregon high school tennis weekly rankings, Week {week_num}', f'Week {week_num} rankings for Oregon high school boys and girls tennis, {week_label}: five computer ranking systems and their average.', '/weekly-rankings.html' if is_latest else f'/weekly/week-{week_num}.html')}
<link rel="icon" type="image/x-icon" href="{prefix}favicon.ico">
<link rel="stylesheet" href="{prefix}css/site.css">
<style>
  /* Weekly rankings only. Shared pieces are in public/css/site.css.
     Generated by scripts/generate_weekly_rankings.py; edit the template there. */
  /* Week and gender pickers: boxed buttons, centered */
  .weeks, #gender-tabs {{ display: flex; flex-wrap: wrap; justify-content: center; gap: var(--s-1); border: 0; margin: var(--s-4) 0; }}
  .weeks a, .weeks span, #gender-tabs button {{
    padding: var(--s-1) var(--s-3); border: 1px solid var(--line); border-radius: 6px; margin: 0;
    background: var(--card); color: var(--ink-2); font-weight: 600; font-size: var(--step--1);
    text-decoration: none; white-space: nowrap; cursor: pointer;
  }}
  #gender-tabs button {{ padding: var(--s-2) var(--s-5); font-size: var(--step-0); }}
  .weeks a:hover, #gender-tabs button:hover {{ background: var(--accent-wash); }}
  .weeks [aria-current], #gender-tabs button[aria-pressed="true"] {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .gender-tab {{ display: none; }}
  .gender-tab.active {{ display: block; }}
  .report {{ background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); padding: var(--s-4) var(--s-5); margin: 0 0 var(--s-4); }}
  .report h2 {{ margin: 0 0 var(--s-2); font-size: var(--step--1); font-weight: 700; color: var(--accent); }}
  .report p {{ margin: 0; max-width: none; font-size: 0.9375rem; }}
  .gender-tab .controls {{ margin: var(--s-3) 0; }}
  .gender-tab .controls label {{ flex-direction: row; align-items: center; gap: var(--s-2); color: var(--muted); }}
  .gender-tab .controls select {{ height: 2rem; min-height: 0; padding-block: 0; font-size: var(--step--1); }}
  .sortable {{ font-size: 0.875rem; }}
  .sortable th, .sortable td {{ padding: 6px var(--s-2); }}
  .rk.rank-1 {{ color: var(--gold); }}
  .rk.rank-2 {{ color: var(--silver); }}
  .rk.rank-3 {{ color: var(--bronze); }}
  .pi {{ color: var(--blue); font-weight: 600; }}
  .sortable th {{ cursor: pointer; transition: color 150ms; }}
  .sortable th:hover {{ color: var(--accent-dark); }}
  .rk {{ font-weight: 700; }}
  .school-name {{ font-weight: 600; }}
  .sortable tbody td {{ background: #fff; }}
  .sortable th.sortable-col {{ padding: 0; }}
  .sortable th:not([aria-sort]) .th-sort::after {{ content: none; }}
  .sortable .th-sort {{ min-height: 32px; padding: 6px var(--s-2); }}
  .sortable td {{ white-space: nowrap; }}
  .sortable td:nth-child(2), .sortable td:last-child {{ white-space: normal; }}
  .sortable td:nth-child(2) {{ min-width: 13rem; }}
  .sortable td:last-child {{ min-width: 9rem; }}
</style>
</head>
<body>

<header class="mast" data-current="Rankings" data-sub="Weekly rankings"></header>
<script type="module" src="/js/shell.js"></script>

<main class="wrap page-data">

<div class="page-head">
    <h1 class="opi plain">Weekly rankings</h1>
    <p class="t-lede">Week {week_num}, {week_label}</p>
</div>

{week_nav}

<div class="tabs" role="group" aria-label="Boys or girls" id="gender-tabs">
    <button type="button" class="tab-btn active" aria-pressed="true" onclick="showGender('boys', this)">Boys</button>
    <button type="button" class="tab-btn" aria-pressed="false" onclick="showGender('girls', this)">Girls</button>
</div>

{gender_section('boys', 'Boys', boys_rows, boys_narrative, True)}

{gender_section('girls', 'Girls', girls_rows, girls_narrative, False)}

<p class="note">Composite = average rank across five systems. Minimum {min_matches_word} dual matches. <a href="{prefix}methodology.html#weekly">How it works</a></p>

</main>

<footer class="site-foot">
  <div class="wrap cluster">
    <span class="push"></span>
    <a href="{prefix}changelog.html">Changelog</a>
  </div>
</footer>

<script>
function showGender(g, btn) {{
    document.querySelectorAll('.gender-tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(b => {{ b.classList.remove('active'); b.setAttribute('aria-pressed', 'false'); }});
    document.getElementById(g + '-tab').classList.add('active');
    btn.classList.add('active');
    btn.setAttribute('aria-pressed', 'true');
}}
function filterRows(g) {{
    const cv = document.getElementById(g + '-cf').value;
    const rows = document.querySelectorAll('#' + g + '-table tbody tr');
    let n = 0;
    rows.forEach(r => {{
        const match = !cv || r.querySelectorAll('td')[1].innerHTML.includes(cv);
        r.style.display = match ? '' : 'none';
        if (match) {{ n++; r.querySelectorAll('td')[0].textContent = n; }}
    }});
}}
document.querySelectorAll('table').forEach(table => {{
    table.querySelectorAll('thead th').forEach((th, ci) => {{
        const button = document.createElement('button');
        button.type = 'button'; button.className = 'th-sort';
        button.append(...th.childNodes); th.append(button); th.classList.add('sortable-col');
        button.addEventListener('click', () => {{
            const tbody = table.querySelector('tbody');
            const rows = Array.from(tbody.querySelectorAll('tr'));
            const dir = th.dataset.sd === 'd' ? 'a' : 'd';
            rows.sort((a, b) => {{
                let av = a.querySelectorAll('td')[ci].textContent.trim();
                let bv = b.querySelectorAll('td')[ci].textContent.trim();
                const an = parseFloat(av), bn = parseFloat(bv);
                if (!isNaN(an) && !isNaN(bn)) return dir === 'a' ? an - bn : bn - an;
                return dir === 'a' ? av.localeCompare(bv) : bv.localeCompare(av);
            }});
            rows.forEach((r, i) => {{ tbody.appendChild(r); r.querySelectorAll('td')[0].textContent = i + 1; }});
            th.dataset.sd = dir;
            table.querySelectorAll('thead th').forEach(x => x.removeAttribute('aria-sort'));
            th.setAttribute('aria-sort', dir === 'a' ? 'ascending' : 'descending');
        }});
    }});
}});
</script>
</body>
</html>"""
    return html


def main():
    parser = argparse.ArgumentParser(description='Generate weekly tennis rankings')
    parser.add_argument('--week', type=str, default=None, help='Saturday date YYYY-MM-DD')
    parser.add_argument('--all', action='store_true', help='Generate all weeks through today')
    args = parser.parse_args()

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Load data once
    school_info = load_school_info(project_root)
    raw_data = load_2026_data(project_root)
    pi_path = os.path.join(project_root, 'public', 'data', 'processed_rankings.json')
    with open(pi_path) as f:
        pi_data = json.load(f)
    print(f"Loaded {len(raw_data)} data files")

    systems = ['Elo', 'Colley', 'Massey', 'PageRank', 'Win-Score']

    # Determine which weeks to generate
    if args.all:
        weeks = all_week_saturdays()
    elif args.week:
        weeks = [datetime.strptime(args.week, '%Y-%m-%d')]
    else:
        weeks = [get_week_saturday()]

    # Build list of all weeks for navigation
    all_sats = all_week_saturdays()
    all_weeks_nav = [(get_week_num(s), s.strftime('%Y-%m-%d')) for s in all_sats]

    # Create output directories
    weekly_dir = os.path.join(project_root, 'public', 'weekly')
    os.makedirs(weekly_dir, exist_ok=True)
    snap_dir = os.path.join(project_root, 'public', 'data', 'weekly')
    os.makedirs(snap_dir, exist_ok=True)

    latest_html = None
    prev_boys_ranks = None  # {team_id: rank} from previous week
    prev_girls_ranks = None
    prev_boys_results = None  # Full results list from previous week (for narrative)
    prev_girls_results = None
    for week_date in weeks:
        week_num = get_week_num(week_date)
        print(f"\nWeek {week_num}: {week_date.strftime('%Y-%m-%d')}")

        # If we don't already have prior-week ranks in memory (first iteration
        # or a partial run like --week), load them from the canonical published
        # snapshot on disk rather than recomputing.
        if prev_boys_ranks is None and prev_girls_ranks is None:
            prior_date = get_prior_publish_date(week_date)
            prior_boys, prior_girls = load_published_week(project_root, prior_date)
            if prior_boys:
                prev_boys_ranks = {t['school_id']: t['rank'] for t in prior_boys}
                prev_boys_results = prior_boys
                print(f"  Loaded prior boys ranks from {prior_date.strftime('%Y-%m-%d')}.json")
            if prior_girls:
                prev_girls_ranks = {t['school_id']: t['rank'] for t in prior_girls}
                prev_girls_results = prior_girls
                print(f"  Loaded prior girls ranks from {prior_date.strftime('%Y-%m-%d')}.json")

        boys = build_weekly_rankings(raw_data, 1, school_info, pi_data, cutoff_date=week_date, prev_rankings=prev_boys_ranks)
        girls = build_weekly_rankings(raw_data, 2, school_info, pi_data, cutoff_date=week_date, prev_rankings=prev_girls_ranks)

        print(f"  Boys: {len(boys)} teams | Girls: {len(girls)} teams")

        # Generate archive page (relative paths go up one level)
        archive_html = generate_week_html(boys, girls, week_date, week_num, systems, all_weeks_nav,
                                          is_latest=False, prev_boys=prev_boys_results, prev_girls=prev_girls_results)
        archive_path = os.path.join(weekly_dir, f'week-{week_num}.html')
        with open(archive_path, 'w') as f:
            f.write(archive_html)
        print(f"  Archive: {archive_path}")

        # Save JSON snapshot
        snap = {
            'week': week_date.strftime('%Y-%m-%d'),
            'week_num': week_num,
            'generated': datetime.now().isoformat(),
            'systems': systems,
            'boys': boys,
            'girls': girls,
        }
        snap_path = os.path.join(snap_dir, f"{week_date.strftime('%Y-%m-%d')}.json")
        with open(snap_path, 'w') as f:
            json.dump(snap, f)

        # Track latest for main page
        latest_html = generate_week_html(boys, girls, week_date, week_num, systems, all_weeks_nav,
                                         is_latest=True, prev_boys=prev_boys_results, prev_girls=prev_girls_results)

        # Save this week's data for next week's narrative and Top-25 calculation
        prev_boys_ranks = {t['school_id']: t['rank'] for t in boys}
        prev_girls_ranks = {t['school_id']: t['rank'] for t in girls}
        prev_boys_results = boys
        prev_girls_results = girls

    # Write latest week as main weekly-rankings.html
    if latest_html:
        main_path = os.path.join(project_root, 'public', 'weekly-rankings.html')
        with open(main_path, 'w') as f:
            f.write(latest_html)
        print(f"\nLatest: {main_path}")


if __name__ == '__main__':
    main()
