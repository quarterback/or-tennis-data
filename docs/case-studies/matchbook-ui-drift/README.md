# After Action Report: Where the spec drifted and what the UI skill corrected

A coding agent rebuilt Oregon Matchbook from a detailed redesign spec written by
another agent. The first build met most of the spec and still looked wrong for
tennis. A second pass used `interface-editing`, an early copy of the layout guide
in [Scrumptious UI](https://www.npmjs.com/package/scrumptious-ui).
This report compares the two passes on the same data and the same 1440 by 900
window.

## The instructions

The spec ran to 11 sections. It named eight reference sites and set control
heights, page gutters, screenshot widths and accessibility rules. It also asked
for tabular numbers, compact type and useful density.

It listed what each match should show: status, teams, records, score, conference
and a box score link. It never said what a tennis result looks like.

## What the first build produced

| Screen | Spec instruction | First build |
| --- | --- | --- |
| Scoreboard | "Full-width grouped result rows or a responsive match grid" | Wide rows with the two scores meeting in the middle, and "Box score" at the far edge of each one |
| Records | "Use tabular numerals for scores and records" | Plain figures with no parentheses, written 13-1-0 on one page and 15-0 on another |
| Standings | "Show one conference table at a time" | Eight teams in one table 960 pixels wide, with most of the page empty |
| Coach dashboard | "Keep a clearly labeled action" on each row | A filled button on every row that needed action, plus "Report a match" |

The spec offered a match grid for the scoreboard. The agent chose the rows. The
standings layout is what the spec asked for. The filled buttons were the agent's
reading of an instruction about labels.

## What caused the drift

The agent worked through the spec as a list of parts. Each part could be present
and correct while the whole read as a spreadsheet. Its own checks looked for
sideways scrolling and page errors, and the pages passed both.

Two of the reference sites, ESPN and GOV.UK, were opened. The other six were not
read. The agent took date navigation from ESPN and missed its score box.

## What caught it

A person caught it. Review of the first build found that records on sports sites
are written (5-4-1), and that the pages had become worse than the ones they
replaced. The skill was brought in after that review.

## What the skill changed

The copy used here is older than the first package release. All four rules below
are also in the layout guide of version 0.3.0.

| Rule in the skill | Change |
| --- | --- |
| Find the subject's own form | Results became score boxes: two teams stacked, scores on the right, status underneath |
| Table columns fit their content | The dashboard table went from 1328 pixels wide to 765 |
| Use width that opens up for something useful | Standings show every conference side by side |
| Give each view one primary action | Next steps on the dashboard became colored text |

The record format came from the review. The skill's rule about a subject's own
form covers it, and the fix went into one shared function used across the site.

The skill's advice on standings contradicted the spec. The skill's version was
used, and the menu still narrows the page to one conference.

## Measured on the same window

| Measure | First build | After the skill |
| --- | --- | --- |
| Scoreboard: complete matches visible | 13 | 14 |
| Scoreboard: distance to the first result | 408px | 403px |
| Standings: complete team rows visible | 8 | 37 |
| Dashboard: filled buttons in the page body | 4 | 1 |
| Dashboard: height of a match row | 52px | 38px |

The scoreboard holds almost the same number of matches in both versions. Density
was never its problem. The change is that a result now has the shape people know
from other scoreboards.

Counts were read from the saved screenshots.

## Screenshots

Each pair shows the first build, then the version after the skill.

### Scoreboard

Before

![Scoreboard, first build: wide rows with the two scores in the middle of each row](scoreboard-before.png)

After

![Scoreboard, after the skill: stacked score boxes in a column per conference](scoreboard-after.png)

### Standings

Before

![Standings, first build: one eight team table with most of the page empty](standings-before.png)

After

![Standings, after the skill: six conference tables side by side](standings-after.png)

### Coach dashboard

Before

![Coach dashboard, first build: match list with a filled button on three rows](dashboard-before.png)

After

![Coach dashboard, after the skill: compact match list with colored text for next steps](dashboard-after.png)

The demo picks a school at random, so the two dashboard pictures show different
teams.

## Limits of this comparison

- The same agent did both passes. The second pass also had the review comments,
  so the skill cannot take credit for the whole difference.
- This pass did not use the published package. Version 0.3.0 adds guides for
  navigation, visual design, writing and accessibility, a grid, and a script that
  checks the layout. None of those were run.
- The "after" screens would not pass version 0.3.0 as they are. It bans arrow
  glyphs, and the date buttons and sort headers use them.
- The skill calls for five screen widths. This pass looked at two, 1440 and 390.
- "Before" is the agent's first build. It was never released, and it is not the
  site as it stood before the redesign.
- No coach or fan has used either version in a study.

## What to do next time

- Run the skill before building. Its second step, finding the subject's own
  form, would have changed the scoreboard at the start.
- Put the form in the spec. "A score box with two stacked teams and records as
  (5-4-1)" does more than a list of six fields.
- Check the picture against a real example from the sport as well as against the
  spec.
