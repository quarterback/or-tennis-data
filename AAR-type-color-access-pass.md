# After Action Report: Type, color, wording and accessibility pass

## Goal

Apply the visual design, writing and accessibility guides from Scrumptious UI
0.3.0 to Matchbook. Its style generator, layout, density and navigation
guidance were left out.

## What changed

- One type scale replaced more than a dozen sizes.
- Navy and orange replaced a mix of navy, indigo and two oranges in the interface.
- Sort headers on weekly rankings and the selection board became real buttons.
- Checkboxes and menus on the committee pages got names. 65 had none.
- Links and buttons under 24px grew to meet the minimum target size.
- Error messages from the server and the demo were rewritten.

## What was reversed

The first version of this pass also removed arrows, icons and data colors, and
replaced them with words. That was wrong. The skill's ban on arrow glyphs was
applied without asking what each mark did. On the rankings, color marks the
classification, the top three and high or low values, the knot marks a team
moved up on a head-to-head win, and the arrow shows the sort. The words that
replaced them took more room and read more slowly.

The rankings and weekly pages were rebuilt from the version before the redesign.
They keep the shared header, records in parentheses and links to team pages.
Margo and Marcel, which had set the site name above the rankings, is back as the
title typeface. Arrows are back on the scoreboard, standings, teams, match page
and selection board.

## What was checked

The package's checks ran on 34 page views at 1440 and 390 pixels after data
loaded, including open dialogs. The changed controls were also clicked through
once. The full test suites were not run by hand.

## What the checks found

- The coach dashboard scrolled sideways by 139 pixels on a phone. An earlier
  look at a screenshot had missed it. It is fixed.

## Still open

- Committee and seeding packets are laid out for paper. They keep small print
  sizes, and the committee packet is wider than a phone screen.
- The gold used for first place has low contrast on white, at 2.3 to 1. The rank
  number and row order carry the same information.
- No screen reader was used.
