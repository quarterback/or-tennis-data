// The chair tools without a server, for showing the committee how they work.
//
// Answers the same /api/committee routes as netlify/functions/committee.mjs,
// with the same rules (committee-rules.js), but keeps everything in this
// browser's localStorage. Sign-in is skipped and the visitor acts as chair for
// every classification. The packets read the same storage, so a visitor can
// confirm champions, pick teams, finalize the field and then print the
// bracketing packet.
//
// Like the coach demo (coach-demo.js), it switches on only when the real server
// isn't ready, or with ?demo=1, and never once a real server answers.

import { probeBackend } from './coach-demo.js';
import {
  FIELD_SIZE, HOW_DECIDED, atLargeBids, finalizeProblems, pickProblems, scope,
} from './committee-rules.js';

const KEY = 'ort_committee_demo';

let demo = null;

/** Is this page running the demo? Decided once per page load. */
export async function isCommitteeDemo() {
  if (demo === null) demo = !(await probeBackend());
  return demo;
}

function loadAll() {
  try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; }
}

function saveAll(all) {
  try { localStorage.setItem(KEY, JSON.stringify(all)); } catch { /* private mode */ }
}

export function resetCommitteeDemo() {
  localStorage.removeItem(KEY);
}

const keyOf = (s) => `${s.year}|${s.classification}|${s.genderId}`;
const empty = () => ({ autoBids: [], packetTeams: [], atLarge: [], final: null });

/** Has anyone made a choice in the demo for this year, class and gender? */
export function demoHasChoices(year, classification, gender) {
  const s = scope({ year, classification, gender });
  if (s.error) return false;
  const st = loadAll()[keyOf(s)];
  return Boolean(st && (st.autoBids.length || st.packetTeams.length || st.atLarge.length || st.final));
}

function fail(message, status = 400) {
  return Object.assign(new Error(message), { status });
}

async function classTeams(s) {
  const slug = s.classification.replace(/[/\s]/g, '').toLowerCase();
  const gender = s.genderId === 1 ? 'boys' : 'girls';
  const res = await fetch(`data/committee/${s.year}/${slug}-${gender}.json`);
  if (!res.ok) return new Map();
  const data = await res.json();
  return new Map(data.teams.map((t) => [Number(t.schoolId), t]));
}

const leaguesOf = (teams) => [...new Set([...teams.values()].map((t) => t.league).filter(Boolean))].sort();

/** Same routes and answers as the server's /api/committee. */
export async function committeeDemoApi(path, options = {}) {
  const method = (options.method || 'GET').toUpperCase();
  const url = new URL(path, location.origin);
  const action = url.pathname.replace(/^\/api\/committee\//, '').split('/')[0];
  const body = options.body ? JSON.parse(options.body) : Object.fromEntries(url.searchParams);

  if (action === 'chairs') {
    if (method === 'GET') return { chairs: [] };
    throw fail('The demo can’t add chairs. On the live site, an administrator adds them here.');
  }

  const s = scope(body);
  if (s.error) throw fail(s.error);
  const all = loadAll();
  const st = all[keyOf(s)] || empty();
  const save = () => { all[keyOf(s)] = st; saveAll(all); };
  const now = new Date().toISOString();
  const locked = () => { if (st.final) throw fail('The field is final. Reopen it before making changes.', 409); };

  if (action === 'state' && method === 'GET') {
    const teams = await classTeams(s);
    return {
      year: s.year,
      classification: s.classification,
      fieldSize: FIELD_SIZE[s.classification],
      atLargeBids: atLargeBids(s.classification, leaguesOf(teams).length),
      canEdit: true,
      final: st.final,
      autoBids: st.autoBids.map((b) => ({ ...b, setBy: 'Demo chair' })),
      packetTeams: st.packetTeams,
      atLarge: st.atLarge,
    };
  }

  if (action === 'auto-bid' && method === 'PUT') {
    locked();
    const league = String(body.league || '');
    const schoolId = Number(body.schoolId);
    const how = HOW_DECIDED.includes(body.how) ? body.how : null;
    const note = String(body.note || '').slice(0, 500);
    if (!how) throw fail('Choose how the champion was decided.');
    if (how === 'other' && !note) throw fail('Explain how the champion was decided.');
    const team = (await classTeams(s)).get(schoolId);
    if (!team) throw fail('That team isn’t in this classification.');
    if (team.league !== league) throw fail(`That team doesn’t play in ${league}.`);
    st.autoBids = st.autoBids.filter((b) => b.league !== league)
      .concat({ league, schoolId, how, note, setAt: now });
    st.atLarge = st.atLarge.filter((id) => id !== schoolId);
    save();
    return { ok: true };
  }

  if (action === 'auto-bid' && method === 'DELETE') {
    locked();
    st.autoBids = st.autoBids.filter((b) => b.league !== body.league);
    save();
    return { ok: true };
  }

  if (action === 'packet-team' && method === 'PUT') {
    const schoolId = Number(body.schoolId);
    if (!(await classTeams(s)).has(schoolId)) throw fail('That team isn’t in this classification.');
    st.packetTeams = st.packetTeams.filter((p) => p.schoolId !== schoolId);
    if (body.include !== null && body.include !== undefined) {
      st.packetTeams.push({ schoolId, include: Boolean(body.include) });
    }
    save();
    return { ok: true };
  }

  if (action === 'at-large' && method === 'PUT') {
    locked();
    const picks = (Array.isArray(body.schoolIds) ? body.schoolIds : []).map(Number);
    const teams = await classTeams(s);
    const problems = pickProblems({
      picks,
      bids: atLargeBids(s.classification, leaguesOf(teams).length),
      autoBidSchools: new Set(st.autoBids.map((b) => b.schoolId)),
      classSchools: new Set(teams.keys()),
    });
    if (problems.length) throw fail(problems.join(' '));
    st.atLarge = picks;
    save();
    return { ok: true, picks };
  }

  if (action === 'final' && method === 'PUT') {
    if (!body.final) {
      st.final = null;
      save();
      return { ok: true, final: false };
    }
    const leagues = leaguesOf(await classTeams(s));
    const problems = finalizeProblems({
      leagues,
      confirmedLeagues: new Set(st.autoBids.map((b) => b.league)),
      picks: st.atLarge.length,
      bids: atLargeBids(s.classification, leagues.length),
    });
    if (problems.length) throw fail(problems.join(' '), 409);
    st.final = st.final || { at: now };
    save();
    return { ok: true };
  }

  throw fail(`The demo has no route for ${method} ${url.pathname}.`, 404);
}
