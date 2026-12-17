#!/usr/bin/env python3
"""
Generate a static HTML dashboard for Oregon high school tennis rankings.

Features:
- Modern high-density UI with Inter font
- Sortable/filterable tables with DataTables
- League column with filter support
- Tie detection (W-L-T format)
- Playoff Simulator with bracket sizes and auto-bids
- Tiebreaker logic: H2H, Common Opponents Win%, APR
"""

import os
import bisect
import json
from html import escape as html_escape
import csv
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from site_meta import social_tags
from geopy.geocoders import Nominatim
from geopy.exc import GeocoderTimedOut, GeocoderServiceError

# Flight weights for ranking calculation
FLIGHT_WEIGHTS = {
    ('Singles', '1'): 1.00,
    ('Singles', '2'): 0.75,
    ('Singles', '3'): 0.25,
    ('Singles', '4'): 0.10,
    ('Doubles', '1'): 1.00,
    ('Doubles', '2'): 0.50,
    ('Doubles', '3'): 0.25,
    ('Doubles', '4'): 0.10,
}  # Total: 3.95

# Max possible FWS per match (sum of all flight weights)
MAX_FWS = sum(FLIGHT_WEIGHTS.values())  # 3.95

# Standard RPI formula weights (OSAA style)
# APR = (WP * 0.25) + (OWP * 0.50) + (OOWP * 0.25)
WP_WEIGHT = 0.25    # Team's own win percentage
OWP_WEIGHT = 0.50   # Opponent win percentage (strength of schedule)
OOWP_WEIGHT = 0.25  # Opponent's opponent win percentage

# Power Index formula weights (50/50 split: Results vs Depth)
APR_WEIGHT = 0.50   # Dual match outcomes (winning)
FWS_WEIGHT = 0.50   # Roster depth (flight performance)

# TOSS Power Index weights (3-component split since 2026-04-26 oGS fold-in)
# PI_toss = TOSS_APR_WEIGHT * APR + TOSS_FQI_WEIGHT * FQI + TOSS_OGS_WEIGHT * oGS
TOSS_APR_WEIGHT = 0.55  # Dual match outcomes (RPI-style) — primary signal
TOSS_FQI_WEIGHT = 0.30  # Flight Quality Index (opp-APR-weighted FWS)
TOSS_OGS_WEIGHT = 0.15  # Opp-weighted game share (set/game-level dominance)
# The weights above apply from TOSS_WEIGHTS_START_YEAR. The 2026 season keeps
# the 65/25/10 weights it was published with. 55/30/15 was chosen on
# scripts/backtest_rankings.py: rank on duals before April 15, count how often
# the higher-ranked team won the duals after. Over 2022-2026 it called 84.7%
# of 3,720 later duals against 84.1% for 65/25/10, better in four of five
# seasons; moving further toward flight results gained nothing.
TOSS_WEIGHTS_START_YEAR = 2027
TOSS_WEIGHTS_BEFORE = (0.65, 0.25, 0.10)


def toss_weights_for(year):
    """(APR, FQI, oGS) weights for a season that uses the TOSS formula."""
    if int(year) >= TOSS_WEIGHTS_START_YEAR:
        return (TOSS_APR_WEIGHT, TOSS_FQI_WEIGHT, TOSS_OGS_WEIGHT)
    return TOSS_WEIGHTS_BEFORE


def power_index_formula(year):
    """How a season's Power Index is built, for page text: {'note', 'tip'}.

    Seasons before TOSS_START_YEAR use the baseline 50% APR + 50% flight win
    share; later seasons use the TOSS weights in force that year.
    """
    if int(year) < TOSS_START_YEAR:
        return {
            'note': 'Power Index = 50% APR + 50% flight win share.',
            'tip': "This site's rating. It combines schedule-adjusted record (APR, 50%) "
                   "and the share of flights won (50%). Higher is better.",
        }
    a, f, o = (round(w * 100) for w in toss_weights_for(year))
    return {
        'note': f'Power Index = {a}% APR + {f}% FQI + {o}% oGS.',
        'tip': f"This site's rating. It combines schedule-adjusted record (APR, {a}%), "
               f"flight results (FQI, {f}%) and share of games won ({o}%). Higher is better.",
    }
# First season the TOSS formula is computed for. Earlier seasons keep the
# baseline Power Index they were published with. A setting so that
# scripts/backtest_rankings.py can apply TOSS to past seasons.
TOSS_START_YEAR = 2026

# Empirical-Bayes shrinkage applied to FQI and oGS so small-sample teams
# regress toward the league-average baseline. Implemented as K phantom
# matches at neutral (match_score = 0.5, opp multiplier = 1.0), added to
# the per-match arithmetic mean. A team with N actual matches sees its
# raw FQI/oGS pulled (TOSS_PRIOR_MATCHES / (N + TOSS_PRIOR_MATCHES)) of
# the way toward the 0.5 baseline. APR is already RPI-shrunk via OWP/OOWP
# and is left alone.
TOSS_PRIOR_MATCHES = 5
TOSS_PRIOR_VALUE = 0.5

# Minimum dual matches required before a team appears in the ranked list.
# Teams below this threshold are emitted with rank/class_rank/league_rank set
# to null and rendered as "NR" by the frontend; their numeric metrics still
# compute (so the data is there if they later qualify) but they are excluded
# from H2H swaps, league/class ordering, and the playoff simulator.
MIN_RANKED_MATCHES = 3

# League-depth adjustment for OWP (two-pass APR)
# Each opponent's effective strength = opp_wp * (loo_league_depth / median_league_depth).
# LOO depth excludes both the opponent and the team being evaluated, so a team
# can't prop up its own strength-of-schedule by being in its own league.
LEAGUE_DEPTH_TOP_N = 4  # Top-N APR average used as league depth

# From 2026 the league-depth adjustment above is retired and replaced by loss
# forgiveness, scaled by how strong the opponent was. Each loss counts as
# 1 - LOSS_FORGIVE * (opponent's standing), where standing runs from 0 for the
# lowest first-pass APR in that year and gender to 1 for the highest. A loss to
# the top team counts 0.25 of a loss; a loss to the bottom team counts in full;
# everything in between is proportional. Wins and ties are never discounted,
# and nothing depends on which league a team is in. Same rule as the college
# sim's rating.LOSS_FORGIVE.
# RPI's opponents' and opponents' opponents' win percentages already account
# for schedule, so no second strength-of-schedule layer is applied.
# Adopted in December 2026 and applied back to the 2026 season; seasons
# through 2025 keep the formula they were published with.
LOSS_FORGIVE_START_YEAR = 2027
LOSS_FORGIVE = 0.75

# H2H Tiebreaker threshold - swap if PI difference is less than this
H2H_THRESHOLD = 0.02  # Teams within 2% PI difference eligible for H2H swap
H2H_LEAGUE_RANK_THRESHOLD = 2  # Teams within 2 league rank spots eligible for league-based H2H

# From 2026 the three head-to-head passes above are replaced by one rule that
# works within a classification; see apply_class_h2h(). It was adopted in
# December 2026 and applied back to the 2026 season. Seasons through 2025
# keep the order they were published with.
H2H_CLASS_RULE_START_YEAR = 2026
H2H_CLASS_PI_BAND = 0.05  # how close two teams' Power Indexes must be

# Postseason duals (the state team playoffs) are left out of the rankings
# from 2027, so the regular-season ranking stays fixed once the playoffs
# start. After the championship, add the year here to publish one final
# ranking that counts them.
POSTSEASON_FREEZE_START_YEAR = 2027
POSTSEASON_FINAL_RELEASED = set()

# --- Alternative-model A/B test (TOSS + QWS) ---
# On/after ADJUSTED_FWS_EFFECTIVE_DATE, build_rankings() computes two additional
# Power Index variants alongside the baseline for live comparison. On/after
# TOSS_PRIMARY_DATE, TOSS is promoted to the primary power_index used for
# ranking, H2H tiebreakers, league ranks, and the playoff simulator — the
# baseline RPI formula is retained as "power_index_legacy" for reference.
# QWS remains the experimental B of the A/B test throughout.
# Override with env var ADJ_MODELS_ENABLED=1|0 for testing the computation;
# override TOSS_PRIMARY=1|0 to force the primacy gate independent of date.
ADJUSTED_FWS_EFFECTIVE_DATE = date(2026, 4, 20)
TOSS_PRIMARY_DATE = date(2026, 4, 26)

# TOSS flight-quality component = FQI (Flight Quality Index).
# Per-match multiplier = opp_apr / median_apr, unclamped. Unknown opponents
# default to median (multiplier 1.0). See docs/oFWS-PRD.md for the portable
# spec and design rationale for the uncapped normalization.

# QWS: ITA-style quality-weighted APR. APR_qws = (sum(opp_PI * 100) for wins
# - 50 * losses) / total_matches, iterated until opponent PI converges.
QWS_WIN_SCALE = 100
QWS_LOSS_PENALTY = 50
QWS_MAX_ITER = 5
QWS_CONVERGE_EPS = 0.01
QWS_NORM_OFFSET = 50   # linear normalization: (x + OFFSET) / RANGE
QWS_NORM_RANGE = 150   # raw range ~[-50, +100]


def _adjusted_models_enabled(today=None):
    """True when TOSS/QWS models should be computed and emitted."""
    override = os.environ.get('ADJ_MODELS_ENABLED')
    if override in ('0', '1'):
        return override == '1'
    return (today or date.today()) >= ADJUSTED_FWS_EFFECTIVE_DATE


def _toss_is_primary(today=None):
    """True when TOSS is the primary power_index (drives ranks, H2H, playoffs).

    Requires alt models to be enabled; on/after TOSS_PRIMARY_DATE by default.
    """
    if not _adjusted_models_enabled(today):
        return False
    override = os.environ.get('TOSS_PRIMARY')
    if override in ('0', '1'):
        return override == '1'
    return (today or date.today()) >= TOSS_PRIMARY_DATE

GENDER_MAP = {1: 'Boys', 2: 'Girls'}

_SCHOOL_NAME_OVERRIDES = {'Ida B. Wells-Barnett High School': 'Wells'}

def clean_school_name(name):
    """Strip 'High School'/'School' suffixes and fix all-caps names."""
    if name in _SCHOOL_NAME_OVERRIDES:
        return _SCHOOL_NAME_OVERRIDES[name]
    if name == name.upper() and len(name) > 2:
        name = name.title()
    for suffix in [' High School', ' School']:
        if name.endswith(suffix):
            return name[:-len(suffix)]
    return name

# Oregon city coordinates for distance calculations (lat, lng)
# Used for playoff bracket regionalization
OREGON_CITY_COORDS = {
    'albany': (44.6365, -123.1059),
    'arlington': (45.7226, -120.1990),
    'ashland': (42.1946, -122.7095),
    'astoria': (46.1879, -123.8313),
    'baker city': (44.7749, -117.8344),
    'bandon': (43.1190, -124.4084),
    'beaverton': (45.4871, -122.8037),
    'bend': (44.0582, -121.3153),
    'brookings': (42.0526, -124.2839),
    'burns': (43.5863, -119.0541),
    'canby': (45.2629, -122.6926),
    'coos bay': (43.3665, -124.2179),
    'corvallis': (44.5646, -123.2620),
    'cottage grove': (43.7973, -123.0595),
    'dallas': (44.9193, -123.3170),
    'enterprise': (45.4268, -117.2787),
    'eugene': (44.0521, -123.0868),
    'florence': (43.9826, -124.0999),
    'forest grove': (45.5198, -123.1107),
    'grants pass': (42.4390, -123.3284),
    'gresham': (45.4983, -122.4310),
    'hermiston': (45.8404, -119.2895),
    'hillsboro': (45.5229, -122.9898),
    'hood river': (45.7054, -121.5215),
    'junction city': (44.2193, -123.2054),
    'klamath falls': (42.2249, -121.7817),
    'la grande': (45.3246, -118.0877),
    'lake oswego': (45.4207, -122.6706),
    'lakeview': (42.1888, -120.3458),
    'lebanon': (44.5368, -122.9070),
    'lincoln city': (44.9582, -124.0178),
    'madras': (44.6332, -121.1295),
    'mcminnville': (45.2101, -123.1987),
    'medford': (42.3265, -122.8756),
    'milwaukie': (45.4462, -122.6393),
    'newberg': (45.3007, -122.9729),
    'newport': (44.6368, -124.0535),
    'north bend': (43.4065, -124.2243),
    'nyssa': (43.8776, -116.9938),
    'ontario': (44.0266, -116.9629),
    'oregon city': (45.3573, -122.6068),
    'pendleton': (45.6721, -118.7886),
    'phoenix': (42.2751, -122.8181),
    'pleasant hill': (43.9443, -122.9562),
    'portland': (45.5152, -122.6784),
    'prineville': (44.2999, -120.8345),
    'redmond': (44.2726, -121.1739),
    'reedsport': (43.7023, -124.0968),
    'roseburg': (43.2165, -123.3417),
    'salem': (44.9429, -123.0351),
    'sandy': (45.3973, -122.2612),
    'seaside': (45.9932, -123.9226),
    'silverton': (45.0054, -122.7831),
    'springfield': (44.0462, -123.0220),
    'st helens': (45.8640, -122.8065),
    'stayton': (44.8007, -122.7937),
    'sublimity': (44.8296, -122.7934),
    'sweet home': (44.3973, -122.7359),
    'the dalles': (45.5946, -121.1787),
    'tigard': (45.4312, -122.7715),
    'tillamook': (45.4562, -123.8426),
    'toledo': (44.6215, -123.9384),
    'tualatin': (45.3840, -122.7640),
    'turner': (44.8443, -122.9526),
    'west linn': (45.3657, -122.6120),
    'wilsonville': (45.2998, -122.7735),
    'woodburn': (45.1437, -122.8554),
}


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate distance in miles between two points using Haversine formula."""
    from math import radians, sin, cos, sqrt, atan2
    R = 3959  # Earth's radius in miles

    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))

    return R * c


# Geocoding cache file path
GEOCODE_CACHE_FILE = Path(__file__).parent / 'geocode_cache.json'

# Global geocoder instance (lazy initialized)
_geocoder = None
_geocode_cache = None

def _get_geocoder():
    """Get or create the geocoder instance."""
    global _geocoder
    if _geocoder is None:
        _geocoder = Nominatim(user_agent="or-tennis-rankings", timeout=10)
    return _geocoder

def _load_geocode_cache():
    """Load geocoding cache from file."""
    global _geocode_cache
    if _geocode_cache is None:
        if GEOCODE_CACHE_FILE.exists():
            try:
                with open(GEOCODE_CACHE_FILE, 'r') as f:
                    _geocode_cache = json.load(f)
            except (json.JSONDecodeError, IOError):
                _geocode_cache = {}
        else:
            _geocode_cache = {}
    return _geocode_cache

def _save_geocode_cache():
    """Save geocoding cache to file."""
    global _geocode_cache
    if _geocode_cache:
        with open(GEOCODE_CACHE_FILE, 'w') as f:
            json.dump(_geocode_cache, f, indent=2)

def geocode_city(city, state='Oregon'):
    """Geocode a city using OpenStreetMap Nominatim API with caching."""
    if not city:
        return None

    cache = _load_geocode_cache()
    cache_key = f"{city.lower().strip()}, {state}"

    # Check cache first
    if cache_key in cache:
        cached = cache[cache_key]
        if cached is None:
            return None
        return tuple(cached)

    # Try geocoding
    try:
        geocoder = _get_geocoder()
        location = geocoder.geocode(f"{city}, {state}, USA")
        if location:
            coords = (location.latitude, location.longitude)
            cache[cache_key] = list(coords)
            _save_geocode_cache()
            time.sleep(1)  # Rate limiting for Nominatim
            return coords
        else:
            cache[cache_key] = None
            _save_geocode_cache()
            return None
    except (GeocoderTimedOut, GeocoderServiceError) as e:
        print(f"  Geocoding error for {city}: {e}")
        return None

def get_city_coords(city):
    """Get coordinates for a city, using cache then geocoding API."""
    if not city:
        return None
    city_lower = city.lower().strip()

    # Check hardcoded cache first (fast)
    if city_lower in OREGON_CITY_COORDS:
        return OREGON_CITY_COORDS[city_lower]

    # Try partial match in hardcoded cache
    for known_city, coords in OREGON_CITY_COORDS.items():
        if known_city in city_lower or city_lower in known_city:
            return coords

    # Fall back to geocoding API
    return geocode_city(city)


def load_master_school_list(filepath):
    """Load master school list with classification and league data."""
    schools = {}
    with open(filepath, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['id']:
                schools[int(row['id'])] = {
                    'name': row['name'],
                    'city': row['city'],
                    'state': row['state'],
                    'classification': row.get('Classification', ''),
                    'league': row.get('League', ''),
                }
    return schools


def is_dual_match(meet):
    """Check if a meet is a dual match (not a tournament or event)."""
    title = meet.get('title', '')
    if 'State Championship' in title:
        return False
    if 'Event' in title and '.' in title:
        return False
    if 'District' in title:
        return False
    schools = meet.get('schools', {})
    winners = schools.get('winners', [])
    losers = schools.get('losers', [])
    return len(winners) == 1 and len(losers) == 1


def dedupe_meets(meets):
    """Drop duplicate dual-match entries created when both coaches post the same match.

    Two dual meets with the same date and same pair of school IDs are treated as
    duplicates even if the meet-level scores differ slightly (coaches sometimes
    record different flights). A coach-entered meet always beats a scraped one;
    among meets from the same source, keeps the entry with the most completed
    flight match data, ties broken by lowest meet id.

    The source rank is the second of two independent guards against a dual being
    counted twice — merge_entered_data.py already removes the scraped twin before
    the file is written. Keeping the rule here as well means a missed removal
    degrades to "the scraped copy is ignored" rather than to inflated records.
    """
    if not meets:
        return meets

    def source_rank(meet):
        """1 for a coach-entered meet, 0 for a scraped one."""
        return 1 if meet.get('source') == 'entered' else 0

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
            new_score = (source_rank(meet), flight_count(meet), -(meet.get('id') or 0))
            old_score = (source_rank(kept), flight_count(kept), -(kept.get('id') or 0))
            if new_score > old_score:
                result[idx] = meet
        else:
            seen[key] = len(result)
            result.append(meet)
    return result


def get_meet_result(meet, school_id, for_h2h=False):
    """Determine if a school won, lost, or tied a meet.

    Uses flight scores first. When scores are equal, falls back to
    winnerSchoolId, which is set by the Oregon tiebreaker (sets won, then games
    won).

    **A team that loses a 4-4 tiebreaker is recorded with a TIE, not a loss.**
    The dual was level on the court; the tiebreaker decides who advances and who
    takes the win, but it does not turn the other team's afternoon into a defeat.
    This is the NHL's overtime-loss convention, and it matters here because these
    records feed playoff seeding: win percentage counts a tie as half a win
    (`wp = (wins + ties * 0.5) / total`), which is exactly what a 4-4 is worth.
    Charging a full loss would understate a team that never lost the dual.

    The consequence is that wins and losses do not balance statewide — one team
    banks a win, the other a tie. That asymmetry is deliberate.

    `for_h2h=True` asks the other question: who won the meeting. **Losing a
    tiebreaker does lose the head-to-head**, so this returns 'loss' where the
    record returns 'tie'. Seeding arguments turn on "did you beat them", and the
    answer there is no. Use it for head-to-head comparisons only; every W-L-T
    record on the site uses the default.

    Returns 'win', 'loss', or 'tie'.
    """
    schools = meet.get('schools', {})
    winners = schools.get('winners', [])
    losers = schools.get('losers', [])

    school_score = None
    opponent_score = None

    for w in winners:
        if w['id'] == school_id:
            school_score = w.get('score', 0)
        else:
            opponent_score = w.get('score', 0)
    for l in losers:
        if l['id'] == school_id:
            school_score = l.get('score', 0)
        else:
            opponent_score = l.get('score', 0)

    if school_score is None or opponent_score is None:
        return None

    if school_score > opponent_score:
        return 'win'
    elif school_score < opponent_score:
        return 'loss'

    # Scores tied — check winnerSchoolId (tiebreaker: sets, then games).
    # The tiebreak winner takes the win; the other side keeps a tie.
    winner_school_id = meet.get('winnerSchoolId')
    if winner_school_id is not None:
        if winner_school_id == school_id:
            return 'win'
        # Head to head asks who won the meeting, and they did not.
        if for_h2h:
            return 'loss'

    # Covers both the tiebreak loser and a dual left level by mutual agreement —
    # coaches are not obliged to break a tie, and the system does not force it.
    return 'tie'


def get_flight_weight(match_type, flight):
    """Get the weight for a given match type and flight."""
    return FLIGHT_WEIGHTS.get((match_type, str(flight)), 0.10)


def extract_match_results(meet, school_id):
    """Extract individual match results from a meet."""
    results = []
    schools = meet.get('schools', {})
    winners = schools.get('winners', [])
    losers = schools.get('losers', [])

    opponent_id = None
    for w in winners:
        if w['id'] != school_id:
            opponent_id = w['id']
    for l in losers:
        if l['id'] != school_id:
            opponent_id = l['id']

    if opponent_id is None:
        return results

    matches = meet.get('matches', {})
    for match_type in ['Singles', 'Doubles']:
        type_matches = matches.get(match_type, [])
        if isinstance(type_matches, list):
            for match in type_matches:
                flight = match.get('flight', '1')
                weight = get_flight_weight(match_type, flight)
                match_teams = match.get('matchTeams', [])
                is_win = False
                played = False
                for team in match_teams:
                    players = team.get('players', [])
                    for player in players:
                        if player.get('schoolId') == school_id:
                            played = True
                            is_win = team.get('isWinner', False)
                            break
                    if played:
                        break
                if played:
                    results.append((opponent_id, match_type, flight, is_win, weight))
    return results


def get_dual_match_record(meets, school_id):
    """Get the dual match win-loss-tie record for a school."""
    wins = 0
    losses = 0
    ties = 0

    for meet in meets:
        if not is_dual_match(meet):
            continue

        result = get_meet_result(meet, school_id)
        if result == 'win':
            wins += 1
        elif result == 'loss':
            losses += 1
        elif result == 'tie':
            ties += 1

    return wins, losses, ties


def get_dual_match_results(meets, school_id):
    """Return per-dual-match (opponent_id, 'W'|'L'|'T') records for QWS."""
    records = []
    for meet in meets:
        if not is_dual_match(meet):
            continue

        result = get_meet_result(meet, school_id)
        if result is None:
            continue

        opp_id = None
        for side in ('winners', 'losers'):
            for s in meet.get('schools', {}).get(side, []) or []:
                sid = s.get('id')
                if sid is not None and sid != school_id:
                    opp_id = sid
                    break
            if opp_id is not None:
                break

        outcome = {'win': 'W', 'loss': 'L', 'tie': 'T'}.get(result)
        if outcome is not None:
            records.append((opp_id, outcome))
    return records


def get_league_record(meets, school_id, school_league, school_info):
    """Get the league-only win-loss-tie record."""
    wins = 0
    losses = 0
    ties = 0

    if not school_league:
        return wins, losses, ties

    for meet in meets:
        if not is_dual_match(meet):
            continue

        schools = meet.get('schools', {})
        winners = schools.get('winners', [])
        losers = schools.get('losers', [])

        opponent_id = None
        for w in winners:
            if w['id'] != school_id:
                opponent_id = w['id']
        for l in losers:
            if l['id'] != school_id:
                opponent_id = l['id']

        # Check if opponent is in same league
        if opponent_id and opponent_id in school_info:
            opponent_league = school_info[opponent_id].get('league', '')
            if opponent_league == school_league:
                result = get_meet_result(meet, school_id)
                if result == 'win':
                    wins += 1
                elif result == 'loss':
                    losses += 1
                elif result == 'tie':
                    ties += 1

    return wins, losses, ties


def get_head_to_head(school1_meets, school1_id, school2_id):
    """Get head-to-head record between two schools. Returns (wins, losses, ties)."""
    wins = 0
    losses = 0
    ties = 0

    for meet in school1_meets:
        if not is_dual_match(meet):
            continue

        schools = meet.get('schools', {})
        all_ids = [w['id'] for w in schools.get('winners', [])] + \
                  [l['id'] for l in schools.get('losers', [])]
        if school2_id not in all_ids:
            continue

        # Head to head, not the record: a lost tiebreaker is a lost meeting.
        result = get_meet_result(meet, school1_id, for_h2h=True)
        if result == 'win':
            wins += 1
        elif result == 'loss':
            losses += 1
        elif result == 'tie':
            ties += 1

    return wins, losses, ties


def apply_class_h2h(ranked, school_info, meets_for,
                    band=H2H_CLASS_PI_BAND):
    """Head-to-head ordering within a classification (2026 on).

    A team is placed just above a team it beat when all four hold:
      1. they are in the same classification;
      2. it won the season series outright (a split changes nothing);
      3. its winning percentage is at least as good as the other team's;
      4. their Power Indexes are within `band` of each other.
    When results run in a circle (A beat B, B beat C, C beat A) none of those
    teams move for it: Power Index decides.

    ranked: [(school_id, stats)] in Power Index order, best first.
    meets_for: school_id -> that school's meets.
    Returns (new_ranked, swaps); swaps are (winner, loser, wins, losses,
    'Class', date) for each pair whose order the rule changed.
    """
    pos = {sid: i for i, (sid, _) in enumerate(ranked)}
    stats_of = dict(ranked)
    by_class = defaultdict(list)
    for sid, _ in ranked:
        c = school_info.get(sid, {}).get('classification', '')
        if c:
            by_class[c].append(sid)

    above = defaultdict(set)   # loser -> teams that must sit above it
    below = defaultdict(set)   # winner -> teams it must sit above
    detail = {}
    for ids in by_class.values():
        for i, a in enumerate(ids):
            a_meets = meets_for(a)
            for b in ids[i + 1:]:
                if abs(stats_of[a]['power_index'] - stats_of[b]['power_index']) > band:
                    continue
                d = get_head_to_head_detailed(a_meets, a, b)
                if d['wins'] == d['losses']:
                    continue
                w, l = (a, b) if d['wins'] > d['losses'] else (b, a)
                if stats_of[w].get('wp', 0) < stats_of[l].get('wp', 0):
                    continue
                above[l].add(w)
                below[w].add(l)
                won = [m for m in d['matches'] if m['result'] == ('win' if w == a else 'loss')]
                detail[(w, l)] = (max(d['wins'], d['losses']), min(d['wins'], d['losses']),
                                  won[-1]['date'] if won else None)

    # Circles: drop every pairing inside a group of teams that can each reach
    # the others through wins (a strongly connected component).
    order_seen, seen = [], set()
    def walk(n, graph, out):
        stack = [(n, iter(sorted(graph[n], key=pos.get)))]
        seen.add(n)
        while stack:
            node, it = stack[-1]
            nxt = next((m for m in it if m not in seen), None)
            if nxt is None:
                stack.pop()
                out.append(node)
            else:
                seen.add(nxt)
                stack.append((nxt, iter(sorted(graph[nxt], key=pos.get))))
    for sid, _ in ranked:
        if sid not in seen:
            walk(sid, below, order_seen)
    seen = set()
    group = {}
    for sid in reversed(order_seen):
        if sid not in seen:
            members = []
            walk(sid, above, members)
            for m in members:
                group[m] = sid
    for (w, l) in list(detail):
        if group[w] == group[l]:
            above[l].discard(w)
            below[w].discard(l)
            del detail[(w, l)]

    # Place teams in Power Index order, but seat every team that must sit
    # above a team first. With the circles gone this always finishes.
    placed, out = set(), []
    def seat(sid):
        stack = [sid]
        while stack:
            node = stack[-1]
            waiting = [w for w in sorted(above[node], key=pos.get) if w not in placed]
            if waiting:
                stack.append(waiting[0])
                continue
            stack.pop()
            if node not in placed:
                placed.add(node)
                out.append((node, stats_of[node]))
    for sid, _ in ranked:
        seat(sid)

    swaps = [(w, l, wins, losses, 'Class', date)
             for (w, l), (wins, losses, date) in detail.items() if pos[w] > pos[l]]
    return out, swaps


def get_head_to_head_detailed(school1_meets, school1_id, school2_id):
    """
    Get detailed head-to-head record between two schools.
    Returns dict with wins, losses, ties, and match details including dates and FWS.
    """
    results = {
        'wins': 0,
        'losses': 0,
        'ties': 0,
        'matches': []  # List of {date, score1, score2, result, fws1, fws2}
    }

    for meet in school1_meets:
        if not is_dual_match(meet):
            continue

        schools = meet.get('schools', {})
        winners = schools.get('winners', [])
        losers = schools.get('losers', [])

        is_vs_school2 = False
        school1_score = None
        school2_score = None

        for w in winners:
            if w['id'] == school1_id:
                school1_score = w.get('score', 0)
            elif w['id'] == school2_id:
                school2_score = w.get('score', 0)
                is_vs_school2 = True
        for l in losers:
            if l['id'] == school1_id:
                school1_score = l.get('score', 0)
            elif l['id'] == school2_id:
                school2_score = l.get('score', 0)
                is_vs_school2 = True

        if is_vs_school2 and school1_score is not None and school2_score is not None:
            # Get match date (try multiple possible field names)
            match_date = meet.get('meetDateTime', meet.get('startDate', meet.get('date', '')))
            if match_date and 'T' in match_date:
                match_date = match_date.split('T')[0]

            # Calculate FWS for each school in this match
            fws1 = 0.0
            fws2 = 0.0
            matches_data = meet.get('matches', {})
            for match_type in ['Singles', 'Doubles']:
                type_matches = matches_data.get(match_type, [])
                if isinstance(type_matches, list):
                    for match in type_matches:
                        flight = match.get('flight', '1')
                        weight = get_flight_weight(match_type, flight)
                        match_teams = match.get('matchTeams', [])
                        for team in match_teams:
                            if team.get('isWinner', False):
                                players = team.get('players', [])
                                for player in players:
                                    if player.get('schoolId') == school1_id:
                                        fws1 += weight
                                    elif player.get('schoolId') == school2_id:
                                        fws2 += weight
                                    break

            # Head to head, not the record: a lost tiebreaker is a lost meeting.
            result = get_meet_result(meet, school1_id, for_h2h=True)
            if result is None:
                result = 'tie'

            if result == 'win':
                results['wins'] += 1
            elif result == 'loss':
                results['losses'] += 1
            else:
                results['ties'] += 1

            results['matches'].append({
                'date': match_date,
                'score1': school1_score,
                'score2': school2_score,
                'result': result,
                'fws1': fws1,
                'fws2': fws2
            })

    return results


def process_school_data(data, school_id):
    """Process all meets for a school and extract match results."""
    all_results = []
    opponents = set()
    for meet in data.get('meets', []):
        if is_dual_match(meet):
            results = extract_match_results(meet, school_id)
            all_results.extend(results)
            for r in results:
                opponents.add(r[0])
            # Even if all individual flights are forfeited/defaulted (empty players),
            # still record the opponent from the meet's school structure so that
            # RPI calculations include this school's opponents.
            if not results:
                schools = meet.get('schools', {})
                for w in schools.get('winners', []):
                    if w['id'] != school_id:
                        opponents.add(w['id'])
                for l in schools.get('losers', []):
                    if l['id'] != school_id:
                        opponents.add(l['id'])
    return all_results, opponents


def calculate_wwp(results):
    """Calculate Weighted Win Percentage from match results."""
    if not results:
        return 0.0
    weighted_wins = sum(r[4] for r in results if r[3])
    weighted_total = sum(r[4] for r in results)
    if weighted_total == 0:
        return 0.0
    return weighted_wins / weighted_total


def calculate_fws_per_match(data, school_id):
    """
    Calculate Flight Weighted Score (FWS) per dual match using Proportional Weighting.

    Instead of dividing by MAX_FWS (3.95) every time, we divide by the total
    potential weight of flights actually contested in each match. This handles
    forfeits and shorthanded matches fairly.

    Example:
    - Full match (8 flights): Denominator = 3.95
    - Short match (1S, 2S, 1D, 2D only): Denominator = 3.0 (1.0+0.75+1.0+0.5)

    Returns dict with:
    - normalized_fws: 0-1 range average
    - match_count: number of dual matches
    - fws_pct: percentage of flights won (simple ratio)
    - flight_breakdown: win rate per flight position
    - total_flights_won: raw count of flights won
    - total_flights_played: raw count of flights contested
    - per_match_records: list of (opponent_id, match_fws) for TOSS reweighting
    - games_won: total games won across all flights (informational)
    - games_played: total games (informational)
    - game_share: aggregate games_won / games_played
    - game_share_match_records: list of (opponent_id, match_game_share) for oGS reweighting
    """
    dual_match_fws_scores = []
    per_match_records = []  # [(opp_id, match_fws), ...]
    game_share_records = []  # [(opp_id, match_game_share), ...]
    total_games_won = 0
    total_games_played = 0

    # Track flight-by-flight stats
    flight_stats = {
        'S1': {'wins': 0, 'played': 0},
        'S2': {'wins': 0, 'played': 0},
        'S3': {'wins': 0, 'played': 0},
        'S4': {'wins': 0, 'played': 0},
        'D1': {'wins': 0, 'played': 0},
        'D2': {'wins': 0, 'played': 0},
        'D3': {'wins': 0, 'played': 0},
        'D4': {'wins': 0, 'played': 0},
    }

    total_flights_won = 0
    total_flights_played = 0

    for meet in data.get('meets', []):
        if not is_dual_match(meet):
            continue

        # Identify the opponent for this dual (needed for TOSS per-match records)
        opp_id = None
        for side in ('winners', 'losers'):
            for s in meet.get('schools', {}).get(side, []) or []:
                sid = s.get('id')
                if sid is not None and sid != school_id:
                    opp_id = sid
                    break
            if opp_id is not None:
                break

        # Track points earned and available weight for this match
        points_earned = 0.0
        available_weight = 0.0
        match_games_won = 0
        match_games_played = 0
        matches = meet.get('matches', {})

        for match_type in ['Singles', 'Doubles']:
            type_matches = matches.get(match_type, [])
            if isinstance(type_matches, list):
                for match in type_matches:
                    flight = match.get('flight', '1')
                    weight = get_flight_weight(match_type, flight)
                    match_teams = match.get('matchTeams', [])

                    # Flight key for breakdown (S1, S2, D1, D2, etc.)
                    flight_key = f"{'S' if match_type == 'Singles' else 'D'}{flight}"

                    # Check if this flight was actually contested (has teams/result)
                    flight_contested = len(match_teams) >= 2

                    if flight_contested:
                        available_weight += weight
                        total_flights_played += 1
                        if flight_key in flight_stats:
                            flight_stats[flight_key]['played'] += 1

                        # Identify our team and opponent's team in this flight
                        my_tid = opp_tid = None
                        my_won = False
                        for team in match_teams:
                            players = team.get('players', [])
                            for player in players:
                                if player.get('schoolId') == school_id:
                                    my_tid = team.get('id')
                                    my_won = bool(team.get('isWinner', False))
                                    break
                            if my_tid is None:
                                opp_tid = team.get('id')
                        # opp_tid may be set in either order; recover if missed
                        if opp_tid is None:
                            for team in match_teams:
                                if team.get('id') != my_tid:
                                    opp_tid = team.get('id')
                                    break

                        if my_won:
                            points_earned += weight
                            total_flights_won += 1
                            if flight_key in flight_stats:
                                flight_stats[flight_key]['wins'] += 1

                        # Game-share accounting (informational + oGS input).
                        # Match tiebreakers (super-TB, set 3 with one side ≥10)
                        # count as 1 game to the winner, not their raw points,
                        # since 10-7 is a single decision, not 17 games.
                        if my_tid is not None and opp_tid is not None:
                            for s in match.get('sets') or []:
                                n = s.get('number') or 0
                                mg = s.get(str(my_tid)) if s.get(str(my_tid)) is not None else s.get(my_tid)
                                og = s.get(str(opp_tid)) if s.get(str(opp_tid)) is not None else s.get(opp_tid)
                                if not isinstance(mg, int) or not isinstance(og, int):
                                    continue
                                vals = [v for k, v in s.items() if isinstance(v, int) and k not in ('number', 'tie')]
                                is_match_tb = (n >= 3) and len(vals) >= 2 and max(vals) >= 10
                                if is_match_tb:
                                    if mg > og:
                                        match_games_won += 1
                                        match_games_played += 1
                                    else:
                                        match_games_played += 1
                                else:
                                    match_games_won += mg
                                    match_games_played += mg + og

        # Calculate proportionally-weighted FWS for this match
        if available_weight > 0:
            match_fws = points_earned / available_weight
            dual_match_fws_scores.append(match_fws)
            per_match_records.append((opp_id, match_fws))
            if match_games_played > 0:
                match_game_share = match_games_won / match_games_played
                game_share_records.append((opp_id, match_game_share))
                total_games_won += match_games_won
                total_games_played += match_games_played

    if not dual_match_fws_scores:
        return {
            'normalized_fws': 0.0,
            'match_count': 0,
            'fws_pct': 0.0,
            'flight_breakdown': flight_stats,
            'total_flights_won': 0,
            'total_flights_played': 0,
            'per_match_records': [],
            'games_won': 0,
            'games_played': 0,
            'game_share': 0.0,
            'game_share_match_records': [],
        }

    # Average of normalized match FWS scores (already in 0-1 range)
    avg_fws = sum(dual_match_fws_scores) / len(dual_match_fws_scores)

    # Simple FWS percentage (flights won / flights played)
    fws_pct = (total_flights_won / total_flights_played * 100) if total_flights_played > 0 else 0.0

    game_share = (total_games_won / total_games_played) if total_games_played > 0 else 0.0

    return {
        'normalized_fws': avg_fws,
        'match_count': len(dual_match_fws_scores),
        'fws_pct': fws_pct,
        'flight_breakdown': flight_stats,
        'total_flights_won': total_flights_won,
        'total_flights_played': total_flights_played,
        'per_match_records': per_match_records,
        'games_won': total_games_won,
        'games_played': total_games_played,
        'game_share': game_share,
        'game_share_match_records': game_share_records,
    }


def build_rankings(data_dir, master_school_list):
    """Build rankings for all schools across all years and genders."""
    school_info = load_master_school_list(master_school_list)
    school_data = defaultdict(lambda: defaultdict(dict))
    raw_data_cache = defaultdict(lambda: defaultdict(dict))

    data_path = Path(data_dir)

    for year_dir in sorted(data_path.iterdir()):
        if not year_dir.is_dir():
            continue
        year = year_dir.name
        if not year.isdigit() or int(year) < 2021 or int(year) > 2027:
            continue

        print(f"Processing year {year}...")

        # Sorted: glob() returns directory order, which differs between a local
        # checkout and the Actions runner. Ranked teams are emitted in rank order
        # regardless, but unranked (NR) teams are appended as encountered, so an
        # unsorted glob made processed_rankings.json churn between machines with
        # no change in any value.
        for json_file in sorted(year_dir.glob('school_*_gender_*.json')):
            parts = json_file.stem.split('_')
            school_id = int(parts[1])
            gender_id = int(parts[3])
            gender = GENDER_MAP.get(gender_id, 'Unknown')

            with open(json_file, 'r') as f:
                data = json.load(f)

            data['meets'] = dedupe_meets(data.get('meets', []))
            if int(year) >= POSTSEASON_FREEZE_START_YEAR and int(year) not in POSTSEASON_FINAL_RELEASED:
                data['meets'] = [m for m in data['meets'] if not m.get('postSeason')]
            raw_data_cache[year][gender][school_id] = data
            results, opponents = process_school_data(data, school_id)
            wins, losses, ties = get_dual_match_record(data.get('meets', []), school_id)

            # Get league record
            info = school_info.get(school_id, {})
            school_league = info.get('league', '')
            league_wins, league_losses, league_ties = get_league_record(
                data.get('meets', []), school_id, school_league, school_info
            )

            if results or (wins + losses + ties > 0):
                # FWS calculation returns dict with breakdown data
                fws_data = calculate_fws_per_match(data, school_id)

                # Per-dual (opp_id, W|L|T) records for QWS
                dual_results = get_dual_match_results(data.get('meets', []), school_id)

                # Calculate simple Win Percentage (WP) - ties count as 0.5 wins
                total_duals = wins + losses + ties
                wp = (wins + ties * 0.5) / total_duals if total_duals > 0 else 0.0

                school_data[year][gender][school_id] = {
                    'wp': wp,  # Simple win percentage for RPI
                    'opponents': opponents,
                    'results': results,
                    'matches_played': len(results),
                    'dual_wins': wins,
                    'dual_losses': losses,
                    'dual_ties': ties,
                    'league_wins': league_wins,
                    'league_losses': league_losses,
                    'league_ties': league_ties,
                    # FWS data
                    'fws': fws_data['normalized_fws'] * MAX_FWS,  # Scale to 0-3.95 for display
                    'normalized_fws': fws_data['normalized_fws'],  # 0-1 range for Power Index
                    'fws_pct': fws_data['fws_pct'],  # Simple percentage (flights won / played)
                    'fws_match_count': fws_data['match_count'],
                    'flight_breakdown': fws_data['flight_breakdown'],
                    'total_flights_won': fws_data['total_flights_won'],
                    'total_flights_played': fws_data['total_flights_played'],
                    # Game-share aggregates (informational + oGS input for TOSS)
                    'games_won': fws_data.get('games_won', 0),
                    'games_played': fws_data.get('games_played', 0),
                    'game_share': fws_data.get('game_share', 0.0),
                    # Alt-model inputs (TOSS + QWS)
                    'fws_match_records': fws_data.get('per_match_records', []),
                    'game_share_match_records': fws_data.get('game_share_match_records', []),
                    'dual_match_results': dual_results,
                }

    # Calculate OWP (Opponent Win Percentage) - based on simple WP
    for year in school_data:
        for gender in school_data[year]:
            for school_id in school_data[year][gender]:
                school = school_data[year][gender][school_id]
                opponents = school['opponents']

                opponent_wps = []
                for opp_id in opponents:
                    if opp_id in school_data[year][gender]:
                        opponent_wps.append(school_data[year][gender][opp_id]['wp'])
                    else:
                        # Unknown opponents (e.g., Idaho schools) rated as neutral average
                        opponent_wps.append(0.5)

                owp = sum(opponent_wps) / len(opponent_wps) if opponent_wps else 0.5
                school['owp'] = owp

    # Calculate OOWP (Opponent's Opponent Win Percentage) and final APR
    for year in school_data:
        for gender in school_data[year]:
            for school_id in school_data[year][gender]:
                school = school_data[year][gender][school_id]
                opponents = school['opponents']

                # OOWP = average of all opponents' OWP values
                opponent_owps = []
                for opp_id in opponents:
                    if opp_id in school_data[year][gender]:
                        opponent_owps.append(school_data[year][gender][opp_id]['owp'])
                    else:
                        # Unknown opponents rated as neutral average
                        opponent_owps.append(0.5)

                oowp = sum(opponent_owps) / len(opponent_owps) if opponent_owps else 0.5
                school['oowp'] = oowp

                # APR = Standard RPI formula: (WP * 0.25) + (OWP * 0.50) + (OOWP * 0.25)
                school['apr'] = (school['wp'] * WP_WEIGHT) + (school['owp'] * OWP_WEIGHT) + (oowp * OOWP_WEIGHT)

                # Power Index = 50/50 split between Results (APR) and Depth (FWS)
                school['power_index'] = (school['apr'] * APR_WEIGHT) + (school['normalized_fws'] * FWS_WEIGHT)

    # --- Pass 2: league-depth-weighted OWP ---
    # Reweight each opponent's contribution to OWP by the depth of their league.
    # Keeps raw record as the primary signal but dampens the "undefeated vs weak
    # league" effect so comparable records in stronger leagues rank higher.
    # Uses pass-1 APRs to compute league depth, with leave-one-out exclusion of
    # both the opponent and the team being evaluated (so a team can't inflate
    # its own strength-of-schedule by being in its own league).
    league_aprs = defaultdict(list)  # (year, gender, league) -> [(apr, school_id), ...]
    for year in school_data:
        for gender in school_data[year]:
            for sid, school in school_data[year][gender].items():
                league = school_info.get(sid, {}).get('league', '')
                if league:
                    league_aprs[(year, gender, league)].append((school['apr'], sid))

    # Median league depth per (year, gender) as normalizer (uses non-LOO top-N).
    median_depth = {}
    gender_depths = defaultdict(list)
    for (year, gender, _league), pairs in league_aprs.items():
        top = sorted([a for a, _ in pairs], reverse=True)[:LEAGUE_DEPTH_TOP_N]
        if top:
            gender_depths[(year, gender)].append(sum(top) / len(top))
    for key, depths in gender_depths.items():
        depths.sort()
        median_depth[key] = depths[len(depths) // 2] if depths else 0.5

    def loo_depth(year, gender, league, exclude_ids):
        pairs = league_aprs.get((year, gender, league), [])
        filtered = sorted([a for a, s in pairs if s not in exclude_ids], reverse=True)
        top = filtered[:LEAGUE_DEPTH_TOP_N]
        return sum(top) / len(top) if top else median_depth.get((year, gender), 0.5)

    # Recompute OWP with league-depth-weighted opponent strengths
    for year in school_data:
        if int(year) >= LOSS_FORGIVE_START_YEAR:
            continue  # handled by loss forgiveness below
        for gender in school_data[year]:
            med = median_depth.get((year, gender), 0.5) or 0.5
            for school_id, school in school_data[year][gender].items():
                eff_strengths = []
                for opp_id in school['opponents']:
                    if opp_id in school_data[year][gender]:
                        opp = school_data[year][gender][opp_id]
                        opp_league = school_info.get(opp_id, {}).get('league', '')
                        if opp_league:
                            d = loo_depth(year, gender, opp_league, {opp_id, school_id})
                            eff_strengths.append(opp['wp'] * (d / med))
                        else:
                            eff_strengths.append(opp['wp'])
                    else:
                        eff_strengths.append(0.5)
                school['owp'] = sum(eff_strengths) / len(eff_strengths) if eff_strengths else 0.5

    # Pass 2 from LOSS_FORGIVE_START_YEAR: loss forgiveness. Opponent standing
    # is read from the first-pass APR so the rule is not circular. The adjusted win
    # percentage replaces 'wp_rpi' everywhere inside RPI (a team's own term and
    # its opponents'), while 'wp' stays the plain record for display and
    # tiebreakers.
    for year in school_data:
        if int(year) < LOSS_FORGIVE_START_YEAR:
            continue
        for gender in school_data[year]:
            teams = school_data[year][gender]
            # Standing 0..1 from first-pass APR (tied APRs share the average).
            aprs = sorted(t['apr'] for t in teams.values())
            n = len(aprs)
            def standing(a):
                if n < 2:
                    return 0.0
                below = bisect.bisect_left(aprs, a)
                equal = bisect.bisect_right(aprs, a) - below
                return (below + (equal - 1) / 2) / (n - 1)
            stand = {sid: standing(t['apr']) for sid, t in teams.items()}
            for sid, t in teams.items():
                wins = losses = ties = 0.0
                forgiven = 0.0
                for opp_id, outcome in t.get('dual_match_results', []):
                    if outcome == 'W':
                        wins += 1
                    elif outcome == 'T':
                        ties += 1
                    elif outcome == 'L':
                        # Unknown (e.g. out-of-state) opponents count in full.
                        cut = LOSS_FORGIVE * stand.get(opp_id, 0.0)
                        losses += 1 - cut
                        forgiven += cut
                den = wins + ties + losses
                t['wp_rpi'] = (wins + 0.5 * ties) / den if den else 0.0
                t['losses_forgiven'] = round(forgiven, 2)
            for sid, t in teams.items():
                owps = [teams[o]['wp_rpi'] if o in teams else 0.5 for o in t['opponents']]
                t['owp'] = sum(owps) / len(owps) if owps else 0.5

    # Recompute OOWP, APR, PI from pass-2 OWPs
    for year in school_data:
        for gender in school_data[year]:
            for school_id, school in school_data[year][gender].items():
                opponent_owps = []
                for opp_id in school['opponents']:
                    if opp_id in school_data[year][gender]:
                        opponent_owps.append(school_data[year][gender][opp_id]['owp'])
                    else:
                        opponent_owps.append(0.5)
                school['oowp'] = sum(opponent_owps) / len(opponent_owps) if opponent_owps else 0.5
                school['apr'] = (school.get('wp_rpi', school['wp']) * WP_WEIGHT) + (school['owp'] * OWP_WEIGHT) + (school['oowp'] * OOWP_WEIGHT)
                school['power_index'] = (school['apr'] * APR_WEIGHT) + (school['normalized_fws'] * FWS_WEIGHT)

    # --- Alt-model A/B test: TOSS + QWS ---
    # Only compute on/after ADJUSTED_FWS_EFFECTIVE_DATE (or when overridden by
    # ADJ_MODELS_ENABLED env var). Baseline 'power_index' is never modified so
    # the primary display, playoff simulator, and H2H logic keep using the
    # unchanged signal.
    toss_primary = _toss_is_primary()
    if _adjusted_models_enabled():
        # Alt models are forward-only: 2026 season and beyond. Historical
        # seasons (2021-2025) keep only the baseline power_index.
        for year in school_data:
            if int(year) < TOSS_START_YEAR:
                continue
            for gender in school_data[year]:
                teams = school_data[year][gender]
                if not teams:
                    continue

                # --- Pass 3: TOSS (opponent-APR-weighted FWS + opp-weighted game share) ---
                # PI_toss = TOSS_APR_WEIGHT * APR + TOSS_FQI_WEIGHT * FQI + TOSS_OGS_WEIGHT * oGS
                # FQI is the opponent-APR-weighted Flight Quality Index.
                # oGS is the opponent-APR-weighted Game Share — captures whether
                # a team's wins/losses were tight or lopsided in actual games.
                apr_values = sorted(s['apr'] for s in teams.values())
                median_apr = apr_values[len(apr_values) // 2] if apr_values else 0.5
                if median_apr <= 0:
                    median_apr = 0.5

                for sid, school in teams.items():
                    records = school.get('fws_match_records') or []
                    gs_records = school.get('game_share_match_records') or []

                    if not records:
                        school['fqi'] = school['normalized_fws']
                        school['adjusted_fws'] = school['normalized_fws']  # Backcompat alias
                        school['schedule_multiplier'] = 1.0
                        school['ogs'] = school.get('game_share', 0.0)
                        school['power_index_toss'] = school['power_index']
                        continue

                    # FQI = arithmetic mean of (flight_score * multiplier),
                    # per docs/oFWS-PRD.md §4.4, with K phantom matches at the
                    # neutral baseline appended to the denominator (and K *
                    # TOSS_PRIOR_VALUE to the numerator). The arithmetic mean
                    # preserves opponent-strength scaling — a team that plays
                    # below-median opponents gets discounted in aggregate, a
                    # team that plays above-median opponents gets amplified —
                    # while the prior matches pull small-sample teams toward
                    # the league baseline so a 5-match dominant run can't out-
                    # rank a 13-match strong-opposition season on raw average.
                    total = 0.0
                    for opp_id, match_fws in records:
                        m = (teams[opp_id]['apr'] / median_apr) if opp_id in teams else 1.0
                        total += match_fws * m
                    fqi = (
                        (total + TOSS_PRIOR_MATCHES * TOSS_PRIOR_VALUE)
                        / (len(records) + TOSS_PRIOR_MATCHES)
                    )
                    raw_fws = school['normalized_fws']
                    school['fqi'] = fqi
                    school['adjusted_fws'] = fqi  # Backcompat alias
                    school['schedule_multiplier'] = (fqi / raw_fws) if raw_fws > 0 else 1.0

                    # oGS = same arithmetic mean approach with the same
                    # phantom-match shrinkage, applied to per-match game share.
                    # Falls back to raw game_share when set data is
                    # unavailable. Naturally penalizes teams whose flight wins
                    # were tight against weak opponents (low game share × low
                    # multiplier) and rewards competitive losses against strong
                    # opponents.
                    if gs_records:
                        ogs_total = 0.0
                        for opp_id, match_gs in gs_records:
                            m = (teams[opp_id]['apr'] / median_apr) if opp_id in teams else 1.0
                            ogs_total += match_gs * m
                        ogs = (
                            (ogs_total + TOSS_PRIOR_MATCHES * TOSS_PRIOR_VALUE)
                            / (len(gs_records) + TOSS_PRIOR_MATCHES)
                        )
                    else:
                        ogs = school.get('game_share', 0.0)
                    school['ogs'] = ogs

                    w_apr, w_fqi, w_ogs = toss_weights_for(year)
                    school['power_index_toss'] = (
                        (school['apr'] * w_apr) +
                        (fqi * w_fqi) +
                        (ogs * w_ogs)
                    )

                # --- Pass 4: QWS (iterative quality-weighted APR) ---
                # Seed opponent PI with WP (iter 0), then iterate using the
                # previous iteration's power_index_qws until convergence.
                pi_prev = {sid: s['wp'] for sid, s in teams.items()}
                iterations = 0
                for it in range(1, QWS_MAX_ITER + 1):
                    iterations = it
                    pi_next = {}
                    apr_qws_next = {}
                    for sid, school in teams.items():
                        dr = school.get('dual_match_results') or []
                        total_matches = len(dr)
                        if total_matches == 0:
                            apr_qws_next[sid] = 0.5
                            pi_next[sid] = school['power_index']
                            continue

                        quality_points = 0.0
                        loss_penalty = 0.0
                        for opp_id, outcome in dr:
                            opp_pi = pi_prev.get(opp_id, 0.5) if opp_id in teams else 0.5
                            if outcome == 'W':
                                quality_points += opp_pi * QWS_WIN_SCALE
                            elif outcome == 'L':
                                loss_penalty += QWS_LOSS_PENALTY
                            else:  # Tie counts as 0.5W + 0.5L
                                quality_points += 0.5 * opp_pi * QWS_WIN_SCALE
                                loss_penalty += 0.5 * QWS_LOSS_PENALTY

                        raw = (quality_points - loss_penalty) / total_matches
                        apr_qws = max(0.0, min(1.0, (raw + QWS_NORM_OFFSET) / QWS_NORM_RANGE))
                        apr_qws_next[sid] = apr_qws
                        pi_next[sid] = (apr_qws * APR_WEIGHT) + (school['normalized_fws'] * FWS_WEIGHT)

                    max_delta = max(abs(pi_next[sid] - pi_prev.get(sid, 0.0)) for sid in pi_next) if pi_next else 0.0
                    pi_prev = pi_next
                    if max_delta < QWS_CONVERGE_EPS:
                        break

                for sid, school in teams.items():
                    school['apr_qws'] = apr_qws_next.get(sid, 0.5)
                    school['power_index_qws'] = pi_prev.get(sid, school['power_index'])
                    school['qws_iterations'] = iterations

                # Promote TOSS to primary for 2026+: everything downstream
                # (sort, league ranks, H2H, playoff sim, class_rank) reads
                # school['power_index'], so overwriting it swaps the whole
                # system onto TOSS in one place. The original RPI value is
                # preserved as power_index_legacy for the reference column.
                if toss_primary:
                    for sid, school in teams.items():
                        school['power_index_legacy'] = school['power_index']
                        school['power_index'] = school.get('power_index_toss', school['power_index'])

    # Build output
    alt_models = _adjusted_models_enabled()
    output = []
    for year in sorted(school_data.keys()):
        for gender in sorted(school_data[year].keys()):
            # Partition: teams with < MIN_RANKED_MATCHES dual matches are
            # excluded from ranking and emitted as NR. Everything below
            # operates on the qualified subset only.
            def _dual_match_count(stats):
                return (stats.get('dual_wins', 0)
                        + stats.get('dual_losses', 0)
                        + stats.get('dual_ties', 0))

            qualified_items = [
                (sid, s) for sid, s in school_data[year][gender].items()
                if _dual_match_count(s) >= MIN_RANKED_MATCHES
            ]
            unranked_items = [
                (sid, s) for sid, s in school_data[year][gender].items()
                if _dual_match_count(s) < MIN_RANKED_MATCHES
            ]

            # Initial sort by Power Index (TOSS when primary, otherwise RPI)
            ranked = sorted(
                qualified_items,
                key=lambda x: x[1]['power_index'],
                reverse=True
            )

            # Independent ranks for alt models (pure PI sort, no H2H tiebreak)
            rank_toss_map = {}
            rank_qws_map = {}
            rank_legacy_map = {}
            if alt_models:
                toss_sorted = sorted(
                    qualified_items,
                    key=lambda x: x[1].get('power_index_toss', x[1]['power_index']),
                    reverse=True,
                )
                for i, (sid, _) in enumerate(toss_sorted, 1):
                    rank_toss_map[sid] = i
                qws_sorted = sorted(
                    qualified_items,
                    key=lambda x: x[1].get('power_index_qws', x[1]['power_index']),
                    reverse=True,
                )
                for i, (sid, _) in enumerate(qws_sorted, 1):
                    rank_qws_map[sid] = i
                # Legacy ranks use the RPI power_index (stored as
                # power_index_legacy once TOSS is promoted). Falls back to the
                # primary power_index in the pre-primary window.
                legacy_sorted = sorted(
                    qualified_items,
                    key=lambda x: x[1].get('power_index_legacy', x[1]['power_index']),
                    reverse=True,
                )
                for i, (sid, _) in enumerate(legacy_sorted, 1):
                    rank_legacy_map[sid] = i

            # Calculate league rankings for H2H league position condition
            league_rankings = {}  # {league: [(school_id, league_rank), ...]}
            league_groups = defaultdict(list)
            for i, (school_id, stats) in enumerate(ranked):
                info = school_info.get(school_id, {})
                league = info.get('league', '')
                if league:
                    league_groups[league].append((school_id, i + 1, stats))  # (id, state_rank, stats)

            # Assign league ranks based on state rank order within each league
            school_league_rank = {}  # {school_id: league_rank}
            for league, teams in league_groups.items():
                # Teams already sorted by state rank (from ranked list order)
                for league_rank, (school_id, state_rank, stats) in enumerate(teams, 1):
                    school_league_rank[school_id] = league_rank

            # H2H Tiebreaker Pass with two conditions:
            # A: Statewide PI Gap (within 2%)
            # B: League Context (same league, within 2 league rank spots)
            h2h_swaps = []  # [(winner_id, loser_id, wins, losses, reason)]
            swapped_pairs = set()  # Track swapped pairs to detect circles

            def would_create_circle(new_winner, new_loser, existing_swaps):
                """Check if adding this swap would create a circular dependency."""
                # Build graph of who beat whom via swaps
                beat_graph = defaultdict(set)
                for swap in existing_swaps:
                    winner, loser = swap[0], swap[1]
                    beat_graph[winner].add(loser)

                # Add the proposed swap
                beat_graph[new_winner].add(new_loser)

                # Check if there's a path from new_loser back to new_winner (would be circular)
                visited = set()
                stack = [new_loser]
                while stack:
                    current = stack.pop()
                    if current == new_winner:
                        return True  # Circle detected
                    if current in visited:
                        continue
                    visited.add(current)
                    stack.extend(beat_graph.get(current, []))
                return False

            if int(year) >= H2H_CLASS_RULE_START_YEAR:
                # 2026 on: one rule, within a classification. See apply_class_h2h().
                ranked, h2h_swaps = apply_class_h2h(
                    ranked, school_info,
                    lambda sid: raw_data_cache[year][gender].get(sid, {}).get('meets', []),
                )
            else:
                # PHASE 1: In-League H2H enforcement
                # For same-league teams, if Team A beat Team B H2H, Team A should rank above Team B
                # Only applies when teams are close in league standings (within threshold)
                # This prevents a last-place team with a fluke win from vaulting up
                for league, teams in league_groups.items():
                    if len(teams) < 2:
                        continue

                    # Build league rank lookup for this league
                    league_rank_lookup = {}
                    for league_rank, (school_id, state_rank, stats) in enumerate(teams, 1):
                        league_rank_lookup[school_id] = league_rank

                    # Get all H2H results within this league
                    league_h2h = {}  # {(winner_id, loser_id): (wins, losses)}
                    for school_id, state_rank, stats in teams:
                        if school_id not in raw_data_cache[year][gender]:
                            continue
                        school_meets = raw_data_cache[year][gender][school_id].get('meets', [])

                        for other_id, other_rank, other_stats in teams:
                            if school_id == other_id:
                                continue
                            if other_id not in raw_data_cache[year][gender]:
                                continue

                            h2h_detail = get_head_to_head_detailed(school_meets, school_id, other_id)
                            if h2h_detail['wins'] > 0 or h2h_detail['losses'] > 0:
                                league_h2h[(school_id, other_id)] = (h2h_detail['wins'], h2h_detail['losses'])

                    # Find pairs where lower-ranked team beat higher-ranked team H2H
                    # Only apply if teams are within threshold league rank spots
                    for (winner_id, loser_id), (wins, losses) in league_h2h.items():
                        if wins <= losses:  # Not a clear winner
                            continue

                        # Check league rank proximity - don't let a 9th place team vault over 1st
                        winner_league_rank = league_rank_lookup.get(winner_id, 0)
                        loser_league_rank = league_rank_lookup.get(loser_id, 0)
                        if abs(winner_league_rank - loser_league_rank) > H2H_LEAGUE_RANK_THRESHOLD:
                            continue  # Too far apart in league standings

                        # Find positions of both teams in overall ranking
                        winner_pos = None
                        loser_pos = None
                        for i, (sid, _) in enumerate(ranked):
                            if sid == winner_id:
                                winner_pos = i
                            if sid == loser_id:
                                loser_pos = i

                        # If winner is ranked lower than loser, bubble them up
                        if winner_pos is not None and loser_pos is not None and winner_pos > loser_pos:
                            if not would_create_circle(winner_id, loser_id, h2h_swaps):
                                # Bubble winner up to just above loser
                                current_pos = winner_pos
                                while current_pos > loser_pos:
                                    ranked[current_pos], ranked[current_pos - 1] = ranked[current_pos - 1], ranked[current_pos]
                                    current_pos -= 1

                                if (winner_id, loser_id) not in swapped_pairs:
                                    h2h_swaps.append((winner_id, loser_id, wins, losses, 'League', None))
                                    swapped_pairs.add((winner_id, loser_id))

                # PHASE 2: Standard adjacent-pair swap for statewide PI threshold
                i = 0
                while i < len(ranked) - 1:
                    school1_id, stats1 = ranked[i]
                    school2_id, stats2 = ranked[i + 1]

                    info1 = school_info.get(school1_id, {})
                    info2 = school_info.get(school2_id, {})
                    league1 = info1.get('league', '')
                    league2 = info2.get('league', '')

                    pi_diff = abs(stats1['power_index'] - stats2['power_index'])

                    # Condition A: Statewide PI Gap (within 2%)
                    condition_a = pi_diff < H2H_THRESHOLD

                    # Condition B: League Context (same league, within 2 league rank spots)
                    condition_b = False
                    if league1 and league1 == league2:
                        lr1 = school_league_rank.get(school1_id, 0)
                        lr2 = school_league_rank.get(school2_id, 0)
                        if abs(lr1 - lr2) <= H2H_LEAGUE_RANK_THRESHOLD:
                            condition_b = True

                    if condition_a or condition_b:
                        # Check H2H - does lower-ranked team (school2) beat higher-ranked (school1)?
                        if school1_id in raw_data_cache[year][gender] and school2_id in raw_data_cache[year][gender]:
                            school2_meets = raw_data_cache[year][gender][school2_id].get('meets', [])
                            h2h_detail = get_head_to_head_detailed(school2_meets, school2_id, school1_id)
                            h2h_wins = h2h_detail['wins']
                            h2h_losses = h2h_detail['losses']

                            # Determine if swap should occur
                            should_swap = False
                            swap_date = None

                            if h2h_wins > h2h_losses:
                                # Clear winner - swap
                                should_swap = True
                                # Get the most recent win date
                                win_matches = [m for m in h2h_detail['matches'] if m['result'] == 'win']
                                if win_matches:
                                    swap_date = win_matches[-1]['date']
                            elif h2h_wins == h2h_losses and h2h_wins > 0:
                                # Split series (1-1, 2-2, etc.) - use FWS as tiebreaker
                                total_fws_school2 = sum(m['fws1'] for m in h2h_detail['matches'])
                                total_fws_school1 = sum(m['fws2'] for m in h2h_detail['matches'])
                                if total_fws_school2 > total_fws_school1:
                                    should_swap = True
                                    swap_date = h2h_detail['matches'][-1]['date'] if h2h_detail['matches'] else None
                                # If FWS also tied or school1 has higher FWS, no swap (default to PI)

                            if should_swap:
                                # Determine reason
                                if condition_a and condition_b:
                                    reason = 'Both'
                                elif condition_a:
                                    reason = 'Statewide'
                                else:
                                    reason = 'League'

                                # Check for circular swap before applying
                                if not would_create_circle(school2_id, school1_id, h2h_swaps):
                                    # Swap: school2 beat school1 H2H
                                    ranked[i], ranked[i + 1] = ranked[i + 1], ranked[i]
                                    h2h_swaps.append((school2_id, school1_id, h2h_wins, h2h_losses, reason, swap_date))
                                    swapped_pairs.add((school2_id, school1_id))
                    i += 1

                # PHASE 3: Classification-level H2H enforcement
                # Similar to Phase 1 (league) but for classification groupings.
                # This catches H2H boosts for same-classification teams that aren't
                # adjacent in overall state rankings (because teams from other
                # classifications are interspersed between them).
                class_groups_h2h = defaultdict(list)
                for i, (school_id, stats) in enumerate(ranked):
                    info = school_info.get(school_id, {})
                    classification = info.get('classification', '')
                    if classification:
                        class_groups_h2h[classification].append((school_id, i, stats))

                for classification, teams in class_groups_h2h.items():
                    if len(teams) < 2:
                        continue

                    # Build class rank lookup for this classification
                    class_rank_lookup = {}
                    for cr, (school_id, state_pos, stats) in enumerate(teams, 1):
                        class_rank_lookup[school_id] = cr

                    # Check H2H for teams within class rank or PI proximity
                    for school_id, state_pos, stats in teams:
                        if school_id not in raw_data_cache[year][gender]:
                            continue
                        school_meets = raw_data_cache[year][gender][school_id].get('meets', [])

                        for other_id, other_pos, other_stats in teams:
                            if school_id == other_id:
                                continue
                            if other_id not in raw_data_cache[year][gender]:
                                continue

                            # Skip if already swapped by Phase 1 or 2
                            if (school_id, other_id) in swapped_pairs:
                                continue

                            winner_cr = class_rank_lookup.get(school_id, 0)
                            loser_cr = class_rank_lookup.get(other_id, 0)

                            # Only consider if this school is ranked lower (worse)
                            # than the other school in classification
                            if winner_cr <= loser_cr:
                                continue

                            # Check proximity: class rank threshold OR PI threshold
                            pi_diff = abs(stats['power_index'] - other_stats['power_index'])
                            within_class_threshold = abs(winner_cr - loser_cr) <= H2H_LEAGUE_RANK_THRESHOLD
                            within_pi_threshold = pi_diff < H2H_THRESHOLD

                            if not (within_class_threshold or within_pi_threshold):
                                continue

                            h2h_detail = get_head_to_head_detailed(school_meets, school_id, other_id)
                            h2h_wins = h2h_detail['wins']
                            h2h_losses = h2h_detail['losses']

                            should_swap = False
                            swap_date = None

                            if h2h_wins > h2h_losses:
                                should_swap = True
                                win_matches = [m for m in h2h_detail['matches'] if m['result'] == 'win']
                                if win_matches:
                                    swap_date = win_matches[-1]['date']
                            elif h2h_wins == h2h_losses and h2h_wins > 0:
                                # Split series - use FWS tiebreaker
                                total_fws_school = sum(m['fws1'] for m in h2h_detail['matches'])
                                total_fws_other = sum(m['fws2'] for m in h2h_detail['matches'])
                                if total_fws_school > total_fws_other:
                                    should_swap = True
                                    swap_date = h2h_detail['matches'][-1]['date'] if h2h_detail['matches'] else None

                            if not should_swap:
                                continue

                            # Find current positions in overall ranking
                            winner_pos = None
                            loser_pos = None
                            for idx, (sid, _) in enumerate(ranked):
                                if sid == school_id:
                                    winner_pos = idx
                                if sid == other_id:
                                    loser_pos = idx

                            if winner_pos is not None and loser_pos is not None and winner_pos > loser_pos:
                                if not would_create_circle(school_id, other_id, h2h_swaps):
                                    # Bubble winner up to just above loser
                                    current_pos = winner_pos
                                    while current_pos > loser_pos:
                                        ranked[current_pos], ranked[current_pos - 1] = ranked[current_pos - 1], ranked[current_pos]
                                        current_pos -= 1

                                    h2h_swaps.append((school_id, other_id, h2h_wins, h2h_losses, 'Statewide', swap_date))
                                    swapped_pairs.add((school_id, other_id))

            if h2h_swaps:
                print(f"  H2H swaps in {year} {gender}: {len(h2h_swaps)}")

            # Resync league rank with the post-H2H state rank order so league
            # standings match the overall rankings. Pre-swap league_rank was
            # used as a *condition* for swap eligibility above and is now stale.
            school_league_rank = {}
            post_swap_league_groups = defaultdict(list)
            for school_id, stats in ranked:
                league = school_info.get(school_id, {}).get('league', '')
                if league:
                    post_swap_league_groups[league].append(school_id)
            for league, ids in post_swap_league_groups.items():
                for league_rank, sid in enumerate(ids, 1):
                    school_league_rank[sid] = league_rank

            # Build H2H lookup for nearby teams (for UI display)
            h2h_nearby = {}
            for i, (school_id, stats) in enumerate(ranked):
                nearby_h2h = []
                info = school_info.get(school_id, {})
                my_league = info.get('league', '')

                # Check teams within ±3 state ranks OR same league within ±5 league ranks
                for j in range(len(ranked)):
                    if i == j:
                        continue
                    other_id, other_stats = ranked[j]
                    other_info = school_info.get(other_id, {})
                    other_league = other_info.get('league', '')

                    # Include if within ±3 state ranks
                    state_rank_close = abs(i - j) <= 3

                    # Include if same league and within ±5 league ranks
                    league_close = False
                    if my_league and my_league == other_league:
                        my_lr = school_league_rank.get(school_id, 0)
                        other_lr = school_league_rank.get(other_id, 0)
                        if abs(my_lr - other_lr) <= 5:
                            league_close = True

                    if state_rank_close or league_close:
                        if school_id in raw_data_cache[year][gender]:
                            school_meets = raw_data_cache[year][gender][school_id].get('meets', [])
                            h2h_detail = get_head_to_head_detailed(school_meets, school_id, other_id)
                            wins = h2h_detail['wins']
                            losses = h2h_detail['losses']
                            ties = h2h_detail['ties']

                            if wins + losses + ties > 0:
                                # Get match dates
                                match_dates = [m['date'] for m in h2h_detail['matches'] if m['date']]

                                # Determine if this matchup triggered H2H
                                swap_reason = None
                                swap_date = None
                                for swap in h2h_swaps:
                                    if (swap[0] == school_id and swap[1] == other_id) or \
                                       (swap[0] == other_id and swap[1] == school_id):
                                        swap_reason = swap[4]
                                        swap_date = swap[5] if len(swap) > 5 else None
                                        break

                                # Check if same league for league-specific tooltip
                                is_league_match = my_league and my_league == other_league

                                nearby_h2h.append({
                                    'opponent_id': other_id,
                                    'opponent_name': other_info.get('name', f'School {other_id}'),
                                    'opponent_rank': j + 1,
                                    'opponent_league_rank': school_league_rank.get(other_id, 0),
                                    'wins': wins,
                                    'losses': losses,
                                    'ties': ties,
                                    'match_dates': match_dates,
                                    'swap_reason': swap_reason,  # 'Statewide', 'League', 'Both', or None
                                    'swap_date': swap_date,
                                    'is_league_match': is_league_match
                                })

                h2h_nearby[school_id] = nearby_h2h

            # Generate output with final ranks
            for rank, (school_id, stats) in enumerate(ranked, 1):
                info = school_info.get(school_id, {})

                # Check if this team was boosted by H2H and get the reason
                h2h_boosted = False
                h2h_boost_reason = None
                for swap in h2h_swaps:
                    if swap[0] == school_id:
                        h2h_boosted = True
                        h2h_boost_reason = swap[4]  # 'Statewide', 'League', or 'Both'
                        break

                # Calculate flight breakdown percentages
                flight_breakdown = stats.get('flight_breakdown', {})
                flight_pcts = {}
                for flight, data in flight_breakdown.items():
                    if data['played'] > 0:
                        flight_pcts[flight] = round(data['wins'] / data['played'] * 100, 1)
                    else:
                        flight_pcts[flight] = None

                entry = {
                    'year': int(year),
                    'gender': gender,
                    'rank': rank,  # State rank (all schools)
                    'class_rank': 0,  # Will be calculated below
                    'school_id': school_id,
                    'school_name': clean_school_name(info.get('name', f'School {school_id}')),
                    'city': info.get('city', ''),
                    'coords': get_city_coords(info.get('city', '')),
                    'classification': info.get('classification', ''),
                    'league': info.get('league', ''),
                    'league_rank': school_league_rank.get(school_id, 0),  # Rank within league
                    'wp': round(stats['wp'], 4),      # Win Percentage (simple)
                    # From LOSS_FORGIVE_START_YEAR: win % used inside RPI, each loss
                    # discounted by the opponent's standing (see LOSS_FORGIVE).
                    **({'wp_rpi': round(stats['wp_rpi'], 4), 'losses_forgiven': stats.get('losses_forgiven', 0)} if 'wp_rpi' in stats else {}),
                    'owp': round(stats['owp'], 4),    # Opponent Win Percentage
                    'oowp': round(stats['oowp'], 4),  # Opponent's Opponent Win Percentage
                    'apr': round(stats['apr'], 4),    # RPI: (WP*0.25)+(OWP*0.50)+(OOWP*0.25)
                    'fws': round(stats['fws'], 4),    # Proportional FWS (0-3.95 scale)
                    'normalized_fws': round(stats['normalized_fws'], 4),  # FWS normalized (0-1)
                    'fws_pct': round(stats.get('fws_pct', 0), 1),  # Simple percentage (flights won / played)
                    'fws_plus': 100,  # Will be calculated below (league-adjusted, 100 = average)
                    'power_index': round(stats['power_index'], 4),  # (APR*0.50)+(Normalized_FWS*0.50)
                    'matches_played': stats['matches_played'],
                    'opponents_count': len(stats['opponents']),
                    'record': f"{stats['dual_wins']}-{stats['dual_losses']}-{stats['dual_ties']}",
                    'wins': stats['dual_wins'],
                    'losses': stats['dual_losses'],
                    'ties': stats['dual_ties'],
                    'league_record': f"{stats['league_wins']}-{stats['league_losses']}-{stats['league_ties']}",
                    'league_wins': stats['league_wins'],
                    'league_losses': stats['league_losses'],
                    'league_ties': stats['league_ties'],
                    'h2h_boosted': h2h_boosted,       # True if rank improved via H2H tiebreaker
                    'h2h_boost_reason': h2h_boost_reason,  # 'Statewide', 'League', 'Both', or None
                    'h2h_nearby': h2h_nearby.get(school_id, []),  # H2H records vs nearby teams
                    'flight_breakdown': flight_pcts,  # Win % per flight position
                    'total_flights_won': stats.get('total_flights_won', 0),
                    'total_flights_played': stats.get('total_flights_played', 0),
                    'games_won': stats.get('games_won', 0),
                    'games_played': stats.get('games_played', 0),
                    'game_share': round(stats.get('game_share', 0.0), 4),
                }
                if alt_models and int(year) >= TOSS_START_YEAR and 'power_index_toss' in stats:
                    fqi_val = round(stats.get('fqi', stats.get('adjusted_fws', stats['normalized_fws'])), 4)
                    entry.update({
                        'power_index_toss': round(stats['power_index_toss'], 4),
                        'fqi': fqi_val,
                        'adjusted_fws': fqi_val,  # Backcompat alias
                        'schedule_multiplier': round(stats.get('schedule_multiplier', 1.0), 4),
                        'ogs': round(stats.get('ogs', stats.get('game_share', 0.0)), 4),
                        'rank_toss': rank_toss_map.get(school_id, rank),
                        'power_index_qws': round(stats.get('power_index_qws', stats['power_index']), 4),
                        'apr_qws': round(stats.get('apr_qws', stats['apr']), 4),
                        'qws_iterations': stats.get('qws_iterations', 0),
                        'rank_qws': rank_qws_map.get(school_id, rank),
                        # Legacy (pre-2026-04-26 primary) RPI formula retained for reference.
                        'power_index_legacy': round(stats.get('power_index_legacy', stats['power_index']), 4),
                        'rank_legacy': rank_legacy_map.get(school_id, rank),
                    })
                output.append(entry)

            # Emit NR (Not Ranked) teams — fewer than MIN_RANKED_MATCHES dual
            # matches. Numeric metrics are still computed so the data is present
            # if the team later qualifies, but rank-style fields are null.
            for school_id, stats in unranked_items:
                info = school_info.get(school_id, {})
                flight_breakdown = stats.get('flight_breakdown', {})
                flight_pcts = {}
                for flight, data in flight_breakdown.items():
                    if data['played'] > 0:
                        flight_pcts[flight] = round(data['wins'] / data['played'] * 100, 1)
                    else:
                        flight_pcts[flight] = None

                entry = {
                    'year': int(year),
                    'gender': gender,
                    'rank': None,
                    'class_rank': None,
                    'school_id': school_id,
                    'school_name': clean_school_name(info.get('name', f'School {school_id}')),
                    'city': info.get('city', ''),
                    'coords': get_city_coords(info.get('city', '')),
                    'classification': info.get('classification', ''),
                    'league': info.get('league', ''),
                    'league_rank': None,
                    'wp': round(stats['wp'], 4),
                    'owp': round(stats['owp'], 4),
                    'oowp': round(stats['oowp'], 4),
                    'apr': round(stats['apr'], 4),
                    'fws': round(stats['fws'], 4),
                    'normalized_fws': round(stats['normalized_fws'], 4),
                    'fws_pct': round(stats.get('fws_pct', 0), 1),
                    'fws_plus': None,
                    'power_index': round(stats['power_index'], 4),
                    'matches_played': stats['matches_played'],
                    'opponents_count': len(stats['opponents']),
                    'record': f"{stats['dual_wins']}-{stats['dual_losses']}-{stats['dual_ties']}",
                    'wins': stats['dual_wins'],
                    'losses': stats['dual_losses'],
                    'ties': stats['dual_ties'],
                    'league_record': f"{stats['league_wins']}-{stats['league_losses']}-{stats['league_ties']}",
                    'league_wins': stats['league_wins'],
                    'league_losses': stats['league_losses'],
                    'league_ties': stats['league_ties'],
                    'h2h_boosted': False,
                    'h2h_boost_reason': None,
                    'h2h_nearby': [],
                    'flight_breakdown': flight_pcts,
                    'total_flights_won': stats.get('total_flights_won', 0),
                    'total_flights_played': stats.get('total_flights_played', 0),
                    'games_won': stats.get('games_won', 0),
                    'games_played': stats.get('games_played', 0),
                    'game_share': round(stats.get('game_share', 0.0), 4),
                }
                if alt_models and int(year) >= TOSS_START_YEAR and 'power_index_toss' in stats:
                    fqi_val = round(stats.get('fqi', stats.get('adjusted_fws', stats['normalized_fws'])), 4)
                    entry.update({
                        'power_index_toss': round(stats['power_index_toss'], 4),
                        'fqi': fqi_val,
                        'adjusted_fws': fqi_val,
                        'schedule_multiplier': round(stats.get('schedule_multiplier', 1.0), 4),
                        'ogs': round(stats.get('ogs', stats.get('game_share', 0.0)), 4),
                        'rank_toss': None,
                        'power_index_qws': round(stats.get('power_index_qws', stats['power_index']), 4),
                        'apr_qws': round(stats.get('apr_qws', stats['apr']), 4),
                        'qws_iterations': stats.get('qws_iterations', 0),
                        'rank_qws': None,
                        'power_index_legacy': round(stats.get('power_index_legacy', stats['power_index']), 4),
                        'rank_legacy': None,
                    })
                output.append(entry)

    # Classification-relative FQI index (100 = classification average).
    # On 2026+ entries uses the opponent-weighted `fqi`; falls back to raw
    # flight-win percentage for seasons that predate FQI.
    class_groups = defaultdict(list)
    for entry in output:
        key = (entry['year'], entry['gender'], entry['classification'])
        class_groups[key].append(entry)

    for key, entries in class_groups.items():
        # NR teams (rank=None) are excluded from class_rank ordering and the
        # class-average FQI/FWS+ calculation. Their fqi_plus/class_rank stay
        # null so the frontend can render them as "NR".
        ranked_entries = [e for e in entries if e.get('rank') is not None]
        ranked_entries.sort(key=lambda x: x['rank'])

        fqi_vals = [e['fqi'] for e in ranked_entries if 'fqi' in e and e['fqi'] > 0]
        if fqi_vals:
            class_avg = sum(fqi_vals) / len(fqi_vals)
            for class_rank, entry in enumerate(ranked_entries, 1):
                entry['class_rank'] = class_rank
                val = entry.get('fqi', 0)
                plus = round(val / class_avg * 100, 0) if class_avg > 0 and val > 0 else 100
                entry['fqi_plus'] = plus
                entry['fws_plus'] = plus  # Backcompat alias
        else:
            fws_pcts = [e['fws_pct'] for e in ranked_entries if e['fws_pct'] > 0]
            class_avg_fws_pct = sum(fws_pcts) / len(fws_pcts) if fws_pcts else 50.0
            for class_rank, entry in enumerate(ranked_entries, 1):
                entry['class_rank'] = class_rank
                if class_avg_fws_pct > 0 and entry['fws_pct'] > 0:
                    plus = round(entry['fws_pct'] / class_avg_fws_pct * 100, 0)
                else:
                    plus = 100
                entry['fqi_plus'] = plus
                entry['fws_plus'] = plus  # Backcompat alias

        # Alt-model class ranks (only present on 2026+ entries). NR teams
        # (rank_toss/qws/legacy = None) get null class_rank_* and are not
        # included in the ordering.
        if ranked_entries and 'rank_toss' in ranked_entries[0]:
            for cr, e in enumerate(sorted(ranked_entries, key=lambda x: x['rank_toss']), 1):
                e['class_rank_toss'] = cr
            for cr, e in enumerate(sorted(ranked_entries, key=lambda x: x['rank_qws']), 1):
                e['class_rank_qws'] = cr
            for cr, e in enumerate(sorted(ranked_entries, key=lambda x: x['rank_legacy']), 1):
                e['class_rank_legacy'] = cr
            for e in entries:
                if e.get('rank') is None and 'rank_toss' in e:
                    e['class_rank_toss'] = None
                    e['class_rank_qws'] = None
                    e['class_rank_legacy'] = None

    return output, school_data, raw_data_cache, school_info


def calculate_league_power_scores(rankings):
    """Calculate Conference Power Score and Depth Score for each league."""
    from collections import defaultdict

    # Group by year, gender, league
    league_data = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))

    for r in rankings:
        if r['league']:
            league_data[r['year']][r['gender']][r['league']].append(r)

    league_scores = []
    for year in league_data:
        for gender in league_data[year]:
            for league, teams in league_data[year][gender].items():
                if not teams:
                    continue

                # Sort by APR descending
                sorted_teams = sorted(teams, key=lambda x: x['apr'], reverse=True)

                # Avg APR of all teams
                avg_apr = sum(t['apr'] for t in sorted_teams) / len(sorted_teams)

                # Top 4 depth score
                top_4 = sorted_teams[:4]
                depth_score = sum(t['apr'] for t in top_4) / len(top_4) if top_4 else 0

                # Get classification from first team
                classification = sorted_teams[0]['classification'] if sorted_teams else ''

                league_scores.append({
                    'year': year,
                    'gender': gender,
                    'league': league,
                    'classification': classification,
                    'avg_apr': round(avg_apr, 4),
                    'depth_score': round(depth_score, 4),
                    'num_schools': len(sorted_teams),
                    'top_team': sorted_teams[0]['school_name'] if sorted_teams else '',
                })

    return league_scores


def load_state_tournament_results(filepath):
    """Load state tournament results from CSV."""
    results = []
    if not filepath.exists():
        return results
    with open(filepath, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            results.append({
                'year': int(row['year']),
                'classification': row['classification'],
                'gender': row['gender'],
                'place': int(row['place']),
                'team': row['team'],
                'entries': int(row['entries']),
                'total_points': float(row['total_points']),
            })
    return results


def generate_html(rankings, school_data, raw_data_cache, school_info, state_results):
    """Generate the HTML dashboard with modern UI and playoff simulator."""

    years = sorted(set(r['year'] for r in rankings), reverse=True)
    genders = sorted(set(r['gender'] for r in rankings))
    classifications = sorted(set(r['classification'] for r in rankings if r['classification']))
    leagues = sorted(set(r['league'] for r in rankings if r['league']))
    alt_models_live = any('power_index_toss' in r for r in rankings)
    toss_primary_live = _toss_is_primary()

    # Calculate league power scores
    league_scores = calculate_league_power_scores(rankings)

    rankings_json = json.dumps(rankings)
    league_scores_json = json.dumps(league_scores)
    state_results_json = json.dumps(state_results)

    def _ap_date(d):
        # AP style: abbreviate Jan., Feb., Aug.-Dec. with a day; spell out March-July.
        short = {1: 'Jan.', 2: 'Feb.', 8: 'Aug.', 9: 'Sept.', 10: 'Oct.', 11: 'Nov.', 12: 'Dec.'}
        return f"{short.get(d.month, d.strftime('%B'))} {d.day}, {d.year}"

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Oregon High School Tennis Rankings &amp; Match Log</title>
{social_tags('Oregon High School Tennis Rankings & Match Log', 'A power rating index for OSAA varsity boys & girls high school tennis in Oregon.', '/')}
<link rel="icon" type="image/x-icon" href="/favicon.ico">
<link rel="stylesheet" href="/css/site.css">
<style>
  /* Rankings page only (written by generate_site.py). Tokens, type,
     tables, tabs, controls and notices are in css/site.css. jQuery
     DataTables 1.13 core runs without its own stylesheet; the few pieces
     it draws (sort arrows, page size, paging, row count) are styled here. */
  [hidden] {{ display: none !important; }}
  .tab-content {{ display: none; }}
  .tab-content.active {{ display: block; }}
  .tabs {{ margin-bottom: var(--s-2); }}

  /* Filters: one compact bar, label beside each control */
  .controls {{ align-items: center; gap: var(--s-2) var(--s-4); margin: var(--s-3) 0; }}
  .controls > label, .ctl-group {{ flex-direction: row; align-items: center; gap: var(--s-2); color: var(--muted); }}
  .controls select, .controls input {{ height: 2rem; min-height: 0; padding-block: 0; font-size: var(--step--1); }}
  .controls select {{ min-width: 4.5rem; }}
  #searchBox {{ width: 9rem; }}
  #minMatchesFilter {{ width: 4.5rem; }}
  .ctl-group {{ display: flex; }}
  .ctl-label {{ font-size: var(--step--1); font-weight: 600; color: var(--muted); }}
  .sort-toggle {{ display: flex; gap: var(--s-1); }}
  .sort-toggle .btn {{ min-height: 2rem; padding-block: 0; font-size: var(--step--1); }}
  .sort-toggle .btn.active {{ background: var(--green); border-color: var(--green); color: #fff; }}
  @media (max-width: 39.99rem) {{
    .controls > label {{ flex: 1 1 9rem; flex-direction: column; align-items: stretch; gap: var(--s-1); }}
    .controls > .ctl-group {{ flex: 1 1 100%; }}
    .controls select, #searchBox, #minMatchesFilter {{ width: 100%; }}
  }}

  /* Table cells */
  #rankingsTable tbody tr {{ cursor: pointer; }}
  #rankingsTable tbody tr.odd td {{ background: var(--paper); }}
  #rankingsTable tbody tr:hover td {{ background: var(--green-wash); }}
  #rankingsTable tbody tr.shown td {{ background: var(--green-wash); }}
  .table abbr {{ text-decoration: none; cursor: help; }}
  .table th .tip {{ border-bottom: 0; }}
  /* Two-word headings wrap, so spelled-out labels don't widen the table. */
  #rankingsTable thead th {{ white-space: normal; line-height: var(--lh-tight); vertical-align: bottom; }}
  #rankingsTable thead th.osaa-group, #rankingsTable thead th.osaa-col {{ white-space: nowrap; }}
  #rankingsTable {{ font-size: 0.875rem; }}
  #rankingsTable th, #rankingsTable td {{ padding: 6px var(--s-2); vertical-align: middle; }}
  .school-name {{ font-weight: 600; white-space: nowrap; }}
  .rank-1, .rank-2, .rank-3 {{ font-weight: 700; }}
  .rank-1 {{ color: var(--gold); }}
  .rank-2 {{ color: var(--silver); }}
  .rank-3 {{ color: var(--bronze); }}
  .rank-nr {{ color: var(--muted); font-weight: 600; }}
  .osaa-rank {{ cursor: help; border-radius: 4px; }}
  /* The OSAA's numbers are reference only: set apart at the end and muted. */
  #rankingsTable .osaa-col {{ color: var(--muted); }}
  #rankingsTable th.osaa-group, #rankingsTable th.osaa-col:first-child, #rankingsTable td.osaa-col:nth-child(12) {{ border-left: 1px solid var(--line); }}
  #rankingsTable th.osaa-group {{ color: var(--muted); font-weight: 600; text-align: center; border-bottom: 0; padding-bottom: 0; cursor: default; }}
  #rankingsTable th.osaa-col {{ font-weight: 600; padding-top: 2px; }}
  .power-index {{ font-weight: 600; color: var(--blue); }}
  .apr-high {{ color: var(--green); font-weight: 600; }}
  .apr-mid {{ color: var(--ink-2); }}
  .apr-low {{ color: #b02a37; }}
  .league-name {{ color: var(--muted); white-space: nowrap; }}
  #rankingsTable td.t-num, #rankingsTable td.h2h {{ white-space: nowrap; }}

  /* Head-to-head: a record tag with the matchups on hover */
  .h2h-tooltip {{ position: relative; display: inline-block; }}
  .h2h-tooltip .h2h-content {{
    display: none; position: absolute; z-index: 10; top: calc(100% + 4px); left: 0;
    background: var(--ink); color: #fff; padding: var(--s-2) var(--s-3); border-radius: 6px;
    white-space: nowrap; font-size: var(--step--1); line-height: var(--lh-snug); text-align: left;
    box-shadow: 0 2px 8px rgba(0,0,0,.08);
  }}
  .h2h-tooltip:hover .h2h-content, .h2h-tooltip:focus-within .h2h-content {{ display: block; }}
  .h2h-boost {{ margin-left: var(--s-1); cursor: help; }}

  /* Row expansion: win percentage at each flight */
  tr.flight-detail-row > td {{ background: var(--paper); padding: var(--s-3) var(--s-4); }}
  #rankingsTable tbody tr.flight-detail-row {{ cursor: default; }}
  .flight-breakdown {{ display: flex; flex-wrap: wrap; align-items: center; gap: var(--s-2); }}
  .flight-title {{ font-weight: 600; color: var(--ink-2); margin-right: var(--s-2); }}
  .flight-stat {{
    display: inline-flex; flex-direction: column; align-items: center; min-width: 3.25rem;
    padding: var(--s-1) var(--s-2); background: var(--card); border: 1px solid var(--line); border-radius: 6px;
  }}
  .flight-stat-label {{ font-size: var(--step--1); color: var(--muted); }}
  .flight-stat-value {{ font-weight: 700; font-variant-numeric: tabular-nums; }}
  .flight-stat-value.high {{ color: var(--green-dark); }}
  .flight-stat-value.mid {{ color: var(--ink-2); }}
  .flight-stat-value.low {{ color: #b02a37; }}
  .flight-divider {{ width: 1px; align-self: stretch; background: var(--line); margin: 0 var(--s-1); }}

  /* DataTables pieces */
  .dt-top, .dt-bottom {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--s-3); margin: var(--s-3) 0; font-size: var(--step--1); color: var(--ink-2); }}
  .dataTables_length select {{ margin: 0 var(--s-1); height: 2rem; min-height: 0; padding-block: 0; font-size: var(--step--1); width: auto; }}
  .dt-top {{ margin: var(--s-2) 0; }}
  .dataTables_processing {{ display: none !important; }}
  .table th.sorting, .table th.sorting_asc, .table th.sorting_desc {{ cursor: pointer; }}
  .table th.sorting_asc::after {{ content: " \\2191"; color: var(--green); }}
  .table th.sorting_desc::after {{ content: " \\2193"; color: var(--green); }}
  .dataTables_paginate {{ display: flex; flex-wrap: wrap; gap: var(--s-1); }}
  .dataTables_paginate span {{ display: contents; }}
  .dataTables_paginate .paginate_button {{
    display: inline-flex; align-items: center; justify-content: center; min-width: 2.25rem; min-height: 36px;
    padding: 0 var(--s-2); border: 1px solid var(--line); border-radius: 6px; background: var(--card);
    color: var(--ink); text-decoration: none; cursor: pointer; transition: background-color .15s;
  }}
  .dataTables_paginate .paginate_button:hover {{ background: var(--line-soft); }}
  .dataTables_paginate .paginate_button.current {{ background: var(--green); border-color: var(--green); color: #fff; }}
  .dataTables_paginate .paginate_button.disabled {{ color: var(--muted); cursor: default; background: var(--card); }}
  .dataTables_paginate .ellipsis {{ padding: 0 var(--s-1); align-self: center; }}

  .notice p:last-child {{ margin-bottom: 0; }}
  .notice .cluster {{ gap: var(--s-4); }}
</style>
</head>
<body>
<header class="masthead">
  <div class="wrap">
    <a class="brand" href="/">Oregon Tennis Power Index</a>
    <nav aria-label="Main">
      <a href="/" aria-current="page">Rankings</a>
      <a href="weekly-rankings.html">Weekly rankings</a>
      <a href="methodology.html">Methodology</a>
    </nav>
  </div>
</header>

<main class="wrap page-data">
    <h1 class="sr-only">Oregon high school tennis rankings</h1>

    <!-- Shown only with ?view=analysis or the league analysis link. -->
    <div class="tabs" id="pageTabs" hidden>
        <button type="button" data-tab="rankings" aria-pressed="true" class="active">Rankings</button>
        <button type="button" data-tab="analysis" aria-pressed="false" id="analysisNavItem" hidden>League analysis</button>
    </div>

    <!-- Rankings Tab -->
    <section id="rankings-tab" class="tab-content active" aria-label="Rankings">
        <div class="controls">
            <label>Year
                <select id="yearFilter">
                    {chr(10).join(f'<option value="{y}">{y}</option>' for y in years)}
                </select>
            </label>
            <label>Gender
                <select id="genderFilter">
                    {chr(10).join(f'<option value="{g}">{g}</option>' for g in genders)}
                </select>
            </label>
            <label>Class
                <select id="classFilter">
                    <option value="">All</option>
                    {chr(10).join(f'<option value="{c}">{c}</option>' for c in classifications)}
                </select>
            </label>
            <label>League
                <select id="leagueFilter">
                    <option value="">All</option>
                    {chr(10).join(f'<option value="{l}">{l}</option>' for l in leagues)}
                </select>
            </label>
            <label>Search
                <input type="text" id="searchBox" placeholder="School name">
            </label>
            <label>Minimum matches
                <input type="number" id="minMatchesFilter" value="3" min="0" max="20">
            </label>
            <div class="ctl-group" role="group" aria-labelledby="sortByLabel">
                <span class="ctl-label" id="sortByLabel">Sort by</span>
                <div class="sort-toggle">
                    <button type="button" class="btn sm active" id="sortRank" aria-pressed="true">Rank</button>
                    <button type="button" class="btn sm" id="sortPowerIndex" aria-pressed="false">Power Index</button>
                    <button type="button" class="btn sm" id="sortAPR" aria-pressed="false">APR</button>
                </div>
            </div>
            {("<label id='modelFilterGroup'>Model"
              "<select id='modelFilter'>"
              + ("<option value='toss' selected>TOSS (primary)</option>"
                 "<option value='qws'>QWS (experimental)</option>"
                 "<option value='legacy'>Legacy (RPI)</option>"
                 if toss_primary_live else
                 "<option value='current' selected>Current</option>"
                 "<option value='toss'>TOSS</option>"
                 "<option value='qws'>QWS</option>")
              + "</select>"
              "</label>") if alt_models_live else ""}
        </div>

        <table id="rankingsTable" class="table">
            <thead>
                <tr>
                    <th rowspan="2"><span class="tip" tabindex="0" data-tip="Where a team stands among all teams on this site. Teams are ordered by Power Index, then adjusted for head-to-head results.">Power rank</span></th>
                    <th rowspan="2">School</th>
                    <th rowspan="2"><span class="tip" tabindex="0" data-tip="Where a team stands in its classification on this site.">Class rank</span></th>
                    <th rowspan="2"><span class="tip" id="piTip" tabindex="0" data-tip="{html_escape(power_index_formula(years[0])['tip'])}">Power Index</span></th>
                    <th rowspan="2"><span class="tip" tabindex="0" data-tip="Adjusted Power Rating. It combines a team's winning percentage (25%), its opponents' (50%) and their opponents' (25%).">APR</span></th>
                    <th rowspan="2"><span class="tip" tabindex="0" data-tip="Flight Quality Index. It measures results at each flight, weighted by how strong the opponent is.">FQI</span></th>
                    <th rowspan="2"><span class="tip" tabindex="0" data-tip="The team's league or special district.">League</span></th>
                    <th rowspan="2"><span class="tip end" tabindex="0" data-tip="Wins, losses and ties in dual matches.">Record</span></th>
                    <th rowspan="2"><span class="tip end" tabindex="0" data-tip="Record against teams ranked nearby. 🪢 means the team moved up for beating one of them.">Head-to-head</span></th>
                    <th rowspan="2"><span class="tip end" tabindex="0" data-tip="Wins, losses and ties in league dual matches.">League record</span></th>
                    <th rowspan="2"><span class="tip end" tabindex="0" data-tip="Our best guess at how strong the team is right now. Early in the season it leans on last season's rating, which counts like three duals and fades as the team plays more. It doesn't change Power rank or seeding.">Projected rank</span></th>
                    <th colspan="3" class="osaa-group"><span class="tip end" tabindex="0" data-tip="How the OSAA's method rates each team. These numbers don't change this site's ranks.">OSAA rank</span></th>
                </tr>
                <tr>
                    <th class="osaa-col"><span class="tip end" tabindex="0" data-tip="The average of a team's RPI rank and Colley rank in its classification. Lower is better.">Average</span></th>
                    <th class="osaa-col"><span class="tip end" tabindex="0" data-tip="Rating Percentage Index. It combines a team's winning percentage (35%) and its opponents' (65%). Higher is better.">RPI</span></th>
                    <th class="osaa-col"><span class="tip end" tabindex="0" data-tip="A rating from wins and losses, adjusted for how strong the opponents are. Higher is better.">Colley</span></th>
                </tr>
            </thead>
            <tbody></tbody>
        </table>
        <p class="note"><span id="piNote">{html_escape(power_index_formula(years[0])['note'])}</span> <a href="methodology.html">How it works</a></p>
    </section>

    <!-- Playoff Simulator Tab -->
    <div id="playoffs-tab" class="tab-content">
        <div class="playoff-container">
            <div class="playoff-toolbar">
                <div class="form-group">
                    <label>Year</label>
                    <select id="playoffYear" class="form-select form-select-sm">
                        {chr(10).join(f'<option value="{y}">{y}</option>' for y in years)}
                    </select>
                </div>
                <div class="form-group">
                    <label>Gender</label>
                    <select id="playoffGender" class="form-select form-select-sm">
                        {chr(10).join(f'<option value="{g}">{g}</option>' for g in genders)}
                    </select>
                </div>
                <div class="form-group">
                    <label>Classification</label>
                    <select id="playoffClass" class="form-select form-select-sm">
                        {chr(10).join(f'<option value="{c}">{c}</option>' for c in classifications)}
                    </select>
                </div>
                <div class="form-group">
                    <label>Bracket Size</label>
                    <select id="bracketSize" class="form-select form-select-sm">
                        <option value="8">8 Teams</option>
                        <option value="12" selected>12 Teams</option>
                        <option value="16">16 Teams</option>
                    </select>
                </div>
                <div class="form-group">
                    <label>Min Matches</label>
                    <input type="number" id="playoffMinMatches" class="form-control form-control-sm" value="3" min="0" max="20" style="width:70px;">
                </div>
                <div class="form-group">
                    <label>&nbsp;</label>
                    <button id="loadTeamsBtn" class="btn btn-outline-secondary btn-sm">Load Teams</button>
                </div>
            </div>

            <div class="playoff-toolbar" style="margin-top:10px; padding-top:10px; border-top:1px solid #dee2e6;">
                <div class="form-group">
                    <label>Bracket Mode</label>
                    <select id="bracketMode" class="form-select form-select-sm">
                        <option value="pure">Pure Seeding (1v16, 2v15...)</option>
                        <option value="regional">OSAA Regional (Travel Optimized)</option>
                        <option value="osaa">OSAA Bracketing (3-Move Same-League Avoidance)</option>
                    </select>
                </div>
                <div id="regionalInfo" class="form-group" style="display:none;">
                    <small class="text-muted">
                        <strong>Regional Mode:</strong> Seeds 1-4 protected. Seeds 5-12 optimized for proximity (no same-district matchups).
                    </small>
                </div>
                <div id="osaaInfo" class="form-group" style="display:none;">
                    <small class="text-muted">
                        <strong>OSAA Bracketing:</strong> Follows official OSAA rules. Attempts up to 3 visitor swaps (downward preferred) to avoid same-league first-round matchups. Never removes home games.
                    </small>
                </div>
            </div>

            <div id="autobidSelection" style="display:none;">
                <div class="section-title">Step 1: Select Auto-Bid Teams (League Champions)</div>
                <p class="text-muted small mb-2">Check the boxes for confirmed league champions. Remaining spots will be filled by Power Index.</p>
                <div id="leagueTeamsList" class="bg-white rounded shadow-sm mb-3"></div>
                <button id="generateFieldBtn" class="btn btn-success">Generate Playoff Field</button>
            </div>

            <div id="playoffResults"></div>
        </div>
    </div>

    <!-- APR vs State Comparison Tab -->
    <div id="comparison-tab" class="tab-content">
        <div class="comparison-container">
            <div class="comparison-toolbar">
                <div class="form-group" style="display:inline-block; margin-right:16px;">
                    <label style="display:block; font-size:12px; font-weight:600; color:#6c757d; margin-bottom:4px;">Year</label>
                    <select id="compYear" class="form-select form-select-sm">
                        {chr(10).join(f'<option value="{y}">{y}</option>' for y in years)}
                    </select>
                </div>
                <div class="form-group" style="display:inline-block; margin-right:16px;">
                    <label style="display:block; font-size:12px; font-weight:600; color:#6c757d; margin-bottom:4px;">Gender</label>
                    <select id="compGender" class="form-select form-select-sm">
                        {chr(10).join(f'<option value="{g}">{g}</option>' for g in genders)}
                    </select>
                </div>
                <div class="form-group" style="display:inline-block; margin-right:16px;">
                    <label style="display:block; font-size:12px; font-weight:600; color:#6c757d; margin-bottom:4px;">Classification</label>
                    <select id="compClass" class="form-select form-select-sm">
                        {chr(10).join(f'<option value="{c}">{c}</option>' for c in classifications)}
                    </select>
                </div>
                <div class="form-group" style="display:inline-block; margin-right:16px;">
                    <label style="display:block; font-size:12px; font-weight:600; color:#6c757d; margin-bottom:4px;">Bracket Size</label>
                    <select id="compBracket" class="form-select form-select-sm">
                        <option value="8">8 Teams</option>
                        <option value="12" selected>12 Teams</option>
                        <option value="16">16 Teams</option>
                    </select>
                </div>
                <div class="form-group" style="display:inline-block;">
                    <label style="display:block;">&nbsp;</label>
                    <button id="runComparison" class="btn btn-success btn-sm">Compare</button>
                </div>
            </div>
            <div id="comparisonResults"></div>
        </div>
    </div>

    <!-- League Analysis Tab (Hidden) -->
    <section id="analysis-tab" class="tab-content" aria-label="League analysis">
        <div class="controls">
            <label>Year
                <select id="analysisYear">
                    {chr(10).join(f'<option value="{y}">{y}</option>' for y in years)}
                </select>
            </label>
            <label>Gender
                <select id="analysisGender">
                    {chr(10).join(f'<option value="{g}">{g}</option>' for g in genders)}
                </select>
            </label>
            <button type="button" id="refreshAnalysis" class="btn">Refresh</button>
        </div>
        <div class="scroll">
            <table id="analysisTable" class="table">
                <thead>
                    <tr>
                        <th class="num">Rank</th>
                        <th>League</th>
                        <th>Class</th>
                        <th class="num">Average APR</th>
                        <th class="num">Top 4 APR</th>
                        <th class="num">Schools</th>
                        <th>Top team</th>
                    </tr>
                </thead>
                <tbody></tbody>
            </table>
        </div>
    </section>

    <!-- Oregon Scorebook is deliberately NOT linked here yet — it goes into the nav
         when it launches, not before. -->
    <p class="note"><a href="?view=analysis" id="adminLink">League analysis</a></p>
</main>

<footer class="site-foot">
  <div class="wrap cluster">
    <span class="push"></span>
    <a href="changelog.html">Changelog</a>
  </div>
</footer>

    <script src="/js/tip.js" defer></script>
    <script src="https://code.jquery.com/jquery-3.7.1.min.js"></script>
    <script src="https://cdn.datatables.net/1.13.7/js/jquery.dataTables.min.js"></script>

    <script>
        const rankings = {rankings_json};
        const leagueScores = {league_scores_json};
        const stateResults = {state_results_json};
        let table;

        // The league analysis tab (and the tab row) show only on request.
        function showAnalysisNav() {{
            document.getElementById('pageTabs').hidden = false;
            document.getElementById('analysisNavItem').hidden = false;
        }}
        function markTab(tab) {{
            document.querySelectorAll('[data-tab]').forEach(t => {{
                t.classList.remove('active');
                t.setAttribute('aria-pressed', 'false');
            }});
            tab.classList.add('active');
            tab.setAttribute('aria-pressed', 'true');
        }}

        // Check for analysis view URL param
        const urlParams = new URLSearchParams(window.location.search);
        if (urlParams.get('view') === 'analysis') {{
            showAnalysisNav();
        }}

        // Tab switching
        document.querySelectorAll('[data-tab]').forEach(tab => {{
            tab.addEventListener('click', (e) => {{
                e.preventDefault();
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
                markTab(tab);
                document.getElementById(tab.dataset.tab + '-tab').classList.add('active');
                if (tab.dataset.tab === 'analysis') refreshAnalysisTable();
            }});
        }});

        // Admin link
        document.getElementById('adminLink').addEventListener('click', (e) => {{
            e.preventDefault();
            showAnalysisNav();
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            markTab(document.querySelector('[data-tab="analysis"]'));
            document.getElementById('analysis-tab').classList.add('active');
            refreshAnalysisTable();
        }});

        let currentSortColumn = 0; // State Rank by default

        $(document).ready(function() {{
            // Model selector. When TOSS is primary (post 2026-04-26), the
            // baseline 'rank'/'power_index'/'class_rank' fields already carry
            // the TOSS values for 2026+; Legacy references the pre-shift RPI
            // formula via '*_legacy' fields. Pre-primary the selector lets
            // users compare Current (baseline) against the alt models.
            const TOSS_IS_PRIMARY = {'true' if toss_primary_live else 'false'};
            let currentModel = TOSS_IS_PRIMARY ? 'toss' : 'current';
            const MODEL_RANK_FIELD = {{
                current: 'rank', toss: 'rank_toss', qws: 'rank_qws', legacy: 'rank_legacy'
            }};
            const MODEL_PI_FIELD = {{
                current: 'power_index', toss: 'power_index_toss', qws: 'power_index_qws', legacy: 'power_index_legacy'
            }};
            const MODEL_CLASS_RANK_FIELD = {{
                current: 'class_rank', toss: 'class_rank_toss', qws: 'class_rank_qws', legacy: 'class_rank_legacy'
            }};
            const MODEL_LABEL = {{
                current: 'Current', toss: 'TOSS', qws: 'QWS', legacy: 'Legacy'
            }};
            // Tag the PI cell when a non-primary model is selected so it's
            // obvious you're looking at a comparison view.
            function isPrimaryModel(m) {{
                return TOSS_IS_PRIMARY ? (m === 'toss') : (m === 'current');
            }}
            function modelVal(row, fieldMap, fallback) {{
                // The primary model's rank is the published one, which includes
                // head-to-head. The rank_<model> fields are plain Power Index
                // sorts, for comparing models.
                if (isPrimaryModel(currentModel) && (fieldMap === MODEL_RANK_FIELD || fieldMap === MODEL_CLASS_RANK_FIELD)) return row[fallback];
                const f = fieldMap[currentModel];
                const v = row[f];
                return (v !== undefined && v !== null) ? v : row[fallback];
            }}

            table = $('#rankingsTable').DataTable({{
                data: rankings,
                autoWidth: false,  // let the columns size to their content
                columns: [
                    {{
                        data: 'rank',
                        render: (d, t, row) => {{
                            const r = modelVal(row, MODEL_RANK_FIELD, 'rank');
                            // NR teams (insufficient match count) sort to the
                            // bottom and render as "NR".
                            if (t === 'sort' || t === 'type') return r == null ? 99999 : r;
                            if (t !== 'display') return r;
                            if (r == null) return `<span class="rank-nr" title="Not ranked: fewer than {MIN_RANKED_MATCHES} dual matches">NR</span>`;
                            let cls = '';
                            if (r === 1) cls = 'rank-1';
                            else if (r === 2) cls = 'rank-2';
                            else if (r === 3) cls = 'rank-3';
                            return `<span class="${{cls}}">${{r}}</span>`;
                        }}
                    }},
                    {{
                        // The class label sits beside the school name, not in its own column.
                        data: 'school_name',
                        render: (d, t, row) => {{
                            if (t !== 'display') return d;
                            const c = row.classification;
                            const tag = c ? ` <span class="tag class-${{c.slice(0, 2).toLowerCase()}}">${{c}}</span>` : '';
                            return `<span class="school-name">${{d}}</span>${{tag}}`;
                        }}
                    }},
                    {{
                        data: 'class_rank',
                        render: (d, t, row) => {{
                            const r = modelVal(row, MODEL_CLASS_RANK_FIELD, 'class_rank');
                            if (t === 'sort' || t === 'type') return r == null ? 99999 : r;
                            if (t !== 'display') return r;
                            if (r == null) return `<span class="rank-nr">NR</span>`;
                            let rankCls = '';
                            if (r === 1) rankCls = 'rank-1';
                            else if (r === 2) rankCls = 'rank-2';
                            else if (r === 3) rankCls = 'rank-3';
                            return `<span class="${{rankCls}}">${{r}}</span>`;
                        }}
                    }},
                    {{
                        data: 'power_index',
                        render: (d, t, row) => {{
                            const v = modelVal(row, MODEL_PI_FIELD, 'power_index');
                            if (t !== 'display') return v;
                            const tag = isPrimaryModel(currentModel) ? '' : ` <span class="tag">${{MODEL_LABEL[currentModel]}}</span>`;
                            return `<span class="power-index">${{v.toFixed(4)}}</span>${{tag}}`;
                        }}
                    }},
                    {{
                        data: 'apr',
                        render: (d, t) => {{
                            if (t !== 'display') return d;
                            let cls = 'apr-mid';
                            if (d >= 0.55) cls = 'apr-high';
                            else if (d < 0.40) cls = 'apr-low';
                            return `<span class="${{cls}}">${{d.toFixed(4)}}</span>`;
                        }}
                    }},
                    {{
                        // FQI (opponent-weighted flight quality) for 2026+ entries;
                        // falls back to raw fws_pct/100 for historical seasons.
                        data: (row) => row.fqi != null ? row.fqi : (row.fws_pct != null ? row.fws_pct / 100 : 0),
                        render: (d, t, row) => {{
                            if (t !== 'display') return d;
                            const fqiPlus = row.fqi_plus || row.fws_plus || 100;
                            let cls = '';
                            if (fqiPlus >= 115) cls = 'apr-high';
                            else if (fqiPlus < 85) cls = 'apr-low';
                            const tooltip = `FQI+ ${{fqiPlus}} (100 = classification average)`;
                            return `<abbr class="${{cls}}" title="${{tooltip}}" style="cursor:help; text-decoration:none;">${{d.toFixed(4)}}</abbr>`;
                        }}
                    }},
                    {{ data: 'league', render: (d) => d ? `<span class="league-name">${{d}}</span>` : '-' }},
                    {{ data: 'record' }},
                    {{
                        data: 'h2h_nearby',
                        render: (d, t, row) => {{
                            if (t !== 'display') return d ? d.length : 0;
                            if (!d || d.length === 0) return '-';

                            // Calculate overall H2H record vs nearby teams (including ties)
                            let wins = 0, losses = 0, ties = 0;
                            d.forEach(h => {{
                                wins += h.wins;
                                losses += h.losses;
                                ties += h.ties || 0;
                            }});

                            if (wins + losses + ties === 0) return '-';

                            let cls = 'tag ';
                            if (wins > losses) cls += 'ok';
                            else if (losses > wins) cls += 'error';
                            else cls += 'warn';

                            // The popup lists each nearby opponent and the record
                            // against it. Nothing else.
                            const tooltipLines = d.map(h => {{
                                const tieStr = (h.ties || 0) > 0 ? `-${{h.ties}}` : '';
                                return `${{h.opponent_name}}: ${{h.wins}}-${{h.losses}}${{tieStr}}`;
                            }}).join('<br>');

                            // 🪢 marks a rank moved by a head-to-head win; its tooltip
                            // says why, in the terms methodology.html uses.
                            let boostBadge = '';
                            if (row.h2h_boosted) {{
                                const why = row.h2h_boost_reason === 'Statewide'
                                    ? 'Moved up for beating the team ranked just above it, whose Power Index was within 2%.'
                                    : row.h2h_boost_reason === 'League'
                                    ? 'Moved up for beating a league rival within two spots of it in the league standings.'
                                    : row.h2h_boost_reason === 'Class'
                                    ? 'Moved up for beating a team in its classification with a similar Power Index and no better record.'
                                    : row.h2h_boost_reason === 'Both'
                                    ? 'Moved up for head-to-head wins over a nearby league rival and over the team ranked just above it statewide.'
                                    : 'Moved up for a head-to-head win.';
                                boostBadge = `<span class="h2h-boost" role="img" aria-label="${{why}}" title="${{why}}">🪢</span>`;
                            }}

                            // Format record with ties if present
                            const tieDisplay = ties > 0 ? `-${{ties}}` : '';

                            return `<div class="h2h-tooltip" tabindex="0">
                                <span class="${{cls}}">${{wins}}-${{losses}}${{tieDisplay}}</span>${{boostBadge}}
                                <div class="h2h-content">${{tooltipLines}}</div>
                            </div>`;
                        }}
                    }},
                    {{ data: 'league_record' }},
                    {{
                        data: 'proj_rank',
                        render: (d, t) => {{
                            if (t === 'sort' || t === 'type') return d == null ? 99999 : d;
                            if (t !== 'display') return d;
                            return d == null ? '<span class="rank-nr">NR</span>' : d;
                        }}
                    }},
                    {{
                        // The OSAA's number: the average of the team's RPI rank and Colley
                        // rank within its classification. Lower is better. Equal averages
                        // go to the better Colley rank, as the OSAA breaks them.
                        data: 'osaa_rank',
                        render: (d, t, row) => {{
                            const avg = d == null ? null : (row.osaa_rpi_rank + row.osaa_colley_rank) / 2;
                            if (t === 'sort' || t === 'type') return avg == null ? 99999 : avg + row.osaa_colley_rank / 10000;
                            if (t !== 'display') return avg;
                            if (avg == null) return '<span class="rank-nr">-</span>';
                            const why = `No. ${{d}} in ${{row.classification}} by the OSAA method: RPI rank ${{row.osaa_rpi_rank}}, Colley rank ${{row.osaa_colley_rank}}`;
                            return `<span class="osaa-rank" tabindex="0" title="${{why}}">${{avg.toFixed(1)}}</span>`;
                        }}
                    }},
                    {{
                        data: 'osaa_rpi',
                        orderSequence: ['desc', 'asc'],
                        render: (d, t, row) => {{
                            if (t === 'sort' || t === 'type') return d == null ? -1 : d;
                            if (t !== 'display') return d;
                            if (d == null) return '<span class="rank-nr">-</span>';
                            return `<span class="osaa-rank" tabindex="0" title="No. ${{row.osaa_rpi_rank}} in ${{row.classification}}">${{(d * 1000).toFixed(1)}}</span>`;
                        }}
                    }},
                    {{
                        data: 'osaa_colley',
                        orderSequence: ['desc', 'asc'],
                        render: (d, t, row) => {{
                            if (t === 'sort' || t === 'type') return d == null ? -1 : d;
                            if (t !== 'display') return d;
                            if (d == null) return '<span class="rank-nr">-</span>';
                            return `<span class="osaa-rank" tabindex="0" title="No. ${{row.osaa_colley_rank}} in ${{row.classification}}">${{(d * 1000).toFixed(1)}}</span>`;
                        }}
                    }}
                ],
                columnDefs: [
                    {{ targets: [3, 4, 5], className: 'num' }},
                    {{ targets: [11, 12, 13], className: 'num osaa-col' }},
                    {{ targets: [0, 2, 7, 9, 10], className: 't-num' }},
                    {{ targets: [8], className: 'h2h' }}
                ],
                order: [[0, 'asc']],  // State Rank column (ascending, reflects H2H boosts)
                pageLength: 50,
                lengthMenu: [[25, 50, 100, -1], [25, 50, 100, "All"]],
                // Same pieces as 'lrtip'; the table scrolls inside .scroll on phones.
                dom: '<"dt-top"l>r<"scroll"t><"dt-bottom"ip>',
                language: {{
                    lengthMenu: 'Show _MENU_ teams',
                    info: '_START_ to _END_ of _TOTAL_ teams',
                    infoEmpty: 'No teams',
                    infoFiltered: '',
                    zeroRecords: 'No teams match these filters.'
                }}
            }});

            // Keep aria-pressed in step with the sort buttons' active class.
            function syncSortPressed() {{
                $('.sort-toggle .btn').each(function() {{
                    this.setAttribute('aria-pressed', $(this).hasClass('active') ? 'true' : 'false');
                }});
            }}
            // Delegated, so it runs after the sort handlers below.
            $(document).on('click', '#sortRank, #sortPowerIndex, #sortAPR', syncSortPressed);

            // Sort toggle buttons
            $('#sortRank').on('click', function() {{
                $(this).addClass('active');
                $('#sortPowerIndex, #sortAPR').removeClass('active');
                table.order([[0, 'asc']]).draw();  // State Rank is column 0
            }});

            $('#sortPowerIndex').on('click', function() {{
                $(this).addClass('active');
                $('#sortRank, #sortAPR').removeClass('active');
                table.order([[3, 'desc']]).draw();  // Power Index is column 3
            }});

            $('#sortAPR').on('click', function() {{
                $(this).addClass('active');
                $('#sortRank, #sortPowerIndex').removeClass('active');
                table.order([[4, 'desc']]).draw();  // APR is column 4
            }});

            // A/B model selector — re-renders rank/class-rank/PI columns
            $('#modelFilter').on('change', function() {{
                currentModel = this.value;
                // Re-sort by rank to reflect the new model's ordering
                $('#sortRank').addClass('active');
                $('#sortPowerIndex, #sortAPR').removeClass('active');
                table.order([[0, 'asc']]).rows().invalidate('data').draw();
                syncSortPressed();
            }});

            // Filtering
            $.fn.dataTable.ext.search.push((settings, data, idx) => {{
                const row = table.row(idx).data();
                const year = $('#yearFilter').val();
                const gender = $('#genderFilter').val();
                const cls = $('#classFilter').val();
                const league = $('#leagueFilter').val();
                const minMatches = parseInt($('#minMatchesFilter').val()) || 0;

                if (year && row.year != year) return false;
                if (gender && row.gender !== gender) return false;
                if (cls && row.classification !== cls) return false;
                if (league && row.league !== league) return false;
                const totalMatches = row.wins + row.losses + row.ties;
                if (totalMatches < minMatches) return false;
                return true;
            }});

            $('#yearFilter, #genderFilter, #classFilter, #leagueFilter, #minMatchesFilter').on('change', () => table.draw());
            $('#searchBox').on('keyup', function() {{ table.search(this.value).draw(); }});

            // The Power Index formula differs by season; keep its description in step.
            const PI_FORMULA = {json.dumps({str(y): power_index_formula(y) for y in years})};
            function syncFormulaText() {{
                const f = PI_FORMULA[$('#yearFilter').val()];
                if (!f) return;
                $('#piNote').text(f.note);
                $('#piTip').attr('data-tip', f.tip);
            }}
            $('#yearFilter').on('change', syncFormulaText);

            $('#yearFilter').val('{years[0]}');
            syncFormulaText();
            table.draw();

            // Expandable row for flight breakdown
            function formatFlightBreakdown(d) {{
                const fb = d.flight_breakdown || {{}};
                const flights = ['S1', 'S2', 'S3', 'S4', 'D1', 'D2', 'D3', 'D4'];

                let html = '<div class="flight-breakdown">';
                html += '<span class="flight-title">Flight win %</span>';

                // Singles
                html += '<div class="flight-breakdown">';
                ['S1', 'S2', 'S3', 'S4'].forEach(f => {{
                    const val = fb[f];
                    let cls = 'mid';
                    if (val !== null && val !== undefined) {{
                        if (val >= 70) cls = 'high';
                        else if (val < 40) cls = 'low';
                        html += `<div class="flight-stat"><span class="flight-stat-label">${{f}}</span><span class="flight-stat-value ${{cls}}">${{val.toFixed(0)}}%</span></div>`;
                    }} else {{
                        html += `<div class="flight-stat"><span class="flight-stat-label">${{f}}</span><span class="flight-stat-value mid">—</span></div>`;
                    }}
                }});
                html += '</div>';

                html += '<div class="flight-divider"></div>';

                // Doubles
                html += '<div class="flight-breakdown">';
                ['D1', 'D2', 'D3', 'D4'].forEach(f => {{
                    const val = fb[f];
                    let cls = 'mid';
                    if (val !== null && val !== undefined) {{
                        if (val >= 70) cls = 'high';
                        else if (val < 40) cls = 'low';
                        html += `<div class="flight-stat"><span class="flight-stat-label">${{f}}</span><span class="flight-stat-value ${{cls}}">${{val.toFixed(0)}}%</span></div>`;
                    }} else {{
                        html += `<div class="flight-stat"><span class="flight-stat-label">${{f}}</span><span class="flight-stat-value mid">—</span></div>`;
                    }}
                }});
                html += '</div>';

                // Add totals
                html += '<div class="flight-divider"></div>';
                html += `<div class="flight-stat"><span class="flight-stat-label">Total</span><span class="flight-stat-value">${{d.total_flights_won || 0}}/${{d.total_flights_played || 0}}</span></div>`;
                html += `<div class="flight-stat"><span class="flight-stat-label">FQI+</span><span class="flight-stat-value ${{(d.fqi_plus ?? d.fws_plus) >= 115 ? 'high' : (d.fqi_plus ?? d.fws_plus) < 85 ? 'low' : 'mid'}}">${{d.fqi_plus ?? d.fws_plus ?? 100}}</span></div>`;

                html += '</div>';
                return html;
            }}

            $('#rankingsTable tbody').on('click', 'tr', function() {{
                const tr = $(this);
                const row = table.row(tr);

                if (tr.hasClass('flight-detail-row')) return;

                if (row.child.isShown()) {{
                    row.child.hide();
                    tr.removeClass('shown');
                }} else {{
                    row.child(formatFlightBreakdown(row.data())).show();
                    row.child().addClass('flight-detail-row');
                    tr.addClass('shown');
                }}
            }});

            $('#loadTeamsBtn').on('click', loadTeamsForSelection);
            $('#generateFieldBtn').on('click', generatePlayoffFieldFromSelection);

            // Bracket mode toggle handler
            $('#bracketMode').on('change', function() {{
                const mode = $(this).val();
                if (mode === 'regional') {{
                    $('#regionalInfo').show();
                    $('#osaaInfo').hide();
                }} else if (mode === 'osaa') {{
                    $('#regionalInfo').hide();
                    $('#osaaInfo').show();
                }} else {{
                    $('#regionalInfo').hide();
                    $('#osaaInfo').hide();
                }}
                // Regenerate if field already exists
                if (currentPlayoffTeams.length > 0) {{
                    generatePlayoffFieldFromSelection();
                }}
            }});
        }});

        let currentPlayoffTeams = [];
        let currentLeagueTeams = {{}};

        function loadTeamsForSelection() {{
            const year = parseInt($('#playoffYear').val());
            const gender = $('#playoffGender').val();
            const classification = $('#playoffClass').val();
            const minMatches = parseInt($('#playoffMinMatches').val()) || 0;

            currentPlayoffTeams = rankings.filter(r =>
                r.year === year &&
                r.gender === gender &&
                r.classification === classification &&
                r.rank != null &&
                (r.wins + r.losses + r.ties) >= minMatches
            );

            if (currentPlayoffTeams.length === 0) {{
                $('#playoffResults').html('<p class="text-muted p-3">No teams found for selected criteria.</p>');
                $('#autobidSelection').hide();
                return;
            }}

            // Group by league
            currentLeagueTeams = {{}};
            currentPlayoffTeams.forEach(t => {{
                if (t.league) {{
                    if (!currentLeagueTeams[t.league]) currentLeagueTeams[t.league] = [];
                    currentLeagueTeams[t.league].push(t);
                }}
            }});

            // Sort each league by league win %, then apply H2H tiebreaker, then Power Index
            Object.keys(currentLeagueTeams).forEach(league => {{
                // First sort by league win % and Power Index
                currentLeagueTeams[league].sort((a, b) => {{
                    const aWinPct = a.league_wins / Math.max(1, a.league_wins + a.league_losses + a.league_ties);
                    const bWinPct = b.league_wins / Math.max(1, b.league_wins + b.league_losses + b.league_ties);
                    if (bWinPct !== aWinPct) return bWinPct - aWinPct;
                    return b.power_index - a.power_index;
                }});

                // Apply H2H swaps for adjacent teams with same league win %
                let swapped = true;
                while (swapped) {{
                    swapped = false;
                    for (let i = 0; i < currentLeagueTeams[league].length - 1; i++) {{
                        const a = currentLeagueTeams[league][i];
                        const b = currentLeagueTeams[league][i + 1];

                        const aWinPct = a.league_wins / Math.max(1, a.league_wins + a.league_losses + a.league_ties);
                        const bWinPct = b.league_wins / Math.max(1, b.league_wins + b.league_losses + b.league_ties);

                        // Only apply H2H if league win % is close (within 0.1)
                        if (Math.abs(aWinPct - bWinPct) <= 0.1) {{
                            // Check if b beat a in H2H
                            const h2hMatch = (b.h2h_nearby || []).find(h =>
                                h.opponent_id === a.school_id && h.is_league_match
                            );
                            if (h2hMatch && h2hMatch.wins > h2hMatch.losses) {{
                                // Swap: b beat a in H2H
                                currentLeagueTeams[league][i] = b;
                                currentLeagueTeams[league][i + 1] = a;
                                swapped = true;
                            }}
                        }}
                    }}
                }}
            }});

            // Build selection UI
            let html = '';
            Object.keys(currentLeagueTeams).sort().forEach(league => {{
                const teams = currentLeagueTeams[league];
                html += `<div class="league-group">
                    <div class="league-group-header">${{league}} (${{teams.length}} teams)</div>`;

                teams.forEach((team, idx) => {{
                    const isTopTeam = idx === 0;

                    // Check for H2H tiebreaker indicator
                    let h2hIndicator = '';
                    let h2hTitle = '';
                    if (team.h2h_boosted && (team.h2h_boost_reason === 'League' || team.h2h_boost_reason === 'Both')) {{
                        h2hIndicator = ' 🪢';
                        h2hTitle = 'Moved up for beating a league rival within two spots of it in the league standings.';
                    }}

                    // Find league H2H matchups with adjacent teams
                    let leagueH2H = '';
                    const leagueH2HMatches = (team.h2h_nearby || []).filter(h =>
                        h.is_league_match && (h.wins > 0 || h.losses > 0)
                    );
                    if (leagueH2HMatches.length > 0) {{
                        const h2hSummary = leagueH2HMatches.map(h => {{
                            const result = h.wins > h.losses ? 'W' : (h.losses > h.wins ? 'L' : 'T');
                            return `${{result}} vs ${{h.opponent_name}}`;
                        }}).slice(0, 2).join(', ');
                        leagueH2H = ` <span class="text-muted small">[H2H: ${{h2hSummary}}]</span>`;
                    }}

                    html += `
                        <div class="team-checkbox ${{isTopTeam ? 'selected' : ''}}">
                            <input type="checkbox" id="team_${{team.school_id}}" value="${{team.school_id}}"
                                ${{isTopTeam ? 'checked' : ''}} onchange="updateTeamSelection(this)">
                            <label for="team_${{team.school_id}}" ${{h2hTitle ? `title="${{h2hTitle}}"` : ''}}>
                                ${{team.school_name}}${{h2hIndicator}}
                                <span class="team-stats">
                                    League: ${{team.league_record}} | Overall: ${{team.record}} | PI: ${{team.power_index.toFixed(4)}}${{leagueH2H}}
                                </span>
                            </label>
                        </div>
                    `;
                }});
                html += '</div>';
            }});

            $('#leagueTeamsList').html(html);
            $('#autobidSelection').show();
            $('#playoffResults').empty();
        }}

        function updateTeamSelection(checkbox) {{
            const parent = checkbox.closest('.team-checkbox');
            if (checkbox.checked) {{
                parent.classList.add('selected');
            }} else {{
                parent.classList.remove('selected');
            }}
        }}

        // Distance calculation for regionalization
        function calcDistance(coords1, coords2) {{
            if (!coords1 || !coords2) return 999;
            const R = 3959; // Earth's radius in miles
            const lat1 = coords1[0] * Math.PI / 180;
            const lat2 = coords2[0] * Math.PI / 180;
            const dLat = (coords2[0] - coords1[0]) * Math.PI / 180;
            const dLon = (coords2[1] - coords1[1]) * Math.PI / 180;
            const a = Math.sin(dLat/2) * Math.sin(dLat/2) +
                      Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon/2) * Math.sin(dLon/2);
            const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a));
            return Math.round(R * c);
        }}

        // Check if two teams are in the same league (OSAA rule: no same-league first round matchups)
        function sameLeague(team1, team2) {{
            if (!team1?.league || !team2?.league) return false;
            return team1.league === team2.league;
        }}

        // Generate regionalized matchups using greedy nearest-neighbor (baseball/softball methodology)
        // Hosts (1-8) can match with any Visitor (9-16) based on proximity
        // Constraint: No same-league first-round matchups (OSAA rule)
        // Treats seeds 9-16 as interchangeable "peer group"
        function generateRegionalMatchups(field) {{
            const matchups = [];
            const bracketSize = field.length;

            if (bracketSize === 16) {{
                // Hosts: seeds 1-8, Visitors: seeds 9-16 (peer group)
                const hosts = field.slice(0, 8);
                const visitors = field.slice(8, 16);
                const usedVisitors = new Set();

                // Greedy nearest-neighbor: for each host, find closest available visitor
                hosts.forEach((host, i) => {{
                    let bestMatch = null;
                    let bestDist = Infinity;

                    visitors.forEach((visitor, j) => {{
                        if (usedVisitors.has(j)) return;
                        if (sameLeague(host, visitor)) return; // OSAA rule
                        const dist = calcDistance(host.coords, visitor.coords);
                        if (dist < bestDist) {{
                            bestDist = dist;
                            bestMatch = {{ index: j, team: visitor, dist }};
                        }}
                    }});

                    if (bestMatch) {{
                        usedVisitors.add(bestMatch.index);
                        matchups.push({{
                            seed1: i + 1, team1: host,
                            seed2: 9 + bestMatch.index, team2: bestMatch.team,
                            distance: bestMatch.dist,
                            optimized: true
                        }});
                    }} else {{
                        // Fallback: find any unused visitor (same-league if unavoidable)
                        for (let j = 0; j < visitors.length; j++) {{
                            if (!usedVisitors.has(j)) {{
                                usedVisitors.add(j);
                                const visitor = visitors[j];
                                matchups.push({{
                                    seed1: i + 1, team1: host,
                                    seed2: 9 + j, team2: visitor,
                                    distance: calcDistance(host.coords, visitor?.coords),
                                    conflict: sameLeague(host, visitor)
                                }});
                                break;
                            }}
                        }}
                    }}
                }});
            }} else if (bracketSize === 12) {{
                // 12-team: seeds 1-4 have byes, Hosts: 5-8, Visitors: 9-12
                const hosts = field.slice(4, 8);
                const visitors = field.slice(8, 12);
                const usedVisitors = new Set();

                hosts.forEach((host, i) => {{
                    let bestMatch = null;
                    let bestDist = Infinity;

                    visitors.forEach((visitor, j) => {{
                        if (usedVisitors.has(j)) return;
                        if (sameLeague(host, visitor)) return;
                        const dist = calcDistance(host.coords, visitor.coords);
                        if (dist < bestDist) {{
                            bestDist = dist;
                            bestMatch = {{ index: j, team: visitor, dist }};
                        }}
                    }});

                    if (bestMatch) {{
                        usedVisitors.add(bestMatch.index);
                        matchups.push({{
                            seed1: i + 5, team1: host,
                            seed2: 9 + bestMatch.index, team2: bestMatch.team,
                            distance: bestMatch.dist,
                            optimized: true
                        }});
                    }} else {{
                        for (let j = 0; j < visitors.length; j++) {{
                            if (!usedVisitors.has(j)) {{
                                usedVisitors.add(j);
                                const visitor = visitors[j];
                                matchups.push({{
                                    seed1: i + 5, team1: host,
                                    seed2: 9 + j, team2: visitor,
                                    distance: calcDistance(host.coords, visitor?.coords),
                                    conflict: sameLeague(host, visitor)
                                }});
                                break;
                            }}
                        }}
                    }}
                }});
            }} else if (bracketSize === 8) {{
                // 8-team: Hosts: 1-4, Visitors: 5-8
                const hosts = field.slice(0, 4);
                const visitors = field.slice(4, 8);
                const usedVisitors = new Set();

                hosts.forEach((host, i) => {{
                    let bestMatch = null;
                    let bestDist = Infinity;

                    visitors.forEach((visitor, j) => {{
                        if (usedVisitors.has(j)) return;
                        if (sameLeague(host, visitor)) return;
                        const dist = calcDistance(host.coords, visitor.coords);
                        if (dist < bestDist) {{
                            bestDist = dist;
                            bestMatch = {{ index: j, team: visitor, dist }};
                        }}
                    }});

                    if (bestMatch) {{
                        usedVisitors.add(bestMatch.index);
                        matchups.push({{
                            seed1: i + 1, team1: host,
                            seed2: 5 + bestMatch.index, team2: bestMatch.team,
                            distance: bestMatch.dist,
                            optimized: true
                        }});
                    }} else {{
                        for (let j = 0; j < visitors.length; j++) {{
                            if (!usedVisitors.has(j)) {{
                                usedVisitors.add(j);
                                const visitor = visitors[j];
                                matchups.push({{
                                    seed1: i + 1, team1: host,
                                    seed2: 5 + j, team2: visitor,
                                    distance: calcDistance(host.coords, visitor?.coords),
                                    conflict: sameLeague(host, visitor)
                                }});
                                break;
                            }}
                        }}
                    }}
                }});
            }}

            return matchups;
        }}

        // Generate pure seeding matchups with same-district avoidance
        function generatePureMatchups(field) {{
            const matchups = [];
            const bracketSize = field.length;

            if (bracketSize === 16) {{
                // Hosts: seeds 1-8, Visitors: seeds 9-16
                const hosts = field.slice(0, 8);
                const visitors = field.slice(8, 16);
                const usedVisitors = new Set();

                hosts.forEach((host, i) => {{
                    // Standard opponent index (1v16=index 7, 2v15=index 6, etc.)
                    const standardIdx = 7 - i;
                    let assignedIdx = standardIdx;
                    let isConflict = false;

                    // Check if standard matchup is same-district
                    if (sameLeague(host, visitors[standardIdx])) {{
                        // Try to find a non-same-district swap
                        let found = false;
                        for (let j = 0; j < visitors.length; j++) {{
                            if (usedVisitors.has(j)) continue;
                            if (!sameLeague(host, visitors[j])) {{
                                assignedIdx = j;
                                found = true;
                                break;
                            }}
                        }}
                        if (!found) {{
                            // No swap available, use standard but mark as conflict
                            assignedIdx = standardIdx;
                            isConflict = true;
                        }}
                    }}

                    // If standard opponent already used, find next available
                    if (usedVisitors.has(assignedIdx)) {{
                        for (let j = 0; j < visitors.length; j++) {{
                            if (!usedVisitors.has(j)) {{
                                assignedIdx = j;
                                isConflict = sameLeague(host, visitors[j]);
                                break;
                            }}
                        }}
                    }}

                    usedVisitors.add(assignedIdx);
                    const visitor = visitors[assignedIdx];
                    matchups.push({{
                        seed1: i + 1, team1: host,
                        seed2: 9 + assignedIdx, team2: visitor,
                        distance: calcDistance(host.coords, visitor?.coords),
                        tier: i < 4 ? 'protected' : 'standard',
                        conflict: isConflict
                    }});
                }});
            }} else if (bracketSize === 12) {{
                // 5v12, 6v11, 7v10, 8v9 (1-4 have byes)
                const hosts = field.slice(4, 8);  // Seeds 5-8
                const visitors = field.slice(8, 12);  // Seeds 9-12
                const usedVisitors = new Set();

                hosts.forEach((host, i) => {{
                    // Standard opponent index (5v12=index 3, 6v11=index 2, etc.)
                    const standardIdx = 3 - i;
                    let assignedIdx = standardIdx;
                    let isConflict = false;

                    if (sameLeague(host, visitors[standardIdx])) {{
                        let found = false;
                        for (let j = 0; j < visitors.length; j++) {{
                            if (usedVisitors.has(j)) continue;
                            if (!sameLeague(host, visitors[j])) {{
                                assignedIdx = j;
                                found = true;
                                break;
                            }}
                        }}
                        if (!found) {{
                            assignedIdx = standardIdx;
                            isConflict = true;
                        }}
                    }}

                    if (usedVisitors.has(assignedIdx)) {{
                        for (let j = 0; j < visitors.length; j++) {{
                            if (!usedVisitors.has(j)) {{
                                assignedIdx = j;
                                isConflict = sameLeague(host, visitors[j]);
                                break;
                            }}
                        }}
                    }}

                    usedVisitors.add(assignedIdx);
                    const visitor = visitors[assignedIdx];
                    matchups.push({{
                        seed1: i + 5, team1: host,
                        seed2: 9 + assignedIdx, team2: visitor,
                        distance: calcDistance(host.coords, visitor?.coords),
                        tier: 'standard',
                        conflict: isConflict
                    }});
                }});
            }} else if (bracketSize === 8) {{
                const hosts = field.slice(0, 4);  // Seeds 1-4
                const visitors = field.slice(4, 8);  // Seeds 5-8
                const usedVisitors = new Set();

                hosts.forEach((host, i) => {{
                    const standardIdx = 3 - i;  // 1v8=index 3, 2v7=index 2, etc.
                    let assignedIdx = standardIdx;
                    let isConflict = false;

                    if (sameLeague(host, visitors[standardIdx])) {{
                        let found = false;
                        for (let j = 0; j < visitors.length; j++) {{
                            if (usedVisitors.has(j)) continue;
                            if (!sameLeague(host, visitors[j])) {{
                                assignedIdx = j;
                                found = true;
                                break;
                            }}
                        }}
                        if (!found) {{
                            assignedIdx = standardIdx;
                            isConflict = true;
                        }}
                    }}

                    if (usedVisitors.has(assignedIdx)) {{
                        for (let j = 0; j < visitors.length; j++) {{
                            if (!usedVisitors.has(j)) {{
                                assignedIdx = j;
                                isConflict = sameLeague(host, visitors[j]);
                                break;
                            }}
                        }}
                    }}

                    usedVisitors.add(assignedIdx);
                    const visitor = visitors[assignedIdx];
                    matchups.push({{
                        seed1: i + 1, team1: host,
                        seed2: 5 + assignedIdx, team2: visitor,
                        distance: calcDistance(host.coords, visitor?.coords),
                        tier: 'standard',
                        conflict: isConflict
                    }});
                }});
            }}

            return matchups;
        }}

        // Generate OSAA bracketing matchups with 3-move same-league avoidance
        // Implements official OSAA rules for avoiding same-league first-round matchups
        function generateOSAAMatchups(field) {{
            const bracketSize = field.length;
            let matchups = [];

            // Start with pure seeding matchups
            if (bracketSize === 16) {{
                // Initial matchups: 1v16, 2v15, 3v14, ..., 8v9
                const hosts = field.slice(0, 8);
                const visitors = field.slice(8, 16);

                for (let i = 0; i < hosts.length; i++) {{
                    matchups.push({{
                        seed1: i + 1,
                        team1: hosts[i],
                        seed2: 16 - i,
                        team2: visitors[7 - i],
                        distance: calcDistance(hosts[i].coords, visitors[7 - i]?.coords)
                    }});
                }}
            }} else if (bracketSize === 12) {{
                // 12-team: seeds 1-4 have byes, 5v12, 6v11, 7v10, 8v9
                const hosts = field.slice(4, 8);  // Seeds 5-8
                const visitors = field.slice(8, 12);  // Seeds 9-12

                for (let i = 0; i < hosts.length; i++) {{
                    matchups.push({{
                        seed1: i + 5,
                        team1: hosts[i],
                        seed2: 12 - i,
                        team2: visitors[3 - i],
                        distance: calcDistance(hosts[i].coords, visitors[3 - i]?.coords)
                    }});
                }}
            }} else if (bracketSize === 8) {{
                // 8-team: 1v8, 2v7, 3v6, 4v5
                const hosts = field.slice(0, 4);  // Seeds 1-4
                const visitors = field.slice(4, 8);  // Seeds 5-8

                for (let i = 0; i < hosts.length; i++) {{
                    matchups.push({{
                        seed1: i + 1,
                        team1: hosts[i],
                        seed2: 8 - i,
                        team2: visitors[3 - i],
                        distance: calcDistance(hosts[i].coords, visitors[3 - i]?.coords)
                    }});
                }}
            }}

            // Apply OSAA 3-move rule to resolve same-league conflicts
            // Rule: Always move the lower ranked team (visitor), never take away home games
            const visitorStartSeed = bracketSize === 12 ? 9 : (bracketSize === 16 ? 9 : 5);
            const visitorEndSeed = bracketSize;

            for (let i = 0; i < matchups.length; i++) {{
                const matchup = matchups[i];

                // Check if there's a same-league conflict
                if (!sameLeague(matchup.team1, matchup.team2)) {{
                    matchup.conflict = false;
                    continue;
                }}

                // Try to resolve conflict with up to 3 moves
                let resolved = false;
                const originalVisitorSeed = matchup.seed2;

                // Try moving downward first (to lower seeds)
                for (let move = 1; move <= 3 && !resolved; move++) {{
                    const targetSeed = originalVisitorSeed + move;

                    // Check if target seed is within visitor range
                    if (targetSeed > visitorEndSeed) break;

                    // Find the matchup that has this target seed as visitor
                    const targetMatchupIdx = matchups.findIndex(m => m.seed2 === targetSeed);
                    if (targetMatchupIdx === -1) continue;

                    const targetMatchup = matchups[targetMatchupIdx];

                    // Check if swapping would resolve current conflict without creating new one
                    if (!sameLeague(matchup.team1, targetMatchup.team2) &&
                        !sameLeague(targetMatchup.team1, matchup.team2)) {{
                        // Perform the swap
                        const temp = matchup.team2;
                        matchup.team2 = targetMatchup.team2;
                        matchup.distance = calcDistance(matchup.team1.coords, matchup.team2?.coords);
                        matchup.swapped = true;
                        matchup.swapMove = move;
                        matchup.swapDirection = 'down';

                        targetMatchup.team2 = temp;
                        targetMatchup.distance = calcDistance(targetMatchup.team1.coords, targetMatchup.team2?.coords);
                        targetMatchup.swapped = true;
                        targetMatchup.swapMove = move;
                        targetMatchup.swapDirection = 'up';  // Opposite direction

                        resolved = true;
                        matchup.conflict = false;
                    }}
                }}

                // If not resolved by moving down, try moving up
                if (!resolved) {{
                    for (let move = 1; move <= 3 && !resolved; move++) {{
                        const targetSeed = originalVisitorSeed - move;

                        // Check if target seed is within visitor range
                        if (targetSeed < visitorStartSeed) break;

                        // Find the matchup that has this target seed as visitor
                        const targetMatchupIdx = matchups.findIndex(m => m.seed2 === targetSeed);
                        if (targetMatchupIdx === -1) continue;

                        const targetMatchup = matchups[targetMatchupIdx];

                        // Check if swapping would resolve current conflict without creating new one
                        if (!sameLeague(matchup.team1, targetMatchup.team2) &&
                            !sameLeague(targetMatchup.team1, matchup.team2)) {{
                            // Perform the swap
                            const temp = matchup.team2;
                            matchup.team2 = targetMatchup.team2;
                            matchup.distance = calcDistance(matchup.team1.coords, matchup.team2?.coords);
                            matchup.swapped = true;
                            matchup.swapMove = move;
                            matchup.swapDirection = 'up';

                            targetMatchup.team2 = temp;
                            targetMatchup.distance = calcDistance(targetMatchup.team1.coords, targetMatchup.team2?.coords);
                            targetMatchup.swapped = true;
                            targetMatchup.swapMove = move;
                            targetMatchup.swapDirection = 'down';  // Opposite direction

                            resolved = true;
                            matchup.conflict = false;
                        }}
                    }}
                }}

                // If still not resolved after 3 moves, mark as conflict but leave as is
                if (!resolved) {{
                    matchup.conflict = true;
                    matchup.unresolvable = true;
                }}
            }}

            return matchups;
        }}

        function generatePlayoffFieldFromSelection() {{
            const bracketSize = parseInt($('#bracketSize').val());
            const bracketMode = $('#bracketMode').val();

            // Get manually selected auto-bids
            const selectedAutoBids = [];
            const selectedIds = new Set();
            document.querySelectorAll('#leagueTeamsList input[type="checkbox"]:checked').forEach(cb => {{
                const schoolId = parseInt(cb.value);
                const team = currentPlayoffTeams.find(t => t.school_id === schoolId);
                if (team) {{
                    selectedAutoBids.push({{ ...team, qualifyType: 'auto' }});
                    selectedIds.add(schoolId);
                }}
            }});

            // Fill remaining spots with at-large by Power Index
            const remainingSpots = bracketSize - selectedAutoBids.length;
            const atLargeTeams = currentPlayoffTeams
                .filter(t => !selectedIds.has(t.school_id))
                .sort((a, b) => b.power_index - a.power_index)
                .slice(0, Math.max(0, remainingSpots))
                .map(t => ({{ ...t, qualifyType: 'atlarge' }}));

            // Combine and sort by Power Index for initial seeding
            let field = [...selectedAutoBids, ...atLargeTeams].sort((a, b) => b.power_index - a.power_index);

            // OSAA Rule: At-large teams cannot be seeded higher than their league champion
            // Find all leagues with champions
            const leagueChampionIndices = new Map(); // league -> highest-ranked champion index
            field.forEach((team, idx) => {{
                if (team.qualifyType === 'auto' && team.league) {{
                    const currentChampIdx = leagueChampionIndices.get(team.league);
                    if (currentChampIdx === undefined || idx < currentChampIdx) {{
                        leagueChampionIndices.set(team.league, idx);
                    }}
                }}
            }});

            // Single-pass: Move at-large teams below their league champion if needed
            // Build corrected field without infinite loops
            const correctedField = [];
            const pendingAtLarge = []; // At-large teams that need to be moved down

            for (let i = 0; i < field.length; i++) {{
                const team = field[i];

                if (team.qualifyType === 'atlarge' && team.league && leagueChampionIndices.has(team.league)) {{
                    const champIdx = leagueChampionIndices.get(team.league);
                    if (i < champIdx) {{
                        // This at-large is ranked higher than their champion - hold it back
                        pendingAtLarge.push(team);
                        continue;
                    }}
                }}

                // Add team to corrected field
                correctedField.push(team);

                // If this is a league champion, insert any pending at-large teams from this league after them
                if (team.qualifyType === 'auto' && team.league) {{
                    const fromThisLeague = pendingAtLarge.filter(t => t.league === team.league);
                    fromThisLeague.forEach(t => {{
                        correctedField.push(t);
                        const idx = pendingAtLarge.indexOf(t);
                        pendingAtLarge.splice(idx, 1);
                    }});
                }}
            }}

            // Add any remaining pending at-large teams at the end
            correctedField.push(...pendingAtLarge);
            field = correctedField;

            // OSAA Rule: League champions get guaranteed home games
            // Home game positions: 16-team (1-8), 12-team (5-8 host, 1-4 bye), 8-team (1-4)
            const lastHomeGameSeed = bracketSize === 16 ? 8 : (bracketSize === 12 ? 8 : 4);

            // Find all league champions that need to be moved up for home games
            const adjustedSeeds = [];
            const championsToMove = [];
            const championIdsToMove = new Set();

            for (let i = 0; i < field.length; i++) {{
                const team = field[i];
                const currentSeed = i + 1;

                if (team.qualifyType === 'auto' && currentSeed > lastHomeGameSeed) {{
                    championsToMove.push({{ team, fromSeed: currentSeed }});
                    championIdsToMove.add(team.school_id);
                }}
            }}

            // Rebuild the field by pulling champions out and reinserting them as a
            // contiguous block starting at the last home-game seed. Avoids the
            // stale-index bug: the previous splice(champ.fromIdx, 1) loop used
            // indices captured before any mutation, so after the first insert,
            // later splices removed the wrong team and re-inserted a champion
            // that was still in the array — ending with the same school twice.
            if (championsToMove.length > 0) {{
                const remaining = field.filter(t => !championIdsToMove.has(t.school_id));
                const insertAt = Math.min(remaining.length, Math.max(0, lastHomeGameSeed - 1));
                const movedTeams = championsToMove.map(c => c.team);
                field = [
                    ...remaining.slice(0, insertAt),
                    ...movedTeams,
                    ...remaining.slice(insertAt),
                ];

                championsToMove.forEach((champ, idx) => {{
                    const toSeed = insertAt + 1 + idx;
                    if (toSeed !== champ.fromSeed) {{
                        adjustedSeeds.push({{
                            team: champ.team.school_name,
                            from: champ.fromSeed,
                            to: toSeed
                        }});
                    }}
                }});
            }}

            // Add APR (Adjusted Playoff Ranking) to each team after all adjustments
            field.forEach((team, idx) => {{
                team.apr_seed = idx + 1;
                team.moved_for_home = adjustedSeeds.find(a => a.team === team.school_name) !== undefined;
            }});

            let html = `
                <div class="section-title">Qualifying Field (${{field.length}} Teams)</div>
                <div class="field-list">
                    <div class="field-header d-flex justify-content-between">
                        <span>Seed / Team</span>
                        <span>Record / Power Index</span>
                    </div>
            `;

            field.forEach((team, idx) => {{
                const seed = idx + 1;
                const hasBye = bracketSize === 12 && seed <= 4;
                const movedForHome = team.moved_for_home ? '<span class="badge bg-primary text-white ms-1">🏠 Home Guarantee</span>' : '';
                html += `
                    <div class="field-team">
                        <span class="field-seed">${{seed}}</span>
                        <span class="field-name">${{team.school_name}}</span>
                        <span class="badge ${{team.qualifyType === 'auto' ? 'badge-autobid' : 'badge-atlarge'}}">
                            ${{team.qualifyType === 'auto' ? 'AUTO' : 'AT-LARGE'}}
                        </span>
                        ${{hasBye ? '<span class="badge badge-bye ms-1">BYE</span>' : ''}}
                        ${{movedForHome}}
                        <span class="field-league">${{team.league || '-'}}</span>
                        <span class="field-record">${{team.record}}</span>
                        <span class="field-apr">${{team.power_index.toFixed(4)}}</span>
                    </div>
                `;
            }});

            html += '</div>';

            html += `
                <button id="copyFieldBtn" class="btn btn-sm btn-outline-primary mt-2 mb-2">
                    📋 Copy Qualifying Field
                </button>
            `;

            const autoCount = field.filter(t => t.qualifyType === 'auto').length;
            const atLargeCount = field.filter(t => t.qualifyType === 'atlarge').length;
            const movedCount = adjustedSeeds.length;
            html += `
                <div class="section-title mt-3">Summary</div>
                <div class="bg-white p-3 rounded shadow-sm">
                    <strong>${{field.length}}</strong> teams qualify &bull;
                    <span class="text-success"><strong>${{autoCount}}</strong> auto-bids (selected)</span> &bull;
                    <span style="color:#6f42c1;"><strong>${{atLargeCount}}</strong> at-large (by Power Index)</span>
                    ${{bracketSize === 12 ? ' &bull; Top 4 seeds receive first-round byes' : ''}}
                    ${{movedCount > 0 ? ` &bull; <span class="text-primary"><strong>${{movedCount}}</strong> league champion(s) moved up for home game guarantee</span>` : ''}}
                </div>
            `;

            if (adjustedSeeds.length > 0) {{
                html += `
                    <div class="alert alert-info mt-2">
                        <strong>🏠 OSAA Home Game Adjustments:</strong><br>
                        ${{adjustedSeeds.map(a => `#${{a.from}} → #${{a.to}}: ${{a.team}}`).join('<br>')}}
                    </div>
                `;
            }}

            // Generate matchups based on bracket mode
            const pureMatchups = generatePureMatchups(field);
            const regionalMatchups = bracketMode === 'regional' ? generateRegionalMatchups(field) : pureMatchups;
            const osaaMatchups = bracketMode === 'osaa' ? generateOSAAMatchups(field) : pureMatchups;

            const pureMileage = pureMatchups.reduce((sum, m) => sum + (m.distance || 0), 0);
            const regionalMileage = regionalMatchups.reduce((sum, m) => sum + (m.distance || 0), 0);
            const osaaMileage = osaaMatchups.reduce((sum, m) => sum + (m.distance || 0), 0);
            const mileageSaved = pureMileage - regionalMileage;

            html += `
                <div class="section-title mt-3">First Round Matchups</div>
                <div class="bg-white p-3 rounded shadow-sm">
            `;

            if (bracketMode === 'regional') {{
                const validMileage = !isNaN(pureMileage) && !isNaN(regionalMileage);
                if (validMileage && mileageSaved > 0) {{
                    html += `
                        <div class="alert alert-success mb-3">
                            <strong>🚗 Mileage Savings:</strong> ${{Math.round(mileageSaved)}} miles saved vs pure seeding
                            <br><small>Pure seeding: ${{Math.round(pureMileage)}} mi | Regional: ${{Math.round(regionalMileage)}} mi</small>
                        </div>
                    `;
                }} else if (validMileage) {{
                    html += `
                        <div class="alert alert-info mb-3">
                            <strong>🚗 Mileage Comparison:</strong> No savings with regional matching
                            <br><small>Pure seeding: ${{Math.round(pureMileage)}} mi | Regional: ${{Math.round(regionalMileage)}} mi</small>
                        </div>
                    `;
                }} else {{
                    html += `
                        <div class="alert alert-warning mb-3">
                            <strong>⚠️ Mileage:</strong> Unable to calculate distances (missing coordinates)
                            <br><small>Pure: ${{pureMileage}} | Regional: ${{regionalMileage}} | Matchups: ${{pureMatchups.length}} pure, ${{regionalMatchups.length}} regional</small>
                        </div>
                    `;
                }}
            }}

            if (bracketMode === 'osaa') {{
                // Show OSAA bracketing statistics
                const swappedCount = osaaMatchups.filter(m => m.swapped).length;
                const unresolvedCount = osaaMatchups.filter(m => m.unresolvable).length;
                const downMoves = osaaMatchups.filter(m => m.swapDirection === 'down').length;
                const upMoves = osaaMatchups.filter(m => m.swapDirection === 'up').length;

                if (unresolvedCount > 0) {{
                    html += `
                        <div class="alert alert-warning mb-3">
                            <strong>⚠️ OSAA Bracketing:</strong> ${{unresolvedCount}} same-league matchup(s) could not be resolved after 3 swap attempts
                            <br><small>Resolved: ${{swappedCount}} conflicts | Down moves: ${{downMoves}} | Up moves: ${{upMoves}}</small>
                        </div>
                    `;
                }} else if (swappedCount > 0) {{
                    html += `
                        <div class="alert alert-success mb-3">
                            <strong>✓ OSAA Bracketing:</strong> All same-league conflicts resolved
                            <br><small>Swaps made: ${{swappedCount}} | Down moves: ${{downMoves}} | Up moves: ${{upMoves}}</small>
                        </div>
                    `;
                }} else {{
                    html += `
                        <div class="alert alert-info mb-3">
                            <strong>✓ OSAA Bracketing:</strong> No same-league conflicts detected
                            <br><small>Pure seeding maintained</small>
                        </div>
                    `;
                }}
            }}

            // Define displayMatchups early so we can use it in the bye team section
            const displayMatchups = bracketMode === 'regional' ? regionalMatchups :
                                   (bracketMode === 'osaa' ? osaaMatchups : pureMatchups);

            if (bracketSize === 12) {{
                // Show bye teams and their potential QF opponents
                html += `<div class="section-title mt-3">Quarterfinal Preview (Seeds 1-4 have byes)</div>`;
                html += `<div class="bg-white p-3 rounded shadow-sm mb-3">`;
                html += `<p class="text-muted small mb-2"><em>After first round, winners are reseeded: #1 plays lowest remaining seed, #4 plays highest.</em></p>`;

                const byeTeams = field.slice(0, 4);

                // Get all first round seeds (both high and low from each matchup)
                const firstRoundSeeds = [];
                displayMatchups.forEach(m => {{
                    firstRoundSeeds.push({{ seed: m.seed1, team: m.team1 }});
                    firstRoundSeeds.push({{ seed: m.seed2, team: m.team2 }});
                }});
                // Sort by seed number (ascending = highest seed first like #5, then #6...)
                firstRoundSeeds.sort((a, b) => a.seed - b.seed);

                // Show bye teams with their QF opponents if chalk holds (higher seeds win)
                // If chalk: #5,#6,#7,#8 advance → #1 plays #8, #2 plays #7, #3 plays #6, #4 plays #5
                const chalkWinners = firstRoundSeeds.filter(s => s.seed <= 8).sort((a, b) => b.seed - a.seed);

                byeTeams.forEach((byeTeam, i) => {{
                    const chalkOpponent = chalkWinners[i];
                    const worstCaseOpponent = firstRoundSeeds.filter(s => s.seed > 8).sort((a, b) => b.seed - a.seed)[i];

                    html += `
                        <div style="padding:8px 0; border-bottom:1px solid #eee;">
                            <span class="matchup-seed">#${{i + 1}}</span>
                            <strong>${{byeTeam.school_name}}</strong>
                            <span class="badge bg-secondary ms-1">BYE</span>
                            <span class="text-muted mx-2">→ QF vs</span>
                            <span class="text-muted">
                                ${{chalkOpponent ? `#${{chalkOpponent.seed}} ${{chalkOpponent.team?.school_name}}` : '?'}}
                                <small>(if chalk)</small>
                            </span>
                        </div>
                    `;
                }});
                html += `</div>`;
            }}

            html += `
                <div class="section-title mt-3">First Round Matchups</div>
                <div class="bg-white p-3 rounded shadow-sm">
            `;

            displayMatchups.forEach(m => {{
                const conflictBadge = m.conflict ? '<span class="badge bg-warning text-dark ms-1">⚠️ Same League</span>' : '';
                const optimizedBadge = m.optimized ? '<span class="badge bg-info text-white ms-1">📍 Optimized</span>' : '';
                const swappedBadge = m.swapped && !m.unresolvable ? `<span class="badge bg-success text-white ms-1">🔄 Swapped (${{m.swapDirection}})</span>` : '';
                const unresolvedBadge = m.unresolvable ? '<span class="badge bg-danger text-white ms-1">⚠️ Unresolved</span>' : '';
                const tierClass = m.tier === 'flex' ? 'border-start border-info border-3 ps-2' : '';

                html += `
                    <div class="matchup-row ${{tierClass}}" style="padding:8px 0; border-bottom:1px solid #eee;">
                        <span class="matchup-seed">#${{m.seed1}}</span>
                        <strong>${{m.team1?.school_name || 'TBD'}}</strong>
                        <span class="text-muted mx-2">vs</span>
                        <span class="matchup-seed">#${{m.seed2}}</span>
                        <strong>${{m.team2?.school_name || 'TBD'}}</strong>
                        <span class="text-muted ms-2">(${{m.distance === 999 ? '~far' : (m.distance !== undefined ? m.distance : '?')}} mi)</span>
                        ${{conflictBadge}}${{optimizedBadge}}${{swappedBadge}}${{unresolvedBadge}}
                    </div>
                `;
            }});

            html += '</div>';

            html += `
                <button id="copyMatchupsBtn" class="btn btn-sm btn-outline-primary mt-2 mb-2">
                    📋 Copy First Round Matchups
                </button>
            `;

            // Add "First 4 Out" section - teams that just missed the playoff field
            const fieldSchoolIds = new Set(field.map(t => t.school_id));
            const firstFourOut = currentPlayoffTeams
                .filter(t => !fieldSchoolIds.has(t.school_id))
                .sort((a, b) => b.power_index - a.power_index)
                .slice(0, 4);

            if (firstFourOut.length > 0) {{
                html += `
                    <div class="section-title mt-4">First 4 Out</div>
                    <div class="bg-light p-3 rounded shadow-sm">
                        <small class="text-muted d-block mb-2">These teams just missed the playoff field:</small>
                        <div class="field-list">
                `;

                firstFourOut.forEach((team, idx) => {{
                    html += `
                        <div class="field-team" style="opacity: 0.75;">
                            <span class="field-seed text-muted">-</span>
                            <span class="field-name">${{team.school_name}}</span>
                            <span class="badge badge-secondary" style="background-color: #6c757d;">MISSED</span>
                            <span class="field-league">${{team.league || '-'}}</span>
                            <span class="field-record">${{team.record}}</span>
                            <span class="field-apr">${{team.power_index.toFixed(4)}}</span>
                        </div>
                    `;
                }});

                html += `
                        </div>
                        <button id="copyFirstFourOutBtn" class="btn btn-sm btn-outline-secondary mt-2">
                            📋 Copy First 4 Out
                        </button>
                    </div>
                `;
            }}

            $('#playoffResults').html(html);

            // Attach copy button event handlers (using event delegation since buttons are dynamically created)
            setTimeout(() => {{
                $('#copyFieldBtn').off('click').on('click', copyPlayoffField);
                $('#copyMatchupsBtn').off('click').on('click', copyMatchups);
                $('#copyFirstFourOutBtn').off('click').on('click', copyFirstFourOut);
            }}, 100);
        }}

        // Helper function to copy text to clipboard and show feedback
        function copyToClipboard(text, buttonId) {{
            navigator.clipboard.writeText(text).then(() => {{
                const btn = $(`#${{buttonId}}`);
                const originalText = btn.html();
                btn.html('✅ Copied!');
                setTimeout(() => {{
                    btn.html(originalText);
                }}, 2000);
            }}).catch(err => {{
                console.error('Failed to copy:', err);
                alert('Failed to copy to clipboard');
            }});
        }}

        // Copy playoff field to clipboard
        function copyPlayoffField() {{
            const lines = [];
            lines.push('PLAYOFF QUALIFYING FIELD');
            lines.push('='.repeat(80));
            lines.push('');
            lines.push(padRight('Seed', 6) + padRight('Team', 30) + padRight('Type', 12) + padRight('League', 20) + padRight('Record', 10) + 'Power Index');
            lines.push('-'.repeat(80));

            $('.field-list .field-team').each(function() {{
                const seed = $(this).find('.field-seed').text().trim();
                const name = $(this).find('.field-name').text().trim();
                const badges = $(this).find('.badge').first().text().trim();
                const league = $(this).find('.field-league').text().trim();
                const record = $(this).find('.field-record').text().trim();
                const apr = $(this).find('.field-apr').text().trim();

                // Only include teams in the qualifying field (not First 4 Out)
                if (seed !== '-') {{
                    lines.push(
                        padRight(seed, 6) +
                        padRight(name, 30) +
                        padRight(badges, 12) +
                        padRight(league, 20) +
                        padRight(record, 10) +
                        apr
                    );
                }}
            }});

            lines.push('');
            copyToClipboard(lines.join('\\n'), 'copyFieldBtn');
        }}

        // Copy first round matchups to clipboard
        function copyMatchups() {{
            const lines = [];
            lines.push('FIRST ROUND MATCHUPS');
            lines.push('='.repeat(80));
            lines.push('');

            $('.matchup-row').each(function() {{
                const seeds = $(this).find('.matchup-seed');
                const teams = $(this).find('strong');
                const seed1 = seeds.eq(0).text().trim();
                const seed2 = seeds.eq(1).text().trim();
                const team1 = teams.eq(0).text().trim();
                const team2 = teams.eq(1).text().trim();

                // Extract distance from the text
                const distanceMatch = $(this).text().match(/\\((\\d+|~far|\\?) mi\\)/);
                const distance = distanceMatch ? distanceMatch[1] + ' mi' : '? mi';

                // Check for badges/warnings
                const warnings = [];
                if ($(this).find('.bg-warning').length > 0) warnings.push('⚠️ Same League');
                if ($(this).find('.bg-danger').length > 0) warnings.push('⚠️ Unresolved');

                const warningText = warnings.length > 0 ? ' [' + warnings.join(', ') + ']' : '';

                lines.push(`${{seed1}} ${{team1}} vs ${{seed2}} ${{team2}} (${{distance}})${{warningText}}`);
            }});

            lines.push('');
            copyToClipboard(lines.join('\\n'), 'copyMatchupsBtn');
        }}

        // Copy First 4 Out to clipboard
        function copyFirstFourOut() {{
            const lines = [];
            lines.push('FIRST 4 OUT (Teams That Just Missed Playoffs)');
            lines.push('='.repeat(80));
            lines.push('');
            lines.push(padRight('Team', 30) + padRight('League', 20) + padRight('Record', 10) + 'Power Index');
            lines.push('-'.repeat(80));

            // Find the First 4 Out section specifically
            const firstFourSection = $('.section-title:contains("First 4 Out")').next('.bg-light');
            firstFourSection.find('.field-team').each(function() {{
                const name = $(this).find('.field-name').text().trim();
                const league = $(this).find('.field-league').text().trim();
                const record = $(this).find('.field-record').text().trim();
                const apr = $(this).find('.field-apr').text().trim();

                lines.push(
                    padRight(name, 30) +
                    padRight(league, 20) +
                    padRight(record, 10) +
                    apr
                );
            }});

            lines.push('');
            copyToClipboard(lines.join('\\n'), 'copyFirstFourOutBtn');
        }}

        // Helper function to pad strings for alignment
        function padRight(str, length) {{
            return (str + ' '.repeat(length)).substring(0, length);
        }}

        function refreshAnalysisTable() {{
            const year = parseInt($('#analysisYear').val());
            const gender = $('#analysisGender').val();
            const filtered = leagueScores
                .filter(ls => ls.year === year && ls.gender === gender)
                .sort((a, b) => b.avg_apr - a.avg_apr);

            const tbody = $('#analysisTable tbody');
            tbody.empty();
            filtered.forEach((ls, idx) => {{
                tbody.append(`
                    <tr>
                        <td class="num">${{idx + 1}}</td>
                        <td>${{ls.league}}</td>
                        <td>${{ls.classification || '-'}}</td>
                        <td class="num apr-high">${{ls.avg_apr.toFixed(4)}}</td>
                        <td class="num">${{ls.depth_score.toFixed(4)}}</td>
                        <td class="num">${{ls.num_schools}}</td>
                        <td class="school-name">${{ls.top_team}}</td>
                    </tr>
                `);
            }});
        }}

        $('#refreshAnalysis').on('click', refreshAnalysisTable);
        $('#analysisYear, #analysisGender').on('change', refreshAnalysisTable);

        // APR vs State Comparison
        $('#runComparison').on('click', runComparison);

        function runComparison() {{
            const year = parseInt($('#compYear').val());
            const gender = $('#compGender').val();
            const classification = $('#compClass').val();
            const bracketSize = parseInt($('#compBracket').val());

            // Get all ranked teams for this year/gender/classification
            const allTeams = rankings.filter(r =>
                r.year === year &&
                r.gender === gender &&
                r.classification === classification &&
                (r.wins + r.losses + r.ties) >= 3
            ).sort((a, b) => (b.power_index || b.apr) - (a.power_index || a.apr));

            // Power Index playoff qualifiers (top N by bracket size)
            const piQualifiers = allTeams.slice(0, bracketSize);
            const piQualifierIds = new Set(piQualifiers.map(t => t.school_id));

            // Get state tournament results for this year/gender/classification
            const stateData = stateResults.filter(s =>
                s.year === year &&
                s.gender === gender &&
                s.classification === classification
            ).sort((a, b) => a.place - b.place);

            // Helper to normalize names for matching
            const normalizeName = (name) => name.toLowerCase()
                .replace(/st\\.? mary'?s?.*/i, 'st marys')
                .replace(/oregon episcopal school/i, 'oregon episcopal')
                .replace(/ high school/i, '')
                .replace(/^barlow$/i, 'sam barlow')
                .trim();

            // Match state tournament teams with rankings data
            const stateTeamsWithRecords = stateData.map(stateTeam => {{
                const stateNorm = normalizeName(stateTeam.team);

                // Find matching team in rankings
                let rankingMatch = null;
                let piRank = null;

                for (let i = 0; i < allTeams.length; i++) {{
                    const teamNorm = normalizeName(allTeams[i].school_name);
                    if (stateNorm === teamNorm ||
                        stateNorm.includes(teamNorm) ||
                        teamNorm.includes(stateNorm) ||
                        stateTeam.team.toLowerCase().includes(allTeams[i].school_name.toLowerCase()) ||
                        allTeams[i].school_name.toLowerCase().includes(stateTeam.team.toLowerCase())) {{
                        rankingMatch = allTeams[i];
                        piRank = i + 1;
                        break;
                    }}
                }}

                const hasLosingRecord = rankingMatch ? rankingMatch.wins < rankingMatch.losses : false;
                const wouldQualifyPI = rankingMatch ? piQualifierIds.has(rankingMatch.school_id) : false;
                const winPct = rankingMatch ? rankingMatch.wins / Math.max(1, rankingMatch.wins + rankingMatch.losses + rankingMatch.ties) : null;

                return {{
                    ...stateTeam,
                    rankingMatch,
                    piRank,
                    hasLosingRecord,
                    wouldQualifyPI,
                    winPct
                }};
            }});

            // Calculate statistics
            const teamsWithLosingRecords = stateTeamsWithRecords.filter(t => t.hasLosingRecord);
            const teamsWouldNotQualify = stateTeamsWithRecords.filter(t => !t.wouldQualifyPI && t.rankingMatch);
            const piQualifiersNotAtState = piQualifiers.filter(team => {{
                const teamNorm = normalizeName(team.school_name);
                return !stateData.some(s => {{
                    const stateNorm = normalizeName(s.team);
                    return stateNorm === teamNorm || stateNorm.includes(teamNorm) || teamNorm.includes(stateNorm);
                }});
            }});

            let html = `
                <div class="row mb-4">
                    <div class="col-md-3">
                        <div class="comparison-card text-center">
                            <div class="stat-highlight text-danger">${{teamsWithLosingRecords.length}}</div>
                            <div class="stat-label">State Placers with Losing Records</div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="comparison-card text-center">
                            <div class="stat-highlight text-warning">${{teamsWouldNotQualify.length}}</div>
                            <div class="stat-label">State Placers Who Wouldn't Qualify by PI</div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="comparison-card text-center">
                            <div class="stat-highlight text-success">${{piQualifiersNotAtState.length}}</div>
                            <div class="stat-label">PI Qualifiers NOT at State</div>
                        </div>
                    </div>
                    <div class="col-md-3">
                        <div class="comparison-card text-center">
                            <div class="stat-highlight">${{stateData.length}}</div>
                            <div class="stat-label">Total Teams at State Tournament</div>
                        </div>
                    </div>
                </div>
            `;

            // Highlight teams that placed at state with losing records
            if (teamsWithLosingRecords.length > 0) {{
                html += `
                    <div class="comparison-card" style="border-left: 4px solid #dc3545;">
                        <h5 style="color: #dc3545;">State Placers with Losing Records</h5>
                        <p class="text-muted small">These teams placed at the state tournament despite having losing team records. Under the current individual-based system, 1-2 strong players can carry a team to state success:</p>
                        <div class="table-responsive">
                            <table class="table table-sm">
                                <thead class="table-light">
                                    <tr>
                                        <th>State Place</th>
                                        <th>Team</th>
                                        <th>Record</th>
                                        <th>Win %</th>
                                        <th>Entries</th>
                                        <th>Points</th>
                                        <th>PI Rank</th>
                                        <th>Would Qualify?</th>
                                    </tr>
                                </thead>
                                <tbody>
                `;
                teamsWithLosingRecords.forEach(team => {{
                    const record = team.rankingMatch ? team.rankingMatch.record : 'N/A';
                    const winPctDisplay = team.winPct !== null ? (team.winPct * 100).toFixed(0) + '%' : 'N/A';
                    const piRankDisplay = team.piRank ? '#' + team.piRank : 'N/A';
                    const qualifyBadge = team.wouldQualifyPI ?
                        '<span class="badge bg-success">Yes</span>' :
                        '<span class="badge bg-danger">No</span>';
                    html += `
                        <tr class="table-danger">
                            <td><strong>${{team.place}}</strong></td>
                            <td class="school-name">${{team.team}}</td>
                            <td><strong style="color: #dc3545;">${{record}}</strong></td>
                            <td style="color: #dc3545;">${{winPctDisplay}}</td>
                            <td>${{team.entries}}</td>
                            <td>${{team.total_points}}</td>
                            <td>${{piRankDisplay}}</td>
                            <td>${{qualifyBadge}}</td>
                        </tr>
                    `;
                }});
                html += '</tbody></table></div></div>';
            }}

            // Show PI qualifiers that didn't make it to state
            if (piQualifiersNotAtState.length > 0) {{
                html += `
                    <div class="comparison-card" style="border-left: 4px solid #198754;">
                        <h5 style="color: #198754;">Teams Rewarded by Power Index (No State Presence)</h5>
                        <p class="text-muted small">These teams would qualify for playoffs under the Power Index system but had no entries at the individual state tournament:</p>
                `;
                piQualifiersNotAtState.slice(0, 10).forEach(team => {{
                    const piRank = allTeams.findIndex(t => t.school_id === team.school_id) + 1;
                    html += `
                        <div class="team-comparison" style="background: #d1e7dd; padding: 8px; margin: 4px 0; border-radius: 4px;">
                            <span class="tc-rank">#${{piRank}}</span>
                            <span class="tc-name" style="font-weight: bold;">${{team.school_name}}</span>
                            <span class="tc-record">${{team.record}}</span>
                            <span class="tc-apr">PI: ${{(team.power_index || team.apr).toFixed(4)}}</span>
                            <span style="color: #198754;">Full roster depth, no state entries</span>
                        </div>
                    `;
                }});
                if (piQualifiersNotAtState.length > 10) {{
                    html += `<p class="text-muted small">... and ${{piQualifiersNotAtState.length - 10}} more teams</p>`;
                }}
                html += '</div>';
            }}

            // Full state tournament results table
            html += `
                <div class="comparison-card">
                    <h5>All State Tournament Placers vs Power Index Rankings</h5>
                    <p class="text-muted small">Every team that placed at the ${{year}} ${{classification}} ${{gender === 'boys' ? "Boys'" : "Girls'"}} State Tournament, with their season record and Power Index rank:</p>
                    <div class="table-responsive">
                        <table class="table table-sm">
                            <thead class="table-light">
                                <tr>
                                    <th>State Place</th>
                                    <th>Team</th>
                                    <th>Season Record</th>
                                    <th>Win %</th>
                                    <th>Entries</th>
                                    <th>Points</th>
                                    <th>Power Index</th>
                                    <th>PI Rank</th>
                                    <th>Qualifies by PI?</th>
                                </tr>
                            </thead>
                            <tbody>
            `;

            stateTeamsWithRecords.forEach(team => {{
                const record = team.rankingMatch ? team.rankingMatch.record : 'N/A';
                const winPctDisplay = team.winPct !== null ? (team.winPct * 100).toFixed(0) + '%' : 'N/A';
                const piDisplay = team.rankingMatch ? (team.rankingMatch.power_index || team.rankingMatch.apr).toFixed(4) : 'N/A';
                const piRankDisplay = team.piRank ? '#' + team.piRank : 'N/A';
                const qualifyBadge = team.wouldQualifyPI ?
                    '<span class="badge bg-success">Yes</span>' :
                    (team.rankingMatch ? '<span class="badge bg-danger">No</span>' : '<span class="badge bg-secondary">N/A</span>');

                let rowClass = '';
                if (team.hasLosingRecord) rowClass = 'table-danger';
                else if (!team.wouldQualifyPI && team.rankingMatch) rowClass = 'table-warning';

                html += `
                    <tr class="${{rowClass}}">
                        <td><strong>${{team.place}}</strong></td>
                        <td class="school-name">${{team.team}}</td>
                        <td>${{record}}</td>
                        <td>${{winPctDisplay}}</td>
                        <td>${{team.entries}}</td>
                        <td>${{team.total_points}}</td>
                        <td class="power-index">${{piDisplay}}</td>
                        <td>${{piRankDisplay}}</td>
                        <td>${{qualifyBadge}}</td>
                    </tr>
                `;
            }});

            html += `
                            </tbody>
                        </table>
                    </div>
                    <div class="mt-2">
                        <span class="badge bg-danger">Red</span> = Losing record &nbsp;
                        <span class="badge bg-warning text-dark">Yellow</span> = Wouldn't qualify by Power Index &nbsp;
                        <span class="badge bg-light text-dark">White</span> = Would qualify
                    </div>
                </div>
            `;

            // Summary insight
            const losingRecordPct = stateData.length > 0 ? ((teamsWithLosingRecords.length / stateData.length) * 100).toFixed(0) : 0;
            const wouldNotQualifyPct = stateData.length > 0 ? ((teamsWouldNotQualify.length / stateData.length) * 100).toFixed(0) : 0;

            html += `
                <div class="comparison-card">
                    <h5>Key Insight: Individual vs Team Success</h5>
                    <p><strong>${{losingRecordPct}}%</strong> of teams that placed at the state tournament had <strong>losing records</strong> during the regular season.</p>
                    <p><strong>${{wouldNotQualifyPct}}%</strong> of state tournament placers <strong>would NOT qualify</strong> for the playoffs under the Power Index system.</p>
                    <p class="text-muted">This demonstrates how the current individual-based system allows teams to succeed at state on the strength of just 1-2 elite players,
                    even when the team as a whole has a losing record. The Power Index system would instead reward programs that field competitive players across ALL flights throughout the dual match season.</p>
                </div>
            `;

            $('#comparisonResults').html(html);
        }}
    </script>
</body>
</html>'''

    return html


def render_md_page(md_path, out_path, page_title='Changelog - Oregon Tennis Power Index',
                   description='Changes to the Oregon Tennis Power Index and its rankings, newest first.'):
    """Render a markdown file to a simple styled HTML page.

    Supports headings (h1/h2/h3), paragraphs, lists, fenced code blocks,
    inline **bold**, `code`, and [text](url) links. Used for the changelog
    and the AAR pages.
    """
    import re, html

    if not md_path.exists():
        return

    with open(md_path) as f:
        lines = f.read().splitlines()

    body_parts = []
    para = []
    in_code = False
    code_lines = []
    in_table = False
    table_rows = []

    def flush_para():
        if para:
            text = ' '.join(para).strip()
            if text:
                body_parts.append(f'<p>{text}</p>')
            para.clear()

    def flush_table():
        nonlocal in_table
        if not in_table:
            return
        in_table = False
        if not table_rows:
            return
        # First row = header, second = separator (skip), rest = body
        header_cells = [c.strip() for c in table_rows[0].strip('|').split('|')]
        body = []
        for row in table_rows[2:]:
            cells = [c.strip() for c in row.strip('|').split('|')]
            body.append('<tr>' + ''.join(f'<td>{fmt_inline(c)}</td>' for c in cells) + '</tr>')
        head = '<tr>' + ''.join(f'<th>{fmt_inline(c)}</th>' for c in header_cells) + '</tr>'
        body_parts.append(f'<table><thead>{head}</thead><tbody>{"".join(body)}</tbody></table>')
        table_rows.clear()

    def fmt_inline(s):
        # Order matters: protect code spans first so their contents aren't escaped twice.
        codes = []
        def stash_code(m):
            codes.append(m.group(1))
            return f'\x00CODE{len(codes)-1}\x00'
        s = re.sub(r'`([^`]+)`', stash_code, s)
        s = html.escape(s)
        s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
        s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', s)
        for i, c in enumerate(codes):
            s = s.replace(f'\x00CODE{i}\x00', f'<code>{html.escape(c)}</code>')
        return s

    for raw in lines:
        line = raw.rstrip()
        if line.startswith('```'):
            if in_code:
                body_parts.append('<pre><code>' + html.escape('\n'.join(code_lines)) + '</code></pre>')
                code_lines.clear()
                in_code = False
            else:
                flush_para()
                flush_table()
                in_code = True
            continue
        if in_code:
            code_lines.append(raw)
            continue
        if line.startswith('|') and line.endswith('|'):
            flush_para()
            in_table = True
            table_rows.append(line)
            continue
        if in_table and not line.startswith('|'):
            flush_table()
        if not line:
            flush_para()
            continue
        if line.startswith('### '):
            flush_para()
            body_parts.append(f'<h3>{fmt_inline(line[4:])}</h3>')
        elif line.startswith('## '):
            flush_para()
            body_parts.append(f'<h2>{fmt_inline(line[3:])}</h2>')
        elif line.startswith('# '):
            flush_para()
            body_parts.append(f'<h1>{fmt_inline(line[2:])}</h1>')
        elif line.startswith('- '):
            # Simple list item — gather contiguous items into a <ul>
            flush_para()
            if body_parts and body_parts[-1].startswith('<ul>') and body_parts[-1].endswith('</ul>'):
                body_parts[-1] = body_parts[-1][:-5] + f'<li>{fmt_inline(line[2:])}</li></ul>'
            else:
                body_parts.append(f'<ul><li>{fmt_inline(line[2:])}</li></ul>')
        else:
            para.append(fmt_inline(line))
    flush_para()
    flush_table()

    # The markdown's first H1 becomes the page head; the rest is the article.
    head_html = ''
    if body_parts and body_parts[0].startswith('<h1>'):
        head_html = f'<header class="page-head">\n  {body_parts.pop(0)}\n</header>'

    # Wide markdown tables scroll inside their own box on phones.
    body_parts = [f'<div class="scroll">{b}</div>' if b.startswith('<table>') else b
                  for b in body_parts]

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title, quote=False)}</title>
{social_tags(page_title.rsplit(' - ', 1)[0], description, '/' + out_path.name)}
<link rel="icon" type="image/x-icon" href="/favicon.ico">
<link rel="stylesheet" href="css/site.css">
<style>
  /* Markdown pages (changelog, after-action reports), written by
     generate_site.py's render_md_page. Everything else is in css/site.css. */
  .prose {{ overflow-wrap: break-word; }}
  .prose > :first-child {{ margin-top: 0; }}
  .prose .scroll table {{ margin: 0; }}
  .prose .scroll {{ margin: var(--s-4) 0; }}
</style>
</head>
<body>
<header class="masthead">
  <div class="wrap">
    <a class="brand" href="/">Oregon Tennis Power Index</a>
    <nav aria-label="Main">
      <a href="/">Rankings</a>
      <a href="weekly-rankings.html">Weekly rankings</a>
      <a href="methodology.html">Methodology</a>
    </nav>
  </div>
</header>

<main class="wrap page-article">
{head_html}
<article class="prose">
{chr(10).join(body_parts)}
</article>
</main>

<footer class="site-foot">
  <div class="wrap cluster">
    <span class="push"></span>
    <a href="changelog.html">Changelog</a>
  </div>
</footer>
</body>
</html>
"""
    with open(out_path, 'w') as f:
        f.write(page)


# Backward-compat alias.
render_changelog_page = render_md_page


def _full_name(player):
    fn = (player.get('firstName') or '').strip()
    ln = (player.get('lastName') or '').strip()
    return (fn + ' ' + ln).strip()


# Projected rank: a separate, predictive column. It never changes Power rank,
# Power Index or seeding. Each team's Power Index is blended with last
# season's, which counts as PROJ_PRIOR_DUALS duals and fades as the team plays
# more. Last season's value is carried over at PROJ_CARRY of its distance from
# average (rosters turn over), measured in standard deviations so seasons
# rated under different formulas compare fairly. Chosen on
# scripts/backtest_rankings.py --projection over 2022-2026: on March 31 the
# higher-projected team won 80.2% of later duals against 71.5% for Power
# Index alone; on April 15, 84.8% against 84.0%; on May 1, 87.5% against 86.9%.
PROJ_PRIOR_DUALS = 3
PROJ_CARRY = 0.8


def attach_projection(rankings, prior_rows=None):
    """Add proj_index and proj_rank (statewide, ranked teams only) to every row.

    prior_rows supplies last season's ratings; it defaults to rankings itself.
    The backtest passes full-season rows so a cutoff never truncates the prior.
    """
    from statistics import mean, pstdev
    prior_rows = rankings if prior_rows is None else prior_rows

    def zscores(rows):
        out = {}
        groups = defaultdict(list)
        for r in rows:
            groups[(int(r['year']), r['gender'])].append(r)
        for key, grp in groups.items():
            vals = [r['power_index'] for r in grp]
            m, sd = mean(vals), (pstdev(vals) or 1.0)
            for r in grp:
                out[key + (r['school_id'],)] = (r['power_index'] - m) / sd
        return out

    last = zscores(prior_rows)
    groups = defaultdict(list)
    for r in rankings:
        groups[(int(r['year']), r['gender'])].append(r)
    for (year, gender), grp in groups.items():
        vals = [r['power_index'] for r in grp]
        m, sd = mean(vals), (pstdev(vals) or 1.0)
        for r in grp:
            z = last.get((year - 1, gender, r['school_id']))
            if z is None:
                proj = r['power_index']
            else:
                n = (r.get('wins') or 0) + (r.get('losses') or 0) + (r.get('ties') or 0)
                prior = m + PROJ_CARRY * z * sd
                proj = (n * r['power_index'] + PROJ_PRIOR_DUALS * prior) / (n + PROJ_PRIOR_DUALS)
            r['proj_index'] = round(proj, 4)
            r['proj_rank'] = None
        ranked = sorted((r for r in grp if r.get('rank')), key=lambda r: -r['proj_index'])
        for i, r in enumerate(ranked, 1):
            r['proj_rank'] = i
    return rankings


def attach_osaa_ranks(rankings):
    """Add the OSAA's own ranking to every row, for comparison.

    The method is osaa_ranking() in build_committee_data.py: RPI (0.35 WWP +
    0.65 OWP) and Colley, each ranked within the classification, then averaged.
    Adds osaa_rank, osaa_rpi, osaa_rpi_rank, osaa_colley and osaa_colley_rank;
    they are None for a team the method doesn't rank.
    """
    # Imported here: both modules import this one.
    from build_committee_data import osaa_ranking
    from season_duals import load_year

    by_year = defaultdict(list)
    for row in rankings:
        by_year[int(row['year'])].append(row)
    for year, rows in by_year.items():
        duals = load_year(year)
        for gender in ('Boys', 'Girls'):
            osaa = osaa_ranking(rows, duals, gender)
            for row in rows:
                if row['gender'] != gender:
                    continue
                o = osaa.get(row['school_id']) or {}
                row['osaa_rank'] = o.get('rank')
                row['osaa_rpi'] = o.get('rpi')
                row['osaa_rpi_rank'] = o.get('rpiRank')
                row['osaa_colley'] = o.get('colley')
                row['osaa_colley_rank'] = o.get('colleyRank')
    return rankings


def main():
    script_dir = Path(__file__).parent
    repo_root = script_dir

    data_dir = repo_root / 'data'
    master_school_list = repo_root / 'master_school_list.csv'
    state_results_file = repo_root / 'state_tournament_results.csv'
    # The rankings table is the site's home page: index.html at the repository
    # root, which the Vite build publishes at "/".
    output_file = repo_root / 'index.html'
    json_output = repo_root / 'public' / 'data' / 'processed_rankings.json'

    json_output.parent.mkdir(parents=True, exist_ok=True)

    print("Building rankings...")
    rankings, school_data, raw_data_cache, school_info = build_rankings(data_dir, master_school_list)
    attach_osaa_ranks(rankings)
    attach_projection(rankings)

    print("Loading state tournament results...")
    state_results = load_state_tournament_results(state_results_file)
    print(f"Loaded {len(state_results)} state tournament entries")

    # Save JSON
    with open(json_output, 'w') as f:
        json.dump(rankings, f, indent=2)
    print(f"JSON saved to {json_output}")
    print("Home page summary saved")

    print("Generating HTML dashboard...")
    html = generate_html(rankings, school_data, raw_data_cache, school_info, state_results)

    with open(output_file, 'w') as f:
        f.write(html)

    print(f"Dashboard saved to {output_file}")
    print(f"Total rankings: {len(rankings)}")

    changelog_md = repo_root / 'CHANGELOG.md'
    changelog_html = repo_root / 'public' / 'changelog.html'
    render_md_page(changelog_md, changelog_html, page_title='Changelog - Oregon Tennis Power Index')
    print(f"Changelog saved to {changelog_html}")

    # Render AAR pages alongside the changelog. The first H1 line of the
    # markdown drives the page title.
    for aar_md in sorted(repo_root.glob('AAR-*.md')):
        aar_html = repo_root / 'public' / (aar_md.stem.lower() + '.html')
        with open(aar_md) as f:
            first_h1 = next((l[2:].strip() for l in f if l.startswith('# ')), aar_md.stem)
        render_md_page(aar_md, aar_html, page_title=f'{first_h1} - Oregon Tennis Power Index',
                       description=f'{first_h1}: a review of a change to the Oregon Tennis Power Index.')
        print(f"AAR saved to {aar_html}")

    # Build the derived data for the Lineups section (ladder + position matrix).
    # Kept in a standalone module so it can also be run on its own; failures here
    # must not sink the main ranking build.
    print("Building lineup data (ladder + position matrix)...")
    try:
        import build_lineup_data
        build_lineup_data.main(['2026', '2027'])  # seasons with the Lineups tool
    except Exception as exc:  # noqa: BLE001 - best-effort, don't fail the site build
        print(f"WARNING: lineup data build failed: {exc}")

    # Seeding packets read processed_rankings.json and the lineup data written
    # above, so they run last. Best-effort for the same reason as the lineups
    # build: a formatting failure here must not cost the site its rankings.
    print("Building league seeding packets...")
    try:
        import build_seeding_packet
        for packet_year in ('2026', '2027'):
            if (data_dir / packet_year).is_dir():
                build_seeding_packet.main(['--year', packet_year])
    except Exception as exc:  # noqa: BLE001 - best-effort
        print(f"WARNING: seeding packet build failed: {exc}")

    # The scoreboard and the committee board read the merged season the same way
    # the rankings do, so they run here rather than as separate CI steps. Both
    # are best-effort for the same reason as the two above.
    for label, module in (("scoreboard", "build_scoreboard"),
                          ("committee evaluation data", "build_committee_data")):
        print(f"Building {label}...")
        try:
            mod = __import__(module)
            for build_year in ('2026', '2027'):
                if (data_dir / build_year).is_dir():
                    mod.main(['--year', build_year])
        except Exception as exc:  # noqa: BLE001 - best-effort
            print(f"WARNING: {label} build failed: {exc}")


if __name__ == '__main__':
    main()
