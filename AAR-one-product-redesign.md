# After Action Report: One product, one look

## Goal

Put every page of the site under one header, one set of colors and one
typeface, and rework the scoreboard, standings, teams, coach dashboard and
match page.

## What changed

- `public/js/shell.js` draws the header, section links and footer on every page.
- `public/js/scoreboard-view.js`, `standings.js` and `coach-queue.js` hold the
  filtering, ranking and next step logic that pages used to repeat.
- `public/css/site.css` holds the only palette. The warm palette on the coach
  pages is gone.
- `generate_site.py` and `scripts/generate_weekly_rankings.py` carry the same
  changes as the pages they write, so the nightly run keeps them.
- `GET /api/duals/:id` adds `reported_lines` to a returned match, read from the
  audit log, so the page can show the score first reported.

## What went wrong

- The first version followed the written spec and lost the form of a
  scoreboard. Rows were wide, scores sat in the middle and records had no
  parentheses. Real scoreboards should have been the starting point.
- Dashboard rows each had a filled button, so nothing stood out.

## Not verified

- The node and Python suites were not run on the final version. The gate test
  was edited for the new page title and has not been run since.
- The new shared modules have no tests yet, including equal records in
  standings.
- The committee, lineup and seeding pages have the new header and colors but
  were not looked at one by one.

## Known limits

- The season export lists the winner first and does not record who was home, so
  score boxes list the winner first.
