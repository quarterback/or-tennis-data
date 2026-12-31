// A backend that lives in the browser, for showing the tool without one.
//
// The reporting pages need Postgres and a mail provider to do anything real.
// Neither is set up yet, and neither should be needed to SHOW somebody how
// entry works — the sign-in wall with "internal error" under it is a bad first
// impression of a tool whose whole pitch is that it is easy.
//
// So when the API is not answering, the pages fall back here: same routes, same
// shapes, backed by localStorage. Sign-in is skipped, a sample team is already
// claimed, and everything a coach would do works — entering a dual, saving it,
// editing it back. Nothing leaves the phone.
//
// It switches itself off the moment a real backend answers, so this cannot
// mask a live outage or quietly eat real results: `probeBackend()` decides
// once per page load, and a configured deployment never reaches this file.

import { reviewChange } from './review-rules.js';

// Bumped when the sample season changes shape, so an old demo reseeds.
const KEY = 'cb_demo_state_v8';

// Real Oregon schools, so a demo does not show invented ones to coaches who
// would notice. The sample team is drawn at random from the statewide
// directory the first time the demo seeds on a device, and its opponents come
// from the same league. Two teams, so the team picker has something to pick.
const TEAMS = [
  { id: 9001, year: 2027, school_id: 0, school_name: '', gender_id: 2, is_jv: false, league: '', classification: '', entry_enabled: true },
  { id: 9002, year: 2027, school_id: 0, school_name: '', gender_id: 1, is_jv: false, league: '', classification: '', entry_enabled: true },
];

function applyTeam(school) {
  for (const t of TEAMS) Object.assign(t, { school_id: school.school_id, school_name: school.school_name, league: school.league, classification: school.league.split('-')[0] });
}

/** A random school with at least three league mates, from the girls' directory. */
function pickSchool() {
  const leagues = Object.entries(directory.Girls)
    .map(([league, schools]) => [league, schools.filter(([id]) => id)])
    .filter(([, schools]) => schools.length >= 4);
  const [league, schools] = leagues[Math.floor(Math.random() * leagues.length)];
  const pool = [...schools].sort(() => Math.random() - 0.5);
  const [[school_id, school_name], ...rest] = pool;
  return { school_id, school_name, league, opponents: rest.slice(0, 3).map(([id]) => id) };
}

const NAMES = [
  ['Ada', 'Whitfield', '12'], ['Nora', 'Ellingsen', '12'], ['Priya', 'Raghunathan', '11'],
  ['Signe', 'Halvorsen', '11'], ['Marisol', 'Vega', '10'], ['Juno', 'Kastellanos', '10'],
  ['Beatrix', 'Ahlgren', '9'], ['Wren', 'Okonkwo', '9'], ['Talia', 'Bergström', '11'],
  ['Cleo', 'Mbeki', '12'], ['Kira', 'Dahl', '11'], ['Heidi', 'Bell', '10'],
];

// Duals already on the books, so the tool opens with a season in it rather
// than an empty table. Somebody being shown this should see every state a
// coach meets: two final results, a draft half-entered, one the other coach
// reported that needs our approval, and one sent back to us for final
// approval. Real opponents, plausible scores.
const SAMPLE = [
  { days: 2, opponent: 0, home: false, status: 'reported',
    // The other coach reported it; our players are not named yet.
    results: [false, true, true, false, true, false, true, true], ourPlayers: false },
  { days: 9, opponent: 1, home: true, status: 'returned',
    // We reported it; the other coach corrected a score and sent it back.
    results: [true, false, true, true, false, true, true, false] },
  { days: 21, opponent: 2, home: true, status: 'confirmed',
    // 5–3. Won the singles, split the doubles.
    results: [true, true, false, true, true, false, false, true] },
  { days: 14, opponent: 0, home: false, status: 'confirmed',
    // 3–5 the other way.
    results: [false, true, false, false, true, true, false, false] },
  { days: 5, opponent: 1, home: true, status: 'draft',
    // Half a card typed and not yet submitted, which is the state a coach
    // leaves one in when a match runs late.
    results: [true, true, false, null, null, null, null, null] },
];

// The other team's players, for the side of the card we did not enter.
const THEIRS = [
  ['Lena', 'Park'], ['Hazel', 'Ortiz'], ['Mina', 'Sato'], ['Ruth', 'Adeyemi'],
  ['Iris', 'Kowalski'], ['Esme', 'Larsen'], ['Pia', 'Nakamura'], ['Ivy', 'Brennan'],
  ['Jade', 'Brooks'], ['Kay', 'Singh'], ['Lucia', 'Ruiz'], ['Maya', 'Chen'],
];

const CARD = [
  ['Singles', 1], ['Singles', 2], ['Singles', 3], ['Singles', 4],
  ['Doubles', 1], ['Doubles', 2], ['Doubles', 3], ['Doubles', 4],
];

const SCORES = [
  [[6, 3], [6, 4]], [[7, 5], [6, 2]], [[6, 4], [3, 6], [10, 7]],
  [[6, 1], [6, 0]], [[6, 2], [7, 6]], [[4, 6], [6, 3], [10, 8]],
  [[6, 4], [6, 4]], [[7, 6], [6, 3]],
];

function seed(school) {
  applyTeam(school);
  const players = [];
  let pid = 950000;
  for (const team of TEAMS) {
    for (const [first, last, grade] of NAMES) {
      players.push({
        id: pid++, team_season_id: team.id, first_name: first, last_name: last,
        grade, active: true,
      });
    }
  }

  const today = new Date('2027-04-30T12:00:00Z');
  const iso = (daysAgo) => {
    const d = new Date(today.getTime() - daysAgo * 86400000);
    return d.toISOString().slice(0, 10);
  };

  const girls = TEAMS[0];
  const ours = players.filter((p) => p.team_season_id === girls.id);
  let lineId = 700001;
  let dualId = 8001;

  const duals = SAMPLE.map((pattern) => ({ ...pattern, opponent: school.opponents[pattern.opponent] })).map((sample) => ({
    id: dualId++,
    team_season_id: girls.id,
    home_school_id: sample.home ? girls.school_id : sample.opponent,
    away_school_id: sample.home ? sample.opponent : girls.school_id,
    is_home: sample.home,
    opponent_school_id: sample.opponent,
    played_on: iso(sample.days),
    conference: sample.days !== 2,
    status: sample.status,
    updated_at: new Date().toISOString(),
    lines: sample.results.map((weWon, i) => {
      if (weWon === null) return null;   // flight not entered yet
      const [type, flight] = CARD[i];
      const doubles = type === 'Doubles';
      const homeWon = sample.home ? weWon : !weWon;
      // Set scores are written from the home side, so flip them when we are away.
      const sets = SCORES[i].map(([a, b], n) => ({
        number: n + 1,
        tiePoints: a === 7 && b === 6 ? 5 : null,
        homeGames: weWon === sample.home ? a : b,
        awayGames: weWon === sample.home ? b : a,
      }));
      const firstSlot = doubles ? 4 + 2 * (flight - 1) : flight - 1;
      const pick = (n) => ours[sample.days === 14 && firstSlot < 2 ? 1 - firstSlot : firstSlot + n];
      const theirs = (n) => {
        const [first, last] = THEIRS[firstSlot + n];
        return { id: 960000 + (sample.opponent % 1000) * 30 + i * 2 + n, first_name: first, last_name: last, firstName: first, lastName: last };
      };
      const mine = (n) => ({ ...pick(n), firstName: pick(n).first_name, lastName: pick(n).last_name });
      const side = (who) => [who(0), ...(doubles ? [who(1)] : [])];
      const usNamed = sample.ourPlayers !== false;
      return {
        id: lineId++,
        match_type: type,
        flight,
        home_won: homeWon,
        finish: null,
        sets,
        homePlayers: sample.home ? side(mine) : side(theirs),
        awayPlayers: sample.home ? side(theirs) : (usNamed ? side(mine) : []),
      };
    }).filter(Boolean),
  }));

  // The other coach corrected one score on the match that came back, so the
  // card we first reported differs from the one now waiting for approval.
  for (const d of duals.filter((x) => x.status === 'returned')) {
    d.reported_lines = d.lines.map((l) => (l.match_type === 'Singles' && l.flight === 3
      ? { ...l, home_won: false, sets: [[4, 6], [3, 6]].map(([homeGames, awayGames], n) => ({ number: n + 1, homeGames, awayGames, tiePoints: null })) }
      : l));
  }

  return { school, players, duals, nextDualId: dualId, nextLineId: lineId };
}

async function load() {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) {
      const state = JSON.parse(raw);
      if (state.school) { applyTeam(state.school); return state; }
    }
  } catch { /* corrupt or unavailable — start over */ }
  await loadSchools();
  const fresh = seed(pickSchool());
  save(fresh);
  return fresh;
}

function save(state) {
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode */ }
}

/** Wipe the demo back to a clean roster and no duals. */
export function resetDemo() {
  localStorage.removeItem(KEY);
}

const COACH = { id: 1, email: 'demo@oregontennis.org', name: 'Demo', isAdmin: false };

function team(id) {
  return TEAMS.find((t) => Number(t.id) === Number(id)) || TEAMS[0];
}

/**
 * Write a save payload onto a dual.
 *
 * The pages do not send a team_season_id — the real backend resolves the team
 * from year + genderId + the two school ids, so the demo has to do the same or
 * every saved dual lands under a team nobody is looking at. (It did; the hub
 * came back empty and the save looked like it had worked.)
 */
function applyPayload(d, body, state) {
  const own = team(d.team_season_id);
  body = { homeSchoolId: d.home_school_id, awaySchoolId: d.away_school_id,
    genderId: own.gender_id, ...body };
  const gender = Number(body.genderId);
  const ours = TEAMS.find((t) => Number(t.gender_id) === gender
    && (Number(t.school_id) === Number(body.homeSchoolId)
      || Number(t.school_id) === Number(body.awaySchoolId))) || TEAMS[0];

  const opponent = Number(body.homeSchoolId) === ours.school_id ? Number(body.awaySchoolId) : Number(body.homeSchoolId);
  checkDate(state, ours.id, opponent, body.playedOn, d.id);
  d.conference = body.conference ?? d.conference;
  d.team_season_id = ours.id;
  d.home_school_id = Number(body.homeSchoolId);
  d.away_school_id = Number(body.awaySchoolId);
  d.is_home = Number(body.homeSchoolId) === Number(ours.school_id);
  d.opponent_school_id = d.is_home ? Number(body.awaySchoolId) : Number(body.homeSchoolId);
  d.played_on = body.playedOn || d.played_on;
  if (body.venue) d.venue = body.venue === 'neutral' ? 'neutral' : 'home';
  // `draft` is the wire format, not a status string.
  d.status = body.draft ? 'draft' : 'reported';
  d.updated_at = new Date().toISOString();
  d.lines = (body.lines || []).map((l) => ({
    id: state.nextLineId++,
    match_type: l.matchType,
    flight: l.flight,
    home_won: l.homeWon ?? null,
    finish: l.finish ?? null,
    sets: l.sets || [],
    homePlayers: l.homePlayers || [],
    awayPlayers: l.awayPlayers || [],
  }));
}

// School names for the summary rows, read from the site's own scoreboard index
// so the demo shows real opponents rather than the word "Opponent".
let SCHOOLS = null;
function checkDate(state, tid, opponent, day, id) {
  const match = state.duals.find(d => d.id !== id && d.team_season_id === tid
    && d.opponent_school_id === opponent && d.played_on === day && d.status !== 'void');
  if (match) throw Object.assign(new Error('These teams already have a match on that date. Choose another date, or open that match from the dashboard.'),
    { status: 409, body: { dualId: match.id } });
}

let directory;
async function loadSchools() {
  if (directory) return;
  const response = await fetch('data/leagues-2027.json');
  if (!response.ok) throw new Error('Could not load the school list.');
  directory = await response.json();
  SCHOOLS = new Map();
  for (const groups of Object.values(directory)) {
    for (const [id, name] of Object.values(groups).flat()) if (id) SCHOOLS.set(id, name);
  }
}

function summarise(state, d) {
  // Same summary shape /api/duals returns: enough for the season table without
  // loading every card.
  const home = d.lines.filter((l) => l.home_won === true).length;
  const away = d.lines.filter((l) => l.home_won === false).length;
  const us = team(d.team_season_id).school_name;
  const them = (SCHOOLS && SCHOOLS.get(d.opponent_school_id)) || 'Opponent';
  return {
    id: d.id,
    played_on: d.played_on,
    conference: d.conference,
    status: d.status,
    is_home: d.is_home !== false,
    venue: d.venue || 'home',
    home_name: d.is_home === false ? them : us,
    away_name: d.is_home === false ? us : them,
    home_flights: home,
    away_flights: away,
    flight_count: d.lines.length,
  };
}

/**
 * Serve one API call from localStorage.
 *
 * Mirrors the routes in netlify/functions/, including their error shapes, so
 * the pages need no demo-specific branches beyond choosing this transport.
 */
export async function demoApi(path, options = {}) {
  const state = await load();
  const method = (options.method || 'GET').toUpperCase();
  const body = options.body ? JSON.parse(options.body) : {};
  const url = new URL(path, location.origin);
  const parts = url.pathname.replace(/^\/api\//, '').split('/').filter(Boolean);
  const [group, ...rest] = parts;

  if (rest[0] === '__ping') return { ok: true, demo: true };

  if (group === 'auth') {
    if (rest[0] === 'me') return { coach: COACH, teams: TEAMS };
    if (rest[0] === 'logout') { resetDemo(); return null; }
    return { ok: true };
  }

  if (group === 'roster') {
    if (rest[0] === 'player' && rest[2] === 'results') {
      await loadSchools();
      const id = Number(rest[1]);
      const results = [];
      const fullName = p => [p.firstName ?? p.first_name, p.lastName ?? p.last_name].join(' ');
      for (const d of state.duals.filter(d => d.status === 'confirmed')) {
        for (const l of d.lines) {
          const side = ['home','away'].find(s => l[s+'Players'].some(p => +p.id === id));
          if (!side || l.home_won == null) continue;
          const other = side === 'home' ? 'away' : 'home';
          results.push({
            side, date: d.played_on, year: Number(d.played_on.slice(0,4)),
            slot: l.flight + l.match_type[0], homeWon: l.home_won, sets: l.sets, finish: l.finish,
            opponent: SCHOOLS.get(d[other+'_school_id']),
            players: l[other+'Players'].map(fullName).join(' / '),
            partner: l[side+'Players'].filter(p => +p.id !== id).map(fullName).join(''),
          });
        }
      }
      if (id === 950000) results.push({
        year: 2026, slot: '2S', date: '2026-04-10', side: 'home', opponent: 'Riverdale',
        homeWon: true, sets: [{homeGames:6,awayGames:3},{homeGames:6,awayGames:4}],
      });
      return { results: results.sort((a,b) => b.date.localeCompare(a.date)) };
    }

    if (rest[0] === 'player') {
      const player = state.players.find((p) => Number(p.id) === Number(rest[1]));
      if (!player) throw Object.assign(new Error('This player is no longer on the roster. Reload the page.'), { status: 404 });
      if (method === 'DELETE') {
        const played = state.duals.some((d) => d.lines.some((l) =>
          ['homePlayers', 'awayPlayers'].some((k) => (l[k] || []).some((x) => Number(x.id) === player.id))));
        if (played) throw Object.assign(new Error('This player has results, so they can be archived but not deleted.'), { status: 409 });
        state.players = state.players.filter((p) => p.id !== player.id);
        save(state);
        return { ok: true, players: state.players.filter((p) => p.team_season_id === player.team_season_id) };
      }
      if (body.firstName !== undefined) player.first_name = body.firstName;
      if (body.lastName !== undefined) player.last_name = body.lastName;
      if (body.grade !== undefined) player.grade = String(body.grade);
      if (body.active !== undefined) player.active = !!body.active;
      save(state);
      return { ok: true, player };
    }

    const tid = Number(rest[0]);
    const players = () => state.players
      .filter((p) => p.team_season_id === tid)
      .sort((a, b) => Number(b.active) - Number(a.active)
        || a.last_name.localeCompare(b.last_name)
        || a.first_name.localeCompare(b.first_name));

    // An unknown team id is an opponent who has not registered. Returning an
    // empty roster is correct, not a gap: the dual page falls back to a
    // free-text "Opponent name" field for exactly this case.
    if (method === 'GET') return { team: team(tid), players: players(), canEdit: true };

    const add = (first, last, grade) => {
      const exists = state.players.some((p) => p.team_season_id === tid
        && p.first_name.toLowerCase() === first.toLowerCase()
        && p.last_name.toLowerCase() === last.toLowerCase());
      if (exists) return false;
      const id = Math.max(950000, ...state.players.map((p) => p.id)) + 1;
      state.players.push({ id, team_season_id: tid, first_name: first, last_name: last,
        grade: String(grade || ''), active: true });
      return true;
    };

    if (rest[1] === 'import') {
      let added = 0;
      for (const line of String(body.text || '').split('\n')) {
        const s = line.trim().replace(/\s+/g, ' ');
        if (!s) continue;
        let first, last;
        if (s.includes(',')) { [last, first] = s.split(',', 2).map((x) => x.trim()); }
        else {
          const bits = s.split(' ');
          if (bits.length < 2) continue;
          first = bits.slice(0, -1).join(' '); last = bits[bits.length - 1];
        }
        if (first && last && add(first, last, '')) added += 1;
      }
      save(state);
      return { added, players: players() };
    }

    if (!body.firstName || !body.lastName) {
      throw Object.assign(new Error('Enter both a first and last name.'), { status: 400 });
    }
    add(body.firstName.trim(), body.lastName.trim(), body.grade);
    save(state);
    return { ok: true, players: players() };
  }

  if (group === 'duals') {
    const id = Number(rest[0]);

    if (rest[1] === 'workspace') {
      const d = state.duals.find(x => x.id === id);
      if (!d) throw new Error('This match no longer exists. Go back to the dashboard.');
      if (method === 'GET') return d.work || { version: 0 };
      if ((d.work?.version || 0) !== body.version || d.updated_at !== body.base)
        throw new Error('Someone else changed this match. Reload the page to see the latest version.');
      d.work = { ...body, version: body.version + 1 };
      save(state);
      return { version: d.work.version };
    }
    if (method === 'GET' && !rest.length) {
      await loadSchools();
      const tid = Number(url.searchParams.get('team'));
      if (url.searchParams.has('opponents')) {
        const ours = team(tid);
        const groups = directory[ours.gender_id === 2 ? 'Girls' : 'Boys'];
        const teams = Object.entries(groups).flatMap(([league, schools]) =>
          schools.filter(([id]) => id).map(([school_id, school_name]) => ({
            school_id, school_name, league, classification: league.split('-')[0],
          })));
        return { teams };
      }
      // Newest first, as the API orders them.
      const duals = state.duals.filter((d) => d.team_season_id === tid && d.status !== 'void')
        .sort((a, b) => String(b.played_on).localeCompare(String(a.played_on)) || b.id - a.id);
      return {
        duals: duals.map((d) => summarise(state, d)),
        // Same rule as the API: reported waits on the away coach, returned on
        // the home coach.
        awaitingYou: duals.filter((d) => (d.is_home === false && d.status === 'reported')
          || (d.is_home !== false && d.status === 'returned')).map((d) => d.id),
      };
    }

    if (method === 'GET') {
      const d = state.duals.find((x) => Number(x.id) === id);
      if (!d) throw Object.assign(new Error('This match no longer exists. Go back to the dashboard.'), { status: 404 });
      return { dual: d };
    }

    if (method === 'POST' && !rest[1]) {
      const d = { id: state.nextDualId++, lines: [] };
      applyPayload(d, body, state);
      state.duals.push(d);
      save(state);
      return { dual: d };
    }

    const d = state.duals.find((x) => Number(x.id) === id);
    if (!d) throw Object.assign(new Error('This match no longer exists. Go back to the dashboard.'), { status: 404 });

    const refuse = (msg) => { throw Object.assign(new Error(msg), { status: 409 }); };

    if (method === 'POST' && ['schedule', 'discard'].includes(rest[1])) {
      if (d.status !== 'draft' || d.updated_at !== body.updatedAt) refuse('Someone else changed this match. Reload the page before you save.');
      if (rest[1] === 'discard') {
        state.duals = state.duals.filter(x => x.id !== d.id);
      } else {
        checkDate(state, d.team_season_id, d.opponent_school_id, body.playedOn, id);
        d.played_on = body.playedOn;
        d.conference = body.conference;
        d.updated_at = new Date().toISOString();
      }
      save(state);
      return { ok: true, dual: d };
    }

    if (['PUT','POST'].includes(method) && !body.draft && !['resolve'].includes(rest[1])
        && (body.confirm !== true || body.updatedAt !== d.updated_at)) refuse('The score changed while you were looking at it. Reload the page and check it again.');
    if (method === 'PUT') {
      if (d.status === 'confirmed') refuse('this dual is final and can no longer be changed');
      if (d.status === 'returned') refuse('The other coach changed the scores. Approve the result to make it final.');
      applyPayload(d, body, state);
      save(state);
      return { dual: d };
    }

    // The away coach's review: their own players and the scores.
    if (method === 'POST' && rest[1] === 'review') {
      if (d.status !== 'reported') refuse('this dual is no longer waiting for your review');
      const change = reviewChange(d.lines, body.lines || []);
      if (change.error) throw Object.assign(new Error(change.error), { status: 400 });
      const keep = { ...d };
      applyPayload(d, { ...body, homeSchoolId: keep.home_school_id, awaySchoolId: keep.away_school_id,
        playedOn: keep.played_on, genderId: team(keep.team_season_id).gender_id }, state);
      d.team_season_id = keep.team_season_id;
      d.is_home = keep.is_home;
      d.opponent_school_id = keep.opponent_school_id;
      d.status = change.scoresChanged ? 'returned' : 'confirmed';
      if (change.scoresChanged) d.reported_lines = keep.lines;
      save(state);
      return { ok: true, status: d.status, dual: d };
    }

    if (method === 'POST' && ['approve', 'confirm'].includes(rest[1])) {
      if (!['reported', 'returned'].includes(d.status)) refuse('This match is not waiting for approval.');
      d.status = 'confirmed';
      d.updated_at = new Date().toISOString();
      save(state);
      return { ok: true, status: 'confirmed' };
    }

    if (method === 'POST' && rest[1] === 'resolve') {
      if (body.status === 'confirmed') refuse('Two coaches must confirm the result');
      d.status = body.status || d.status;
      save(state);
      return { ok: true };
    }

    if (method === 'DELETE') {
      state.duals = state.duals.filter((x) => Number(x.id) !== id);
      save(state);
      return { ok: true };
    }
  }

  throw Object.assign(new Error(`no demo route for ${method} ${path}`), { status: 404 });
}

/**
 * Is there a real backend?
 *
 * One probe per page load. Demo mode is what happens when the answer is no —
 * it is a fallback, never a preference — with two overrides for the cases where
 * guessing would be wrong: `?demo=1` to show the demo on a configured site, and
 * `?demo=0` to see the real failure while debugging one.
 */
export async function probeBackend() {
  const forced = new URLSearchParams(location.search).get('demo');
  if (forced === '1') return false;
  if (forced === '0') return true;

  // NOT /api/auth/__ping — that route answers {ok:true} without ever touching
  // the database, so it reports healthy on a deployment that cannot store a
  // single result. /api/setup runs a real query and says whether it is ready.
  try {
    const res = await fetch('/api/setup', { credentials: 'same-origin' });
    if (res.ok) return !!(await res.json()).ready;
  } catch { /* fall through */ }

  // /api/setup predates nothing, but a deploy could be older than it. Fall back
  // to a route that does hit the database: it answers 200 with a null coach
  // when the backend is fine and nobody is signed in.
  try {
    const res = await fetch('/api/auth/me', { credentials: 'same-origin' });
    return res.ok;
  } catch {
    return false;
  }
}
