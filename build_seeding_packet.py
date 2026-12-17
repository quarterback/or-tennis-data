#!/usr/bin/env python3
"""Build the print-ready league seeding packet.

At a district seeding meeting somebody prints the season out and the committee
marks it up in the room. Until now that meant screenshotting the rankings table.
This writes one self-contained page per league that holds everything the meeting
argues about:

  1. Standings — league and overall record, Power Index, state and class rank.
  2. Head-to-head grid — who beat whom, by what flight score, on what date.
  3. A page per team — flight-by-flight record across all eight positions, plus
     the coach's submitted ladder (or the data-derived one, labelled as such).
  4. Scorecards — every league dual, flight by flight, with set scores.

Generated statically at build time rather than fetched live. The seeding meeting
is the one morning of the year this cannot be down, and after the merge step
`data/<year>/` already contains the coach-entered duals, so a static page built
on the existing cron is automatically current.

    python build_seeding_packet.py --year 2026
    python build_seeding_packet.py --year 2026 --league "Special District 1"

Outputs public/seeding/<year>/<slug>.html plus an index.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from collections import defaultdict

from site_meta import social_tags

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(ROOT, "data")
RANKINGS = os.path.join(ROOT, "public", "data", "processed_rankings.json")
LINEUPS_DIR = os.path.join(ROOT, "public", "data", "lineups")
OUT_ROOT = os.path.join(ROOT, "public", "seeding")

SLOTS = ["S1", "S2", "S3", "S4", "D1", "D2", "D3", "D4"]
SLOT_LABEL = {"S1": "1S", "S2": "2S", "S3": "3S", "S4": "4S",
              "D1": "1D", "D2": "2D", "D3": "3D", "D4": "4D"}
GENDERS = {1: "Boys", 2: "Girls"}


def esc(value) -> str:
    return html.escape("" if value is None else str(value))


def slugify(*parts) -> str:
    joined = "-".join(str(p) for p in parts if p)
    return re.sub(r"-+", "-", re.sub(r"[^A-Za-z0-9]+", "-", joined)).strip("-").lower()


# ---------------------------------------------------------------------------
# Reading the season
# ---------------------------------------------------------------------------

def load_rankings(year: int) -> list[dict]:
    with open(RANKINGS, encoding="utf-8") as f:
        return [e for e in json.load(f) if int(e["year"]) == year]


def load_ladder(year: int, gender_id: int, school_id: int) -> dict | None:
    path = os.path.join(LINEUPS_DIR, str(year), f"{gender_id}{school_id}.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def is_two_team(meet: dict) -> tuple[int, int] | None:
    schools = meet.get("schools") or {}
    winners = schools.get("winners") or []
    losers = schools.get("losers") or []
    if len(winners) != 1 or len(losers) != 1:
        return None
    return (winners[0].get("id"), losers[0].get("id"))


def load_duals(year: int, gender_id: int, school_ids: set[int]) -> list[dict]:
    """Every dual between two schools in this league, de-duplicated.

    The same dual appears in both schools' files, so it is keyed on
    (date, unordered pair) the way `dedupe_meets` does. Entered duals win, which
    is the same precedence the ranking pipeline applies.
    """
    seen: dict[tuple, dict] = {}
    for school_id in sorted(school_ids):
        path = os.path.join(DATA_DIR, str(year), f"school_{school_id}_gender_{gender_id}.json")
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        for meet in doc.get("meets") or []:
            pair = is_two_team(meet)
            if not pair or pair[0] not in school_ids or pair[1] not in school_ids:
                continue
            date = (meet.get("meetDateTime") or "")[:10]
            key = (date, min(pair), max(pair))
            rank = (1 if meet.get("source") == "entered" else 0,
                    sum(len(v or []) for v in (meet.get("matches") or {}).values()))
            if key not in seen or rank > seen[key]["_rank"]:
                seen[key] = {**meet, "_rank": rank, "_date": date, "_pair": key[1:]}
    return sorted(seen.values(), key=lambda m: (m["_date"], m["_pair"]))


def meet_scores(meet: dict) -> dict[int, int]:
    out = {}
    for side in ("winners", "losers"):
        for s in (meet.get("schools") or {}).get(side) or []:
            out[s.get("id")] = s.get("score")
    return out


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

# The site's own stylesheet (public/css/site.css) supplies the type, color,
# masthead, footer and print setup. This adds only the sheet layout and the
# marks a seeding packet needs. Every packet page is one letter-size sheet.
STYLE = """
  body { font-size: 11px; }
  .page { line-height: normal; }
  .page-print { max-width: none; }
  .toolbar { background: var(--card); border-bottom: 1px solid var(--line); }
  .toolbar .controls { margin: 0; padding-block: var(--s-3); font-size: var(--step-0); align-items: center; }
  .page { width: 100%; max-width: 7.5in; min-height: 10in; padding: 0.2in; background: #fff;
          border: 1px solid var(--line); margin: 16px auto;
          page-break-after: always; }
  .page:last-child { page-break-after: auto; }
  @media print {
    body { background: #fff; font-size: 11px; }
    .page { margin: 0; border: 0; }
    .scroll { overflow: visible; }
    /* Heat and status shading has to survive the printer, or the completeness
       line and the win/loss cells lose their meaning on paper. */
    * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  }
  .page h1 { margin: 0 0 2px; font-size: 17px; line-height: normal; letter-spacing: 0; }
  .page h2 { margin: 18px 0 6px; font-size: 13px; line-height: normal; letter-spacing: 0;
       border-bottom: 1px solid var(--line); padding-bottom: 3px; }
  .page h3 { margin: 14px 0 4px; font-size: 12px; line-height: normal; }
  .page p { max-width: none; }
  .sub { color: var(--muted); font-size: 11px; margin: 0 0 10px; }
  .page table { border-collapse: collapse; width: 100%; font-size: 10px; }
  .page th, .page td { border: 1px solid var(--line); padding: 3px 5px; text-align: left; }
  .page th { background: var(--line-soft); font-size: 9px; font-weight: 600; color: var(--ink-2); }
  thead { display: table-header-group; }
  .page table { page-break-inside: avoid; }
  td.n, th.n { text-align: center; font-variant-numeric: tabular-nums; }
  .h2h td { text-align: center; font-size: 9px; }
  .h2h td.self { background: var(--ink-2); }
  .h2h td.win { background: var(--green-wash); }
  .h2h td.loss { background: #f8d7da; }
  .h2h th.side { text-align: left; font-size: 9px; white-space: nowrap; }
  .h2h .date { color: var(--muted); }
  .page .note { font-size: 9px; margin: 4px 0 0; }
  .completeness { border: 1px solid var(--line); background: var(--paper); padding: 8px 10px;
                  margin: 10px 0; font-size: 10px; }
  .completeness b { font-size: 11px; }
  .page .tag { font-size: 8px; line-height: 1.5; vertical-align: 1px; }
  .bracket-slot { border: 1px solid var(--line); height: 20px; margin: 3px 0; padding: 2px 4px;
                  font-size: 9px; color: var(--muted); }
"""

MONTHS = ["Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.",
          "Oct.", "Nov.", "Dec."]


def ap_date(iso: str) -> str:
    """'2026-04-14' as AP style writes it in a heading: 'April 14'."""
    try:
        _, m, d = (int(x) for x in str(iso)[:10].split("-"))
        return f"{MONTHS[m - 1]} {d}"
    except (ValueError, IndexError):
        return str(iso)


def masthead(root: str) -> str:
    """The site masthead. `root` is the path back to public/ from the page."""
    return f"""<header class="masthead">
  <div class="wrap">
    <a class="brand" href="/">Oregon Tennis Power Index</a>
    <nav aria-label="Main">
      <a href="/">Rankings</a>
      <a href="{root}weekly-rankings.html">Weekly rankings</a>
      <a href="{root}methodology.html">Methodology</a>
      <a href="/matchbook">Matchbook</a>
      <a href="/tools">Tools</a>
    </nav>
  </div>
</header>"""


def footer(root: str) -> str:
    return f"""<footer class="site-foot">
  <div class="wrap cluster">
    <span class="push"></span>
    <a href="{root}changelog.html">Changelog</a>
  </div>
</footer>"""


ROOT_FROM_PACKET = "../../"


def render_standings(teams: list[dict]) -> str:
    rows = []
    for i, t in enumerate(teams, 1):
        rows.append(
            f"<tr><td class='n'>{i}</td><td>{esc(t['school_name'])}</td>"
            f"<td class='n'>{esc(t.get('league_record') or '')}</td>"
            f"<td class='n'>{esc(t.get('record') or '')}</td>"
            f"<td class='n'>{esc(t.get('total_flights_won'))}&ndash;"
            f"{esc((t.get('total_flights_played') or 0) - (t.get('total_flights_won') or 0))}</td>"
            f"<td class='n'>{t.get('power_index', 0):.4f}</td>"
            f"<td class='n'>{esc(t.get('rank') if t.get('rank') is not None else 'NR')}</td>"
            f"<td class='n'>{esc(t.get('class_rank') if t.get('class_rank') is not None else 'NR')}</td>"
            "</tr>")
    return (
        "<div class='scroll'><table><thead><tr><th class='n'>#</th><th>School</th><th class='n'>League</th>"
        "<th class='n'>Overall</th><th class='n'>Flights</th><th class='n'>Power Index</th>"
        "<th class='n'>State</th><th class='n'>Class</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
        "<p class='note'>League standings are ordered by Power Index. "
        "&ldquo;NR&rdquo; means fewer than three duals played, which is not enough "
        "to support a rank.</p>")


def short_name(name: str) -> str:
    """A grid-column-width name that still reads as the school.

    Truncating at a fixed width gives "RIVERSIDE (WES" and "TRINITY ACADEM".
    Dropping the parenthetical and cutting at a word boundary keeps it legible,
    which matters on a page someone reads across a table.
    """
    name = re.sub(r"\s*\(.*?\)", "", name).strip()
    if len(name) <= 18:
        return name
    words = name.split()
    out = words[0]
    for w in words[1:]:
        if len(out) + 1 + len(w) > 18:
            break
        out += " " + w
    return out[:18].rstrip()


def render_h2h(teams: list[dict], duals: list[dict]) -> str:
    ids = [t["school_id"] for t in teams]
    short = {t["school_id"]: short_name(t["school_name"]) for t in teams}

    played: dict[tuple[int, int], list[dict]] = defaultdict(list)
    for meet in duals:
        a, b = meet["_pair"]
        played[(a, b)].append(meet)

    header = "".join(f"<th class='n'>{esc(short[i])}</th>" for i in ids)
    rows = []
    for a in ids:
        cells = []
        for b in ids:
            if a == b:
                cells.append("<td class='self'></td>")
                continue
            meets = played.get((min(a, b), max(a, b)), [])
            if not meets:
                cells.append("<td>&middot;</td>")
                continue
            parts, kind = [], ""
            for meet in meets:
                scores = meet_scores(meet)
                mine, theirs = scores.get(a), scores.get(b)
                if mine is None or theirs is None:
                    continue
                kind = "win" if mine > theirs else ("loss" if mine < theirs else "")
                parts.append(f"{mine}&ndash;{theirs}<br><span class='date'>"
                             f"{esc(meet['_date'][5:])}</span>")
            cells.append(f"<td class='{kind}'>{'<hr>'.join(parts) or '&middot;'}</td>")
        rows.append(f"<tr><th class='side'>{esc(short[a])}</th>{''.join(cells)}</tr>")

    return (
        f"<div class='scroll'><table class='h2h'><thead><tr><th class='side'></th>{header}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
        "<p class='note'>Read across: the row team's flight score first. "
        "Green is a win for the row team. A dot means the two have not met.</p>")


def render_team_page(team: dict, ladder: dict | None, duals: list[dict]) -> str:
    fb = team.get("flight_breakdown") or {}
    flight_rows = "".join(
        f"<tr><td>{SLOT_LABEL[s]}</td>"
        f"<td class='n'>{'&mdash;' if fb.get(s) is None else f'{fb[s]:.0f}%'}</td></tr>"
        for s in SLOTS)

    if ladder and ladder.get("ladder"):
        source = ("<span class='tag ok'>Coach ladder</span>"
                  if ladder.get("coach_submitted") else
                  "<span class='tag'>Data-derived order</span>")
        ladder_rows = "".join(
            f"<tr><td class='n'>{i}</td><td>{esc(p['name'])}</td>"
            f"<td class='n'>{esc(p.get('grade') or '')}</td>"
            f"<td class='n'>{esc(SLOT_LABEL.get(p.get('primary'), ''))}</td>"
            f"<td class='n'>{p['rec'][0]}&ndash;{p['rec'][1]}</td></tr>"
            for i, p in enumerate(ladder["ladder"][:14], 1))
        ladder_html = (
            f"<h3>Ladder {source}</h3>"
            "<table><thead><tr><th class='n'>#</th><th>Player</th><th class='n'>Grade</th>"
            "<th class='n'>Usual</th><th class='n'>Record</th></tr></thead>"
            f"<tbody>{ladder_rows}</tbody></table>")
    else:
        ladder_html = ("<h3>Ladder</h3><p class='note'>No ladder on file for this "
                       "team. Coaches submit one from the Lineups tool.</p>")

    results = "".join(
        f"<tr><td>{esc(meet['_date'])}</td>"
        f"<td>{esc(opponent_name(meet, team['school_id']))}</td>"
        f"<td class='n'>{esc(meet_scores(meet).get(team['school_id']))}&ndash;"
        f"{esc(next(v for k, v in meet_scores(meet).items() if k != team['school_id']))}</td>"
        f"<td class='n'>{source_tag(meet)}</td></tr>"
        for meet in duals if team["school_id"] in meet["_pair"])

    return f"""
    <div class="page">
      <h1>{esc(team['school_name'])}</h1>
      <p class="sub">{esc(team.get('classification'))}, {esc(team.get('league'))}<br>
        {esc(team.get('record'))} overall, {esc(team.get('league_record'))} in league,
        Power Index {team.get('power_index', 0):.4f}</p>

      <h3>Flight win rate</h3>
      <table style="width:45%"><thead><tr><th>Position</th><th class='n'>Won</th></tr></thead>
        <tbody>{flight_rows}</tbody></table>
      <p class="note">A dash means the position was not contested this season.</p>

      {ladder_html}

      <h3>League results</h3>
      <div class="scroll"><table><thead><tr><th>Date</th><th>Opponent</th><th class='n'>Score</th>
        <th class='n'>Source</th></tr></thead><tbody>{results}</tbody></table></div>
    </div>"""


def opponent_name(meet: dict, school_id: int) -> str:
    for side in ("winners", "losers"):
        for s in (meet.get("schools") or {}).get(side) or []:
            if s.get("id") != school_id:
                return s.get("name") or ""
    return ""


def source_tag(meet: dict) -> str:
    if meet.get("contested"):
        return "<span class='tag error'>Disputed</span>"
    if meet.get("source") == "entered":
        return "<span class='tag ok'>Coach</span>"
    return "<span class='tag'>Imported</span>"


def render_scorecards(duals: list[dict]) -> str:
    """Every league dual as a printed card. This is what gets marked up."""
    cards = []
    for meet in duals:
        rows = []
        for match_type in ("Singles", "Doubles"):
            for line in sorted((meet.get("matches") or {}).get(match_type, []) or [],
                               key=lambda x: str(x.get("flight"))):
                slot = f"{match_type[0]}{line.get('flight')}"
                teams = line.get("matchTeams") or []
                names = []
                for t in teams:
                    names.append(" / ".join(
                        f"{(p.get('firstName') or '').strip()} {(p.get('lastName') or '').strip()}".strip()
                        for p in t.get("players") or []) or "&mdash;")
                score = ""
                if len(teams) == 2:
                    a, b = teams[0].get("id"), teams[1].get("id")
                    parts = []
                    for s in sorted(line.get("sets") or [], key=lambda x: x.get("number") or 0):
                        ga, gb = s.get(str(a)), s.get(str(b))
                        if ga is None or gb is None:
                            continue
                        seg = f"{ga}-{gb}"
                        if s.get("tie") is not None:
                            seg += f"({s['tie']})"
                        parts.append(seg)
                    score = ", ".join(parts)
                rows.append(
                    f"<tr><td>{esc(SLOT_LABEL.get(slot, slot))}</td>"
                    f"<td>{names[0] if names else ''}</td>"
                    f"<td>{names[1] if len(names) > 1 else ''}</td>"
                    f"<td class='n'>{esc(score)}</td></tr>")

        scores = meet_scores(meet)
        title = " vs ".join(
            f"{s.get('name')} {s.get('score')}"
            for side in ("winners", "losers")
            for s in (meet.get("schools") or {}).get(side) or [])
        cards.append(
            f"<h3>{esc(ap_date(meet['_date']))}: {esc(title)} {source_tag(meet)}</h3>"
            "<table><thead><tr><th>Flight</th><th>Home</th><th>Away</th>"
            "<th class='n'>Score</th></tr></thead>"
            f"<tbody>{''.join(rows) or '<tr><td colspan=4>No flight detail recorded.</td></tr>'}"
            "</tbody></table>")
        if not scores:
            continue
    return "".join(cards)


def render_bracket(teams: list[dict]) -> str:
    """A blank bracket seeded off the standings, for the room to fill in."""
    seeds = teams[:8]
    slots = "".join(
        f"<div class='bracket-slot'>{i}. {esc(t['school_name'])}</div>"
        for i, t in enumerate(seeds, 1))
    blanks = "".join("<div class='bracket-slot'>&nbsp;</div>" for _ in range(max(0, len(seeds) - 1)))
    return (f"<div style='display:flex;gap:24px'>"
            f"<div style='flex:1'><h3>Seeds</h3>{slots}</div>"
            f"<div style='flex:1'><h3>Draw</h3>{blanks}</div></div>"
            "<p class='note'>Seeds follow the Power Index order above. The draw is "
            "left blank for the committee.</p>")


def build_league(year: int, league: str, gender_id: int, entries: list[dict]) -> str | None:
    teams = sorted(
        [e for e in entries if e["league"] == league and e["gender"] == GENDERS[gender_id]],
        key=lambda e: (e["rank"] is None, e["rank"] if e["rank"] is not None else 999))
    if len(teams) < 2:
        return None

    school_ids = {t["school_id"] for t in teams}
    duals = load_duals(year, gender_id, school_ids)

    entered = sum(1 for m in duals if m.get("source") == "entered")
    contested = sum(1 for m in duals if m.get("contested"))
    # Count pairings met rather than duals against an expected total: leagues
    # play home-and-away, so a single round-robin is a floor, not a target, and
    # "57 of 55" reads like the page is broken.
    pairs_met = len({m["_pair"] for m in duals})
    total_pairs = len(teams) * (len(teams) - 1) // 2
    unmet = total_pairs - pairs_met
    completeness = (
        f"<div class='completeness'><b>{len(duals)}</b> league duals on file. "
        f"{pairs_met} of {total_pairs} pairings have met"
        + (f", {unmet} still to play" if unmet > 0 else "")
        + f". {entered} reported by coaches, {len(duals) - entered} imported"
        + (f", <b>{contested} disputed</b>" if contested else "")
        + ".<br>A disputed result still counts. It's flagged so the committee "
          "knows to check it.</div>")

    team_pages = "".join(
        render_team_page(t, load_ladder(year, gender_id, t["school_id"]), duals)
        for t in teams)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(league)} {GENDERS[gender_id].lower()} seeding packet, {year} - Oregon Tennis Power Index</title>
{social_tags(f'{league} {GENDERS[gender_id].lower()} seeding packet, {year}', f'The {year} {league} {GENDERS[gender_id].lower()} tennis seeding packet: standings, head-to-head results and rankings for each team.', f'/seeding/{year}/{slugify(league, GENDERS[gender_id])}.html')}
<link rel="stylesheet" href="{ROOT_FROM_PACKET}css/site.css">
<style>{STYLE}</style>
</head>
<body>
{masthead(ROOT_FROM_PACKET)}
<div class="toolbar no-print">
  <div class="wrap controls">
    <button class="btn primary" onclick="window.print()">Print</button>
    <a href="index.html">All packets</a>
    <a href="{ROOT_FROM_PACKET}coach.html">Report results</a>
  </div>
</div>

<main class="wrap page-print">
<div class="page">
  <h1>{esc(league)} {GENDERS[gender_id].lower()}</h1>
  <p class="sub">{year} seeding packet, {esc(teams[0].get('classification'))}</p>
  {completeness}
  <h2>Standings</h2>
  {render_standings(teams)}
  <h2>Head to head</h2>
  {render_h2h(teams, duals)}
  <h2>Bracket</h2>
  {render_bracket(teams)}
</div>

{team_pages}

<div class="page">
  <h1>Scorecards</h1>
  <p class="sub">Every league dual, flight by flight.</p>
  {render_scorecards(duals)}
</div>
</main>
{footer(ROOT_FROM_PACKET)}
</body>
</html>"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--league", help="build one league only")
    args = ap.parse_args(argv)

    entries = load_rankings(args.year)
    if not entries:
        print(f"No ranking entries for {args.year}; nothing to build.")
        return 0

    out_dir = os.path.join(OUT_ROOT, str(args.year))
    os.makedirs(out_dir, exist_ok=True)

    leagues = sorted({e["league"] for e in entries if e.get("league")})
    if args.league:
        leagues = [l for l in leagues if l == args.league]
        if not leagues:
            print(f"No league named {args.league!r} in {args.year}", file=sys.stderr)
            return 1

    built = []
    for league in leagues:
        for gender_id in (1, 2):
            page = build_league(args.year, league, gender_id, entries)
            if not page:
                continue
            slug = slugify(league, GENDERS[gender_id])
            path = os.path.join(out_dir, f"{slug}.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(page)
            built.append((league, GENDERS[gender_id], f"{slug}.html"))

    index_rows = "".join(
        f"<tr><td><a href='{esc(href)}'>{esc(l)}</a></td><td>{esc(g)}</td></tr>"
        for l, g, href in built)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{args.year} seeding packets - Oregon Tennis Power Index</title>
{social_tags(f'{args.year} Oregon high school tennis seeding packets', f'League seeding packets for Oregon high school boys and girls tennis, {args.year}.', f'/seeding/{args.year}/')}
<link rel="stylesheet" href="{ROOT_FROM_PACKET}css/site.css"></head>
<body>
{masthead(ROOT_FROM_PACKET)}
<main class="wrap page-data">
<div class="page-head">
<h1>{args.year} seeding packets</h1>
</div>
<div class="panel"><div class="scroll">
<table class="table"><thead><tr><th>League</th><th>Gender</th></tr></thead>
<tbody>{index_rows}</tbody></table>
</div></div>
</main>
{footer(ROOT_FROM_PACKET)}
</body></html>""")

    print(f"seeding packets: wrote {len(built)} league pages to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
