// State team tournament: automatic qualifiers, at-large picks and the final
// field. See the committee tables at the end of db/schema.sql.
//
//   GET    /api/committee/state?year=&classification=&gender=
//            -> confirmed automatic bids, packet changes, and, once the field is
//               final (or for the chair), the at-large picks
//   PUT    /api/committee/auto-bid     {year, classification, gender, league, schoolId, how, note}
//   DELETE /api/committee/auto-bid?year=&classification=&gender=&league=
//   PUT    /api/committee/packet-team  {year, classification, gender, schoolId, include}
//   PUT    /api/committee/at-large     {year, classification, gender, schoolIds}
//   PUT    /api/committee/final        {year, classification, gender, final}
//   GET    /api/committee/chairs?year=                       (administrator)
//   POST   /api/committee/chairs       {year, classification, email, name}
//   DELETE /api/committee/chairs?year=&classification=&coachId=
//   GET    /api/committee/__ping
//
// Classification names contain slashes ('4A/3A/2A/1A'), so they travel in the
// query string or the body, never in the path.
//
// Who can write: the chair the OSAA appoints for a classification, for both
// boys and girls, and site administrators. Confirmed automatic bids are public
// as soon as they are saved. At-large picks stay with the chair until the field
// is final, so a link to the packet can't leak a selection before the OSAA
// announces it.

import { ensureSchema } from './lib/schema.mjs';
import {
  HttpError, auditStmt, currentCoach, db, json, readJson, requireAdmin,
  requireCoach, route, segments, tx,
} from './lib/db.mjs';
import {
  FIELD_SIZE, HOW_DECIDED, atLargeBids, finalizeProblems, pickProblems, scope,
} from './lib/committee-rules.mjs';

function scoped(input) {
  const s = scope(input);
  if (s.error) throw new HttpError(400, s.error);
  return s;
}

async function isChair(coach, year, classification) {
  if (!coach) return false;
  if (coach.is_admin) return true;
  const rows = await db()`
    SELECT 1 FROM committee_chair
     WHERE year = ${year} AND classification = ${classification} AND coach_id = ${coach.id}
  `;
  return rows.length > 0;
}

async function requireChair(req, year, classification) {
  const coach = await requireCoach(req);
  if (!(await isChair(coach, year, classification))) {
    throw new HttpError(403, `Only the ${classification} chair can make this change.`);
  }
  return coach;
}

/**
 * Teams in the classification, by school, with their league.
 *
 * Read from the committee data the site already publishes, the same file the
 * chair tools and packets draw, so the committee needs nothing loaded into the
 * database first.
 */
async function classTeams(req, { year, classification, genderId }) {
  const slug = classification.replace(/[\/\s]/g, '').toLowerCase();
  const gender = genderId === 1 ? 'boys' : 'girls';
  const url = new URL(`/data/committee/${year}/${slug}-${gender}.json`, req.url);
  const res = await fetch(url);
  if (!res.ok) throw new HttpError(404, `No ${year} season data for this classification yet.`);
  const data = await res.json();
  return new Map((data.teams || []).map((t) => [Number(t.schoolId), {
    school_id: Number(t.schoolId), school_name: t.name, league: t.league,
  }]));
}

async function isFinal({ year, classification, genderId }) {
  const rows = await db()`
    SELECT finalized_at FROM committee_field
     WHERE year = ${year} AND classification = ${classification} AND gender_id = ${genderId}
  `;
  return rows[0] || null;
}

async function assertOpen(s) {
  if (await isFinal(s)) {
    throw new HttpError(409, 'The field is final. Reopen it before making changes.');
  }
}

async function getState(req) {
  const url = new URL(req.url);
  const s = scoped(Object.fromEntries(url.searchParams));
  const sql = db();
  const coach = await currentCoach(req);
  const canEdit = await isChair(coach, s.year, s.classification);

  const [autoBids, packetTeams, picks, final, teams] = await Promise.all([
    sql`SELECT a.league, a.school_id, a.how, a.note, a.set_at, c.name AS set_by_name
          FROM auto_bid a LEFT JOIN coach c ON c.id = a.set_by
         WHERE a.year = ${s.year} AND a.classification = ${s.classification}
           AND a.gender_id = ${s.genderId}`,
    sql`SELECT school_id, include FROM packet_team
         WHERE year = ${s.year} AND classification = ${s.classification}
           AND gender_id = ${s.genderId}`,
    sql`SELECT school_id FROM at_large_pick
         WHERE year = ${s.year} AND classification = ${s.classification}
           AND gender_id = ${s.genderId} ORDER BY school_id`,
    isFinal(s),
    classTeams(req, s).catch(() => new Map()),
  ]);
  const leagues = new Set([...teams.values()].map((t) => t.league).filter(Boolean));

  const showPicks = Boolean(final) || canEdit;
  return json({
    year: s.year,
    classification: s.classification,
    fieldSize: FIELD_SIZE[s.classification],
    atLargeBids: atLargeBids(s.classification, leagues.size),
    canEdit,
    final: final ? { at: final.finalized_at } : null,
    autoBids: autoBids.map((r) => ({
      league: r.league, schoolId: Number(r.school_id), how: r.how, note: r.note,
      setAt: r.set_at, setBy: canEdit ? r.set_by_name : undefined,
    })),
    packetTeams: packetTeams.map((r) => ({ schoolId: Number(r.school_id), include: r.include })),
    atLarge: showPicks ? picks.map((r) => Number(r.school_id)) : null,
  });
}

async function putAutoBid(req) {
  const body = await readJson(req);
  const s = scoped(body);
  const coach = await requireChair(req, s.year, s.classification);
  await assertOpen(s);

  const league = String(body.league || '');
  const schoolId = Number(body.schoolId);
  const how = HOW_DECIDED.includes(body.how) ? body.how : null;
  const note = String(body.note || '').slice(0, 500);
  if (!how) throw new HttpError(400, 'Choose how the champion was decided.');
  if (how === 'other' && !note) throw new HttpError(400, 'Explain how the champion was decided.');

  const team = (await classTeams(req, s)).get(schoolId);
  if (!team) throw new HttpError(400, 'That team isn’t in this classification.');
  if (team.league !== league) throw new HttpError(400, `That team doesn’t play in ${league}.`);

  const sql = db();
  await tx([
    sql`INSERT INTO auto_bid (year, classification, gender_id, league, school_id, how, note, set_by)
        VALUES (${s.year}, ${s.classification}, ${s.genderId}, ${league}, ${schoolId},
                ${how}, ${note}, ${coach.id})
        ON CONFLICT (year, classification, gender_id, league) DO UPDATE
           SET school_id = EXCLUDED.school_id, how = EXCLUDED.how, note = EXCLUDED.note,
               set_by = EXCLUDED.set_by, set_at = now()`,
    // A team that now holds an automatic bid can't also hold an at-large pick.
    sql`DELETE FROM at_large_pick
         WHERE year = ${s.year} AND classification = ${s.classification}
           AND gender_id = ${s.genderId} AND school_id = ${schoolId}`,
    auditStmt(coach.id, 'auto_bid', schoolId, 'confirm', null,
              { year: s.year, classification: s.classification, genderId: s.genderId, league, how, note }),
  ]);
  return json({ ok: true });
}

async function deleteAutoBid(req) {
  const url = new URL(req.url);
  const s = scoped(Object.fromEntries(url.searchParams));
  const coach = await requireChair(req, s.year, s.classification);
  await assertOpen(s);
  const league = url.searchParams.get('league') || '';
  const sql = db();
  await tx([
    sql`DELETE FROM auto_bid
         WHERE year = ${s.year} AND classification = ${s.classification}
           AND gender_id = ${s.genderId} AND league = ${league}`,
    auditStmt(coach.id, 'auto_bid', null, 'clear', { year: s.year, classification: s.classification,
              genderId: s.genderId, league }, null),
  ]);
  return json({ ok: true });
}

async function putPacketTeam(req) {
  const body = await readJson(req);
  const s = scoped(body);
  const coach = await requireChair(req, s.year, s.classification);
  const schoolId = Number(body.schoolId);
  if (!(await classTeams(req, s)).has(schoolId)) {
    throw new HttpError(400, 'That team isn’t in this classification.');
  }
  const sql = db();
  const base = { year: s.year, classification: s.classification, genderId: s.genderId };
  if (body.include === null || body.include === undefined) {
    await tx([
      sql`DELETE FROM packet_team
           WHERE year = ${s.year} AND classification = ${s.classification}
             AND gender_id = ${s.genderId} AND school_id = ${schoolId}`,
      auditStmt(coach.id, 'packet_team', schoolId, 'reset', base, null),
    ]);
  } else {
    const include = Boolean(body.include);
    await tx([
      sql`INSERT INTO packet_team (year, classification, gender_id, school_id, include, set_by)
          VALUES (${s.year}, ${s.classification}, ${s.genderId}, ${schoolId}, ${include}, ${coach.id})
          ON CONFLICT (year, classification, gender_id, school_id) DO UPDATE
             SET include = EXCLUDED.include, set_by = EXCLUDED.set_by, set_at = now()`,
      auditStmt(coach.id, 'packet_team', schoolId, include ? 'add' : 'remove', null, base),
    ]);
  }
  return json({ ok: true });
}

async function putAtLarge(req) {
  const body = await readJson(req);
  const s = scoped(body);
  const coach = await requireChair(req, s.year, s.classification);
  await assertOpen(s);

  const picks = (Array.isArray(body.schoolIds) ? body.schoolIds : []).map(Number);
  const teams = await classTeams(req, s);
  const leagues = new Set([...teams.values()].map((t) => t.league).filter(Boolean));
  const sql = db();
  const bids = await sql`
    SELECT school_id FROM auto_bid
     WHERE year = ${s.year} AND classification = ${s.classification} AND gender_id = ${s.genderId}`;
  const problems = pickProblems({
    picks,
    bids: atLargeBids(s.classification, leagues.size),
    autoBidSchools: new Set(bids.map((r) => Number(r.school_id))),
    classSchools: new Set(teams.keys()),
  });
  if (problems.length) throw new HttpError(400, problems.join(' '));

  await tx([
    sql`DELETE FROM at_large_pick
         WHERE year = ${s.year} AND classification = ${s.classification} AND gender_id = ${s.genderId}`,
    ...picks.map((id) => sql`
      INSERT INTO at_large_pick (year, classification, gender_id, school_id, picked_by)
      VALUES (${s.year}, ${s.classification}, ${s.genderId}, ${id}, ${coach.id})`),
    auditStmt(coach.id, 'at_large_pick', null, 'set', null,
              { year: s.year, classification: s.classification, genderId: s.genderId, picks }),
  ]);
  return json({ ok: true, picks });
}

async function putFinal(req) {
  const body = await readJson(req);
  const s = scoped(body);
  const coach = await requireChair(req, s.year, s.classification);
  const sql = db();
  const base = { year: s.year, classification: s.classification, genderId: s.genderId };

  if (!body.final) {
    await tx([
      sql`DELETE FROM committee_field
           WHERE year = ${s.year} AND classification = ${s.classification} AND gender_id = ${s.genderId}`,
      auditStmt(coach.id, 'committee_field', null, 'reopen', base, null),
    ]);
    return json({ ok: true, final: false });
  }

  const teams = await classTeams(req, s);
  const leagues = [...new Set([...teams.values()].map((t) => t.league).filter(Boolean))].sort();
  const [bids, picks] = await Promise.all([
    sql`SELECT league FROM auto_bid
         WHERE year = ${s.year} AND classification = ${s.classification} AND gender_id = ${s.genderId}`,
    sql`SELECT count(*)::int AS n FROM at_large_pick
         WHERE year = ${s.year} AND classification = ${s.classification} AND gender_id = ${s.genderId}`,
  ]);
  const problems = finalizeProblems({
    leagues,
    confirmedLeagues: new Set(bids.map((r) => r.league)),
    picks: picks[0].n,
    bids: atLargeBids(s.classification, leagues.length),
  });
  if (problems.length) throw new HttpError(409, problems.join(' '));

  await tx([
    sql`INSERT INTO committee_field (year, classification, gender_id, finalized_by)
        VALUES (${s.year}, ${s.classification}, ${s.genderId}, ${coach.id})
        ON CONFLICT (year, classification, gender_id) DO NOTHING`,
    auditStmt(coach.id, 'committee_field', null, 'finalize', null, base),
  ]);
  return json({ ok: true, final: true });
}

async function chairs(req) {
  const admin = await requireAdmin(req);
  const sql = db();
  const url = new URL(req.url);

  if (req.method === 'GET') {
    const year = Number(url.searchParams.get('year')) || new Date().getFullYear();
    const rows = await sql`
      SELECT cc.year, cc.classification, c.id AS coach_id, c.email, c.name, cc.granted_at
        FROM committee_chair cc JOIN coach c ON c.id = cc.coach_id
       WHERE cc.year = ${year} ORDER BY cc.classification, c.email`;
    return json({ chairs: rows });
  }

  if (req.method === 'POST') {
    const body = await readJson(req);
    const year = Number(body.year);
    const classification = String(body.classification || '');
    if (!Number.isInteger(year) || !FIELD_SIZE[classification]) {
      throw new HttpError(400, 'Year and classification are required.');
    }
    const email = String(body.email || '').trim().toLowerCase();
    if (!email.includes('@')) throw new HttpError(400, 'Enter a valid email address.');
    const [coach] = await sql`
      INSERT INTO coach (email, name) VALUES (${email}, ${String(body.name || '')})
      ON CONFLICT (lower(email)) DO UPDATE SET email = EXCLUDED.email
      RETURNING id`;
    await tx([
      sql`INSERT INTO committee_chair (year, classification, coach_id, granted_by)
          VALUES (${year}, ${classification}, ${coach.id}, ${admin.id})
          ON CONFLICT DO NOTHING`,
      auditStmt(admin.id, 'committee_chair', coach.id, 'grant', null, { year, classification, email }),
    ]);
    return json({ ok: true, coachId: Number(coach.id) });
  }

  if (req.method === 'DELETE') {
    const year = Number(url.searchParams.get('year'));
    const classification = url.searchParams.get('classification') || '';
    const coachId = Number(url.searchParams.get('coachId'));
    await tx([
      sql`DELETE FROM committee_chair
           WHERE year = ${year} AND classification = ${classification} AND coach_id = ${coachId}`,
      auditStmt(admin.id, 'committee_chair', coachId, 'revoke', { year, classification }, null),
    ]);
    return json({ ok: true });
  }

  throw new HttpError(405, 'method not allowed');
}

export default async function handler(req) {
  return route(async () => {
    const [action] = segments(req, 'committee');
    const m = req.method;
    if (action === '__ping') return json({ ok: true });
    await ensureSchema();
    if (action === 'state' && m === 'GET') return getState(req);
    if (action === 'auto-bid' && m === 'PUT') return putAutoBid(req);
    if (action === 'auto-bid' && m === 'DELETE') return deleteAutoBid(req);
    if (action === 'packet-team' && m === 'PUT') return putPacketTeam(req);
    if (action === 'at-large' && m === 'PUT') return putAtLarge(req);
    if (action === 'final' && m === 'PUT') return putFinal(req);
    if (action === 'chairs') return chairs(req);
    throw new HttpError(404, 'unknown committee route');
  });
}

export const config = { path: '/api/committee/*' };
