// Team playoff lineups.
//
//   GET    /api/playoff-lineups/status?year=        -> {year, deadline, locked, teams}
//   GET    /api/playoff-lineups/mine?year=          -> the signed-in coach's playoff teams
//   PUT    /api/playoff-lineups/team   {year, schoolId, gender, ladder, lineup}
//   GET    /api/playoff-lineups/all?year=           (administrator)
//   PUT    /api/playoff-lineups/deadline {year, deadline}       (administrator)
//   POST   /api/playoff-lineups/coaches  {year, schoolId, gender, email, name}
//   DELETE /api/playoff-lineups/coaches?year=&schoolId=&gender=&coachId=
//   POST   /api/playoff-lineups/send     {year}     (administrator) send due emails now
//   GET    /api/playoff-lineups/__ping
//
// One lineup per team for the whole playoffs. A coach can save as often as
// they like until the deadline; only a lineup that passes every rule is saved.
// Once the deadline passes only an administrator can change one.

import { ensureSchema } from './lib/schema.mjs';
import {
  HttpError, auditStmt, db, json, readJson, requireAdmin, requireCoach,
  route, segments, tx,
} from './lib/db.mjs';
import {
  checkSubmission, getDeadline, isLocked, playoffTeams, sendDueEmails,
} from './lib/playoff.mjs';

const GENDER_ID = { boys: 1, girls: 2 };

function yearOf(v) {
  const year = Number(v);
  if (!Number.isInteger(year) || year < 2020 || year > 2100) throw new HttpError(400, 'Year is missing or not valid.');
  return year;
}

function teamOf(input) {
  const year = yearOf(input.year);
  const schoolId = Number(input.schoolId);
  const genderId = GENDER_ID[String(input.gender || '').toLowerCase()];
  if (!Number.isInteger(schoolId) || !genderId) throw new HttpError(400, 'Team is missing or not valid.');
  return { year, schoolId, genderId };
}

function origin(req) {
  return process.env.URL || process.env.DEPLOY_PRIME_URL || new URL(req.url).origin;
}

async function coachedKeys(coach, year) {
  const rows = await db()`
    SELECT ts.school_id, ts.gender_id FROM team_claim tc
      JOIN team_season ts ON ts.id = tc.team_season_id
     WHERE tc.coach_id = ${coach.id} AND ts.year = ${year} AND NOT ts.is_jv`;
  return new Set(rows.map((r) => `${r.gender_id}:${r.school_id}`));
}

async function status(req) {
  const year = yearOf(new URL(req.url).searchParams.get('year'));
  const [deadline, teams] = await Promise.all([getDeadline(year), playoffTeams(origin(req), year)]);
  // Team keys as the lineups page names them: gender digit, then school id.
  return json({ year, deadline, locked: isLocked(deadline), teams: teams.map((t) => `${t.genderId}${t.schoolId}`) });
}

async function mine(req) {
  const coach = await requireCoach(req);
  const year = yearOf(new URL(req.url).searchParams.get('year'));
  const [deadline, teams, keys] = await Promise.all([
    getDeadline(year), playoffTeams(origin(req), year), coachedKeys(coach, year),
  ]);
  const locked = isLocked(deadline);
  return json({
    year, deadline, locked,
    isAdmin: coach.is_admin,
    canEdit: coach.is_admin || !locked,
    teams: teams
      .filter((t) => coach.is_admin || keys.has(`${t.genderId}:${t.schoolId}`))
      .map(({ coaches, emails, ...t }) => t),
  });
}

async function putTeam(req) {
  const coach = await requireCoach(req);
  const body = await readJson(req);
  const t = teamOf(body);

  const [deadline, teams, keys] = await Promise.all([
    getDeadline(t.year), playoffTeams(origin(req), t.year), coachedKeys(coach, t.year),
  ]);
  const team = teams.find((x) => x.schoolId === t.schoolId && x.genderId === t.genderId);
  if (!team) throw new HttpError(404, 'This team is not in the playoffs.');
  if (!coach.is_admin && !keys.has(`${t.genderId}:${t.schoolId}`)) throw new HttpError(403, 'not your team');
  if (!coach.is_admin && isLocked(deadline)) throw new HttpError(403, 'The deadline has passed.');

  const { ladder, lineup, problems } = checkSubmission(body);
  if (problems.length) return json({ error: 'This lineup breaks the rules.', problems }, 422);

  const sql = db();
  await tx([
    sql`INSERT INTO playoff_lineup (year, school_id, gender_id, ladder, lineup, submitted_by)
        VALUES (${t.year}, ${t.schoolId}, ${t.genderId},
                ${JSON.stringify(ladder)}::jsonb, ${JSON.stringify(lineup)}::jsonb, ${coach.id})
        ON CONFLICT (year, school_id, gender_id) DO UPDATE
          SET ladder = EXCLUDED.ladder, lineup = EXCLUDED.lineup,
              submitted_by = EXCLUDED.submitted_by, updated_at = now()`,
    auditStmt(coach.id, 'playoff_lineup', t.schoolId, 'save',
      team.lineup ? { ladder: team.lineup.ladder, lineup: team.lineup.lineup } : null,
      { year: t.year, genderId: t.genderId, ladder, lineup }),
  ]);
  return json({ ok: true });
}

async function putDeadline(req) {
  const admin = await requireAdmin(req);
  const body = await readJson(req);
  const year = yearOf(body.year);
  const deadline = new Date(body.deadline);
  if (Number.isNaN(deadline.getTime())) throw new HttpError(400, 'Deadline is missing or not valid.');
  const sql = db();
  await tx([
    sql`INSERT INTO playoff_deadline (year, deadline, set_by) VALUES (${year}, ${deadline.toISOString()}, ${admin.id})
        ON CONFLICT (year) DO UPDATE SET deadline = EXCLUDED.deadline, set_by = EXCLUDED.set_by, set_at = now()`,
    auditStmt(admin.id, 'playoff_deadline', year, 'set', null, { deadline: deadline.toISOString() }),
  ]);
  return json({ ok: true, deadline, locked: isLocked(deadline) });
}

async function addCoach(req) {
  const admin = await requireAdmin(req);
  const body = await readJson(req);
  const t = teamOf(body);
  const email = String(body.email || '').trim().toLowerCase();
  if (!email.includes('@')) throw new HttpError(400, 'Enter a valid email address.');

  const team = (await playoffTeams(origin(req), t.year))
    .find((x) => x.schoolId === t.schoolId && x.genderId === t.genderId);
  if (!team) throw new HttpError(404, 'This team is not in the playoffs.');

  const sql = db();
  const [ts] = await sql`
    INSERT INTO team_season (year, school_id, gender_id, is_jv, school_name, league, classification)
    VALUES (${t.year}, ${t.schoolId}, ${t.genderId}, FALSE, ${team.schoolName}, ${team.league}, ${team.classification})
    ON CONFLICT (year, school_id, gender_id, is_jv) DO UPDATE SET year = EXCLUDED.year
    RETURNING id`;
  const [coach] = await sql`
    INSERT INTO coach (email, name) VALUES (${email}, ${String(body.name || '').trim()})
    ON CONFLICT (lower(email)) DO UPDATE SET email = EXCLUDED.email
    RETURNING id`;
  await tx([
    sql`INSERT INTO team_claim (coach_id, team_season_id, role, granted_by)
        VALUES (${coach.id}, ${ts.id}, 'head', ${admin.id})
        ON CONFLICT (coach_id, team_season_id) DO NOTHING`,
    auditStmt(admin.id, 'team_claim', ts.id, 'grant', null, { email }),
  ]);
  return json({ ok: true });
}

async function removeCoach(req) {
  const admin = await requireAdmin(req);
  const q = new URL(req.url).searchParams;
  const t = teamOf(Object.fromEntries(q));
  const coachId = Number(q.get('coachId'));
  const sql = db();
  const rows = await sql`
    SELECT id FROM team_season
     WHERE year = ${t.year} AND school_id = ${t.schoolId} AND gender_id = ${t.genderId} AND NOT is_jv`;
  if (!rows.length) return json({ ok: true });
  await tx([
    sql`DELETE FROM team_claim WHERE coach_id = ${coachId} AND team_season_id = ${rows[0].id}`,
    auditStmt(admin.id, 'team_claim', rows[0].id, 'revoke', { coachId }, null),
  ]);
  return json({ ok: true });
}

export default async function handler(req) {
  return route(async () => {
    const [action] = segments(req, 'playoff-lineups');
    if (action === '__ping') return json({ ok: true });
    await ensureSchema();
    const m = req.method;

    if (action === 'status' && m === 'GET') return status(req);
    if (action === 'mine' && m === 'GET') return mine(req);
    if (action === 'team' && m === 'PUT') return putTeam(req);
    if (action === 'deadline' && m === 'PUT') return putDeadline(req);
    if (action === 'coaches' && m === 'POST') return addCoach(req);
    if (action === 'coaches' && m === 'DELETE') return removeCoach(req);

    if (action === 'all' && m === 'GET') {
      await requireAdmin(req);
      const year = yearOf(new URL(req.url).searchParams.get('year'));
      const deadline = await getDeadline(year);
      return json({ year, deadline, locked: isLocked(deadline), teams: await playoffTeams(origin(req), year) });
    }
    if (action === 'send' && m === 'POST') {
      await requireAdmin(req);
      const { year } = await readJson(req);
      return json(await sendDueEmails(origin(req), yearOf(year)));
    }
    throw new HttpError(404, 'unknown playoff-lineups route');
  });
}

export const config = { path: '/api/playoff-lineups/*' };
