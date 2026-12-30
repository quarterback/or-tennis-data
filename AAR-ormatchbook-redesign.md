# AAR: Oregon Matchbook redesign, design pass

Branch: `design/ormatchbook-redesign`. Files under `design/ormatchbook/`.

## What was done

- Reviewed the current coach reporting tool (`public/coach*.html`, `netlify/functions`, `scripts/seed_reporting_db.py`) against what a 2027 pilot needs. Gaps found: the live site reports `ready:false` (no `DATABASE_URL`, `SESSION_SECRET`, `ADMIN_EMAILS`, no email provider); there is an admin API but no admin page; no claim flow for a coach not on file; results reach the public scoreboard only through the nightly build; a nonleague opponent not on Matchbook leaves a match at "sent to opponent"; postponed and cancelled are not exposed in the form; the report form is one long scrolling page.
- Renamed the product Oregon Matchbook, ORMatchbook in the interface.
- Built a design system (tokens, brand book, components) and a Design canvas of 17 screens.
- Settled the scorecard on the college box score pattern: one card per flight, set numbers as column heads, winner's row tinted with a triangle, tiebreak superscripts, UF for unfinished. No W marks.
- Added: inline add player from the flight dialog (joins the roster on save); archive or delete on the roster, with delete only for players with no varsity results; one primary button under the total that names the blocker; flight card as the button, no icon column; empty slots as tinted dashed boxes.
- Two canvas pages: the dark palette box score pass as the base, and the light palette with the fixes as the current direction.

## Decisions

- Light palette only. The dark theme is kept on the base page for comparison and nowhere else.
- A ledger style scorecard (ruled grid, mode free cells, typeahead sockets, slide over drawer) was built and rejected: it lost the box score reading that coaches recognise. The box score card stays.
- The team total is derived, never entered.
- Microcopy follows the six point checklist and the 18F content guide: sentence case, buttons named for the action, help text that says why a field is asked for.

## Still open

- Stand up the pilot infrastructure: Neon database, `SESSION_SECRET`, `ADMIN_EMAILS`, email provider, `DATABASE_URL_RO`, seed 2027.
- Build the screens in `public/` from the design system against the existing functions; add the admin page, the claim flow, immediate posting, handling for opponents not on Matchbook, postponed and cancelled.
- Component and artboard fonts load from canvas uploads; the build should load them from `design-system/fonts/`.
