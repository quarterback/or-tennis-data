// What the away coach may change when they review a reported dual.
//
// The home coach reports the dual. The away coach then reviews it, and may:
//
//   - name or correct their OWN players, and
//   - correct the scores.
//
// They may not change the home team's players or which flights were played.
//
// If the away coach changes only their own players, they are agreeing with
// the result, so the dual is approved and final. If they change any score, it
// goes back to the home coach once for final approval, and then it is final.
//
// Shared by the Netlify function (netlify/functions/duals.mjs) and the demo
// backend (js/coach-demo.js), so the two cannot disagree about what a change is.

/** Read either the stored shape (match_type, home_won) or the wire shape. */
function norm(line) {
  const matchType = line.matchType ?? line.match_type;
  const flight = Number(line.flight);
  const homeWon = line.homeWon ?? line.home_won ?? null;
  const finish = line.finish || null;
  const sets = (line.sets || [])
    .map((s) => ({
      n: Number(s.number),
      h: Number(s.homeGames),
      a: Number(s.awayGames),
      t: s.tiePoints == null ? null : Number(s.tiePoints),
    }))
    .sort((x, y) => x.n - y.n);
  const ids = (list) => (list || []).map((p) => (p && p.id != null ? Number(p.id) : null));
  return {
    key: `${matchType}${flight}`,
    score: JSON.stringify({ homeWon, finish, sets }),
    home: ids(line.homePlayers),
  };
}

/**
 * Compare a reported card with the away coach's reviewed copy.
 *
 * Returns { error } when the review changes something the away coach may not
 * change, otherwise { scoresChanged } — true when the dual has to go back to
 * the home coach for final approval.
 */
export function reviewChange(before, after) {
  const a = new Map((before || []).map((l) => { const n = norm(l); return [n.key, n]; }));
  const b = new Map((after || []).map((l) => { const n = norm(l); return [n.key, n]; }));

  if (a.size !== b.size || [...a.keys()].some((k) => !b.has(k))) {
    return { error: 'You can change your players and the scores, but not which flights were played.' };
  }

  let scoresChanged = false;
  for (const [key, was] of a) {
    const now = b.get(key);
    const sameHome = was.home.length === now.home.length
      && was.home.every((id, i) => id !== null && id === now.home[i]);
    if (!sameHome) {
      return { error: "You can change your own players, but not the home team's." };
    }
    if (was.score !== now.score) scoresChanged = true;
  }
  return { scoresChanged };
}

/**
 * Where a dual stands, in words a coach reads.
 *
 * `side` is 'home' or 'away': the same status asks different things of the
 * two coaches.
 */
export function statusFor(status, side) {
  const home = side === 'home';
  switch (status) {
    case 'draft':
      return { label: 'Draft', kind: 'warn', yourTurn: home,
        text: home ? 'Not submitted yet.' : 'The home coach has not submitted this yet.' };
    case 'reported':
      return { label: home ? 'Waiting for opponent' : 'Needs your approval', kind: 'warn', yourTurn: !home,
        text: home ? 'Waiting for the other coach to approve.'
          : 'Check your players and the scores, then approve.' };
    case 'returned':
      return { label: home ? 'Needs your final approval' : 'Waiting for home coach', kind: 'warn', yourTurn: home,
        text: home ? 'The other coach changed the scores. Approve to make this final.'
          : 'Sent back to the home coach for final approval.' };
    case 'confirmed':
      return { label: 'Final', kind: 'ok', yourTurn: false, text: 'Both coaches approved. This dual is final.' };
    case 'void':
      return { label: 'Removed', kind: 'error', yourTurn: false, text: 'An administrator removed this dual.' };
    default:
      return { label: status, kind: '', yourTurn: false, text: '' };
  }
}
