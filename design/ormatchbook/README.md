# Oregon Matchbook redesign

Design files for the 2027 pilot of Oregon Matchbook (ORMatchbook), the coach match reporting tool. These are the source of the Claude Design canvas and the Oregon Matchbook design system; the HTML under `public/` is not yet built from them.

## Folders

- `design-system/`: tokens, brand book and components.
  - `tokens.json`: one light theme, type styles, spacing, radii.
  - `README.md`: the brand book: naming, content rules, type, layout, components, accessibility.
  - `components/bundle.css` and `bundle.js`: `mb-` classes and `window.ORMatchbook` React components (Button, Input, Select, Dialog, Badge, Alert, Tabs, FlightCard, MatchTotal, SectionHead, Abbr, Wordmark). `index.d.ts` has the prop types. Each component folder holds a README and a preview.
  - `fonts/`: Barlow Condensed 800 (normal and italic) and IBM Plex Sans variable.
  - `assets/Logos/`: the mark.
- `canvas/light/`: the current direction. Light palette, box score flight cards, one primary button under the total that names the blocker, no icon columns, tinted empty slots.
- `canvas/dark/`: the earlier box score pass in the dark palette, kept as the base for comparison.
- `generators/`: the Python scripts that produce the artboards and the design system base. Run one to regenerate its folder.

## Reading the artboards

Each `.dc.html` is a self-contained artboard for the Design canvas. Fonts load from canvas uploads (`/_blob/...` paths), so outside the canvas they fall back to system fonts; the local files in `design-system/fonts/` are the same faces.

## Screens

Phone (390 wide): scorecard with Singles and Doubles tabs, draft scorecard, flight dialog (choose player, add a player in place, enter a result), Matches, Report match, Roster (Players and Archived; Archive for players with varsity results, Delete only for those without), sign in, ask to be added. Desktop (1280 wide): scorecard with two column flight cards, pilot admin.

## Rules carried into the build

- The team total is calculated from the flights, never typed.
- One primary button per view. On a scorecard it names what is missing (`Assign 3 slots`) and becomes `Post result` or `Approve result` when nothing is.
- A flight card is one button that opens its dialog.
- A player can be added from the flight dialog and joins the roster on save.
- A player with varsity results can be archived, never deleted.
- Scores read from each side's own line; tiebreak points as superscripts; `UF` for an unfinished set; no letter marks the winner.
