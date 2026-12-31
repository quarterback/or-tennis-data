// What a coach has to do next on a match, and where a match is in the
// reporting workflow. The coach dashboard and the match page both read it, so
// the button on the list always names the step the match page opens on.

const home = (d) => d.is_home !== false;

/** The next step for this coach: { act, label }. `act` is false when they are waiting or done. */
export function nextAction(d) {
  if (d.status === 'draft') {
    if (!home(d)) return { act: false, label: 'View match' };
    return Number(d.flight_count) ? { act: true, label: 'Finish report' } : { act: true, label: 'Enter results' };
  }
  if (d.status === 'reported') return home(d) ? { act: false, label: 'View match' } : { act: true, label: 'Review match' };
  if (d.status === 'returned') return home(d) ? { act: true, label: 'Approve result' } : { act: false, label: 'View match' };
  return { act: false, label: 'View match' };
}

const ORDER = { returned: 0, reported: 1, draft: 2 };

/** Matches this coach has to act on: approvals, then reviews, then drafts, oldest first. */
export function actionQueue(duals) {
  return duals.filter((d) => nextAction(d).act)
    .sort((a, b) => (ORDER[a.status] ?? 9) - (ORDER[b.status] ?? 9)
      || String(a.played_on).localeCompare(String(b.played_on)));
}

/**
 * The three steps of a match and what happens next, for one side of it.
 * `side` is 'home' or 'away'; `other` is the opponent's name.
 */
export function workflow(status, side, other, scoreChanged = false) {
  const isHome = side === 'home';
  const at = { draft: 0, reported: 1, returned: 2, confirmed: 3 }[status] ?? 0;
  const steps = status === 'returned' || scoreChanged
    ? ['Home report', 'Away review', 'Home approval', 'Final']
    : ['Home report', 'Away review', 'Final'];
  const step = status === 'confirmed' ? steps.length - 1 : at;
  const text = {
    draft: isHome
      ? ['Your turn', `Enter each flight and post the result. It then goes to ${other} to review.`]
      : [`Waiting on ${other}`, `The home coach reports first. You then add your players and check the scores.`],
    reported: isHome
      ? [`Waiting on ${other}`, 'They add their players and check the scores. If they approve, the result is final. If they change a score, it comes back to you.']
      : ['Your turn', `Add your players and check the scores. Approving makes the result final. If you change a score, it goes back to ${other} to approve.`],
    returned: isHome
      ? ['Your turn', `${other} changed a score. Check the change below. Approving makes the result final.`]
      : [`Waiting on ${other}`, 'You changed a score, so the home coach approves it. The result is then final.'],
    confirmed: ['Final', 'Both teams approved this result. To change it, contact the site administrator.'],
    void: ['Removed', 'The site administrator removed this match.'],
  }[status] || ['', ''];
  return { steps, step, who: text[0], next: text[1] };
}

const SETS = (l) => (l.sets || []).slice().sort((a, b) => a.number - b.number)
  .map((s) => `${s.homeGames}–${s.awayGames}${s.tiePoints == null ? '' : ` (${s.tiePoints})`}`).join(', ');
const describe = (l) => [SETS(l), l.finish ? { retired: 'retired', default: 'default', forfeit: 'forfeit' }[l.finish] : '']
  .filter(Boolean).join(', ') || 'No score';

/** Flights whose result the away coach changed: Map of "Singles1" to the score as first reported, home games first. */
export function changedFlights(before, after) {
  const out = new Map();
  const key = (l) => `${l.match_type ?? l.matchType}${Number(l.flight)}`;
  const won = (l) => l.home_won ?? l.homeWon ?? null;
  const was = new Map((before || []).map((l) => [key(l), l]));
  for (const l of after || []) {
    const old = was.get(key(l));
    if (old && (describe(old) !== describe(l) || won(old) !== won(l))) out.set(key(l), describe(old));
  }
  return out;
}
