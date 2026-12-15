// OSAA Team Tennis State Championships — lineup rules.
//
// The ONE place the lineup rules live. lineups.html uses it to check a lineup
// as a coach builds it; tests/functions/lineup-rules.test.mjs pins it against
// the committee's four example lineups. Pure: no DOM, no fetch.
//
// Format: 8 flights, 4 singles + 4 doubles.
//
// The rules (settled by the committee, 2026-12):
//   1. Ladder #1 plays No. 1 singles or No. 1 doubles.
//   2. No. 1 doubles is any two of ladder #1-#6.
//   3. Singles: No. 1 singles ranks higher on the ladder than No. 2 singles,
//      and No. 3 higher than No. 4. Nothing else ties singles to the ladder,
//      so a coach may play the top four at No. 1-4 singles, or put top
//      players in doubles.
//   4. Doubles: a team's combined number is the sum of its two players'
//      ladder positions; lower is stronger. No doubles team may have a lower
//      combined number than the team above it. Equal numbers are allowed.
// Carried over from the draft:
//   Absences: an absent player can't be in the lineup. Nobody moves up: every
//     other player keeps their ladder number, the coach fills the spot with
//     whoever they want, and the rules above still apply.
//   Short lineups: 11 players default No. 4 singles, 10 default No. 4
//     doubles, 9 default No. 4 singles and No. 4 doubles, 8 default No. 3 and
//     No. 4 singles and No. 4 doubles. 7 play three singles and two doubles;
//     6 play four singles and one doubles. That is five flights, enough to
//     win. 5 or fewer cannot field a lineup.
//   Ladder: only players listed on the ladder are eligible.
//
// The versions discussed before (the written draft, its variants and the
// survey's 50% rule) were removed once the committee settled these rules;
// see AAR-playoff-lineup-validator.md.

export const SINGLES = ['S1', 'S2', 'S3', 'S4'];
export const DOUBLES = ['D1', 'D2', 'D3', 'D4'];
export const FLIGHTS = [...SINGLES, ...DOUBLES];
export const FLIGHT_NAME = {
  S1: 'No. 1 singles', S2: 'No. 2 singles', S3: 'No. 3 singles', S4: 'No. 4 singles',
  D1: 'No. 1 doubles', D2: 'No. 2 doubles', D3: 'No. 3 doubles', D4: 'No. 4 doubles',
};
export const FULL_LINEUP = 12;
export const D1_POOL = 6;
export const MIN_PLAYERS = 6;

// Short names for each check, used where a rule is named rather than explained.
export const CHECK_NAME = {
  size: 'Enough players', complete: 'Every flight filled', defaults: 'Short-lineup defaults',
  eligible: 'Eligible players', top: 'Ladder #1 placement', d1pool: 'No. 1 doubles pool',
  s1s2: 'No. 1 and No. 2 singles order', s3s4: 'No. 3 and No. 4 singles order',
  d1d2: 'Doubles order', d2d3: 'Doubles order', d3d4: 'Doubles order',
};

// The rules as the page shows them to coaches.
export const RULE_TEXT = [
  'Ladder #1 plays No. 1 singles or No. 1 doubles.',
  'No. 1 doubles is any two of ladder #1-#6.',
  'No. 1 singles ranks higher on the ladder than No. 2 singles. No. 3 singles ranks higher than No. 4 singles.',
  "No doubles team may have a lower combined number than the team above it. A team's combined number is the sum of its two players' ladder positions; lower is stronger. Teams with the same number may play in either order.",
];

// Short lineups: which flights are defaulted for a given number of available players.
export function defaultedFlights(available) {
  if (available >= 12) return [];
  if (available === 11) return ['S4'];
  if (available === 10) return ['D4'];
  if (available === 9) return ['S4', 'D4'];
  if (available === 8) return ['S3', 'S4', 'D4'];
  if (available === 7) return ['S4', 'D3', 'D4'];
  if (available === 6) return ['D2', 'D3', 'D4'];
  return null; // 5 or fewer: no lineup is defined
}

// The available players and their ladder numbers. Returns pid -> rank
// (1-based). An absent player is left out; nobody else's number changes.
export function effectiveRanks(ladder, absent = []) {
  const out = new Map();
  const gone = new Set(absent);
  ladder.forEach((pid, i) => { if (!gone.has(pid)) out.set(pid, i + 1); });
  return out;
}

// A legal lineup built straight from the ladder: singles in ladder order, then
// doubles pairs in ladder order. The coach edits from here.
export function defaultLineup(ladder, absent = []) {
  const order = [...effectiveRanks(ladder, absent).keys()];
  const off = new Set(defaultedFlights(order.length) || []);
  const build = (doublesFirst) => {
    const lineup = {};
    let i = 0;
    // With absences near the top, singles-first can push No. 1 doubles outside
    // the top six. Seating No. 1 doubles first keeps it inside.
    const d1 = doublesFirst && !off.has('D1') ? [order[i++] ?? null, order[i++] ?? null] : null;
    for (const f of SINGLES) lineup[f] = off.has(f) ? null : (order[i++] ?? null);
    for (const f of DOUBLES) {
      if (off.has(f)) { lineup[f] = null; continue; }
      lineup[f] = f === 'D1' && d1 ? d1 : [order[i++] ?? null, order[i++] ?? null];
    }
    return lineup;
  };
  const first = build(false);
  if (!absent.length || validateLineup(ladder, first, absent).valid) return first;
  return build(true);
}

// The committee's four example lineups, written against a 12-player ladder.
// Each lists ladder positions (1-based): No. 1-4 singles, then the
// four doubles pairs. They show coaches more than one legal way to split the
// top of a ladder between singles and doubles.
export const COMMITTEE_EXAMPLES = [
  { id: 'top-four-singles', name: 'Top four in singles',
    note: '#1-#4 play singles; #5 and #6 play No. 1 doubles.',
    singles: [1, 2, 3, 4], doubles: [[5, 6], [7, 8], [9, 10], [11, 12]] },
  { id: 'top-two-doubles', name: 'Top two in doubles',
    note: '#1 and #2 play No. 1 doubles; #3-#6 play singles.',
    singles: [3, 4, 5, 6], doubles: [[1, 2], [7, 8], [9, 10], [11, 12]] },
  { id: 'spread', name: 'Top six spread across singles and doubles',
    note: '#1 and #3 play No. 1 and No. 2 singles; #2/#5 and #4/#6 play No. 1 and No. 2 doubles; #7 and #9 play No. 3 and No. 4 singles.',
    singles: [1, 3, 7, 9], doubles: [[2, 5], [4, 6], [8, 10], [11, 12]] },
  { id: 'equal-doubles', name: 'Equal combined numbers in doubles',
    note: 'No. 3 and No. 4 doubles both total 21, which is allowed.',
    singles: [1, 4, 7, 8], doubles: [[2, 5], [3, 6], [9, 12], [10, 11]] },
];

// The examples on this team's ladder. They are written for twelve players, so
// they are offered only when twelve or more are available.
export function exampleLineups(ladder, absent = []) {
  const order = [...effectiveRanks(ladder, absent).keys()];
  if (order.length < FULL_LINEUP) return [];
  const pick = (r) => order[r - 1];
  return COMMITTEE_EXAMPLES.map((e) => {
    const lineup = {};
    SINGLES.forEach((f, i) => { lineup[f] = pick(e.singles[i]); });
    DOUBLES.forEach((f, i) => { lineup[f] = e.doubles[i].map(pick); });
    return { id: e.id, name: e.name, note: e.note, lineup };
  // With someone absent an example can fall outside the rules; leave it out.
  }).filter((e) => !absent.length || validateLineup(ladder, e.lineup, absent).valid);
}

function pidsAt(lineup, f) {
  const v = lineup[f];
  if (!v) return [];
  return (Array.isArray(v) ? v : [v]).filter(Boolean);
}

// Check a lineup.
//   lineup: { S1: pid|null, ..., D1: [pid|null, pid|null]|null, ... }
//   ctx:    { names } — pid -> name, to make fix text readable
// Returns { valid, available, defaulted, checks: [{ id, name, rule, ok, na, text, fix }] }.
// Every check is reported, passing or not. A failing check carries `fix`: one
// way to repair the lineup, in plain language, naming the players and flights.
export function validateLineup(ladder, lineup, absent = [], ctx = {}) {
  const ranks = effectiveRanks(ladder, absent);
  const available = ranks.size;
  const listed = new Set(ladder);
  const gone = new Set(absent);
  const defaulted = defaultedFlights(available);
  const checks = [];
  const add = (id, rule, ok, text, na = false, fix = '') =>
    checks.push({ id, name: CHECK_NAME[id] || id, rule, ok: na ? true : ok, na, text, fix: (na || ok) ? '' : fix });
  const rk = (pid) => ranks.get(pid);
  const tag = (pid) => (rk(pid) ? `#${rk(pid)}` : '?');
  const nm = (pid) => (ctx.names && ctx.names[pid]) || '';
  // "#3 Jane Doe" — the ladder number and the name, for fix text.
  const who = (pid) => [tag(pid), nm(pid)].filter(Boolean).join(' ');
  const where = new Map(); // pid -> flight, for "now at No. 3 singles"
  for (const f of FLIGHTS) for (const pid of pidsAt(lineup, f)) if (!where.has(pid)) where.set(pid, f);
  const now = (pid) => (where.has(pid) ? ` (now at ${FLIGHT_NAME[where.get(pid)]})` : ' (not in the lineup now)');
  const unused = () => [...ranks.keys()].filter((p) => !where.has(p));

  if (defaulted === null) {
    add('size', 'Short lineups', false,
      `Only ${available} players are available. A lineup needs at least ${MIN_PLAYERS}.`, false,
      `Add players to the ladder or clear an absence so at least ${MIN_PLAYERS} are available.`);
    return { valid: false, available, defaulted: [], checks };
  }
  const off = new Set(defaulted);

  // Every flight filled, or defaulted.
  const missing = [];
  const shouldDefault = [];
  for (const f of FLIGHTS) {
    const need = f[0] === 'S' ? 1 : 2;
    const have = pidsAt(lineup, f).length;
    if (off.has(f)) { if (have) shouldDefault.push(f); }
    else if (have < need) missing.push(f);
  }
  const spare = unused();
  add('complete', 'Lineup', missing.length === 0,
    missing.length ? `Empty: ${missing.map((f) => FLIGHT_NAME[f]).join(', ')}.` : 'Every flight is filled.', false,
    `Fill ${missing.map((f) => FLIGHT_NAME[f]).join(', ')}` +
      (spare.length ? `. Available and not yet in the lineup: ${spare.slice(0, 6).map(who).join(', ')}.` : '.'));
  if (available < FULL_LINEUP) {
    const names = defaulted.map((f) => FLIGHT_NAME[f]).join(', ');
    add('defaults', 'Short lineups', shouldDefault.length === 0,
      shouldDefault.length
        ? `With ${available} players, ${names} must be defaulted; ` +
          `${shouldDefault.map((f) => FLIGHT_NAME[f]).join(', ')} has a player in it.`
        : `With ${available} players, ${names} is defaulted.`, false,
      `Empty ${shouldDefault.map((f) => FLIGHT_NAME[f]).join(' and ')} and leave it as a default. ` +
      'Use those players elsewhere in the lineup if a flight still needs them.');
  }

  // Ladder: on the ladder, present, and in one flight only.
  const seen = new Map();
  const bad = [], fixes = [];
  for (const f of FLIGHTS) for (const pid of pidsAt(lineup, f)) {
    if (!listed.has(pid)) {
      bad.push(`a player not on the ladder is in ${FLIGHT_NAME[f]}`);
      fixes.push(`replace the player in ${FLIGHT_NAME[f]} with someone on the ladder`);
    } else if (gone.has(pid)) {
      bad.push(`an absent player${nm(pid) ? ` (${nm(pid)})` : ''} is in ${FLIGHT_NAME[f]}`);
      fixes.push(`take ${nm(pid) || 'the absent player'} out of ${FLIGHT_NAME[f]}, or clear their absence`);
    }
    if (seen.has(pid)) {
      bad.push(`${nm(pid) || 'the same player'} is in both ${FLIGHT_NAME[seen.get(pid)]} and ${FLIGHT_NAME[f]}`);
      fixes.push(`keep ${nm(pid) || 'that player'} in one of ${FLIGHT_NAME[seen.get(pid)]} or ${FLIGHT_NAME[f]} and put someone else in the other`);
    } else seen.set(pid, f);
  }
  const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);
  add('eligible', 'Ladder', bad.length === 0,
    bad.length ? `Ineligible: ${[...new Set(bad)].join('; ')}.` : 'Every player is on the ladder and plays once.',
    false, cap([...new Set(fixes)].join('; ')) + '.');

  // Rule 1: ladder #1 at No. 1 singles or No. 1 doubles.
  const top = ladder[0];
  const topOut = gone.has(top);
  const topAt = seen.get(top);
  add('top', 'Rule 1', topAt === 'S1' || topAt === 'D1',
    topOut ? "Doesn't apply: ladder #1 is absent."
      : topAt === 'S1' || topAt === 'D1'
      ? `Ladder #1 plays ${FLIGHT_NAME[topAt]}.`
      : 'Ladder #1 must play No. 1 singles or No. 1 doubles.',
    topOut, `Move ${who(top)}${now(top)} to No. 1 singles or into No. 1 doubles.`);

  // Rule 2: No. 1 doubles from the top six.
  const d1 = pidsAt(lineup, 'D1');
  const d1Out = d1.filter((p) => !(rk(p) <= D1_POOL));
  add('d1pool', 'Rule 2', d1.length === 2 && d1Out.length === 0,
    d1.length < 2 ? 'No. 1 doubles is not filled.'
      : d1Out.length ? `No. 1 doubles must come from ladder #1-#${D1_POOL}; ${d1Out.map(tag).join(' and ')} ${d1Out.length > 1 ? 'are' : 'is'} outside it.`
      : `No. 1 doubles is ${d1.map(tag).join(' / ')}, inside the top ${D1_POOL}.`,
    d1.length < 2,
    `Replace ${d1Out.map(who).join(' and ')} on No. 1 doubles with ` +
      `${d1Out.length > 1 ? 'players' : 'a player'} ranked #1-#${D1_POOL}: ` +
      `${[...ranks.keys()].filter((p) => rk(p) <= D1_POOL && !d1.includes(p)).map(who).join(', ')}.`);

  // Rule 3: singles in pairs.
  for (const [a, b, id] of [['S1', 'S2', 's1s2'], ['S3', 'S4', 's3s4']]) {
    const pa = pidsAt(lineup, a)[0], pb = pidsAt(lineup, b)[0];
    if (!pa || !pb) {
      add(id, 'Rule 3', true, `Doesn't apply yet: ${FLIGHT_NAME[a]} and ${FLIGHT_NAME[b]} aren't both filled.`, true);
      continue;
    }
    add(id, 'Rule 3', rk(pa) < rk(pb),
      rk(pa) < rk(pb) ? `${FLIGHT_NAME[a]} (${tag(pa)}) ranks above ${FLIGHT_NAME[b]} (${tag(pb)}).`
                      : `${FLIGHT_NAME[a]} (${tag(pa)}) must rank above ${FLIGHT_NAME[b]} (${tag(pb)}).`,
      false, `Swap ${FLIGHT_NAME[a]} and ${FLIGHT_NAME[b]}: ${who(pb)} to ${FLIGHT_NAME[a]}, ${who(pa)} to ${FLIGHT_NAME[b]}.`);
  }

  // Rule 4: doubles in order on combined ladder number (lower = stronger; equal allowed).
  const sum = (f) => {
    const p = pidsAt(lineup, f);
    return p.length === 2 && p.every(rk) ? rk(p[0]) + rk(p[1]) : null;
  };
  for (const [a, b] of [['D1', 'D2'], ['D2', 'D3'], ['D3', 'D4']]) {
    const ca = sum(a), cb = sum(b);
    const id = `${a}${b}`.toLowerCase();
    if (ca === null || cb === null) {
      add(id, 'Rule 4', true, `Doesn't apply yet: ${FLIGHT_NAME[a]} and ${FLIGHT_NAME[b]} aren't both filled.`, true);
      continue;
    }
    add(id, 'Rule 4', cb >= ca,
      cb >= ca ? `${FLIGHT_NAME[a]} (${ca}) is equal to or stronger than ${FLIGHT_NAME[b]} (${cb}).`
               : `${FLIGHT_NAME[b]} (combined ${cb}) is a stronger pair than ${FLIGHT_NAME[a]} (combined ${ca}); ` +
                 `${FLIGHT_NAME[a]} must be equal or stronger.`,
      false,
      `Swap the two pairs: ${pidsAt(lineup, b).map(who).join(' / ')} to ${FLIGHT_NAME[a]} and ` +
        `${pidsAt(lineup, a).map(who).join(' / ')} to ${FLIGHT_NAME[b]}. ` +
        `Or re-pair them so ${FLIGHT_NAME[a]}'s combined number is ${cb} or lower.`);
  }

  // When ladder #1 sits at No. 2 singles behind a lower-ranked No. 1, rule 1
  // and rule 3 have the same fix: swap No. 1 and No. 2 singles. Give them the
  // same text so the page lists both problems under one instruction.
  const topC = checks.find((c) => c.id === 'top' && !c.ok);
  const s12 = checks.find((c) => c.id === 's1s2' && !c.ok);
  if (topC && s12 && topAt === 'S2') topC.fix = s12.fix;

  return { valid: checks.every((c) => c.ok), available, defaulted, checks };
}

// Combined ladder number of a doubles pair, or null.
export function combined(ladder, pair, absent = []) {
  const ranks = effectiveRanks(ladder, absent);
  if (!pair || pair.length !== 2 || !pair.every((p) => ranks.has(p))) return null;
  return ranks.get(pair[0]) + ranks.get(pair[1]);
}
