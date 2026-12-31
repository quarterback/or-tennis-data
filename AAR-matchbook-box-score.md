# AAR: Matchbook match page as a box score

Replaces the scoring grid on `public/coach-dual.html` with the box score
design from `design/ormatchbook/`.

## What was done

- New `public/js/matchbook-dual.js`: the match page module. Keeps the grid's
  data layer (worksheet cells, autosave to `/api/duals/<id>/workspace`, the
  edit / review / approve / admin modes, the payload sent on post, the
  schedule and discard calls) and replaces the interface: total with school
  chips, a blocker button, Singles and Doubles as tabs on a phone and two
  columns on a desktop, one card per flight, a flight dialog, a match details
  dialog, an add match form when the page opens without a match.
- New `public/css/matchbook.css`: the design system tokens and `mb-` classes
  for the page, alongside the site masthead from `brand.css`.
- Fonts added under `public/fonts/matchbook/`: Barlow Condensed 800 (normal
  and italic), IBM Plex Sans variable.
- Removed `public/js/score-grid.js` and `public/css/score-grid.css`.
- Adding a player from the flight dialog posts to `/api/roster/<team>` and
  rereads the roster, so the new player is selectable at once and appears on
  the roster page.

## Checks

- Demo mode in a local static server: review match (away coach), draft
  match (home coach), new match form, phone width. No script errors.
- Saving a flight with a tiebreak shows `7⁷ 6⁵`; an even score without a
  finish is refused in the dialog with a sentence; a half entered set is
  refused.
- Adding a player in the dialog reduced the blocker count and put the player
  on the roster page; the saved flight survived a reload.

## Second pass

- `coach.html` and `coach-roster.html` restyled on the same stylesheet; the
  roster gained Players and Archived tabs, an Add player dialog and Delete
  for players with no results, backed by a new `DELETE /api/roster/player/<id>`
  in `netlify/functions/roster.mjs` and the demo.
- The demo seeds a random school from `data/leagues-2027.json` with three
  league opponents, so no one school fronts the tool. Demo state key bumped
  to v7 so existing demos reseed.
- Sign-in copy says why the email is asked for and how long the link lasts.

## Brand and scoreboard pass

- The masthead wordmark is Oregon Matchbook. In all capitals the short form
  loses the capitals that make it readable, so ORMatchbook is kept for tab
  titles, the app name and running text. Checked at 1280, 390 and 320 wide
  with no overflow.
- The lit tennis ball is the mark. The drawn ball is removed from the site
  and the design system.
- Scoreboard filters moved out from behind a button into a visible row, with
  the conference list following the classification.

## Open

- The pilot backend is still not stood up (`/api/setup` reports not ready).
- The player results panel the grid offered (F2) is not on this page.
