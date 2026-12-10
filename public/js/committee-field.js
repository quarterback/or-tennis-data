// Who is in the state team tournament field, and who is in each packet.
//
// Shared by the chair screen (committee-chair.html) and the packets
// (committee-packet.html), so the screen a chair edits and the paper the
// committee reads can never disagree about a team.
//
// Inputs:
//   data   public/data/committee/<year>/<class>-<gender>.json (build_committee_data.py)
//   state  GET /api/committee/state, or null when the backend can't be reached.
//          Without a ready server, the browser demo's state (committee-demo.js).

import { committeeDemoApi, isCommitteeDemo } from './committee-demo.js';

export const DEFAULT_DEPTH = 2;

export const slugOf = (cls) => cls.replace(/\//g, '').replace(/\s/g, '').toLowerCase();

export async function loadSeason(year, cls, gender) {
  const res = await fetch(`data/committee/${year}/${slugOf(cls)}-${gender.toLowerCase()}.json`);
  if (!res.ok) return null;
  return res.json();
}

export async function loadState(year, cls, gender) {
  const q = new URLSearchParams({ year, classification: cls, gender: gender.toLowerCase() });
  if (await isCommitteeDemo()) {
    try { return await committeeDemoApi(`/api/committee/state?${q}`); } catch { return null; }
  }
  try {
    const res = await fetch(`/api/committee/state?${q}`, { credentials: 'same-origin' });
    if (!res.ok) return null;
    return await res.json();
  } catch {
    return null;
  }
}

/**
 * Apply the chair's confirmed automatic qualifiers to the season data.
 *
 * A confirmed league takes its champion from the chair; any other league keeps
 * the champion projected from its standings, marked as projected. Mutates and
 * returns `data`, adding `confirmedCount` and `atLargePicks`.
 */
export function applyState(data, state) {
  const byLeague = new Map((state?.autoBids || []).map((b) => [b.league, b]));
  const byId = new Map(data.teams.map((t) => [t.schoolId, t]));

  for (const league of data.leagues) {
    const confirmed = byLeague.get(league);
    if (!confirmed || !byId.has(confirmed.schoolId)) continue;
    for (const t of data.teams) if (t.league === league) t.autoBid = false;
    const champ = byId.get(confirmed.schoolId);
    champ.autoBid = true;
    champ.autoBidDerived = false;
    data.champions[league] = {
      schoolId: champ.schoolId, name: champ.name, derived: false,
      how: confirmed.how, note: confirmed.note, setAt: confirmed.setAt, tiedWith: [],
    };
  }
  data.confirmedCount = data.leagues.filter((l) => byLeague.has(l)).length;
  data.derivedChampions = (data.derivedChampions || []).filter((l) => !byLeague.has(l));
  data.atLargePicks = state?.atLarge ?? null;
  data.final = state?.final ?? null;
  data.canEdit = Boolean(state?.canEdit);
  data.packetChanges = new Map((state?.packetTeams || []).map((p) => [p.schoolId, p.include]));
  return data;
}

/**
 * Teams the at-large committee considers, apart from the automatic qualifiers.
 *
 * The default: the next (depth x at-large bids) teams by class rank, plus any
 * other team that beat one of them or an automatic qualifier. The chair can add
 * or remove any team. Each entry says why it is there:
 *   'rank'   inside the default class-rank cut
 *   'beat'   beat a team in contention (`beat` lists the wins)
 *   'chair'  added by the chair
 */
export function candidates(data, depth = DEFAULT_DEPTH) {
  const teams = data.teams;
  const aqIds = new Set(teams.filter((t) => t.autoBid).map((t) => t.schoolId));
  const ranked = teams.filter((t) => !t.autoBid && t.classRank != null)
    .sort((a, b) => a.classRank - b.classRank)
    .slice(0, Math.max(1, data.atLargeBids) * depth);

  const pool = new Map(ranked.map((t) => [t.schoolId, { team: t, why: 'rank', beat: [] }]));
  const core = new Set([...aqIds, ...pool.keys()]);
  for (const t of teams) {
    if (t.autoBid || pool.has(t.schoolId)) continue;
    const beat = t.results.filter((r) => r.h2h === 'W' && core.has(r.opponentId));
    if (beat.length) pool.set(t.schoolId, { team: t, why: 'beat', beat });
  }

  for (const [id, include] of data.packetChanges || []) {
    const t = teams.find((x) => x.schoolId === id);
    if (!t || t.autoBid) continue;
    if (include && !pool.has(id)) pool.set(id, { team: t, why: 'chair', beat: [] });
    if (!include) pool.delete(id);
  }

  return [...pool.values()].sort((a, b) =>
    (a.team.classRank ?? 999) - (b.team.classRank ?? 999));
}

/** The automatic qualifiers, in class-rank order. */
export function autoQualifiers(data) {
  return data.teams.filter((t) => t.autoBid)
    .sort((a, b) => (a.classRank ?? 999) - (b.classRank ?? 999));
}

/** The field: automatic qualifiers plus the at-large picks, in class-rank order. */
export function field(data) {
  const picks = new Set(data.atLargePicks || []);
  return data.teams.filter((t) => t.autoBid || picks.has(t.schoolId))
    .sort((a, b) => (a.classRank ?? 999) - (b.classRank ?? 999));
}
