# Changelog

## 2026-12-31

### Changed: Type, color, wording and accessibility

- The coach dashboard no longer scrolls sideways on a phone.
- Text uses one scale of seven sizes. Nothing on screen is under 14px except
  the small tiebreak number beside a set.
- Interface color is down to two systems. Navy covers text, links and
  selection. Orange marks the main action.
- The rankings and weekly rankings have their original tables back:
  classification, top three and value colors, sort arrows, the head-to-head
  knot and the Sort by buttons. The rankings title is Oregon Tennis Power
  Index in Margo and Marcel, with the tennis ball.
- Weekly rankings and the selection board sort with the keyboard.
- Messages say what happened and what to do next.
- After a flight is saved, the keyboard returns to that flight.

### Changed: One header, one look and one record format

Every page has the same header: Scoreboard, Teams, Standings, Rankings and
Report a match. The rankings home page uses it too.

- Records print as (5-4-1), or (5-4) with no ties, everywhere.
- The scoreboard shows stacked score boxes in a column per conference. The
  date and filters are in the address, so a view can be shared.
- Standings are their own page, with every conference side by side. Teams with
  equal records share a place, marked T.
- Teams is a sortable directory.
- The coach page is the Coach dashboard: Needs action, All matches and Match
  history, with the next step named on each match.
- The match page shows which step the match is on, who acts next and what
  happens after. A score the away coach changed is marked with the score first
  reported.
- The rankings page links each school to its team page, and the conference
  menu follows the classification.

## 2026-12-30

### Changed: Oregon Matchbook on every page

The wordmark on every Matchbook page is now Oregon Matchbook, set in Barlow
Condensed from the Oregon Matchbook design system, with the lit
tennis ball beside it. Page titles, link previews and the home screen app name say
ORMatchbook; the full name, Oregon Matchbook, is the site name in link
previews. The Heilo wordmark is retired.

### Changed: Scoreboard filters in view

Gender, classification and conference are dropdowns under the date strip
instead of a Filters button that hid them. The conference list follows the
classification: pick 4A/3A/2A/1A and it shows the five special districts;
with no classification picked it lists every conference grouped by
classification. A conference that no longer fits the classification clears
itself.

### Changed: The coach home and roster pages match the match page

Same type, colors and tables as the scorecard. The roster has Players and
Archived tabs and an Add player dialog with the returning player link and
the paste a whole roster option inside it. Archive replaces Deactivate; a
player with no results can also be deleted (new `DELETE
/api/roster/player/<id>`, refused with a sentence when the player has
results). The demo team is drawn at random from the statewide directory the
first time the demo seeds on a device, with opponents from the same league,
instead of one fixed school.

### Changed: The match page is a box score

The match page shows the two schools and the total, then one card per flight
in the layout college athletics sites use for a dual: set numbers as column
heads, the winner's row tinted with a triangle, tiebreak points as
superscripts, UF for an unfinished set. The coach's own team is the top line
of every card. Tapping a card opens its dialog: the players, the games in
each set, how it ended, a note. A player who is not on the roster can be
added from that dialog and joins the roster when the flight is saved.

One primary button sits under the total. While something is missing it
names what: Finish 5 flights, Assign 3 slots. Pressing it opens the first
flight that needs attention. Once nothing is missing it reads Post result or
Approve result. The team total is calculated from the flights.

Every change saves to the match's worksheet at once; the line under the
total says Saving, Saved or Not saved. The scoring grid this replaces, its
keyboard entry and its stylesheet are removed. Drafts saved in it still open,
since both pages use the same worksheet cells.

## 2026-12-17

### Changed: Less repetition in Matchbook and the methodology

The report screen lists each discipline's flights in one table, with the team
names, score and result as column headings instead of on every flight. The
Matchbook home page and the coach page drop headings and links that repeated
the text or the menu. The methodology page states the Power Index formula
once, defines each rating once and drops two FAQ answers covered above them.
The 2026 formula under Earlier rules now shows the 2026 weights.

### Changed: Match reporting in Matchbook

**What:** A match goes from report to final in up to three steps. There are no
disputes.

1. The home team reports the match. The home coach may leave the away
   team's players blank.
2. The away team reviews it. The away coach adds their players and checks the
   scores. Approving makes the result final.
3. If the away coach changes a score, the home coach approves the change. Then
   the result is final.

After that, only the site administrator can change a result. The away coach
can't change the home team's players or which flights were played.

Each flight has a winner and a score, and the score is written winner first,
as tennis scores are. A flight's result is Completed, Retired, Default or
Forfeit. A retired match can end in the middle of a set. Coaches report only
the flights they played; blank flights are left out, and two teams can agree
to play a smaller lineup. The page points out a gap, such as No. 3 singles
played with No. 2 singles blank, but doesn't block it.

The site is Home, Away or Neutral. At a neutral site, either coach can report
the match.

Coaches can add a player from the report screen. Choose **Add a player** in
any player list and enter a first name, last name and grade.

The Matchbook home page, the coach page and the report screen were
redesigned on the site grid, and their wording follows AP style. The
"Disputed" label is gone from the scoreboard and the seeding packets. "Home"
is gone from the Matchbook menu; the wordmark links home.

**Why:** Most results are right the first time, and a wrong score is fixed by
the coach who saw it.

### Changed: Match reporting is behind a password

**What:** The Matchbook reporting pages (`coach`, `coach-dual`,
`coach-inbox`, `coach-roster`) and the sign-in request ask for a password
before anything else. The password is the `MATCHBOOK_PASSWORD` environment
variable in Netlify, or `TOOLS_PASSWORD` if that is not set. The scoreboard,
team, match and player pages stay public.

**Why:** Matchbook reporting is limited to the leagues in the 2027 pilot.

### Changed: Candle ball favicon

The candle ball is now the favicon and home-screen icon across the site. The
"High school tennis" label next to the Matchbook wordmark is gone.

### Changed: Oregon Scorebook is now Matchbook

**What:** The score reporting pages are now called Matchbook, with a new
wordmark set in Heilo Champion Slant beside a new mark, a lit candle tennis ball. The landing page moved from
`scorebook.html` to `matchbook.html`; the old addresses redirect. Page
descriptions and link previews describe it as match recordkeeping for Oregon
high school tennis, with a new card image, `matchbook-social.png`. Matchbook
is a tab in the main site navigation, ahead of Tools.

**Why:** Matchbook will be piloted with several OSAA leagues in 2027.

### Changed: Methodology page order

**What:** The methodology page opens with who makes the rankings, then the
changes for 2027, then how the rankings work. A new "What is this site built
with?" section lists the tech stack. The head-to-head rules used through
2025 and the history of the Power Index formula are folded into a closed
"Earlier rules and formulas" section at the end; links to them open it.

### Added: Who makes these rankings

The methodology page ends with a section on who maintains the rankings and
how to get in touch.

### Removed: Model dropdown and Legacy (RPI) view

**What:** The rankings table no longer has a Model dropdown, and the Legacy
(RPI) view of the 2026 rankings is gone, along with its fields in
`processed_rankings.json` (`power_index_legacy`, `rank_legacy`,
`class_rank_legacy`). The table always shows the current Power Index.
Rankings for 2021 through 2025 and the April 2026 weekly snapshots, which
used the earlier formula, are unchanged.

### Removed: QWS model

**What:** The experimental QWS (quality-weighted) Power Index is no longer
computed or shown. It's gone from the model picker, the methodology page and
`processed_rankings.json` (`power_index_qws`, `apr_qws`, `qws_iterations`,
`rank_qws`, `class_rank_qws`). TOSS stays the primary model and Legacy stays
for reference.

**Why:** TOSS predicted results better and its rankings held up better when
checked by eye.

### Added: A password in front of the committee tools and lineup validator

**What:** `/tools`, linked as Tools in the header on every site page, lists
the committee packets, chair tools, selection board and team playoff lineup
validator. Those pages, and the playoff lineup admin
page, now ask for a password first. A sharing link, any of those pages with
`?key=PASSWORD`, lets someone in without typing it. Once in, a visitor stays
in for 90 days. The rankings, weekly rankings and the rest of the site stay
public.

**Why:** The tools work, but they aren't for the public yet. The password
keeps people from wandering in while still letting the site's owner share
them.

**Impact:** The password is the `TOOLS_PASSWORD` environment variable in
Netlify. Until it is set, the pages stay open. Changing it signs everyone
out. The gate is a Netlify edge function,
`netlify/edge-functions/tools-gate.js`. It keeps casual visitors out; it is
not account security, and the data files the pages read stay public.

## 2026-12-16

### Added: Projected rank column

**What:** The rankings table has a Projected rank column, our best guess at
how strong each team is right now. It blends each team's Power Index with
last season's: last season counts as much as three duals and is carried over
at 80% of its distance from average. It doesn't change Power rank, Power
Index, head-to-head moves or seeding.

**Why:** Early-season rankings rest on two or three duals. In backtests over
2022-2026, the team with the better Projected rank on March 31 won 81.9% of
later duals, against 76.8% for Power rank. `scripts/backtest_rankings.py
--projection` reproduces the numbers.

### Changed for 2027: Power Index weights are 55% APR, 30% FQI, 15% oGS

**What:** From the 2027 season the Power Index weights move from 65/25/10 to
55/30/15, putting more weight on flight results and games won. 2026 keeps
the weights it was published with.

**Why:** Ranking teams on duals before April 15 and checking the 3,720 duals
played after, 2022-2026, the higher-ranked team won 84.7% of them with the
new weights and 84.1% with the old, better in four of five seasons.

### Added: Backtest script

`scripts/backtest_rankings.py` ranks teams on duals played before a cutoff
date and reports how often the higher-ranked team won the duals after. Run
it before and after any change to the formula.

### Changed for 2027: Losses to stronger teams count less; league-depth adjustment removed

**What:** From the 2027 season, each loss is discounted by how strong the
opponent was. A loss to the top-rated team counts as a quarter of a loss, a loss
to the lowest-rated team counts in full, and every other loss falls in
between in proportion to the opponent's place in the first-pass APR order.
This applies to the winning percentages APR uses (the team's own and its
opponents'). Wins and ties count in full, and the displayed record is
unchanged. It is the same rule as the college sim's. The league-depth
adjustment to opponents' winning percentage is not used from 2027 on.
The 2026 and earlier rankings are unchanged.

**Why:** A loss counted the same whether it came against the No. 1 team or
the last-place one, so teams in deep leagues that lost only to better teams
fell far below teams they would likely beat. Sunset and Mountainside boys
were 28th and 29th in 2026 after losing only to top-12 teams. Because the
discount depends on who beat you, a team in a strong league, which loses to
stronger teams, gets more of its losses forgiven than a team in a weaker one.
The league-depth adjustment lowered a team's strength of schedule because of
the league its opponents play in, and RPI already accounts for schedule
through opponents' records.

**How the strength was chosen:** For each season from 2022 to 2026, teams
were ranked on duals played before April 15, then checked against the 3,720
duals played after. The higher-ranked team won 82.9% of them under the old
formula and 83.5% with a loss to the top team counted as a quarter of a
loss. Forgiving losses to the top team entirely did no better and was less
consistent from year to year. On 2026 data, Sunset and Mountainside boys
would move from 28th and 29th to 18th and 19th, and no team with a .500 or
worse record reaches the top 25. The 2026 rankings themselves are not
changed.

### Changed: Public Sans for all text

**What:** Headings and body text on every page use Public Sans, served from
`fonts/public-sans/`, in place of each device's system font. The type scale
in `css/site.css` is unchanged.

### Fixed: Link previews and page descriptions

**Problem:** The home page's link preview pointed at an image that was never
published, so shared links showed no picture. Most other site pages had no
description or preview tags at all.

**Fix:** Every page has a description and a link preview card. Site pages use
a new card image, `og-card.png`, with the OPI mark and the site name; the
Oregon Scorebook pages keep their own card. The tags come from
`site_meta.py`, which the page generators share.

### Changed: The site is named Oregon Tennis Power Index

**What:** The site's name is now Oregon Tennis Power Index, in the page
header, browser tabs, packets and the sign-in and reminder emails. The home
page's browser title and link preview say what the page is: Oregon High
School Tennis Rankings & Match Log. The address is still oregontennis.org. The Oregon Scorebook pages
keep their name. OPI is the short name; the methodology page spells it
out. The header wordmark is a tennis ball beside the name set in Margo and
Marcel, and the same ball, on the site green, is the browser-tab and
home-screen icon. The ball comes from Phosphor Icons (MIT license).

**Why:** "Oregon High School Tennis Rankings" read like a name for the OSAA's
rankings. The new name matches the Power Index the site is built on.

### Added: OSAA numbers, for reference

**What:** The rankings table ends with three columns from the OSAA's
method, grouped under "OSAA rank" and set apart from this site's own
numbers. Average is the average of a team's RPI rank and Colley rank within
its classification; lower is better. RPI and Colley are the two ratings
behind it; higher is better. All three sort. Point at a number, or tab to
it, to see the team's rank on that measure. Every season from 2021 has them.

This site's columns come first and still set the order: Power rank, School,
Class rank, Power Index, APR and FQI. "State rank" is now "Power rank," so
it isn't taken for an OSAA ranking.

Every column heading except School has a short explanation that opens on
hover, keyboard focus or tap. On a phone it sits along the bottom of the
screen.

**Why:** The OSAA's method is likely to be the primary measure for the team
playoffs. It is shown for comparison. The site ranks by the Power Index.

**Impact:** Each team in `processed_rankings.json` gains `osaa_rank`,
`osaa_rpi`, `osaa_rpi_rank`, `osaa_colley` and `osaa_colley_rank`. The
method is the one already used in the committee packets. It is described
under "OSAA numbers" on the methodology page.

## 2026-12-15

### Changed: Head-to-head and playoff rules

**What:** A team is ranked just above a team it beat when the two are in the
same classification, it won the season series outright, its winning
percentage is at least as good, and their Power Indexes are within 0.05. A
split series changes nothing, and results that run in a circle move nobody.
This is a 2027 rule that replaces the league and statewide tiebreakers. It
has been applied retroactively to the 2026 rankings. From 2027, playoff duals are left out of
the rankings until the championship is over, then one final ranking counts
them.

**Why:** The old tiebreakers favored league wins, left nonleague winners
behind teams they beat, and could lift a team with a losing record far up
the table on one result.

**Impact:** The 2026 rankings change: 80 boys teams and 93
girls teams have a new rank. Rankings for 2021 through 2025 are unchanged.
Pages built from the 2026 rankings (team pages, seeding and committee
packets) are rebuilt. To publish a year's final ranking, add the year to
`POSTSEASON_FINAL_RELEASED` in `generate_site.py`. The rule is described
under "Changes for 2027" on the methodology page.

### Fixed: The rankings table ignored head-to-head

**Problem:** With TOSS as the primary model, the State rank and Class rank
columns on the rankings table showed a plain Power Index sort. A team moved
up by head-to-head got the 🪢 mark but kept its old number. Team pages and
the seeding and committee packets already used the head-to-head rank.

**Fix:** The table shows the published rank, head-to-head included, for the
primary model. The other models still show a plain Power Index sort.

### Changed: Class label sits beside the school name

**What:** The rankings table no longer has a Class column. The colored class
label follows the school name.

### Changed: The rankings table is the home page again

**What:** oregontennis.org opens on the rankings table, as it did before
Dec. 14. The separate home page is gone and `rankings.html` redirects to
the home page. The table is tighter, classification labels are colored
(6A blue, 5A purple, 4A/3A/2A/1A green), the top three ranks are gold, grey
and bronze, Power Index is blue, APR and FQI are green, rows are striped, and
the filters sit in one compact bar. The page background is white. Weekly
rankings has boxed week buttons, centered Boys and Girls buttons and the
weekly report in a card. No page links to the lineup pages for now; they
still open by direct link.

**Why:** The home page put the rankings a click away, and the restyle took
out the color and density that made the table easy to scan.

### Added: Team playoff lineup submission

**What:** A coach whose team is in the state team playoffs submits one lineup
for the whole playoffs on the lineup validator: No. 1-4 singles and No. 1-4
doubles. Only a lineup that passes every rule is saved. The OSAA sets one
deadline. Until then a coach can change the lineup; after it only an
administrator can. `playoff-lineups.html` lists every team, shows who hasn't
submitted, prints one school per page, and lets an administrator set the
deadline and correct coach emails.

**Why:** The OSAA asked to collect playoff lineups through the validator and
lock them when the championships start.

**Impact:** Coaches get an email when their team's field is finalized, the
day before the deadline and on the deadline day. Coach emails are the ones
used for score reporting. Three new tables: `playoff_lineup`,
`playoff_email` and `playoff_deadline`.

### Changed: Lineup rules for short teams and absences

**What:** A team with seven players plays three singles and two doubles; a
team with six plays four singles and one doubles. Five or fewer can't field a
lineup. An absent player no longer moves everyone below up a spot: players
keep their ladder numbers and the other rules still apply.

**Why:** The validator refused lineups below eight players and renumbered the
ladder around absences. Neither matched the rules.

## 2026-12-14

### Changed: Every page uses the site's own stylesheet

**What:** All pages now share `css/site.css`: one font, one type scale, a
responsive grid, and page types for reading pages, big tables, team and
player profiles, tools and print packets. Bootstrap is gone. The Scorebook
pages keep the name Oregon Scorebook but use the same green look through
`css/brand.css`, which now loads `site.css`. The site name in the header is
now Oregon High School Tennis Rankings.

**Why:** Pages had three different looks: Bootstrap on the rankings pages,
the brown and gold Scorebook palette, and one-off styles on the tools.

**Impact:** Copy across the site follows AP style: sentence-case headings,
"No. 3" for ranks, no serial comma. Repeated and filler text is cut, with no
facts removed. Two match card bugs are fixed: the tiebreak line showed
"undefined," and a girls team page could open the boys card from the same
day. Three seeding packets print one page longer because their
head-to-head grid now prints at full size instead of shrunk to fit.

### Added: A home page

**What:** oregontennis.org now opens on a home page instead of the full
rankings table. It shows whether the season is on or over, has a school
finder, and lists the top five teams in each classification for girls and boys, each
expandable to the full list. The full table moved to `rankings.html`.

**Why:** The table assumed every visitor already knew the site. A first-time
visitor got 11 columns of terms with no explanation.

**Impact:** The home page reads `data/home.json`, about 40 KB, which
`generate_site.py` writes alongside the 4.5 MB `processed_rankings.json`.
Links that said "Rankings" across the site now go to `rankings.html`, and old
links with `?view=` redirect there. The playoff simulator tab is hidden for
now. The home page uses `css/site.css`, the site's own stylesheet with a type
scale and a responsive grid, and no framework.

## 2026-12-10

### Added: Chair tools for the state team tournament

**What:** `committee-chair.html`, where the chair the OSAA appoints for each
classification works through four steps, for boys and girls:

1. Confirm each league's automatic qualifier and how it was decided (league
   record, league tournament, tiebreaker, or another reason with a note). Each
   league starts with the champion its standings point to.
2. Set the teams in the at-large packet: add a team the default list leaves
   out, or remove one it includes.
3. Record the at-large picks, up to the number of at-large bids.
4. Finalize the field. That publishes the picks and opens the bracketing
   packet. A chair can reopen selection if something changes.

Site administrators add chairs on the same page. Chairs sign in with the same
emailed link coaches use, and the coach page links them to the chair tools.

**Why:** Packets can't go to a committee until the system knows who the
automatic qualifiers are, and the people who know that are the OSAA's chairs,
not the standings and not a file in this repository.

**Impact:** Confirmed qualifiers show up right away on the selection board and
in both packets, without waiting for a site rebuild. At-large picks stay
private to the chair until the field is final. Every change goes to the audit
log. `league_champions.csv` still works as before, and a chair's confirmation
takes precedence over it.

**To turn it on:** in Netlify, add a database and set `SESSION_SECRET`,
`ADMIN_EMAILS` and `RESEND_API_KEY`. The tables create themselves the first
time the site uses the database, so nobody runs SQL or scripts. An address in
`ADMIN_EMAILS` can sign in right away and add the chairs. The chair tools read
teams from the site's own committee data, so they don't need the coach
reporting data loaded.

### Changed: Team pages show each opponent's record and OSAA rank

The schedule on each team page now lists the opponent's record and its rank by
the OSAA's own ranking method, from the OSAA rankings FAQ: the average of a
team's RPI rank (35% winning percentage, 65% opponents' winning percentage)
and Colley rank (duals within one classification), ranked within its own
classification. Tennis results don't record the host, so every dual counts as
a neutral site. Teams from other classes used to show only their
classification; now they show their record and their rank in their own class,
which helps a committee judge a nonleague schedule. The page's state rank is
now the team's OSAA rank. Class rank and the Power Index stay as they were.

### Added: A demo of the chair tools

Until the site has a database, the chair tools run as a demo. Anyone can open
them without signing in, act as chair for any class, confirm champions, pick
the at-large teams and finalize the field. Their choices are saved only in
their browser, and the packets on that device show them, so the bracketing
packet opens with a real field. A note above the packet says the choices come
from the demo; it doesn't print. Add `?demo=1` to see the demo on a site that
has a database.

### Changed: The selection packet is now two packets

**At-large selection** covers the teams competing for at-large bids. The
automatic qualifiers appear in the comparison table and the head-to-head grid
for reference, but no longer get summary pages. **Bracketing** covers the
final field only: a summary page for every team, with its league and city, and
no suggested seeds. Both carry a draft notice until the chair has confirmed
every automatic qualifier or finalized the field.

### Added: Printable selection packet for the team tournament committee

**What:** `committee-packet.html` prints the season of every team in contention
for a state team-tournament bid, one class and gender at a time. A cover page
explains the numbers and lists the automatic qualifiers. Two landscape pages
compare the field: every contender side by side with its record against
automatic qualifiers and against the other contenders, then a head-to-head
grid of every meeting between them and the wins over automatic qualifiers by
teams without a bid. Then one page per team: record by tier of opponent, how
close its wins and losses were, win % at each line, and the full schedule. No
player names appear anywhere in the packet.

**Who is in it:** every automatic qualifier; the next teams by class rank, two
per at-large bid (`?depth=` changes that); and any other team that beat one of
those, with the win that put it there printed on its page. Field sizes are
those already set in `build_committee_data.py`: 12 in 6A, 8 in 5A and 4A-1A.

**Why:** The selection committee needs to read every contender's season on
paper and in one place. The selection board is built for clicking through;
this is built for printing and scrolling.

**Impact:** Rankings are unchanged. The committee data gains a per-dual `sets`
count. It is left empty for a dual whose set scores contradict its own line
winners in the source feed: 545 of 10,395 lines in 2026, across 216
of 1,858 duals.

## 2026-12-02

### Added: Playoff lineup validator

**What:** A tab on the Lineups page ("Lineup ✅") that checks a team tennis lineup
against the OSAA rules for the 2027 state championships. A coach picks a team,
fills in eight flights, and the tool says whether the lineup is valid and, if
not, what to change, naming the players and flights. It includes the
committee's four example lineups on the team's own ladder, absences, and the
short-lineup defaults. The rankings site links to it as "Playoff Lineup
Validator".

**Why:** The championships add a ladder-and-lineup rule to stop stacking. A rule
like that is only fair if every coach can check a lineup the same way before
submitting it.

**Impact:** Nothing changes for rankings or results. The validator reads the
rosters and ladders the Lineups page already has, saves nothing, and checks
against the rules the committee settled in December 2026. Earlier versions of
the rule that the tool compared side by side have been removed.

**Detail:** [Playoff Lineup Validator AAR](aar-playoff-lineup-validator.html).

## 2026-08-04

### Added: Coaches can report dual matches on the site

**What:** A reporting system where coaches sign in, keep a roster, and enter dual
match results directly. Entered results take precedence over the scraped
feed and flow into the rankings through the existing pipeline. The home coach files
a dual; the away coach confirms or disputes it.

**Why:** Every number on this site has been a read over somebody else's data,
which caps its quality at the quality of that feed. Oregon plays four singles and
four doubles, but fourth singles and fourth doubles do not come through the
source feed — only 64 and 70 of those lines exist in the entire 2026
season, against 2,879 duals that arrived as six flights. Two of a team's eight
positions are therefore missing from the record through no fault of the coaches
who played them. Reporting on the site is how those flights get counted.

**Impact:** Nothing changes for a team that never enters anything — the scrape
still populates it, and a build with no entered data leaves `data/` untouched.
No league is enrolled yet; entry is gated per team and the target is a 2027 beta.

**Detail:** [Coach Reporting AAR](aar-coach-reporting.html).

### Added: League seeding packets

**What:** A printable page per league at `seeding/<year>/`, holding the
standings, a head-to-head grid, a page per team with its eight-flight record and
submitted ladder, and every league dual as a scorecard. 32 league pages for 2026.

**Why:** District seeding committees print the season out and mark it up in the
room. Until now that meant screenshotting the rankings table.

### Fixed: Fourth doubles was missing from the ladder and position matrix

**Problem:** `build_lineup_data.py` capped doubles at 3D, so every appearance at
fourth doubles was dropped. Oregon's dual card is four singles and four doubles,
and `generate_site.py` has always weighted 4S and 4D at 0.10 — only the Lineups
tool was short a position. Fourth-flight data is scarce because the
source feed does not deliver it, not because the position isn't played;
the tool has to be ready for it either way.

**Impact:** In 2026 this hid 32 players from their team's ladder and position
matrix entirely, and left 94 more with incomplete records. Rankings were never
affected; the Power Index already counted those flights.

### Fixed: processed_rankings.json churned between machines

**Problem:** Ranked teams were emitted in rank order, but unranked (NR) teams
followed filesystem directory order, which differs between a local checkout and
the Actions runner. The committed artifact changed on rebuild with no value
changing.

**Fix:** The data glob is sorted. Two consecutive builds are now byte-identical,
which is also what makes it verifiable that a build with no coach-entered data
reproduces the published numbers exactly.

## 2026-04-26

### Changed: TOSS Power Index weights rebalanced to 65/25/10

**What:** The TOSS formula is now `0.65 × APR + 0.25 × FQI + 0.10 × oGS` (previously 0.40 / 0.40 / 0.20). Record-based APR is now the primary signal; FQI and oGS are secondary indicators of flight-level and game-level dominance rather than co-equal terms.

**Why:** The 40/40/20 split allowed a strong-flight, weaker-record team to outrank a stronger-record team — a 8-5-2 team with 8-0 / 7-1 wins could land ahead of an 8-2 team that won 5-3 / 6-2. FQI was never meant to be that big a share of the formula; rebalancing keeps its anti-stacking purpose intact while letting head-to-head record do the heavy lifting.

**Impact:** Reorders the 2026 table moderately. Biggest movers: an 8-2-0 6A team rising 17 spots into the top 10, an 11-3-0 team dropping out of the top 5, and several teams with dominant flight scores in shallow leagues sliding back. Historical seasons (2021–2025) use the legacy RPI formula and are unchanged.

### Fixed: Weekly composite rankings broke ties arbitrarily

**Problem:** When two or more teams had the same composite rank in the weekly computer rankings, their relative order was effectively dict insertion order — there was no defined tiebreaker, so a team with median rank 23 could land above a team at median 18 with the same composite. Affected every week's composite table since launch.

**Fix:** The weekly composite sort now applies tiebreakers in order: composite rank → median rank (ascending — more consistent placement wins) → main-site Power Index (descending) → school_id (deterministic fallback). Re-running Week 4 reorders 12 tied groups; the largest case is the three-way 20.2 tie that now resolves to median 18 → 21 → 23 instead of the previous reverse order.

### Added: Teams with fewer than 3 dual matches now display as "NR"

**What:** A team must have played at least 3 dual matches to receive a numeric state rank, class rank, or league rank. Teams below the threshold are emitted with all rank-style fields (`rank`, `class_rank`, `league_rank`, `rank_toss`, `rank_qws`, `rank_legacy`, and the matching `class_rank_*` variants) set to `null`, and the rankings table renders them as **NR**. They're also excluded from head-to-head swap eligibility, the class-average FQI baseline, and the playoff simulator's eligible field.

**Why:** A 1-match résumé is not enough signal to support a rank. Before the fix, a team with a single early-season win could appear at state rank #2 simply because their per-match average sat above everyone else's. The empirical-Bayes shrinkage on FQI/oGS already softened this for teams with 4–5 matches, but truly tiny samples (1–2 matches) still don't belong on a ranked list at all.

**Impact:** 2026 currently has 0 boys teams and 1 girls team marked NR. Across the 2021–2026 archive 30 historical entries flip from numeric to NR, all with 0–2 dual matches. Numeric metrics (APR, FQI, PI, record, etc.) are still computed and emitted on NR entries so they reappear with a rank as soon as match #3 is played. Threshold is `MIN_RANKED_MATCHES = 3` in `generate_site.py`.

### Changed: TOSS FQI and oGS now apply empirical-Bayes shrinkage

**Problem:** Both opponent-weighted components in the TOSS Power Index — FQI (flight quality) and oGS (game share) — were a straight per-match arithmetic mean with no sample-size adjustment. A team that played five lopsided wins early in the season could land above a team with twelve matches and a couple of competitive losses, because the small-sample team's per-match average had nothing pulling it back toward a league baseline. The reported case had a 4-1 team ranking just ahead of a 10-3 league rival on raw PI even though the 10-3 team had won the head-to-head; the H2H swap corrected the state rank but the underlying number was the wrong way around.

**Fix:** Added 5 phantom matches at the neutral 0.5 baseline (multiplier 1.0) to both FQI and oGS calculations. A team with N actual matches is now pulled `5 / (N + 5)` of the way toward 0.5: a 5-match team is shrunk 50%, a 13-match team 28%, a 60-flight (~10 dual-match) team 33%, a full season (~15 matches) team 25%. APR is unchanged — the RPI-style OWP/OOWP terms already shrink it via the schedule graph.

**Constants:** `TOSS_PRIOR_MATCHES = 5`, `TOSS_PRIOR_VALUE = 0.5` in `generate_site.py`. Same prior is applied to FQI and oGS so the regression strength is consistent across the two opp-weighted components.

**Impact:** 2026-only (TOSS is the primary on 2026 alone; 2021–2025 retain their RPI-based legacy formula and are unchanged). Biggest movers are tiny-sample season-opener teams sliding back toward the field — the most dramatic was a 1-match team that had been at state rank #2 dropping to #25 — and a few mid-pack teams with deep schedules moving up. Head-to-head among the affected leagues now matches the user's intuition without relying on a swap to rescue it.

### Fixed: League rank stale after H2H tiebreaker swaps

**Problem:** League standings could show a team at league rank #1 while the same team sat *below* a league-mate in the overall state ranking, because the head-to-head tiebreaker pass had already moved the league-mate ahead in the state list. Affected 466 teams across 139 (year, gender, league) groups going back to 2021, including 88 teams in 2026.

**Root cause:** `school_league_rank` was built once from the initial Power Index sort (used as a *condition* for the H2H swap pass), then never recomputed after the swap pass reordered teams. The output entry's `league_rank` field was reading the stale pre-swap value while `rank` was reading the post-swap order.

**Fix:** After all H2H swap phases finish, rebuild `school_league_rank` from the post-swap `ranked` order. State rank and league rank are now monotonic within every league.

### Changed: TOSS Power Index folds in opponent-weighted Game Share (40/40/20 split)

**What:** The primary Power Index formula is now `0.40 × APR + 0.40 × FQI + 0.20 × oGS`. A new third component, **oGS (opponent-weighted Game Share)**, is the season-aggregate share of *games* (not just flights) a team won, scaled by the same `opp_APR / median_APR` multiplier that FQI uses. Set-type-aware: best-of-3 sets and 8-game pro sets contribute raw game totals, regular-set tiebreakers count as one deciding game, and 10-point match tiebreakers count as a single decision (not 17 games). Coverage is 98.1% on 2026 flight matches; flights without set data fall back to a binary one-game outcome.

**Why:** One week of live data on the 50/50 APR + FQI version surfaced a residual distortion: undefeated teams in shallow conferences could carry a maxed-out raw flight score even after the opponent multiplier discounted it, because `1.0 × 0.7` still sits above field median. Folding in oGS — which natively distinguishes a 6–2 flight win that came in straight 6–0 sets from a 6–2 flight win that went the distance — pulls those teams into more honest bands without introducing any class-aware logic. FQI's anti-stacking purpose is preserved (its weight stays equal to APR; the new term is additive, not a replacement).

**Impact:** Historical seasons (2021–2025) and the three already-published Saturday weekly snapshots (2026-04-04, 2026-04-11, 2026-04-18) are unchanged. The 2026 season-long rankings reorder modestly — Pearson correlation between the previous and new primary PI is ~0.96, most teams move zero or one slot. Biggest movement is at the top of the table (undefeated thin-conference teams move down) and in the mid-pack (deeper-conference teams with competitive losses rise). New JSON fields on every 2026 entry: `games_won`, `games_played`, `game_share` (informational aggregates), and `ogs` (the opp-weighted variant that feeds the formula).

**Detail:** [Game-Share Fold-In AAR](aar-toss-ogs-fold-in.html) · [methodology](methodology.html#ogs).

### Changed: TOSS is now the primary Power Index

**What:** Starting with Week 4 (2026-04-26, the first Sunday-cadence snapshot), the main rankings table, class ranks, head-to-head tiebreakers, league standings, and the playoff simulator all use **TOSS** as the primary Power Index. The pre-2026-04-26 RPI-based formula is retained as **Legacy** in the Model dropdown for comparison, and **QWS** continues as the experimental B of the ongoing A/B test. The Model selector above the rankings table switches the State Rank / Class Rank / Power Index columns between the three models (TOSS primary is the default).

**Why:** One week of live A/B data (weeks 1-3 Saturday snapshots + the 2026-04-20 baseline run) made the problem with the RPI-based model concrete. Teams dominating thin leagues were ranked above teams with comparable records in tougher leagues, because the old FWS component had no opponent-strength awareness. TOSS fixes this with a per-match multiplier keyed to opponent APR while keeping the OSAA-compatible RPI APR unchanged. QWS is a more aggressive structural fix (replaces APR with quality-weighted wins) and stays in parallel for 2027 evaluation; the flat 50-point loss penalty in QWS is the reason it isn't the primary yet.

**Impact:** Historical seasons (2021-2025) are unchanged. The three already-published Saturday weekly snapshots (2026-04-04/11/18) are unchanged. Every 2026 team in `processed_rankings.json` now carries the primary TOSS rank plus `rank_legacy`, `rank_qws`, `class_rank_legacy`, `class_rank_qws`, and the corresponding PI values for side-by-side comparison. Biggest reorderings happen around thin-league undefeated teams (down) and strong-league mid-pack teams (up) — see the AAR for the full list.

**Detail:** [Power Index A/B Test AAR](aar-power-index-ab-test.html) and [methodology page](methodology.html#ab-test).

### Changed: Flight-quality component named FQI, clamping removed

**What:** The opponent-weighted flight metric inside the TOSS formula is now named **FQI (Flight Quality Index)**. The TOSS formula reads as `0.5 × APR + 0.5 × FQI`. On the main rankings table, the prior **FWS%** column is replaced by **FQI**, shown in the same 0–1 range as APR with 4-decimal precision. The prior hover tooltip FWS+ becomes FQI+ (same classification-relative index, 100 = classification average, now computed from FQI instead of raw flight-win percentage).

The 0.75–1.25 per-match multiplier clamp that initially shipped with TOSS has been removed. FQI's opponent-weight multiplier is now `opp_apr / median_apr` uncapped, with unknown opponents defaulting to the median (multiplier 1.0).

**Why rename:** "FWS" described what the metric used to do (flights-weighted by position only). The metric is no longer that — it weights flights by position *and* by opponent strength. A new name makes clear this is a different measurement than the FWS% column it replaces. FQI is the Oregon label; the metric is documented portably under the generic name **oFWS** (opponent-weighted Flight-Weighted Score) in `docs/oFWS-PRD.md` so other states or sports with different flight structures can adopt the same approach.

**Why remove clamping:** The clamp bounded per-match impact to ±25% against the median opponent, which dampens the very signal the metric is designed to produce. A flight-level win against a top-APR opponent is meaningfully more informative than a flight-level win against a bottom-APR opponent; clamping hides that difference rather than exposing it. If APR is trustworthy enough to serve as the multiplier, it's trustworthy enough unclamped; if it isn't, clamping treats a symptom of APR instability instead of the cause. Rollout velocity is managed by the existing TOSS_PRIMARY_DATE gate, not by neutering the math.

**Constraint preserved:** FWS's original role — discouraging singles-heavy stacking by weighting top flights (S1/D1 at 1.00 down to S4/D4 at 0.10) — is untouched. FQI layers opponent-weighting on top of the existing flight-weight structure.

**Backcompat:** Legacy JSON field names (`normalized_fws`, `fws_plus`) remain as aliases in `processed_rankings.json` so existing consumers don't break. `normalized_fws_raw` is preserved as the opponent-blind baseline for debugging. New field names are `fqi` and `fqi_plus`.

## 2026-04-24

### Added: Power Index A/B test (TOSS + QWS) and Sunday publish cadence

**What:** The main rankings table now has a Model dropdown (Current / TOSS / QWS) that swaps the displayed Rank, Class Rank, and Power Index between three formulas computed in parallel from 2026-04-20 forward. The Current model is the default and continues to drive the playoff simulator, head-to-head, and league standings. Weekly publishing also shifts from Saturdays to Sundays starting 2026-04-26 so Saturday match results are included in that week's snapshot. Historical seasons (2021-2025) and the three already-published Saturday weekly snapshots are unchanged.

**Why:** The current Power Index over-rewards dominant flight scores against weak-league opponents because FWS has no opponent-strength awareness. Two design approaches surfaced — TOSS (opponent-APR-weighted FWS) and QWS (ITA-style quality-weighted APR) — and rather than pick one blind, we're running both alongside the unchanged baseline through end of season to compare on live data.

**Detail:** See the [Power Index A/B Test AAR](aar-power-index-ab-test.html) for the full design, math, validation results, and rollout plan. The [methodology page](methodology.html#ab-test) has user-facing explanations of all three formulas.

### Fixed: Duplicate dual matches inflated team records and rankings

**Problem:** Some teams showed inflated win or loss totals because both coaches posted the same dual match to the source feed, producing two distinct meet entries. The reported trigger case was Valley Catholic girls at **7-2-0** vs. Molalla girls at **6-4-0** on 2026-04-07; both teams had the April 7 VC-vs-Molalla match counted twice. An audit across 2021-2026 found 51 duplicate match pairs affecting 92 school files.

**Root cause:** Every meet-iteration site (`get_dual_match_record`, `get_league_record`, `get_head_to_head`, `get_head_to_head_detailed`, `process_school_data`, FWS calculation, and the weekly match graph) consumed the raw `data['meets']` array without checking for duplicate `(date, team_a, team_b)` entries. `scripts/generate_weekly_rankings.py::extract_matches` had a partial guard, but it only gated `match_list`; `match_graph`, `team_records`, `team_top_flight`, and `team_match_log` were all written before the dedup check.

**Fix:** Added a `dedupe_meets()` helper to `generate_site.py`, `scripts/build_rankings.py`, and `scripts/generate_weekly_rankings.py` that collapses any pair of dual meets with the same date and same two school IDs, keeping the entry with the most completed flight match data (ties broken by lowest meet id). The dedup runs once at load time, so every downstream consumer sees the cleaned `meets` list. Non-dual meets (tournaments, state championships) are untouched.

**Impact:** Valley Catholic girls 2026: 7-2-0 -> 6-2-0. Molalla girls 2026: 6-4-0 -> 6-3-0. 106 duplicate meet entries removed across the 2021-2026 history, correcting records, league standings, head-to-head tables, FWS, OWP, and weekly composite rankings.

## 2026-04-23

### Fixed: Weekly rankings counted tiebreaker losses as ties

**Problem:** La Salle Prep girls' record on the weekly rankings page read **3-2-5** while OSAA and the main site both reported **4-5-2**. Three of the five "ties" were 4-4 meets the Oregon tiebreaker awarded to the opponent — Summit, Hood River Valley, and Crescent Valley — and one missing win was simply a later-dated match. Every team's weekly record that included a tiebreaker outcome was off by the same pattern.

**Root cause:** `scripts/generate_weekly_rankings.py::extract_matches` inferred a team's result purely from flight scores (`won = my_score > opp_score`) and treated any 4-4 as a tie, ignoring the `winnerSchoolId` field that the source feed sets based on the Oregon tiebreaker (sets won, then games won). The canonical `get_meet_result` in `generate_site.py` already handled this correctly — the weekly pipeline had a divergent copy.

**Fix:** Added a tiebreaker-aware `get_meet_result` helper to the weekly script mirroring the site version, switched `extract_matches` to tri-state `won` (True/False/None, where None marks a true tie with no `winnerSchoolId`), and updated `scripts/computer_rankings.py` so Elo, Colley, PageRank, and Win-Score handle ties explicitly (0.5 credit each way) instead of implicitly via the `margin==0` sentinel that could no longer distinguish a tiebreaker loss from a true draw. Regenerated all three 2026 weekly snapshots; a full cross-check confirms every team's weekly W-L-T now matches `processed_rankings.json` exactly.

## 2026-04-22

### Fixed: Tournament-format dual matches dropped from team records

**Problem:** Lincoln (Portland, OR) boys showed **4-0** on the site while the source feed reported **8-0-0**. The four "missing" wins were all titled *Caldera Tournament*. Follow-up audit found nine other schools similarly under-counted, including Bend boys (displayed 4-3-1 vs. API 8-3-1), Roseburg boys (displayed 6-3-2 vs. API 10-3-2), and South Medford boys (displayed 4-4 vs. API 8-4).

**Root cause:** `is_dual_match()` in `generate_site.py` dropped any meet whose title contained the word "Tournament". In the 2026 data, every "Tournament" meet is actually a single head-to-head dual match (one winner, one loser, full per-flight scores) — events like the Caldera Tournament, Roseburg Invitational Tournament, and RHS Tournament are scheduled as clusters of dual matches played in one location, and the source feed's own `overallRecord` counts each one. The blanket title filter was a blunt instrument that excluded them from record totals, league standings, head-to-head tables, RPI opponent sets, and FWS.

**Fix:** Removed the `'Tournament' in title` check. The existing structural guard at the bottom of `is_dual_match()` (one winner, one loser) still filters out genuinely multi-team events — e.g., the `OES Invitational` (1 winner, 3 losers) remains correctly excluded as a points-based event.

**Impact:** Ten 2026 boys teams and their opponents now reconcile exactly with the source feed's `overallRecord`. A full pass across all 264 schools × 2 genders shows **0 remaining record mismatches**, ties included. Lincoln boys moved from rank uncertain to rank #1 at 8-0-0. Upcoming events the season will see — Jesuit Tournament, Central Oregon Invite, Roseburg Tournament, Bigfoot Invitational — are all handled by this same change, because each appears in the feed as a set of 1v1 dual matches.

### Fixed: Massey column silently ranked teams by school_id when match graph was disconnected

**Problem:** The Massey column on the weekly rankings was nonsense whenever the match graph had more than one connected component, which has been the case for every 2026 girls week published so far. On the 2026-04-18 snapshot, Jesuit girls (9-0, consensus #1 everywhere else) appeared at Massey #117 out of 127, while Vale, Stayton, Century, Hillsboro, and Glencoe occupied Massey #1-5. The ordering was not tennis at all — it was school_id ascending.

**Root cause:** `massey_rankings` in `scripts/computer_rankings.py` builds an n×n Laplacian-style matrix `M` whose row sums are zero, then replaces the last row with a sum-to-zero constraint to pin the solution. That constraint lifts the rank by one — fine for a connected graph, but the 2026 girls graph has two components (one small-school cluster never played outside itself), so post-constraint `M` is still rank n-1, not n. `np.linalg.solve` raised `LinAlgError`, the `except` branch set every rating to 0.0, and then `ratings_to_ranks` did a stable descending sort. Stable sort on all-equal keys preserves insertion order, which comes from `teams = sorted(match_graph.keys())` — i.e., school_id. Jesuit's school_id 124879 happens to sit 117th in that order. The same failure mode will have silently hit any prior gender/year whose match graph ever fragmented.

**Fix:** Swapped `np.linalg.solve(M, p)` for `np.linalg.lstsq(M, p, rcond=None)`, which returns the minimum-norm least-squares solution even when `M` is singular. Each connected component gets its own self-consistent Massey ratings (centered near zero by the sum-to-zero row) rather than collapsing everything to 0. Regenerated all three 2026 weekly snapshots; Jesuit girls is now Massey #1 in weeks 2 and 3 (matching Elo/Colley/PageRank/Win-Score) and Massey #1 in week 1 before other systems had enough match history to converge. Tradeoff: ratings across disconnected components are not strictly comparable, but that is already true of Massey on disconnected data in theory, and the new behavior is vastly closer to truth than "sort by school_id."

### Fixed: Playoff simulator could seed the same school twice

**Problem:** On the Playoff Simulator page, the home-game-guarantee step could place the same league champion at two different seeds. Example from 4A/3A/2A/1A Girls 2026 with an 8-team bracket: Marist Catholic appeared as AUTO at both seed 4 and seed 6, while another team was silently dropped from the field. The "First 4 Out" list and first-round matchups both reflected the corrupted field.

**Fix:** The loop that moves league champions up into home-game seeds (`generate_site.py` inside `generatePlayoffFieldFromSelection`) captured each mover's array index before any mutations, then used those stale indices to `splice(fromIdx, 1)`. After the first insertion at `lastHomeGameSeed - 1` shifted every element to the right of it, the next splice removed the wrong team — and re-inserted a champion that was still in the array, producing the duplicate. Movers are now pulled out of the field by `school_id` and reinserted as a contiguous block at the last home-game seed, and each champion's reported "moved from X to Y" uses its actual final seed instead of a fixed target. No duplicates can appear in the qualifying field, and no unrelated team is dropped.

### Changed: Power Index now weights opponent strength by league depth (two-pass APR)

**Problem:** APR's OWP term (strength of schedule) averaged opponents' raw win percentages with no league context. That let teams dominating weaker leagues carry OWP scores indistinguishable from teams beating comparably-ranked opponents in deeper leagues — so Power Index rewarded weak-schedule wins and penalized top-bracket teams forced to play each other.

**Fix:** APR is now computed in two passes. Pass 1 uses the existing RPI formula to produce a first-cut APR, and those APRs feed a per-league depth score (top-4 APR average, already computed for the existing league-quality display). Pass 2 recomputes OWP using a league-depth-weighted opponent strength — each opponent's contribution is scaled by `opp_league_depth / median_league_depth` for that year+gender. The depth calculation uses leave-one-out: both the opponent and the team being evaluated are excluded, so a team can't inflate its own strength-of-schedule by being in its own league. OOWP, APR, and Power Index are then recomputed from the pass-2 OWPs. FWS is untouched, so the anti-stacking half of PI is unchanged.

**Impact on 2026:** Biggest Boys movement is Cascade (SD-2) #26→#32 and Marist Catholic (SD-2) #27→#33 dropping, with PIL teams (Wells, Franklin) and Three Rivers teams (Lakeridge) rising. Girls top-10 barely reshuffles — Wells moves up one, McMinnville down one — consistent with the top already being dominated by teams playing strong slates. Vale is unchanged at Girls #5 and rises to Boys #46 (from #42), which reflects their actual non-league slate rather than SD-5 alone.

### Fixed: Quality Wins calculation used drifting in-memory ranks instead of published weekly ranks

**Problem:** `generate_weekly_rankings.py` recomputed every prior week's rankings from scratch on each run and chained them through memory as the `prev_rankings` input for quality-win calculations. Because the underlying match data keeps evolving (new match ingests, tiebreaker corrections, schema updates), the retroactive "previous week" rankings drifted from what was actually published. The result was quality-win totals that didn't match the visible prior-week rankings — Marist Catholic's 6-2 win over Catlin Gabel (4A-1A #2 at the time) showed 0 quality wins instead of 1, and 20+ girls teams and 30+ boys teams had similar mismatches in the Week 3 snapshot. Earlier-week snapshots also still carried the pre-rename `top25_wins` field.

**Fix:** Weekly generation now treats the published `public/data/weekly/<date>.json` snapshots as the canonical source of prior-week ranks. When the loop starts a week and no prior ranks are held in memory (single-week runs, partial reruns), it loads them from disk via the new `load_published_week` helper. Full `--all` runs still chain in memory because each freshly-written snapshot matches what would be read back from disk. Regenerated all three 2026 weeks end-to-end to bring existing snapshots into agreement with the canonical rule; Marist Catholic now correctly shows 1 quality win in Week 3.

### Changed: Unified "Quality Wins" column on weekly rankings

**Problem:** The "Top 25 W" column on the weekly rankings page only counted wins against opponents ranked top-25 overall. Since the overall rankings skew toward 6A teams (who play each other more), teams in smaller classifications had no way to get credit for beating strong opponents within their own classification.

**Fix:** Replaced "Top 25 W" with a unified "Quality Wins" column that counts wins against opponents who were either top-25 overall *or* top-10 within their own classification at the time the match was played. A single win against an opponent who qualifies for both still counts as one quality win (no double-counting).

### Fixed: Tiebreaker wins/losses incorrectly reported as ties

**Problem:** When a dual match ended with equal flight scores (e.g., 4-4), Oregon uses a tiebreaker system (sets won, then games won) to determine a winner. The upstream data feed records these tiebreaker outcomes in a `winnerSchoolId` field, but oregontennis.org was ignoring it and only comparing flight scores — so every 4-4 match was reported as a tie, even when one team officially won the tiebreaker.

**Impact:** 126 team records corrected across 2024-2026 seasons. Examples from 2026:
- Westview Girls: 4-1-1 → 5-1-0
- Crescent Valley Girls: 4-0-1 → 5-0-0
- Ridgeview Boys: 3-0-3 → 5-1-0
- Nelson Boys: 5-1-1 → 6-1-0
- Valley Catholic Girls: 4-1-1 → 5-1-0

Some teams moved significantly in rankings as a result (e.g., Ridgeview Boys +21 spots, Sam Barlow Boys +15).

**Fix:** All four match-result functions (`get_dual_match_record`, `get_league_record`, `get_head_to_head`, `get_head_to_head_detailed`) now fall back to `winnerSchoolId` when flight scores are tied, matching the official tiebreaker outcome.

### Fixed: H2H boost not applying in overall state rankings

**Problem:** The head-to-head tiebreaker system had two phases: Phase 1 handled same-league teams (bubble swaps), Phase 2 checked adjacent pairs in the overall ranking. But when two same-classification teams had teams from other classifications ranked between them, they were never adjacent, so the H2H boost was never evaluated for the overall state ranking.

**Fix:** Added Phase 3 — classification-level H2H enforcement. Groups teams by classification and checks H2H for pairs within class rank or PI proximity, using bubble swaps. This catches 3-6 additional swaps per year/gender that were previously missed.

### Changed: Default table sort order

Rankings table now defaults to sorting by **Rank** (ascending) instead of Power Index (descending). This ensures the display order reflects H2H tiebreaker adjustments. A "Rank" button was added to the sort toggle alongside Power Index and APR.
