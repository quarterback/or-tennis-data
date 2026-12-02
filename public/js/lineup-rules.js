// OSAA Team Tennis State Championships — Ladder and Line-up Format.
//
// THE RULE IS NOT SETTLED. The committee is choosing between several versions,
// so every point still under discussion is an OPTION here, and PRESETS name the
// versions on the table. lineups.html lets the committee switch between them
// and compare one lineup under all of them at once.
// tests/functions/lineup-rules.test.mjs pins every preset against the draft's
// two worked examples.
//
// Pure: no DOM, no fetch.
//
// Format: 8 flights, 4 singles + 4 doubles (Dual Match Format 1).
//
// What every version shares (the draft, numbered as in the draft):
//   2) The #1 player on the ladder plays No. 1 singles or No. 1 doubles.
//   6) No. 3 singles ranks higher on the ladder than No. 4 singles.
//   8) An absent player is removed and everyone below moves up one; the rules
//      then apply to the shifted ladder.
//   Final Ladder Submission 1) only players on the ladder are eligible.
//
// What the options vary:
//   rule3        'examples' — S1 and S2 are the two highest-ranked players not
//                  on No. 1 doubles, in order (how both worked examples read).
//                'literal'  — the text of rule 3: the highest-ranked player not
//                  on No. 1 doubles (other than ladder #1 at S1) plays No. 2
//                  singles; if #1 plays doubles, No. 1 singles is open.
//   d1Pool       6 (draft), 4, 8, or 0 = any player on the ladder.
//   doublesOrder 'd3d4' — the draft: D4's combined ladder number is equal to or
//                  higher than D3's.
//                'all'  — every doubles flight: D1 <= D2 <= D3 <= D4.
//   fiftyRule    false, or true — a player may not be laddered lower than the
//                  singles position they played in 50%+ of their season matches
//                  (survey proposal). Needs each player's season positions.
//   shortDefaults 'draft' — rule 9 as written.
//                 'eight-doubles' — with 8 players, default No. 3 and No. 4
//                  doubles instead (survey proposal); 9-11 as the draft.
//   rule3 'pairs' — the 2026-12 proposal: No. 1 singles ranks above No. 2, and
//                  No. 3 above No. 4. Nothing else ties singles to the ladder.
//   topRule      true (draft) — ladder #1 plays No. 1 singles or No. 1 doubles.
//                false — no separate rule for #1 (the 2026-12 proposal).
//   topSix       false (draft), or true — ladder #1-#6 fill No. 1-4 singles and
//                  No. 1 doubles, in any arrangement (the 2026-12 proposal: a
//                  school may play its best four at No. 1-4 singles and #5/#6 at
//                  No. 1 doubles, or arrange the six any other way). With fewer
//                  singles flights (rule 9), the group shrinks to match.

export const SINGLES = ['S1', 'S2', 'S3', 'S4'];
export const DOUBLES = ['D1', 'D2', 'D3', 'D4'];
export const FLIGHTS = [...SINGLES, ...DOUBLES];
export const FLIGHT_NAME = {
  S1: 'No. 1 singles', S2: 'No. 2 singles', S3: 'No. 3 singles', S4: 'No. 4 singles',
  D1: 'No. 1 doubles', D2: 'No. 2 doubles', D3: 'No. 3 doubles', D4: 'No. 4 doubles',
};
export const FULL_LINEUP = 12;

export const DRAFT = Object.freeze({
  topSix: false, topRule: true, rule3: 'examples', d1Pool: 6, doublesOrder: 'd3d4',
  fiftyRule: false, shortDefaults: 'draft',
});

// The choices for each option, in the order the page lists them.
export const OPTIONS = [
  { key: 'topSix', label: 'No. 1-4 singles and No. 1 doubles', choices: [
    [false, 'No requirement (draft)'],
    [true, 'Must be ladder #1-#6, in any order'],
  ] },
  { key: 'topRule', label: 'Ladder #1 must play', choices: [
    [true, 'No. 1 singles or No. 1 doubles (draft)'],
    [false, 'Any of those top six spots'],
  ] },
  { key: 'rule3', label: 'Singles order', choices: [
    ['examples', 'No. 1 and No. 2 singles are the two highest-ranked players not on No. 1 doubles (draft examples)'],
    ['literal', 'Only No. 2 singles is set (draft text as written)'],
    ['pairs', 'No. 1 above No. 2, and No. 3 above No. 4'],
  ] },
  { key: 'd1Pool', label: 'No. 1 doubles comes from', choices: [
    [6, 'Ladder #1-#6 (draft)'],
    [4, 'Ladder #1-#4'],
    [8, 'Ladder #1-#8'],
    [0, 'Anyone on the ladder'],
  ] },
  { key: 'doublesOrder', label: 'Doubles order', choices: [
    ['d3d4', 'No. 3 doubles at least as strong as No. 4 (draft)'],
    ['all', 'Each doubles team at least as strong as the one below it'],
  ] },
  { key: 'fiftyRule', label: '50% rule', choices: [
    [false, 'Off (draft)'],
    [true, 'On'],
  ] },
  { key: 'shortDefaults', label: 'With 8 players, default', choices: [
    ['draft', 'No. 3 and No. 4 singles and No. 4 doubles (draft)'],
    ['eight-doubles', 'No. 3 and No. 4 doubles'],
  ] },
];

// The versions on the table. `id` is what the page puts in its URL.
export const PRESETS = [
  { id: 'draft', name: 'Draft (current text)', opts: { ...DRAFT },
    note: 'The latest written draft. Rule 3 follows its worked examples.' },
  { id: 'topsix', name: 'Top six in any order (new proposal)',
    opts: { ...DRAFT, topSix: true, topRule: false, rule3: 'pairs', doublesOrder: 'all' },
    note: 'Ladder #1-#6 fill No. 1-4 singles and No. 1 doubles in any order. No. 1 singles ranks above No. 2, No. 3 above No. 4, and each doubles team is at least as strong as the one below it.' },
  { id: 'literal', name: 'Draft, rule 3 as literally written', opts: { ...DRAFT, rule3: 'literal' },
    note: 'Rule 3 as worded: when #1 plays doubles, it names no one for No. 1 singles.' },
  { id: 'ordered', name: 'Draft + all doubles in order', opts: { ...DRAFT, doublesOrder: 'all' },
    note: 'All four doubles teams must be in order of strength.' },
  { id: 'specialists', name: 'Doubles specialists', opts: { ...DRAFT, d1Pool: 0, doublesOrder: 'all' },
    note: 'Anyone may play No. 1 doubles. All four doubles teams must be in order.' },
  { id: 'fifty', name: 'Draft + 50% rule', opts: { ...DRAFT, fiftyRule: true },
    note: 'No one is laddered below the singles position they played most of the season.' },
];

export const CHECK_NAME = {
  size: 'Enough players', complete: 'Every flight filled', defaults: 'Short-lineup defaults',
  eligible: 'Eligible players', top: 'Ladder #1 placement', d1pool: 'No. 1 doubles pool',
  s1: 'No. 1 singles', s2: 'No. 2 singles', s1s2: 'No. 1 and No. 2 singles order',
  s3s4: 'No. 3 and No. 4 singles order', topsix: 'Top six placement',
  d1d2: 'Doubles order', d2d3: 'Doubles order', d3d4: 'Doubles order', fifty: '50% rule',
};

export function presetById(id) { return PRESETS.find((p) => p.id === id) || null; }
export function withDefaults(opts) { return { ...DRAFT, ...(opts || {}) }; }

// Rule 9: which flights are defaulted for a given number of available players.
export function defaultedFlights(available, opts) {
  const o = withDefaults(opts);
  if (available >= 12) return [];
  if (available === 11) return ['S4'];
  if (available === 10) return ['D4'];
  if (available === 9) return ['S4', 'D4'];
  if (available === 8) return o.shortDefaults === 'eight-doubles' ? ['D3', 'D4'] : ['S3', 'S4', 'D4'];
  return null; // below 8: no version defines a lineup
}

// Rule 8: the ladder the rules apply to on the day. Returns pid -> rank (1-based).
export function effectiveRanks(ladder, absent = []) {
  const out = new Map();
  const gone = new Set(absent);
  let r = 0;
  for (const pid of ladder) if (!gone.has(pid)) out.set(pid, ++r);
  return out;
}

// A lineup that satisfies every version: singles in ladder order, then doubles
// pairs in ladder order. The coach edits from here.
export function defaultLineup(ladder, absent = [], opts) {
  const order = [...effectiveRanks(ladder, absent).keys()];
  const off = new Set(defaultedFlights(order.length, opts) || []);
  const lineup = {};
  let i = 0;
  for (const f of SINGLES) lineup[f] = off.has(f) ? null : (order[i++] ?? null);
  for (const f of DOUBLES) {
    if (off.has(f)) { lineup[f] = null; continue; }
    lineup[f] = [order[i++] ?? null, order[i++] ?? null];
  }
  return lineup;
}

// Different ways to arrange the top of a ladder, to show the committee and
// coaches that a version allows more than one lineup. Each entry lists ladder
// positions (1-based, on the day) for No. 1-4 singles and then the No. 1
// doubles pair; everyone below fills No. 2-4 doubles in ladder order. They are
// examples to look at under any version, not lineups any version endorses: the
// page shows each one's result under the version on screen.
export const EXAMPLE_PATTERNS = [
  { id: 'singles-first', name: 'Best four in singles',
    note: '#1-#4 play No. 1-4 singles; #5 and #6 play No. 1 doubles.',
    singles: [1, 2, 3, 4], d1: 'next' },
  { id: 'top-pair', name: 'Top two in doubles',
    note: '#1 and #2 play No. 1 doubles; #3-#6 play singles.',
    singles: [3, 4, 5, 6], d1: [1, 2] },
  { id: 'one-singles', name: '#1 in singles, #2 and #3 in doubles',
    note: '#1 plays No. 1 singles; #2 and #3 play No. 1 doubles.',
    singles: [1, 4, 5, 6], d1: [2, 3] },
  { id: 'one-four', name: '#1 and #4 in doubles',
    note: '#1 and #4 play No. 1 doubles; #2, #3, #5 and #6 play singles.',
    singles: [2, 3, 5, 6], d1: [1, 4] },
  { id: 'four-six', name: '#4 and #6 in doubles',
    note: '#4 and #6 play No. 1 doubles; #5 plays No. 4 singles.',
    singles: [1, 2, 3, 5], d1: [4, 6] },
  { id: 'one-at-three', name: '#1 at No. 3 singles',
    note: '#2 and #3 play No. 1 and No. 2 singles, #1 plays No. 3 and #4 plays No. 4.',
    singles: [2, 3, 1, 4], d1: [5, 6] },
];

// Build the example lineups for this ladder. With fewer than four singles
// flights (rule 9) only the patterns that still make sense are offered, cut
// down to the singles flights that are played.
export function exampleLineups(ladder, absent = [], opts) {
  const order = [...effectiveRanks(ladder, absent).keys()];
  const off = new Set(defaultedFlights(order.length, opts) || []);
  const singles = SINGLES.filter((f) => !off.has(f));
  const n = singles.length;
  const out = [];
  for (const pat of EXAMPLE_PATTERNS) {
    // A pattern is used only if, cut to the singles played, it still uses
    // exactly the top n + 2 players.
    const s = pat.singles.slice(0, n);
    const d1 = pat.d1 === 'next' ? [n + 1, n + 2] : pat.d1;
    const top = [...s, ...d1];
    if (new Set(top).size !== n + 2 || Math.max(...top) > n + 2) continue;
    if (order.length < n + 2) break;
    const pick = (r) => order[r - 1] ?? null;
    const lineup = {};
    SINGLES.forEach((f) => { lineup[f] = null; });
    singles.forEach((f, i) => { lineup[f] = pick(s[i]); });
    lineup.D1 = d1.map(pick);
    const rest = order.slice(n + 2);
    let i = 0;
    for (const f of DOUBLES.slice(1)) {
      if (off.has(f)) { lineup[f] = null; continue; }
      lineup[f] = [rest[i++] ?? null, rest[i++] ?? null];
    }
    out.push({ id: pat.id, name: pat.name, note: pat.note, lineup });
  }
  return out;
}

function pidsAt(lineup, f) {
  const v = lineup[f];
  if (!v) return [];
  return (Array.isArray(v) ? v : [v]).filter(Boolean);
}

// 50% rule. seasonSlots: pid -> { S1: n, ..., D4: n } (season appearances).
// Returns pid -> { k, n, total }: the singles position number (1-4) they
// played in 50%+ of their matches, and the counts behind it.
export function majoritySingles(seasonSlots = {}) {
  const out = new Map();
  for (const [pid, slots] of Object.entries(seasonSlots)) {
    const total = Object.values(slots || {}).reduce((a, b) => a + (b || 0), 0);
    if (!total) continue;
    for (const f of SINGLES) {
      if ((slots[f] || 0) * 2 >= total) { out.set(pid, { k: Number(f[1]), n: slots[f], total }); break; }
    }
  }
  return out;
}

// Check a lineup under one version of the rules.
//   lineup: { S1: pid|null, ..., D1: [pid|null, pid|null]|null, ... }
//   opts:   see the header; missing keys take the draft's value
//   ctx:    { seasonSlots, names } — season positions for the 50% rule, and
//           pid -> name to make its messages readable
// Returns { valid, available, defaulted, checks: [{ id, rule, ok, na, text, fix }] }.
// Every check is reported, passing or not, so the page can show the whole list.
// A failing check carries `fix`: what to change, in plain language, naming the
// players and flights involved. It is one way to repair the lineup, not the
// only one — the coach may prefer another legal arrangement.
export function validateLineup(ladder, lineup, absent = [], opts, ctx = {}) {
  const o = withDefaults(opts);
  const ranks = effectiveRanks(ladder, absent);
  const available = ranks.size;
  const listed = new Set(ladder);
  const gone = new Set(absent);
  const defaulted = defaultedFlights(available, o);
  const checks = [];
  const add = (id, rule, ok, text, na = false, fix = '') =>
    checks.push({ id, name: CHECK_NAME[id] || id, rule, ok: na ? true : ok, na, text, fix: (na || ok) ? '' : fix });
  const rk = (pid) => ranks.get(pid);
  const tag = (pid) => (rk(pid) ? `#${rk(pid)}` : '?');
  const nm = (pid) => (ctx.names && ctx.names[pid]) || '';
  // "#3 Jane Doe" — the ladder number on the day and the name, for fix text.
  const who = (pid) => [tag(pid), nm(pid)].filter(Boolean).join(' ');
  const where = new Map(); // pid -> flight, for "they are at No. 3 singles now"
  for (const f of FLIGHTS) for (const pid of pidsAt(lineup, f)) if (!where.has(pid)) where.set(pid, f);
  const now = (pid) => (where.has(pid) ? ` (now at ${FLIGHT_NAME[where.get(pid)]})` : ' (not in the lineup now)');
  const unused = () => [...ranks.keys()].filter((p) => !where.has(p));

  if (defaulted === null) {
    add('size', '9', false,
      `Only ${available} players are available. The format defines lineups for 8 to 12 players.`, false,
      `Add players to the ladder or clear an absence so at least 8 are available.`);
    return { valid: false, available, defaulted: [], checks };
  }
  const off = new Set(defaulted);

  // Every flight filled (or defaulted, per rule 9).
  const missing = [];
  const shouldDefault = [];
  for (const f of FLIGHTS) {
    const need = f[0] === 'S' ? 1 : 2;
    const have = pidsAt(lineup, f).length;
    if (off.has(f)) { if (have) shouldDefault.push(f); }
    else if (have < need) missing.push(f);
  }
  const spare = unused();
  add('complete', '1', missing.length === 0,
    missing.length ? `Empty: ${missing.map((f) => FLIGHT_NAME[f]).join(', ')}.`
                   : 'Every flight is filled.', false,
    `Fill ${missing.map((f) => FLIGHT_NAME[f]).join(', ')}` +
      (spare.length ? `. Available and not yet in the lineup: ${spare.slice(0, 6).map(who).join(', ')}.` : '.'));
  if (available < FULL_LINEUP) {
    const names = defaulted.map((f) => FLIGHT_NAME[f]).join(', ');
    add('defaults', '9', shouldDefault.length === 0,
      shouldDefault.length
        ? `With ${available} players, ${names} must be defaulted; ` +
          `${shouldDefault.map((f) => FLIGHT_NAME[f]).join(', ')} has a player in it.`
        : `With ${available} players, ${names} is defaulted.`, false,
      `Empty ${shouldDefault.map((f) => FLIGHT_NAME[f]).join(' and ')} and leave it as a default. ` +
      `Use those players elsewhere in the lineup if a flight still needs them.`);
  }

  // Eligibility: on the ladder, present, and in one flight only.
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
  add('eligible', 'Ladder rule 1', bad.length === 0,
    bad.length ? `Ineligible: ${[...new Set(bad)].join('; ')}.` : 'Every player is on the ladder and plays once.',
    false, cap([...new Set(fixes)].join('; ')) + '.');

  // Rule 2: ladder #1 at S1 or D1.
  const top = [...ranks.keys()][0];
  const topAt = seen.get(top);
  if (o.topRule) {
    add('top', '2', topAt === 'S1' || topAt === 'D1',
      topAt === 'S1' || topAt === 'D1'
        ? `Ladder #1 plays ${FLIGHT_NAME[topAt]}.`
        : 'Ladder #1 must play No. 1 singles or No. 1 doubles.',
      false, `Move ${who(top)}${now(top)} to No. 1 singles or into No. 1 doubles.`);
  }

  // Rule 3a: D1 pool.
  const d1 = pidsAt(lineup, 'D1');
  if (o.d1Pool) {
    const d1Out = d1.filter((p) => !(rk(p) <= o.d1Pool));
    add('d1pool', '3', d1.length === 2 && d1Out.length === 0,
      d1.length < 2 ? 'No. 1 doubles is not filled.'
        : d1Out.length ? `No. 1 doubles must come from ladder #1-#${o.d1Pool}; ${d1Out.map(tag).join(' and ')} is outside it.`
        : `No. 1 doubles is ${d1.map(tag).join(' / ')}, inside the top ${o.d1Pool}.`,
      d1.length < 2,
      `Replace ${d1Out.map(who).join(' and ')} on No. 1 doubles with ` +
        `${d1Out.length > 1 ? 'players' : 'a player'} ranked #1-#${o.d1Pool}: ` +
        `${[...ranks.keys()].filter((p) => rk(p) <= o.d1Pool && !d1.includes(p)).map(who).join(', ')}.`);
  } else {
    add('d1pool', '3', true, 'No. 1 doubles may be any two players on the ladder.', true);
  }

  // Top six (2026-12 proposal): ladder #1-#k fill the singles flights and
  // No. 1 doubles, k being how many seats those flights have on the day.
  if (o.topSix) {
    const seats = ['S1', 'S2', 'S3', 'S4', 'D1'].filter((f) => !off.has(f));
    const k = seats.reduce((n, f) => n + (f[0] === 'S' ? 1 : 2), 0);
    const inSeats = seats.flatMap((f) => pidsAt(lineup, f));
    const full = inSeats.length === k;
    const outsiders = inSeats.filter((p) => !(rk(p) <= k));
    const missing = [...ranks.keys()].filter((p) => rk(p) <= k && !inSeats.includes(p));
    // Defaults only ever remove singles from the bottom, so the singles seats
    // are always No. 1 to No. n.
    const ns = seats.filter((f) => f[0] === 'S').length;
    const seatText = `${ns === 2 ? 'No. 1 and No. 2' : `No. 1-${ns}`} singles and No. 1 doubles`;
    const swaps = outsiders.map((p, i) => {
      const m = missing[i];
      if (!m) return `move ${who(p)} out of ${FLIGHT_NAME[where.get(p)]}`;
      return where.has(m)
        ? `swap ${who(p)} (${FLIGHT_NAME[where.get(p)]}) and ${who(m)} (${FLIGHT_NAME[where.get(m)]})`
        : `put ${who(m)} in ${FLIGHT_NAME[where.get(p)]} in place of ${who(p)}`;
    });
    add('topsix', 'Top six', !outsiders.length && !missing.length,
      !outsiders.length && !missing.length
        ? `Ladder #1-#${k} fill ${seatText}.`
        : `${seatText} must be ladder #1-#${k} in some order. ${outsiders.map(tag).join(' and ')} ${outsiders.length > 1 ? 'are' : 'is'} not.`,
      !full && !outsiders.length,
      swaps.length ? swaps.join('; ').replace(/^./, (c) => c.toUpperCase()) + '.' : '');
    // The flights this check is about: where the outsiders sit, and where the
    // top-six players who belong in their place are now.
    checks[checks.length - 1].flights = [...new Set([...outsiders, ...missing].map((p) => where.get(p)).filter(Boolean))];
  }

  // Rule 3b: who plays S1 and S2.
  const d1Set = new Set(d1);
  const notD1 = [...ranks.keys()].filter((p) => !d1Set.has(p));
  const s1 = pidsAt(lineup, 'S1')[0], s2 = pidsAt(lineup, 'S2')[0];
  if (o.rule3 === 'pairs') {
    if (s1 && s2) {
      add('s1s2', 'Singles', rk(s1) < rk(s2),
        rk(s1) < rk(s2) ? `No. 1 singles (${tag(s1)}) ranks above No. 2 singles (${tag(s2)}).`
                        : `No. 1 singles (${tag(s1)}) must rank above No. 2 singles (${tag(s2)}).`,
        false, `Swap No. 1 and No. 2 singles: ${who(s2)} to No. 1 singles, ${who(s1)} to No. 2 singles.`);
    } else {
      add('s1s2', 'Singles', true, "Doesn't apply yet: No. 1 and No. 2 singles aren't both filled.", true);
    }
  } else if (o.rule3 === 'literal') {
    // Ladder #1 at S1 is rule 2. Beyond that, the text pins only No. 2 singles:
    // the highest-ranked player not on D1, setting aside whoever is at S1.
    const want = notD1.filter((p) => p !== s1)[0];
    add('s1', '3', true, d1Set.has(top)
      ? 'No. 1 singles is the coach\'s choice: rule 3 as written names no one for it when #1 plays doubles.'
      : 'No. 1 singles is ladder #1 (rule 2).', true);
    if (!s2) add('s2', '3', true, 'No. 2 singles is not filled.', true);
    else add('s2', '3', s2 === want,
      s2 === want
        ? `No. 2 singles is ${tag(s2)}, the next-highest-ranked player not on No. 1 doubles.`
        : `No. 2 singles must be the next-highest-ranked player not on No. 1 doubles (${tag(want)}).`,
      false, `Put ${who(want)}${now(want)} at No. 2 singles, and move ${who(s2)} to another flight.`);
  } else {
    // Fix text for a wrong player at No. 1 / No. 2 singles under the examples' reading.
    const singlesFix = (f, got, want) => {
      const other = f === 'S1' ? 'S2' : 'S1';
      if (where.get(want) === other && got === (f === 'S1' ? notD1[1] : notD1[0])) {
        return `Swap No. 1 and No. 2 singles: ${who(notD1[0])} to No. 1 singles, ${who(notD1[1])} to No. 2 singles.`;
      }
      let t = `Put ${who(want)}${now(want)} at ${FLIGHT_NAME[f]}, and move ${who(got)} to another flight.`;
      if (where.has(want) && where.get(want)[0] === 'D') {
        t += ` If you want ${nm(want) || tag(want)} in doubles instead, the only doubles flight they can play is No. 1 doubles: ` +
          'the two highest-ranked players not on No. 1 doubles must play No. 1 and No. 2 singles.';
      }
      return t;
    };
    for (const [f, got, want] of [['S1', s1, notD1[0]], ['S2', s2, notD1[1]]]) {
      const which = f === 'S1' ? 'highest' : 'next-highest';
      if (!got) { add(f.toLowerCase(), '3', true, `${FLIGHT_NAME[f]} is not filled.`, true); continue; }
      add(f.toLowerCase(), '3', got === want,
        got === want
          ? `${FLIGHT_NAME[f]} is ${tag(got)}, the ${which}-ranked player not on No. 1 doubles.`
          : `${FLIGHT_NAME[f]} must be the ${which}-ranked player not on No. 1 doubles (${tag(want)}).`,
        false,
        singlesFix(f, got, want));
    }
  }

  // Rule 6a: S3 above S4.
  const s3 = pidsAt(lineup, 'S3')[0], s4 = pidsAt(lineup, 'S4')[0];
  if (s3 && s4) {
    add('s3s4', '6', rk(s3) < rk(s4),
      rk(s3) < rk(s4) ? `No. 3 singles (${tag(s3)}) ranks above No. 4 singles (${tag(s4)}).`
                      : `No. 3 singles (${tag(s3)}) must rank above No. 4 singles (${tag(s4)}).`,
      false, `Swap No. 3 and No. 4 singles: ${who(s4)} to No. 3 singles, ${who(s3)} to No. 4 singles.`);
  } else {
    add('s3s4', '6', true, "Doesn't apply yet: No. 3 and No. 4 singles aren't both filled.", true);
  }

  // Rule 6b: doubles order on combined ladder number (lower = stronger).
  const sum = (f) => {
    const p = pidsAt(lineup, f);
    return p.length === 2 && p.every(rk) ? rk(p[0]) + rk(p[1]) : null;
  };
  const pairs = o.doublesOrder === 'all' ? [['D1', 'D2'], ['D2', 'D3'], ['D3', 'D4']] : [['D3', 'D4']];
  for (const [a, b] of pairs) {
    const ca = sum(a), cb = sum(b);
    const id = `${a}${b}`.toLowerCase();
    if (ca === null || cb === null) {
      add(id, '6', true, `Doesn't apply yet: ${FLIGHT_NAME[a]} and ${FLIGHT_NAME[b]} aren't both filled.`, true);
      continue;
    }
    add(id, '6', cb >= ca,
      cb >= ca ? `${FLIGHT_NAME[a]} (${ca}) is equal to or stronger than ${FLIGHT_NAME[b]} (${cb}).`
               : `${FLIGHT_NAME[b]} (combined ${cb}) is a stronger pair than ${FLIGHT_NAME[a]} (combined ${ca}); ` +
                 `${FLIGHT_NAME[a]} must be equal or stronger.`,
      false,
      `Swap the two pairs: ${pidsAt(lineup, b).map(who).join(' / ')} to ${FLIGHT_NAME[a]} and ` +
        `${pidsAt(lineup, a).map(who).join(' / ')} to ${FLIGHT_NAME[b]}. ` +
        `Or re-pair them so ${FLIGHT_NAME[a]}'s combined number is ${cb} or lower.`);
  }

  // 50% rule: a check on the LADDER (as submitted, before absences).
  if (o.fiftyRule) {
    const maj = majoritySingles(ctx.seasonSlots);
    const name = (pid) => (ctx.names && ctx.names[pid]) || pid;
    const pos = new Map(ladder.map((pid, i) => [pid, i + 1]));
    const low = [...maj].filter(([pid, m]) => pos.has(pid) && pos.get(pid) > m.k);
    add('fifty', '50%', low.length === 0,
      !ctx.seasonSlots ? 'No season positions to check against.'
        : low.length
          ? `Lower on the ladder than the singles position they played most: ${low.map(([pid, m]) => `${name(pid)} (No. ${m.k} singles in ${m.n} of ${m.total} matches, laddered #${pos.get(pid)})`).join('; ')}.`
          : 'No player is laddered below the singles position they played 50%+ of the season.',
      !ctx.seasonSlots,
      `On the Ladder tab, move ${low.map(([pid, m]) => `${name(pid)} up to #${m.k} or higher`).join('; ')}.` +
        ([1, 2, 3, 4].some((k) => [...maj.values()].filter((m) => m.k <= k).length > k)
          ? ` This team has more players with a 50% season position in the top spots than there are spots, so no ladder satisfies the rule as written.`
          : ''));
  }

  // When putting the right player at No. 1 singles also puts ladder #1 there,
  // rule 2 and rule 3 have the same fix. Give them the same text, so the page
  // can list both problems under one instruction instead of two.
  const topC = checks.find((c) => c.id === 'top' && !c.ok);
  const s1C = checks.find((c) => c.id === 's1' && !c.ok);
  if (topC && s1C && notD1[0] === top) topC.fix = s1C.fix;

  return { valid: checks.every((c) => c.ok), available, defaulted, checks };
}

// Combined ladder number of a doubles pair on the day, or null.
export function combined(ladder, pair, absent = []) {
  const ranks = effectiveRanks(ladder, absent);
  if (!pair || pair.length !== 2 || !pair.every((p) => ranks.has(p))) return null;
  return ranks.get(pair[0]) + ranks.get(pair[1]);
}
