# The Playoff Lineup Validator

**What this is:** a tool that checks a team tennis lineup against the OSAA lineup rules for the 2027 Team Tennis State Championships. A coach picks a school and gender, the roster and ladder load from the season's match data, the coach fills in eight flights, and the tool says whether the lineup is valid. When it is not, it says what to change, by name. [Open the validator →](lineups.html?tab=check)

**Date:** 2026-11 to 2026-12
**Where:** the Lineups page, third tab ("Lineup ✅"). Linked from the rankings site's tab bar as "Playoff Lineup Validator".
**Code:** `public/js/lineup-rules.js` (the rules), `public/lineups.html` (the page), `tests/functions/lineup-rules.test.mjs` and `tests/functions/ladder-order.test.mjs`.

## Why it exists

The state championship adds a rule about lineups: each team submits a ladder, a ranked list of its players, and its lineup has to follow the ladder so a coach cannot stack a strong player at a low flight to steal a point. A rule like that is only fair if every coach can check a lineup the same way before submitting it. The site already had each team's roster and a season-derived ladder (see the [Lineups AAR](aar-lineups-ladder-matrix.html)), so the checker could sit on top of data coaches never have to type in.

## The rules it enforces

These are the rules the committee settled on in December 2026.

1. Ladder #1 plays No. 1 singles or No. 1 doubles.
2. No. 1 doubles is any two of ladder #1-#6.
3. No. 1 singles ranks higher on the ladder than No. 2 singles. No. 3 singles ranks higher than No. 4 singles.
4. No doubles team may have a lower combined number than the team above it. A team's combined number is the sum of its two players' ladder positions; lower is stronger. Teams with the same number may play in either order.

Three rules carry over from the earlier draft:

- **Absences:** an absent player can't be in the lineup. Nobody moves up: the coach fills the spot with whoever they want, and the other rules still apply.
- **Short lineups:** 11 players default No. 4 singles; 10 default No. 4 doubles; 9 default No. 4 singles and No. 4 doubles; 8 default No. 3 and No. 4 singles and No. 4 doubles; 7 play three singles and two doubles; 6 play four singles and one doubles. 5 or fewer can't field a lineup.
- **Ladder:** only players on the ladder are eligible, and each plays one flight.

These rules allow more than one lineup. A coach may play the top four at No. 1-4 singles and #5 and #6 at No. 1 doubles, or play #1 and #2 at No. 1 doubles and #3-#6 in singles. The committee's four example lineups show this, and all four are built into the tool.

## How the rule got here

The tool was built while the rule was still being written, so it changed with the rule. This is the order it happened in.

**The written draft.** The first version encoded the committee's draft "Ladder and Line-up Format." Two lines of it confused the coaches who answered the survey. Rule 3 said the next-highest player not on No. 1 doubles "must play the #2 singles position" and never said who plays No. 1 singles; the draft's worked examples settled it (the two highest-ranked players not on No. 1 doubles play No. 1 and No. 2 singles). Rule 6 said No. 4 doubles' combined number must be "equal to or higher (numerically)" than No. 3's. Several coaches called this backwards. It is not: a higher number is a weaker team, so it requires No. 3 doubles to be the stronger pair, which is what the draft's example shows (20 and 22). The trouble was the wording. "Higher" reads as better, and here it means worse.

**Comparing versions.** While the committee was still deciding, the tool offered several versions side by side: the draft, the draft with rule 3 read literally, the draft with all four doubles teams in order, a "doubles specialists" version with no top-six pool, and the survey's proposed 50% rule. One lineup could be checked under all of them at once.

**The 50% rule could not work as written.** The proposal said no player may be laddered below the singles position they played in 50% or more of their season matches. Checked against 2026 data, 142 of the 238 teams with eight or more players had no ladder that could satisfy it: players rotate through positions, so a team often has more players with a majority at, say, No. 2 singles than there are top-two ladder spots. That finding went to the committee with the version.

**The new proposal, and a misreading.** The committee then proposed the singles-pairs and doubles-in-order rules above. The first encoding read "the top six can play anywhere" as a requirement that ladder #1-#6 fill No. 1-4 singles and No. 1 doubles, and dropped the rule for ladder #1. The committee's four example lineups showed both readings were wrong: example 3 plays #7 and #9 in singles and puts #4 and #6 at No. 2 doubles, and every example keeps #1 at No. 1 singles or No. 1 doubles. The tool was corrected to match the examples.

**One rule.** Once the committee settled the rules, every other version, every option switch and the comparison table were removed so coaches see one set of rules. Old links to a version still open the tool; they just check against the settled rules.

## What a coach sees

- **The rules**, in the four plain sentences above, at the top of the tab.
- **The committee's example lineups**, loaded onto the selected team's own ladder, each with its result and a button that puts it into the lineup. They are written for 12 players, so a team with fewer available sees a short note instead.
- **The lineup**, eight flights of dropdowns. Each player shows their ladder number on the day ("#3 Michael Wilkes"). A player already in one flight is greyed out in every other dropdown and labelled with where they are, so nobody can be picked twice.
- **"Is this lineup valid?"** beside the lineup. It answers Valid, or Not valid with each thing to fix. Each problem is stated once, with its fix underneath. The flights a broken rule is about turn red.
- **Who's playing today**, a checkbox per player. Marking someone absent moves everyone below them up one, and the lineup's numbers change to match.

## Decisions worth recording

**The tool says what to fix, not just what is wrong.** Every broken rule carries one concrete fix naming the players and flights: "Swap No. 3 singles and No. 4 singles: #3 Michael Wilkes to No. 3 singles, #4 Shaurya Badiganti to No. 4 singles." It is one legal fix, not the only one. Tests require every failing check to carry a fix.

**One instruction per fix.** When ladder #1 sits at No. 2 singles behind a lower-ranked player, two rules break (rule 1 and rule 3), but the fix is one swap. Both problems are listed under that single instruction. An earlier layout said each problem three times (a banner, a rule-by-rule list with a tick or cross on every rule, and a comparison table). Rules the lineup meets are now folded away with a count.

**Equal doubles totals are valid.** The committee was explicit, and the rule text says it in so many words: "Teams with the same number may play in either order." The suggested wording for the rulebook avoids "equal to or higher," which tripped up coaches in the survey, and says what is not allowed instead: "No doubles team may have a lower combined number than the team above it."

**"Top four in singles" is stated as allowed.** The committee's main requirement was that a coach can play their best four at No. 1-4 singles. Nothing in the rules blocks it, and the suggested rule text says so outright, so no coach reads rules 1 and 2 as forcing a top player into doubles.

**Ladder edits insert, never swap.** The ladder tab used to set positions with a dropdown per row, which swapped two players: moving No. 1 down to No. 3 sent No. 3 up to No. 1. Every move now inserts and everyone between slides one place. A coach can drag a row by its handle, type a new number in a row's position box, or type the whole order ("Type the order"), one name per line, where a first or last name is enough if only one player has it.

**No manual roster entry.** A player with no recorded match is not on the roster, so a coach cannot add them here. That is deliberate while the roster is imported: hand entry would create players the match data does not know about. Once coaches report results on the site, they will manage rosters there, behind the coach login.

**Viewing stays public; editing moves behind the coach login.** Ladders, rosters, positions and the lineup check are useful to everyone, including an opponent's coach. Editing a ladder will only be available from a coach's login when the site goes public. Checking a test lineup saves nothing, so it stays public.

**Forfeit placeholders are not players.** Coaches record a forfeited flight by entering a fake player named "Default" or "Default1 Default1." Those were sitting on 19 teams' ladders. `build_lineup_data.py` now skips them, so they never reach a ladder or a lineup.

## Related changes made along the way

- The product was renamed from Cheesybook to **Oregon Scorebook**, with link-preview tags and a description on every page. The old landing address redirects.
- Headings and interface text across the Scorebook pages were rewritten to plain-language rules (18F and Digital.gov guidance, checked with prosekeep), and the small uppercase "eyebrow" labels were removed.
- The tabs fit on a phone: Ladder, Positions, Lineup ✅ on the Lineups page; Results, Ladder, Positions, Flights on the team page.

## Testing

- `node --test tests/functions/*.test.mjs` covers each rule, the committee's four examples (their flights and combined numbers, matched to the committee's sheet), absences, short lineups, the fix text, and the ladder reordering.
- `python3 -m pytest -q` covers the data pipeline, including the lineup builder.
- Every change to the page was checked in a real browser at desktop width and on iPhone SE and iPhone 13 layouts: no script errors and no sideways scrolling.

## What it does not do yet

- **It does not save or lock a lineup.** The rules require a lineup to be fixed before the championship. Saving one belongs with the coach login.
- **It cannot place a player with no recorded match.** See the roster decision above.
- **It does not check the ladder itself.** Whether a ladder honestly reflects players' strength is a question for the league or special district representative who verifies it. The tool checks lineups against whatever ladder is submitted.
