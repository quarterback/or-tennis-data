# UI decisions

Read this before changing a screen.

## 2026-12-30

Rejected
- Records without parentheses. A record is written (5-4-1), or (5-4) with no
  ties. `recordText` in `public/js/standings.js` is the one formatter.
- A result as one wide row with the two scores meeting in the middle. It read
  as a spreadsheet and left most of the row empty.
- One standings table stretched across the page.

In place, awaiting review
- Score boxes: two teams stacked, scores on the right, status underneath.
- Standings tables side by side, all conferences by default.
- One filled button per screen. Next steps in a list are colored text.

## 2026-12-30, type and color

In place, awaiting review
- Navy and orange stay as the brand. No generated palette or fonts.
- The data colors, icons and arrows on the rankings carry meaning. Keep them.
- Margo and Marcel sets the rankings titles.
- Seven text sizes, set in `public/css/site.css`. Small text is 14px. The
  tiebreak superscript is 12px.

Rejected
- Replacing arrows and icons with words, on any page.
- A sentence above a table that says how it is sorted.
- Dotted underlines on sortable headers.
- Removing the classification, top three and value colors from the rankings.
