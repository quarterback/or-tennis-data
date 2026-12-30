#!/usr/bin/env python3
"""Build the evaluation data for the state team-tournament selection committee.

The committee's job is to fill a field: each league champion takes an automatic
bid, and the committee picks the rest at large, then seeds the whole thing. It
does not need the site to make that decision — it needs to be able to *read* the
season. Who did each team beat. How good were they. Who did they lose to. How
deep is the roster across all eight positions.

Emits one file per classification and gender:

    public/data/committee/<year>/<classification>-<gender>.json

Each carries every team in the classification with a full résumé: every dual
with the opponent's rank attached, the record split by the quality of opponent,
the best win and worst loss, the flight-by-flight profile, and the ladder.

Automatic qualifiers are NOT derived. A league championship is a real-world
designation and the system does not guess at one — they are read from
`league_champions.csv`, which an administrator maintains. Leagues with nobody
designated are reported as undesignated so the gap is visible rather than
silently filled.

    python build_committee_data.py --year 2026
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import defaultdict

from conference import is_conference
import generate_site as gs
from scoreline import result_letter, scoreline, sets_and_games, tiebreak
from season_duals import load_year

ROOT = os.path.dirname(os.path.abspath(__file__))
RANKINGS = os.path.join(ROOT, "public", "data", "processed_rankings.json")
LINEUPS_DIR = os.path.join(ROOT, "public", "data", "lineups")
CHAMPIONS_CSV = os.path.join(ROOT, "league_champions.csv")
OUT_ROOT = os.path.join(ROOT, "public", "data", "committee")

GENDER_ID = {"Boys": 1, "Girls": 2}
SLOTS = ["S1", "S2", "S3", "S4", "D1", "D2", "D3", "D4"]

# The state team tournament field, per classification. Every league or special
# district takes an automatic bid; the committee picks the remainder at large.
#
#   6A      12 teams, 7 leagues          -> 7 automatic, 5 at large
#   5A       8 teams, 4 leagues          -> 4 automatic, 4 at large
#   4A-1A    8 teams, 5 special districts-> 5 automatic, 3 at large
#
# (docs/team-championship-proposal-v2.md still shows an earlier 16-team draft;
# these are the sizes that were actually settled on.)
FIELD_SIZE = {"6A": 12, "5A": 8, "4A/3A/2A/1A": 8}


def load_champions() -> dict:
    """(year, classification, gender, league) -> {school_id, note}.

    Hand-entered overrides only. Nobody publishes Oregon's league champions —
    they are not documented anywhere — so this file exists for the cases where
    someone actually knows (a league tournament, a coaches' vote) and wants to
    correct what the standings imply.
    """
    out = {}
    if not os.path.exists(CHAMPIONS_CSV):
        return out
    with open(CHAMPIONS_CSV, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                key = (int(row["year"]), row["classification"].strip(),
                       row["gender"].strip(), row["league"].strip())
                out[key] = {"school_id": int(row["school_id"]),
                            "note": (row.get("note") or "").strip()}
            except (KeyError, ValueError):
                continue
    return out


def _league_win_pct(team: dict) -> float | None:
    w = team.get("league_wins") or 0
    l = team.get("league_losses") or 0
    t = team.get("league_ties") or 0
    played = w + l + t
    if not played:
        return None
    # Same convention as the overall record: a tie is half a win, which is what
    # a 4-4 is worth.
    return (w + t * 0.5) / played


# How close two teams' league win percentages have to be before head-to-head is
# allowed to reorder them. Matches the playoff simulator's threshold.
LEAGUE_H2H_BAND = 0.1

# A league record ranks a team once three matches sit behind it. Below that,
# win percentage says 1-0-0 is a better season than 10-1-0 — and this decides an
# automatic bid, so it cannot. Same floor the standings page uses.
CHAMPION_MIN_MATCHES = 3


def _league_played(team: dict) -> int:
    return ((team.get("league_wins") or 0) + (team.get("league_losses") or 0)
            + (team.get("league_ties") or 0))


def derive_champion(members: list[dict], duals_by_pair: dict) -> dict | None:
    """The league champion, using the league tiebreakers the site already has.

    Oregon does not publish league champions, so this has to be derived — but
    the rule is not a new one. It mirrors `loadTeamsForSelection` in the playoff
    simulator (inside generate_site.py's generated page), which is where the
    site already decides who tops a league and pre-checks them as the automatic
    bid:

      1. Sort by league win percentage, then Power Index.
      2. Repeatedly swap adjacent teams whose league win percentages are within
         0.1 of each other when the lower one won the head-to-head, until the
         order settles.
      3. The team on top is the champion.

    If the two ever disagreed the owner would find a board and a simulator
    naming different champions, so they follow the same steps. One deliberate
    difference: the simulator reads head-to-head from `h2h_nearby`, which only
    carries nearby opponents, while this has every dual — so where the simulator
    simply cannot see a pair, this is the better-informed answer.

    Head-to-head here is the strict question, where losing a 4-4 tiebreaker is a
    loss.

    Returns None when no member played a league match.
    """
    scored = [(t, _league_win_pct(t)) for t in members]
    scored = [(t, p) for t, p in scored if p is not None]
    if not scored:
        return None

    # A team short of three league matches cannot be champion on a percentage
    # nobody else had the chance to run up. Kept off entirely until somebody
    # clears it, so an early-season league still has a champion.
    eligible = [(t, p) for t, p in scored if _league_played(t) >= CHAMPION_MIN_MATCHES]
    if eligible:
        scored = eligible

    # Ordered on league record alone. Power Index does not decide a league
    # title — a league is won on the league, and where the league cannot
    # separate two teams the answer is that it did not.
    order = [t for t, _ in sorted(
        scored, key=lambda x: (x[1], x[0]["school_name"]), reverse=True)]
    pct = {t["school_id"]: p for t, p in scored}

    def beat(a, b):
        """Did `a` win the head-to-head against `b`?"""
        letters = duals_by_pair.get((a["school_id"], b["school_id"]), [])
        return sum(1 for x in letters if x == "W") > sum(1 for x in letters if x == "L")

    swaps = []
    changed = True
    guard = 0
    while changed and guard < 50:
        changed = False
        guard += 1
        for i in range(len(order) - 1):
            a, b = order[i], order[i + 1]
            if abs(pct[a["school_id"]] - pct[b["school_id"]]) > LEAGUE_H2H_BAND:
                continue
            if beat(b, a):
                order[i], order[i + 1] = b, a
                swaps.append((b["school_name"], a["school_name"]))
                changed = True

    top = order[0]
    level_teams = [t for t in order[1:]
                   if pct[t["school_id"]] == pct[top["school_id"]]]
    level = [t["school_name"] for t in level_teams]

    if not level_teams:
        return {"team": top, "basis": "league record", "tied_with": [],
                "undecided": False}

    # Level on the league, so head to head has to do it. Beating every team
    # level with you wins the league; anything else — a split, or two teams that
    # never met — is a league that did not produce a champion, and saying so is
    # the honest answer. The alternative is inventing one from a rating the
    # league does not use.
    if all(beat(top, t) for t in level_teams):
        return {"team": top, "basis": "league record, head to head",
                "tied_with": level, "undecided": False}

    return {"team": top, "basis": "level on league record and head to head",
            "tied_with": level, "undecided": True}


def _sets_agree(meet: dict) -> bool:
    """True when every line's set scores agree with the line's recorded winner.

    The TennisReporting feed sometimes stores a line's games against the wrong
    side: the winner is flagged on one team, the set scores favour the other.
    """
    for match_type in ("Singles", "Doubles"):
        for line in (meet.get("matches") or {}).get(match_type, []) or []:
            teams = line.get("matchTeams") or []
            if len(teams) != 2 or not line.get("sets"):
                continue
            a, b = str(teams[0].get("id")), str(teams[1].get("id"))
            won_a = won_b = 0
            for st in line["sets"]:
                x, y = st.get(a), st.get(b)
                if isinstance(x, int) and isinstance(y, int):
                    won_a += x > y
                    won_b += y > x
            if won_a != won_b and (won_a > won_b) != bool(teams[0].get("isWinner")):
                return False
    return True


def load_ladder(year, gender_id, school_id):
    path = os.path.join(LINEUPS_DIR, str(year), f"{gender_id}{school_id}.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    return [
        {"name": p["name"], "grade": p.get("grade") or "",
         "primary": p.get("primary"), "record": p.get("rec")}
        for p in (doc.get("ladder") or [])[:10]
    ]


# Tennis classifications from largest to smallest. Colley counts contests
# between teams at most one step apart in this order.
CLASS_ORDER = {"6A": 0, "5A": 1, "4A/3A/2A/1A": 2}


def osaa_ranking(entries: list[dict], duals: list[dict], gender: str) -> dict:
    """The OSAA's ranking method, as its rankings FAQ describes it.

    RPI = 0.35 WWP + 0.65 OWP. WWP weights each contest by where it was
    played; the tennis feed doesn't record the host, so every dual counts as a
    neutral site (a win is 1.0 of 1.0, a tie 0.5 of 1.0). OWP averages each
    opponent's unweighted winning percentage, once per contest, after removing
    the opponent's contests against the team being rated. An opponent with no
    other contests on record (usually an out-of-state team) is left out of OWP.

    Colley: each team starts as 1-1; only contests between Oregon teams in the
    same classification or one classification away count, and out-of-state
    contests don't.

    The OSAA rank is the average of the RPI rank and the Colley rank within the
    team's classification, with ties going to the better Colley rank. Returns
    {school_id: {"rank", "rpi", "rpiRank", "colley", "colleyRank"}}.
    """
    import numpy as np

    gender_id = GENDER_ID[gender]
    cls = {e["school_id"]: e.get("classification") for e in entries
           if e["gender"] == gender and e.get("classification") in CLASS_ORDER}

    # Every contest once, as (a, b, points for a): 1 win, 0.5 tie, 0 loss.
    games = []
    for d in duals:
        if d["gender_id"] != gender_id:
            continue
        a, b = d["winner"]["id"], d["loser"]["id"]
        if a == b:
            continue
        pa = 0.5 if d["winner_id"] is None else (1.0 if d["winner_id"] == a else 0.0)
        games.append((a, b, pa))

    played = defaultdict(list)            # team -> [(opponent, points)]
    for a, b, pa in games:
        played[a].append((b, pa))
        played[b].append((a, 1.0 - pa))

    def win_pct(team, without=None):
        pts = [p for o, p in played[team] if o != without]
        return sum(pts) / len(pts) if pts else None

    rpi = {}
    for team in cls:
        if not played[team]:
            continue
        wwp = win_pct(team)
        opp = [w for w in (win_pct(o, without=team) for o, _ in played[team]) if w is not None]
        owp = sum(opp) / len(opp) if opp else 0.5
        rpi[team] = 0.35 * wwp + 0.65 * owp

    colley = {}
    for c, level in CLASS_ORDER.items():
        pool = [t for t in cls if abs(CLASS_ORDER[cls[t]] - level) <= 1]
        ix = {t: i for i, t in enumerate(pool)}
        m = np.diag(np.full(len(pool), 2.0))
        rhs = np.ones(len(pool))
        for a, b, pa in games:
            if a not in ix or b not in ix:
                continue
            if abs(CLASS_ORDER[cls[a]] - CLASS_ORDER[cls[b]]) > 1:
                continue
            i, j = ix[a], ix[b]
            m[i, i] += 1
            m[j, j] += 1
            m[i, j] -= 1
            m[j, i] -= 1
            rhs[i] += (pa - (1.0 - pa)) / 2
            rhs[j] += ((1.0 - pa) - pa) / 2
        x = np.linalg.solve(m, rhs)
        for t in pool:
            if cls[t] == c:
                colley[t] = float(x[ix[t]])

    out = {}
    for c in CLASS_ORDER:
        members = [t for t in rpi if cls[t] == c]
        by_rpi = {t: i + 1 for i, t in enumerate(sorted(members, key=lambda t: -rpi[t]))}
        by_colley = {t: i + 1 for i, t in enumerate(sorted(members, key=lambda t: -colley[t]))}
        order = sorted(members, key=lambda t: ((by_rpi[t] + by_colley[t]) / 2, by_colley[t]))
        for i, t in enumerate(order):
            out[t] = {"rank": i + 1, "rpi": round(rpi[t], 4), "rpiRank": by_rpi[t],
                      "colley": round(colley[t], 4), "colleyRank": by_colley[t]}
    return out


def build(year: int, classification: str, gender: str, entries: list[dict],
          duals: list[dict], champions: dict) -> dict | None:
    gender_id = GENDER_ID[gender]
    teams = [e for e in entries
             if e["classification"] == classification and e["gender"] == gender]
    if len(teams) < 2:
        return None
    teams.sort(key=lambda e: (e["class_rank"] is None,
                              e["class_rank"] if e["class_rank"] is not None else 999))

    field = FIELD_SIZE.get(classification, 8)
    # Every team of this gender, any classification, so a schedule can show the
    # record and OSAA rank of opponents from other classes too.
    statewide = {e["school_id"]: e for e in entries if e["gender"] == gender}
    osaa = osaa_ranking(entries, duals, gender)
    leagues = sorted({t["league"] for t in teams if t.get("league")})
    class_rank = {t["school_id"]: t["class_rank"] for t in teams}
    by_id = {t["school_id"]: t for t in teams}

    # Every dual involving one of our teams, indexed by school.
    per_team = defaultdict(list)
    duals_by_pair = defaultdict(list)
    for d in duals:
        if d["gender_id"] != gender_id:
            continue
        for side, other in (("winner", "loser"), ("loser", "winner")):
            sid = d[side]["id"]
            if sid in by_id:
                per_team[sid].append((d, d[other]["id"]))
                if not is_conference(d["meet"], by_id[sid].get("league"),
                                     statewide.get(d[other]["id"], {}).get("league")):
                    continue
                duals_by_pair[(sid, d[other]["id"])].append(
                    {"win": "W", "loss": "L", "tie": "T"}.get(
                        gs.get_meet_result(d["meet"], sid, for_h2h=True), "T"))

    # Champions: an administrator's designation if there is one, otherwise the
    # team that won the league. Nobody publishes Oregon's league champions, so
    # deriving is the only way the board has automatic bids at all — but the
    # basis is carried through to the page so a committee can see it was
    # inferred from the standings rather than reported by anyone.
    champion_by_league = {}
    for league in leagues:
        override = champions.get((year, classification, gender, league))
        if override and override["school_id"] in by_id:
            champion_by_league[league] = {
                "schoolId": override["school_id"],
                "name": by_id[override["school_id"]]["school_name"],
                "basis": override["note"] or "entered by an administrator",
                "derived": False,
                "tiedWith": [],
            }
            continue
        members = [t for t in teams if t.get("league") == league]
        got = derive_champion(members, duals_by_pair)
        if got:
            champion_by_league[league] = {
                "schoolId": got["team"]["school_id"],
                "name": got["team"]["school_name"],
                "basis": got["basis"],
                "derived": True,
                "undecided": got.get("undecided", False),
                "tiedWith": got["tied_with"],
            }

    champion_ids = {c["schoolId"] for c in champion_by_league.values()}

    out_teams = []
    for t in teams:
        sid = t["school_id"]
        results = []
        bands = {"field": [0, 0, 0], "next": [0, 0, 0], "rest": [0, 0, 0], "outside": [0, 0, 0]}
        best_win = worst_loss = None

        for d, opp_id in sorted(per_team.get(sid, []), key=lambda x: x[0]["date"], reverse=True):
            meet = d["meet"]
            letter = result_letter(meet, sid)
            # The record and the head-to-head disagree on a lost tiebreaker, and
            # a committee needs both: the record says the dual was level, the
            # head-to-head says who won the meeting.
            h2h = gs.get_meet_result(meet, sid, for_h2h=True)
            opp = by_id.get(opp_id)
            opp_rank = class_rank.get(opp_id)

            if opp is None:
                bucket = "outside"           # a team from another classification
            elif opp_rank is None:
                bucket = "rest"
            elif opp_rank <= field:
                bucket = "field"
            elif opp_rank <= field * 2:
                bucket = "next"
            else:
                bucket = "rest"
            idx = {"W": 0, "L": 1, "T": 2}.get(letter)
            if idx is not None:
                bands[bucket][idx] += 1

            row = {
                "date": d["date"],
                "opponentId": opp_id,
                "opponent": (opp or {}).get("school_name")
                            or d["winner" if d["winner"]["id"] == opp_id else "loser"]["name"],
                "opponentClassRank": opp_rank,
                "opponentClassification": (statewide.get(opp_id) or {}).get("classification"),
                "opponentRecord": (statewide.get(opp_id) or {}).get("record"),
                "opponentOsaaRank": (osaa.get(opp_id) or {}).get("rank"),
                "opponentPowerIndex": (opp or {}).get("power_index"),
                "scoreline": scoreline(meet, sid),
                # Sets won and lost across every flight: how close the dual was
                # beyond the flight score. The selection packet prints it.
                # Null when the feed's set scores contradict its own line
                # winners (about one dual in eight in 2026), rather than print a
                # count that disagrees with the result beside it.
                "sets": list(sets_and_games(meet, sid)[:2]) if meet.get("source") != "batch" and _sets_agree(meet) else None,
                "result": letter,
                "h2h": {"win": "W", "loss": "L", "tie": "T"}.get(h2h, ""),
                "league": is_conference(meet, statewide.get(opp_id, {}).get("league"), t.get("league")),
                "postseason": d["postseason"],
                "source": d["source"],
                "tied": d["tied"],
                # A 4-4 decided on sets is the tennis equivalent of a shootout:
                # the dual is a tie, and the parenthetical says who took the
                # tiebreaker. Null when nothing decided it, which is every
                # scraped tie — the feed records no winner for those.
                "tiebreak": (lambda tb: {"basis": tb[0], "ours": tb[1], "theirs": tb[2]}
                             if tb else None)(tiebreak(d["meet"], sid)),
            }
            results.append(row)

            if letter == "W" and opp_rank is not None:
                if best_win is None or opp_rank < best_win["opponentClassRank"]:
                    best_win = row
            if letter == "L" and opp_rank is not None:
                if worst_loss is None or opp_rank > worst_loss["opponentClassRank"]:
                    worst_loss = row

        champ = champion_by_league.get(t.get("league"))
        is_champ = bool(champ and champ["schoolId"] == sid)
        out_teams.append({
            "schoolId": sid,
            "name": t["school_name"],
            "city": t.get("city"),
            "league": t.get("league"),
            "classRank": t.get("class_rank"),
            "stateRank": t.get("rank"),
            "osaaRank": (osaa.get(sid) or {}).get("rank"),
            "osaaRpi": (osaa.get(sid) or {}).get("rpi"),
            "osaaRpiRank": (osaa.get(sid) or {}).get("rpiRank"),
            "osaaColley": (osaa.get(sid) or {}).get("colley"),
            "osaaColleyRank": (osaa.get(sid) or {}).get("colleyRank"),
            "leagueRank": t.get("league_rank"),
            "record": t.get("record"),
            "wins": t.get("wins"), "losses": t.get("losses"), "ties": t.get("ties"),
            "leagueRecord": t.get("league_record"),
            "powerIndex": t.get("power_index"),
            "apr": t.get("apr"),
            "owp": t.get("owp"),
            "oowp": t.get("oowp"),
            "fqi": t.get("fqi"),
            "ogs": t.get("ogs"),
            "gameShare": t.get("game_share"),
            "flightBreakdown": t.get("flight_breakdown") or {},
            "flightsWon": t.get("total_flights_won"),
            "flightsPlayed": t.get("total_flights_played"),
            "matchesPlayed": t.get("matches_played"),
            "autoBid": is_champ,
            "autoBidBasis": champ["basis"] if is_champ else "",
            "autoBidDerived": bool(is_champ and champ["derived"]),
            "autoBidTiedWith": champ["tiedWith"] if is_champ else [],
            "bands": bands,
            "bestWin": best_win,
            "worstLoss": worst_loss,
            "results": results,
            "ladder": load_ladder(year, gender_id, sid),
        })

    return {
        "year": year,
        "classification": classification,
        "gender": gender,
        "fieldSize": field,
        "leagues": leagues,
        "autoBids": len(leagues),
        "atLargeBids": max(0, field - len(leagues)),
        "champions": champion_by_league,
        # Leagues where nobody played a league match, so not even the standings
        # can suggest a champion.
        "undesignated": [lg for lg in leagues if lg not in champion_by_league],
        "derivedChampions": sorted(
            lg for lg, c in champion_by_league.items() if c["derived"]),
        "teams": out_teams,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--year", type=int, required=True)
    args = ap.parse_args(argv)

    with open(RANKINGS, encoding="utf-8") as f:
        entries = [e for e in json.load(f) if int(e["year"]) == args.year]
    if not entries:
        print(f"No ranking entries for {args.year}.")
        return 0

    duals = load_year(args.year)
    champions = load_champions()

    out_dir = os.path.join(OUT_ROOT, str(args.year))
    os.makedirs(out_dir, exist_ok=True)

    built = []
    for classification in sorted({e["classification"] for e in entries if e.get("classification")}):
        for gender in ("Boys", "Girls"):
            data = build(args.year, classification, gender, entries, duals, champions)
            if not data:
                continue
            slug = classification.replace("/", "").replace(" ", "").lower()
            name = f"{slug}-{gender.lower()}.json"
            with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
                json.dump(data, f, separators=(",", ":"))
            built.append({
                "classification": classification, "gender": gender, "file": name,
                "teams": len(data["teams"]), "fieldSize": data["fieldSize"],
                "autoBids": data["autoBids"], "atLargeBids": data["atLargeBids"],
                "undesignated": len(data["undesignated"]),
            })

    with open(os.path.join(out_dir, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"year": args.year, "fields": built}, f, separators=(",", ":"))

    missing = sum(b["undesignated"] for b in built)
    print(f"committee {args.year}: {len(built)} fields written to {out_dir}"
          + (f" — {missing} leagues have no champion designated" if missing else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
