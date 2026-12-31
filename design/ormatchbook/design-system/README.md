# Oregon Matchbook

Oregon Matchbook is the match reporting tool on oregontennis.org. A coach reports a dual, the other coach adds their players and approves it, and the result posts to the public scoreboard. The wordmark is the full name, **Oregon Matchbook**. The short form, **ORMatchbook**, is for sentences in the interface, browser titles and the home screen app name. Never set the short form in all capitals, because its capitals are what make it readable. Use the full name for the first mention on a page that explains the product and for anything printed.

The mark is the lit tennis ball. It sits to the left of the wordmark.

The scorecard takes its shape from the box scores on college athletics sites and the Grand Slam scoreboards: one card per flight with the set numbers as column heads, the winner's row tinted with a triangle at its left, tiebreak points as superscripts, UF for an unfinished set. Nothing marks a winner with a letter. Anyone who follows tennis reads the card without a key.

## Rules that hold everywhere

- One theme. Warm off white ground (`bg`), lighter panels, ink text, purple `link` for the home side and rust `action` for the one primary button and the away side.
- The total is calculated, never typed. It sits above the cards with the school chips either side.
- One primary button per view, under the total. It names the blocker while one exists (`Assign 3 slots`) and becomes `Post result` or `Approve result` once nothing is missing.
- A flight card is a button. Tapping anywhere on it opens the flight dialog. No pencil, plus or chevron columns.
- A missing name is an empty slot: `Add player`, `Add pair`, `Opponent pending`, dashed `warn` on `tint`. The card around it gets a `warn` border and inset bar.
- Every action on a match happens in a dialog over the scorecard; a new player can be added inside the flight dialog and joins the roster on save.
- A player with varsity results can be archived, never deleted.
- No helper prose on the scorecard. Form screens carry one line of help under a field where the reason isn't obvious.

## Content

Copy follows the U.S. Federal Plain Language Guidelines and the six point microcopy check: useful (an error says what to do next), succinct, transparent (say why we ask for an email and how long the link lasts), human, in the design (labels visible, help below the field), tested.

- Sentence case everywhere except the wordmark, section heads and flight head bars.
- Buttons name the action: `Save flight`, `Start scorecard`, `Archive player`, `Email me a sign-in link`.
- Flights are `No. 1 singles` in sentences and `NO. 1 SINGLES` on the card head.
- Status words, one each. Match: Draft, Review, Check change, Posted, Final, Postponed, Cancelled. Flight: Final, In progress, Unfinished, Retired, Default.
- Games show from each side's own line. Tiebreak points as superscripts on both numbers (`7⁷` over `6⁴`); `UF` for an unfinished set.

## Type

Two families. Barlow Condensed 800 is the display face: the total, the wordmark (italic) and section heads, nothing else. IBM Plex Sans (variable) is everything else, 15px in the cards, 16px in dialogs and fields, 13px for set numbers and card heads. Tabular figures everywhere.

## Layout

- **Top bar**: lit ball and wordmark left, Matches / Roster (and Pilot for admins) right, 56px, `panel` on a `line` border.
- **Total**: chips and school names either side of the display numerals, meta line, primary button. Centered.
- **Phone**: Singles and Doubles as tabs with counts; four cards in a column, 12px apart.
- **Desktop**: Singles and Doubles as section heads; cards in a two column grid, 1120px max width.
- **Dialogs**: 12px corners, 16px padding, title, one line of description, fields, Cancel and the primary action right aligned.
- **Lists** (Matches, Roster, Leagues): rows on hairlines; the current item tinted `chosen` with a `link` inset bar.

## Components

Names follow shadcn/ui where a match exists: `Button`, `Input`, `Select`, `Dialog` (`DialogHeader`, `DialogTitle`, `DialogDescription`, `DialogFooter`), `Badge`, `Alert`, `Tabs`, and the tennis specific `FlightCard`, `MatchTotal`, `SectionHead`, `Abbr`, `Wordmark`. The bundle exposes them on `window.ORMatchbook`; `components/bundle.css` holds the `mb-` classes so plain HTML can use the same markup.

## Accessibility

WCAG 2.2 AA. 44px targets. Focus ring 3px `focus`. The winner's row carries a visually hidden "winner"; set numbers carry a hidden "Set". Each flight card is one button with an `aria-label` naming the flight. `muted` on `bg` is 7.4:1; `warn` on `tint` is 7.1:1.
