import { applyBrand } from './brand.js';
import { demoApi, probeBackend, resetDemo } from './coach-demo.js';

// Session handling and fetch wrappers shared by the coach-* pages.
//
// The four reporting pages each need identical sign-in handling, identical error
// reporting and the same backend health chip the SD1 tools use. Duplicating that
// four times is how they drift, so it lives here. Everything else on each page
// stays self-contained, the way the rest of public/ works.

export const FLIGHTS = [
  { matchType: 'Singles', flight: 1, label: '1S' },
  { matchType: 'Singles', flight: 2, label: '2S' },
  { matchType: 'Singles', flight: 3, label: '3S' },
  { matchType: 'Singles', flight: 4, label: '4S' },
  { matchType: 'Doubles', flight: 1, label: '1D' },
  { matchType: 'Doubles', flight: 2, label: '2D' },
  { matchType: 'Doubles', flight: 3, label: '3D' },
  { matchType: 'Doubles', flight: 4, label: '4D' },
];

/**
 * How a flight ended.
 *
 * `skipped` is not stored — the flight is simply left out of the dual, so it
 * counts for neither team and drops out of the flight denominator. That is what
 * makes a short card score correctly, and coaches agreeing to play a subset of
 * the eight is ordinary practice, not an exception.
 */
export const OUTCOMES = [
  { key: 'played', label: 'Completed' },
  { key: 'retired', label: 'Retired' },
  { key: 'default', label: 'Default' },
  { key: 'forfeit', label: 'Forfeit' },
];

/** Outcomes that need no score: one side simply took the point. */
export const AWARDED = new Set(['forfeit', 'default']);

const CONTESTED = new Set(['played', 'retired']);

/** True when a coach has put anything at all into a flight. */
export function lineTouched(line) {
  return Boolean(line && ((line.homePlayers || []).some(Boolean)
    || (line.awayPlayers || []).some(Boolean)
    || String(line.scoreText || '').trim()
    || (line.sets || []).length
    || line.homeWon != null
    || (line.outcome && line.outcome !== 'played' && line.outcome !== 'skipped')));
}

/**
 * Point out a gap in the lineup: No. 3 singles has a result but No. 2 singles
 * is blank. Usually that is a typo in the flight. It is not an error, because
 * coaches can agree to play any lineup, so the page shows it and lets them
 * submit. Returns an array of messages, empty when there is no gap.
 *
 * `lines` is index-aligned with FLIGHTS.
 */
export function cardProblems(lines) {
  const problems = [];
  for (const matchType of ['Singles', 'Doubles']) {
    const indexes = FLIGHTS
      .map((f, i) => ({ f, i }))
      .filter(({ f }) => f.matchType === matchType);
    const played = (i) => CONTESTED.has(lines[i].outcome) && lineTouched(lines[i]);
    let deepest = 0;
    for (const { f, i } of indexes) if (played(i)) deepest = f.flight;
    for (const { f, i } of indexes) {
      if (f.flight >= deepest || lineTouched(lines[i])) continue;
      const kind = matchType.toLowerCase();
      problems.push(`No. ${f.flight} ${kind} is blank, but No. ${deepest} ${kind} has a result. Check the flight numbers.`);
      break;
    }
  }
  return problems;
}

export function escapeHtml(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// AP style: abbreviate Jan., Feb., Aug., Sept., Oct., Nov. and Dec. with a
// date; spell out March through July. Days of the week are never abbreviated.
const AP_MONTHS = ['Jan.', 'Feb.', 'March', 'April', 'May', 'June', 'July',
  'Aug.', 'Sept.', 'Oct.', 'Nov.', 'Dec.'];
const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

/** "Dec. 15", or "Tuesday, Dec. 15" with { day: true }. */
export function fmtDate(iso, { day = false } = {}) {
  if (!iso) return '';
  // Date-only strings parse as UTC, which shows as the previous day west of
  // Greenwich. Split the parts rather than let the Date constructor decide.
  const [y, m, d] = String(iso).slice(0, 10).split('-').map(Number);
  if (!y || !m || !d) return String(iso);
  const date = `${AP_MONTHS[m - 1]} ${d}`;
  return day ? `${DAYS[new Date(y, m - 1, d).getDay()]}, ${date}` : date;
}

// Resolved once per page load by requireSession(); null until then.
let DEMO = null;

export function isDemo() { return DEMO === true; }

/** Fetch JSON from the API, turning a non-2xx into a thrown Error. */
export async function api(path, options = {}) {
  if (DEMO) return demoApi(path, options);
  const res = await fetch(path, {
    credentials: 'same-origin',
    headers: options.body ? { 'content-type': 'application/json' } : {},
    ...options,
  });
  if (res.status === 204) return null;

  let body = null;
  try { body = await res.json(); } catch { /* empty or non-JSON */ }
  if (!res.ok) {
    const err = new Error((body && body.error) || `request failed (${res.status})`);
    err.status = res.status;
    err.body = body;
    throw err;
  }
  return body;
}

/** The signed-in coach and the teams they may write for, or nulls. */
export async function session() {
  try {
    return await api('/api/auth/me');
  } catch {
    return { coach: null, teams: [] };
  }
}

export async function signOut() {
  if (DEMO) { resetDemo(); location.reload(); return; }
  await api('/api/auth/logout', { method: 'POST' });
  location.href = 'coach.html';
}

/** The backend health chip the SD1 and Lineups pages already show. */
export async function checkBackend(el) {
  if (!el) return;
  if (DEMO) {
    el.textContent = 'Demo mode';
    el.className = 'backend';
    return;
  }
  try {
    await api('/api/auth/__ping');
    el.textContent = 'Server connected';
    el.className = 'backend ok';
  } catch {
    el.textContent = 'Server unavailable. Changes will not save.';
    el.className = 'backend fail';
  }
}

/**
 * Say plainly that this is a demo.
 *
 * Somebody being shown the tool needs to know the results they type are not
 * going anywhere — otherwise the first real season starts with a coach who
 * thinks they already reported three duals.
 */
function showDemoBanner() {
  if (document.getElementById('demo-banner')) return;
  const bar = document.createElement('div');
  bar.id = 'demo-banner';
  bar.className = 'notice warn row';
  bar.innerHTML = '<span class="grow"><strong>This is a demo.</strong> Sign-in is off, and '
    + 'anything you enter is saved only on this device.</span>'
    + '<button class="ghost tiny" id="demo-reset">Clear demo data</button>';
  const host = document.querySelector('.wrap');
  if (host) host.prepend(bar);
  document.getElementById('demo-reset').onclick = () => { resetDemo(); location.reload(); };
}

export function setStatus(el, message, kind = 'ok') {
  if (!el) return;
  el.textContent = message;
  el.className = `status ${kind}`;
  if (kind === 'ok' && message) {
    setTimeout(() => { if (el.textContent === message) el.textContent = ''; }, 4000);
  }
}

export function teamLabel(team) {
  const gender = Number(team.gender_id) === 1 ? 'Boys' : 'Girls';
  const level = team.is_jv ? ' JV' : '';
  return `${team.school_name} ${gender}${level} ${team.year}`;
}

/** Remember the team the coach last worked with, across pages and visits. */
export const lastTeam = {
  get() {
    const fromUrl = new URLSearchParams(location.search).get('team');
    if (fromUrl) return Number(fromUrl);
    const stored = localStorage.getItem('ort_team');
    return stored ? Number(stored) : null;
  },
  set(id) {
    if (id) localStorage.setItem('ort_team', String(id));
  },
};

/**
 * Sets with both scores present and not level.
 *
 * A half-typed set is kept in the model — a coach types "6" before "3" — so
 * every reader has to skip them rather than treat a missing number as zero.
 */
export function completeSets(sets) {
  return (sets || []).filter((s) => {
    const h = s.homeGames;
    const a = s.awayGames;
    if (h === null || h === undefined || a === null || a === undefined) return false;
    return Number.isFinite(Number(h)) && Number.isFinite(Number(a)) && Number(h) !== Number(a);
  }).map((s) => ({ ...s, homeGames: Number(s.homeGames), awayGames: Number(s.awayGames) }));
}

/**
 * Which side won a flight, from its set scores.
 *
 * Returns 'home', 'away' or null when the line is incomplete. Deliberately
 * counts sets rather than trying to know the format — Oregon duals mix best-of-3,
 * 8-game pro sets and a 10-point tiebreak for the third, and the coach entering
 * the score already knows which one they played.
 */
export function lineWinner(sets) {
  let home = 0;
  let away = 0;
  for (const s of completeSets(sets)) {
    if (s.homeGames > s.awayGames) home += 1; else away += 1;
  }
  if (home === 0 && away === 0) return null;
  return home > away ? 'home' : (away > home ? 'away' : null);
}

/** Flights won by each side across a card. */
/**
 * The tiebreak on a level card — computed, never asked.
 *
 * A dual that finishes level goes to sets, then games. Both are already on the
 * card, so the coach is never asked to nominate a winner: totalling what they
 * typed is the whole rule. Mirrors `tiebreak_winner` in entered_shape.py, which
 * is what the pipeline applies on save.
 *
 * Returns null when the card is not level, and {basis: null} when sets AND
 * games are also level — a tie that stays a tie, which is a real result.
 */
export function cardTiebreak(lines) {
  const { home, away } = cardScore(lines);
  if (home !== away) return null;

  let hs = 0; let as = 0; let hg = 0; let ag = 0;
  for (const line of lines) {
    if (line.outcome === 'skipped') continue;
    for (const set of completeSets(line.sets)) {
      if (set.homeGames > set.awayGames) hs += 1; else as += 1;
      hg += set.homeGames;
      ag += set.awayGames;
    }
  }

  if (hs !== as) return { basis: 'sets', home: hs, away: as, homeWon: hs > as };
  if (hg !== ag) return { basis: 'games', home: hg, away: ag, homeWon: hg > ag };
  return { basis: null, home: hs, away: as, homeWon: null };
}

export function cardScore(lines) {
  let home = 0;
  let away = 0;
  for (const line of lines) {
    // A flight marked not-played counts for nobody, even though the coach may
    // have typed a score into it before changing their mind. The outcome is the
    // authority, not the leftover set boxes.
    if (line.outcome === 'skipped') continue;
    const w = line.homeWon === true ? 'home'
      : line.homeWon === false ? 'away'
        : lineWinner(line.sets);
    if (w === 'home') home += 1;
    else if (w === 'away') away += 1;
  }
  return { home, away };
}

/**
 * Render the page's chrome: the site masthead, then its heading.
 *
 * Same masthead as every other Matchbook page, from js/brand.js — these are
 * not a separate tool a coach visits, they are part of the site.
 */
export function renderChrome({ title, subtitle }) {
  applyBrand(title, {
    current: 'Report',
    links: [
      { href: 'scoreboard.html', label: 'Scoreboard' },
      { href: 'teams.html', label: 'Teams' },
      { href: 'coach.html', label: 'Report' },
      { href: 'rankings.html', label: 'Rankings' },
    ],
  });
  const head = document.querySelector('.pagehead');
  if (head) {
    // The subtitle is always rendered, empty or not: pages fill it in with the
    // team name once the session loads, and a conditional element means they
    // have to null-check something that is only sometimes there.
    head.innerHTML = `<h1>${escapeHtml(title)}</h1><p class="sub">${escapeHtml(subtitle || '')}</p>`;
  }
}

/**
 * Set the line under the page heading — the team, once the session knows it.
 *
 * Pages used to reach for `.hero p` themselves, so moving the chrome onto the
 * shared masthead broke three of them at once. The selector lives here now.
 */
export function setSubtitle(text) {
  const el = document.querySelector('.pagehead .sub');
  if (el) el.textContent = text || '';
}

/**
 * Require a signed-in coach, rendering a sign-in prompt if there is not one.
 * Resolves to the session when signed in, or null when the prompt was shown.
 */
export async function requireSession(mountId = 'signin') {
  if (DEMO === null) DEMO = document.body.hasAttribute('data-preview') || !(await probeBackend());
  if (DEMO) {
    if (!document.body.hasAttribute('data-grid')) showDemoBanner();
    return demoApi('/api/auth/me');
  }

  const s = await session();
  if (s.coach) return s;

  const mount = document.getElementById(mountId);
  if (mount) {
    mount.style.display = '';
    mount.innerHTML = `
      <section class="panel">
        <div class="panel-head"><h2>Coach sign-in</h2></div>
        <div class="panel-body">
          <p>Enter your coach email. We use it only to send your sign-in link. The link works once and expires in 15 minutes.</p>
          <label for="signin-email" class="t-strong">Email</label>
          <div class="row" style="margin-top:var(--s-1)">
            <input type="email" id="signin-email" autocomplete="email" class="grow">
            <button class="primary" id="signin-go">Email me a sign-in link</button>
          </div>
          <p class="small t-muted" style="margin:var(--s-3) 0 0">Not on file yet? Contact the site administrator to be added.</p>
          <div id="signin-status" class="status" style="margin-top:var(--s-2)"></div>
        </div>
      </section>`;

    const status = document.getElementById('signin-status');
    const send = async () => {
      const email = document.getElementById('signin-email').value.trim();
      if (!email.includes('@')) return setStatus(status, 'Enter a valid email.', 'err');
      document.getElementById('signin-go').disabled = true;
      try {
        await api('/api/auth/request', { method: 'POST', body: JSON.stringify({ email }) });
        // Always the same message: the API deliberately does not reveal whether
        // an address has an account.
        status.textContent = 'If that email is on file, a sign-in link is on its way.';
        status.className = 'status ok';
      } catch (e) {
        setStatus(status, e.message, 'err');
      } finally {
        document.getElementById('signin-go').disabled = false;
      }
    };
    document.getElementById('signin-go').onclick = send;
    document.getElementById('signin-email').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') send();
    });
  }
  return null;
}

/**
 * Parse a tennis score as a coach writes it.
 *
 * "6-4, 6-2" · "4-6, 6-3, 10-7" · "7-6(5), 6-4" · "6-0 6-0". An en dash reads
 * as a hyphen, because a phone keyboard and a paste from a scoresheet both
 * produce them. Returns { sets, error }; sets is index-ordered and shaped the
 * way the API takes them.
 *
 * This replaced a grid of six number inputs per flight. Coaches read scores off
 * a scoresheet in exactly this notation, and typing it is one field instead of
 * six tab stops.
 */
export function parseScore(text, { retired = false } = {}) {
  // "ret." after a score is how tennis marks a retirement; the result list
  // already says so, so it is dropped here rather than rejected.
  const raw = String(text || '').trim().replace(/\s*\(?\bret(ired|\.)?\)?\.?\s*$/i, '');
  if (!raw) return { sets: [], error: null };

  const chunks = raw
    .replace(/[\u2010-\u2015\u2212]/g, '-')   // en/em dash, minus
    .split(/[,;]|\s{2,}|\s(?=\d+\s*-)/)
    .map((c) => c.trim())
    .filter(Boolean);

  const sets = [];
  for (const [n, chunk] of chunks.entries()) {
    const m = chunk.match(/^(\d{1,2})\s*-\s*(\d{1,2})(?:\s*\((\d{1,2})\))?$/);
    if (!m) return { sets: [], error: `“${chunk}” is not a set score.` };
    const home = Number(m[1]);
    const away = Number(m[2]);
    if (home > 30 || away > 30) return { sets: [], error: `“${chunk}” is not a set score.` };
    // A player can retire in the middle of a set, so a retired match may
    // end on a level set. A completed one cannot.
    const last = n === chunks.length - 1;
    if (home === away && !(retired && last)) return { sets: [], error: `“${chunk}” has no winner.` };
    sets.push({
      number: sets.length + 1,
      homeGames: home,
      awayGames: away,
      tiePoints: m[3] === undefined ? null : Number(m[3]),
    });
  }
  if (sets.length > 5) return { sets: [], error: 'A match is at most five sets.' };
  return { sets, error: null };
}

/** The inverse: sets back to the text a coach would have typed. */
/** Swap which side a set's games are counted from. */
const flipSet = (s) => ({ ...s, homeGames: s.awayGames, awayGames: s.homeGames });

/**
 * Turn sets between the two ways of counting them. Matchbook stores sets home
 * team first. Tennis writes a score winner first, so a coach types it that
 * way and reads it that way. Flipping is its own inverse, so the same call
 * goes in both directions.
 */
export function orientSets(sets, homeWon) {
  return homeWon === false ? (sets || []).map(flipSet) : (sets || []).slice();
}

/**
 * A flight's result as tennis writes it: the winner's games first, then
 * "ret." when the loser retired. A default or forfeit has no score.
 */
export function resultText(sets, homeWon, finish) {
  if (finish === 'default') return 'Default';
  if (finish === 'forfeit') return 'Forfeit';
  const score = formatScore(orientSets(sets, homeWon));
  if (!score) return finish === 'retired' ? 'Retired' : '';
  return finish === 'retired' ? `${score} ret.` : score;
}

export function formatScore(sets) {
  return (sets || [])
    .slice()
    .sort((a, b) => Number(a.number) - Number(b.number))
    .filter((s) => s.homeGames != null && s.awayGames != null)
    .map((s) => `${s.homeGames}-${s.awayGames}`
      + (s.tiePoints == null ? '' : `(${s.tiePoints})`))
    .join(', ');
}
