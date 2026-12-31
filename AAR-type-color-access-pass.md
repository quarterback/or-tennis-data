# After Action Report: Type, color, wording and accessibility pass

## Goal

Apply the visual design, writing and accessibility guides from Scrumptious UI
0.3.0 to Matchbook. Its style generator, layout, density and navigation
guidance were left out.

## What changed

- One type scale replaced more than a dozen sizes.
- Navy and orange replaced a mix of navy, indigo, two oranges, purple and medal
  colors.
- Arrow glyphs, the winner triangle and the knot emoji were removed. Words
  replaced them, and the winner is shown in bold on a shaded row.
- Sort headers on weekly rankings and the selection board became real buttons.
- Checkboxes and menus on the committee pages got names. 65 had none.
- Links and buttons under 24px grew to meet the minimum target size.
- Error messages from the server and the demo were rewritten.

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
- Older changelog entries still contain arrows.
- No screen reader was used.
