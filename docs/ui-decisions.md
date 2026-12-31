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
