// League standings: who is above whom, and which teams share a place.
//
// Record decides, then the other record, then head to head. Power Index does
// not order a league; the committee picks fields, not an index.

/** W-L-T as a fraction, a tie counting half: the same convention as the record. */
export function pct(rec) {
  const [w, l, t] = String(rec || '0-0-0').split('-').map(Number);
  const n = (w || 0) + (l || 0) + (t || 0);
  return n ? ((w || 0) + (t || 0) * 0.5) / n : -1;
}

export function played(rec) {
  const [w, l, t] = String(rec || '0-0-0').split('-').map(Number);
  return (w || 0) + (l || 0) + (t || 0);
}

// A record ranks a team once it has three matches behind it. Under that,
// percentage says 1-0-0 beats 10-1-0; the team is listed below, unranked,
// rather than hidden.
export const MIN_MATCHES = 3;

// How close two teams may be on percentage before head-to-head reorders them.
// The same band the champion derivation and the playoff simulator use.
const H2H_BAND = 0.1;

function beatsHead(a, b, by) {
  let n = 0;
  for (const r of a.results || []) {
    if (by === 'league' && r.league === false) continue;
    if (String(r.opponentId) !== String(b.schoolId)) continue;
    if (r.h2h === 'W') n += 1; else if (r.h2h === 'L') n -= 1;
  }
  return n > 0;
}

/**
 * One league in order: [{ team, place }].
 *
 * `place` is "3", or "T3" on every team that shares third, or "" for a team
 * with too few matches to rank. Teams share a place when their records are
 * level and neither won the head to head.
 */
export function standings(teams, by = 'league') {
  const key = (t) => (by === 'league' ? t.leagueRecord : t.record);
  const other = (t) => (by === 'league' ? t.record : t.leagueRecord);
  // Nobody past three matches yet means nothing to separate, so the gate
  // stays off rather than unranking the whole league.
  const anyQualify = teams.some((t) => played(key(t)) >= MIN_MATCHES);
  const qualifies = (t) => !anyQualify || played(key(t)) >= MIN_MATCHES;

  const sorted = [...teams].sort((a, b) =>
    pct(key(b)) - pct(key(a))
    || pct(other(b)) - pct(other(a))
    || String(a.name).localeCompare(String(b.name)));
  const order = sorted.filter(qualifies);
  const rest = sorted.filter((t) => !qualifies(t));

  // Swap neighbors inside the band when the lower one won the head to head,
  // until the order settles.
  for (let guard = 0; guard < 50; guard += 1) {
    let changed = false;
    for (let i = 0; i < order.length - 1; i += 1) {
      const [a, b] = [order[i], order[i + 1]];
      if (Math.abs(pct(key(a)) - pct(key(b))) > H2H_BAND) continue;
      if (beatsHead(b, a, by)) { order[i] = b; order[i + 1] = a; changed = true; }
    }
    if (!changed) break;
  }

  const groups = [];
  order.forEach((t, i) => {
    const prev = order[i - 1];
    const level = prev && pct(key(prev)) === pct(key(t))
      && !beatsHead(prev, t, by) && !beatsHead(t, prev, by);
    if (level) groups.at(-1).teams.push(t);
    else groups.push({ place: i + 1, teams: [t] });
  });
  return [
    ...groups.flatMap((g) => g.teams.map((team) => ({ team, place: `${g.teams.length > 1 ? 'T' : ''}${g.place}` }))),
    ...rest.map((team) => ({ team, place: '' })),
  ];
}

/** A record the way scoreboards print it: (5-4-1), or (5-4) with no ties. */
export function recordText(record) {
  const m = /^(\d+)-(\d+)(?:-(\d+))?$/.exec(String(record ?? '').trim());
  if (!m) return record ? String(record) : '';
  return `(${m[1]}-${m[2]}${Number(m[3]) ? `-${m[3]}` : ''})`;
}
