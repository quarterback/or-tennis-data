// Dual-match reporting.
//
//   GET    /api/duals?team=<teamSeasonId>[&status=]  -> duals involving a team
//   POST   /api/duals                                -> file a dual (home team)
//   GET    /api/duals/<id>                           -> the full card
//   PUT    /api/duals/<id>                           -> replace the card
//   POST   /api/duals/<id>/schedule  -> reschedule an empty draft
//   POST   /api/duals/<id>/discard   -> delete a draft
//   POST   /api/duals/<id>/review    {lines}         -> away coach checks the card
//   POST   /api/duals/<id>/approve                   -> approve as it stands
//   POST   /api/duals/<id>/resolve   {status}        -> administrator
//   DELETE /api/duals/<id>                           -> void
//   GET    /api/duals/__ping
//
// A confirmation belongs to one side and one scorecard. A correction
// replaces prior signatures. Exports require two distinct coaches.
//
//   GET/PUT /api/duals/<id>/workspace?team=<id> -> private, incomplete cells
//
// Two concurrency rules, both learned from the read-modify-write deep merge in
// scores.mjs (where simultaneous saves silently lose an edit):
//
//   1. A card is REPLACED, never merged. One transaction deletes every line and
//      re-inserts, so there is no question of whether an omitted flight means
//      "unchanged" or "cleared".
//   2. Writes carry the `updatedAt` the client loaded. A mismatch is a 409, not
//      a silent overwrite.

import { ensureSchema } from './lib/schema.mjs';
import {
  HttpError, currentCoach, db, json, nextIds, readJson, requireAdmin,
  requireClaim, requireCoach, route, segments, tx,
} from './lib/db.mjs';
import { ensurePlayers } from './roster.mjs';
import { sameLeague } from '../../public/js/brand.js';
import { reviewChange } from '../../public/js/review-rules.js';

const MATCH_TYPES = new Set(['Singles', 'Doubles']);
/** Statuses the away coach can still review. */
const AWAITING_AWAY = new Set(['reported']);

// ---------------------------------------------------------------------------
// Validation
//
// Coach-entered data always wins statewide, so one fat-fingered entry has teeth.
// Everything below is a rule a real dual cannot break.
// ---------------------------------------------------------------------------

const FINISHES = new Set([null, undefined, 'retired', 'default', 'forfeit']);
/** Finishes where one side simply took the point: no score, one player named. */
const AWARDED = new Set(['default', 'forfeit']);

// Which flights a dual has is the coaches' call. A team short of players
// usually gives up the bottom of the lineup, but two short teams can also agree
// to play a smaller lineup, so the server does not require any set of flights.
// The report screen points out a gap (No. 3 played, No. 2 blank) as a check.

function validateCard(lines) {
  if (!Array.isArray(lines) || !lines.length) {
    throw new HttpError(400, 'Enter at least one flight before you post.');
  }
  const seen = new Set();
  const players = new Set();

  for (const line of lines) {
    if (!MATCH_TYPES.has(line.matchType)) {
      throw new HttpError(400, `unknown match type ${line.matchType}`);
    }
    const flight = Number(line.flight);
    // Oregon's card is 4 singles + 4 doubles. Six-flight duals are legal and
    // common; a short card is simply fewer lines.
    if (!Number.isInteger(flight) || flight < 1 || flight > 4) {
      throw new HttpError(400, `flight ${line.flight} is out of range`);
    }
    const key = `${line.matchType}${flight}`;
    if (seen.has(key)) throw new HttpError(400, `${key} appears twice`);
    seen.add(key);

    if (!FINISHES.has(line.finish ?? null)) {
      throw new HttpError(400, `${key}: unknown finish ${line.finish}`);
    }
    if (line.finish && line.homeWon !== true && line.homeWon !== false) {
      throw new HttpError(400, `${key}: a ${line.finish} needs a winner`);
    }
    if (AWARDED.has(line.finish) && (line.sets || []).length) {
      throw new HttpError(400, `${key}: a default has no score`);
    }

    const expected = line.matchType === 'Doubles' ? 2 : 1;
    for (const side of ['homePlayers', 'awayPlayers']) {
      const list = line[side] || [];
      // On a default one side had nobody — that is the whole meaning of the
      // result, so an empty side is required rather than merely tolerated.
      const winnerSide = line.homeWon ? 'homePlayers' : 'awayPlayers';
      if (AWARDED.has(line.finish) && side !== winnerSide) {
        if (list.length) throw new HttpError(400, `${key}: a defaulting team has no player`);
        continue;
      }
      // The home coach may leave the away players blank: the away coach names
      // their own players when they review the dual.
      if (side === 'awayPlayers' && list.length === 0) continue;
      if (list.length !== expected) {
        throw new HttpError(400, `${key} needs ${expected} player(s) per side`);
      }
      for (const p of list) {
        const id = p && p.id;
        if (id) {
          // A player cannot be in two flights of the same dual.
          if (players.has(`${side}:${id}`)) {
            throw new HttpError(400, 'A player is in two flights of this match. Each player can play one.');
          }
          players.add(`${side}:${id}`);
        }
      }
    }

    for (const s of line.sets || []) {
      const h = Number(s.homeGames);
      const a = Number(s.awayGames);
      const n = Number(s.number);
      if (!Number.isInteger(n) || n < 1 || n > 3) {
        throw new HttpError(400, `${key}: set number ${s.number} is out of range`);
      }
      if (!Number.isInteger(h) || !Number.isInteger(a) || h < 0 || a < 0) {
        throw new HttpError(400, `${key}: set ${n} has a non-numeric score`);
      }
      // Generous upper bound: covers 7-6, 8-game pro sets and 10-point match
      // tiebreaks (which can run past 10) without trying to referee tennis.
      if (h > 30 || a > 30) throw new HttpError(400, `${key}: set ${n} score is implausible`);
      // A player can retire mid-set, so a retired match may end on a level set.
      const lastSet = n === Math.max(...(line.sets || []).map((x) => Number(x.number)));
      if (h === a && !(line.finish === 'retired' && lastSet)) {
        throw new HttpError(400, `${key}: set ${n} cannot be level`);
      }
    }

    if (line.homeWon !== null && line.homeWon !== undefined && typeof line.homeWon !== 'boolean') {
      throw new HttpError(400, `${key}: homeWon must be true, false or null`);
    }
  }

}

// ---------------------------------------------------------------------------
// Loading
// ---------------------------------------------------------------------------

async function loadDual(id) {
  const sql = db();
  const [dual] = await sql`SELECT * FROM dual WHERE id = ${id}
    AND home_school_id BETWEEN 500000000 AND 599999999 AND away_school_id BETWEEN 500000000 AND 599999999`;
  if (!dual) throw new HttpError(404, 'This match no longer exists. Go back to the dashboard.');

  const lines = await sql`
    SELECT id, match_type, flight, home_won, finish
      FROM dual_line WHERE dual_id = ${id}
     ORDER BY match_type, flight
  `;
  if (!lines.length) return { ...dual, lines: [] };

  const ids = lines.map((l) => l.id);
  const [people, sets] = await Promise.all([
    sql`
      SELECT lp.dual_line_id, lp.side, lp.position, rp.id, rp.first_name, rp.last_name, rp.grade
        FROM line_player lp JOIN roster_player rp ON rp.id = lp.roster_player_id
       WHERE lp.dual_line_id = ANY(${ids}) ORDER BY lp.side, lp.position
    `,
    sql`
      SELECT dual_line_id, set_number, home_games, away_games, tie_points
        FROM line_set WHERE dual_line_id = ANY(${ids}) ORDER BY set_number
    `,
  ]);

  const byLine = new Map(lines.map((l) => [Number(l.id), { ...l, homePlayers: [], awayPlayers: [], sets: [] }]));
  for (const p of people) {
    byLine.get(Number(p.dual_line_id))[`${p.side}Players`].push({
      id: Number(p.id), firstName: p.first_name, lastName: p.last_name, grade: p.grade,
    });
  }
  for (const s of sets) {
    byLine.get(Number(s.dual_line_id)).sets.push({
      number: s.set_number, homeGames: s.home_games,
      awayGames: s.away_games, tiePoints: s.tie_points,
    });
  }
  return { ...dual, lines: [...byLine.values()] };
}

/** The card as the home coach first reported it, so a change can be shown. */
async function reportedLines(id) {
  const [row] = await db()`
    SELECT before FROM audit_log
     WHERE entity = 'dual' AND entity_id = ${id} AND action = 'review'
     ORDER BY id DESC LIMIT 1
  `;
  return row?.before?.lines || null;
}

async function teamSeason({ year, schoolId, genderId, isJv }) {
  const [team] = await db()`
    SELECT * FROM team_season
     WHERE year = ${year} AND school_id = ${schoolId} AND school_id BETWEEN 500000000 AND 599999999
       AND gender_id = ${genderId} AND is_jv = ${!!isJv}
  `;
  if (!team) throw new HttpError(404, `no ${year} team for school ${schoolId}`);
  return team;
}

/** Statements that write a whole card. Callers wrap them in one transaction. */
function cardStatements(dualId, lines, lineIds) {
  const sql = db();
  const out = [sql`DELETE FROM dual_line WHERE dual_id = ${dualId}`];
  lines.forEach((line, i) => {
    const lineId = lineIds[i];
    out.push(sql`
      INSERT INTO dual_line (id, dual_id, match_type, flight, home_won, finish)
      VALUES (${lineId}, ${dualId}, ${line.matchType}, ${Number(line.flight)},
              ${line.homeWon ?? null}, ${line.finish || null})
    `);
    for (const side of ['home', 'away']) {
      (line[`${side}Players`] || []).forEach((p, idx) => {
        out.push(sql`
          INSERT INTO line_player (dual_line_id, roster_player_id, side, position)
          VALUES (${lineId}, ${p.id}, ${side}, ${idx + 1})
        `);
      });
    }
    for (const s of line.sets || []) {
      out.push(sql`
        INSERT INTO line_set (dual_line_id, set_number, home_games, away_games, tie_points)
        VALUES (${lineId}, ${Number(s.number)}, ${Number(s.homeGames)},
                ${Number(s.awayGames)}, ${s.tiePoints ?? null})
      `);
    }
  });
  return out;
}

/**
 * Resolve every player on the card to a roster_player id.
 *
 * Away-side players usually do not exist yet: the away coach may not have signed
 * in. The home coach supplies names, they are created on the away team's roster,
 * and when that coach does sign in their roster is already half-built.
 */
async function resolvePlayers(lines, homeTeam, awayTeam, coachId) {
  for (const side of ['home', 'away']) {
    const team = side === 'home' ? homeTeam : awayTeam;
    const field = `${side}Players`;
    const needed = [];
    const selected = new Set();
    for (const line of lines) {
      for (const p of line[field] || []) {
        if (!p.id) needed.push(p);
        else selected.add(Number(p.id));
      }
    }
    if (selected.size) {
      const found = await db()`
        SELECT id FROM roster_player
         WHERE team_season_id = ${team.id} AND id = ANY(${[...selected]}::bigint[])
      `;
      if (found.length !== selected.size) throw new HttpError(400, 'Choose a player on this team’s roster.');
    }
    if (!needed.length) continue;
    const ids = await ensurePlayers(team.id, needed, coachId);
    needed.forEach((p, i) => { p.id = ids[i]; });
  }
}

// ---------------------------------------------------------------------------
// Handlers
// ---------------------------------------------------------------------------

function seasonDate(value, year) {
  const date = String(value ?? '');
  const day = new Date(date);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || !date.startsWith(year + '-')
      || !Number.isFinite(day.getTime()) || day.toISOString().slice(0, 10) !== date) {
    throw new HttpError(400, `Enter a valid date in ${year}.`);
  }
  return date;
}

function matchType(choice, home, away) {
  if (choice == null) return sameLeague(home, away);
  if (typeof choice !== 'boolean') throw new HttpError(400, 'Choose conference or nonconference.');
  return choice;
}

function duplicateDate(err) {
  if (err.constraint === 'dual_natural_key' || String(err.message).includes('dual_natural_key')) {
    throw new HttpError(409, 'These teams already have a match on that date. Choose another date, or open that match from the dashboard.');
  }
  throw err;
}

// Lock before touching the lines. A concurrent change makes the subquery
// return NULL, so the NOT NULL constraint rolls the entire transaction back.
function sign(dual, coach, side, reset, body) {
  if (body.confirm !== true || !sameStamp(dual, body)) throw new HttpError(409, 'The score changed while you were looking at it. Reload the page and check it again.');
  const sql = db();
  return [
    sql`SELECT id FROM dual WHERE id = ${dual.id} FOR UPDATE`,
    reset && sql`DELETE FROM dual_confirmation WHERE dual_id = ${dual.id}`,
    sql`INSERT INTO dual_confirmation (dual_id, side, coach_id)
        VALUES ((SELECT id FROM dual WHERE id = ${dual.id}
          AND status = ${dual.status}
          AND date_trunc('milliseconds', updated_at) = ${new Date(dual.updated_at).toISOString()}::timestamptz
          AND (${reset} OR EXISTS (SELECT 1 FROM dual_confirmation
              WHERE dual_id = ${dual.id} AND side <> ${side}))),
          ${side}, ${coach.id})`,
  ];
}

function sameStamp(dual, body) {
  return body.updatedAt && new Date(dual.updated_at).getTime() === new Date(body.updatedAt).getTime();
}

async function signedTransaction(statements) {
  try { return await tx(statements); }
  catch (err) {
    if (err.table === 'dual_confirmation' || /dual_confirmation/.test(err.message)) {
      throw new HttpError(409, 'Two coaches must confirm the current score');
    }
    throw err;
  }
}

async function createDual(req) {
  const coach = await requireCoach(req);
  const body = await readJson(req);
  const sql = db();

  const year = Number(body.year);
  const genderId = Number(body.genderId);
  const isJv = !!body.isJv;
  const homeSchoolId = Number(body.homeSchoolId);
  const awaySchoolId = Number(body.awaySchoolId);
  const playedOn = seasonDate(body.playedOn, year);
  const venue = body.venue === 'neutral' ? 'neutral' : 'home';
  if (homeSchoolId === awaySchoolId) throw new HttpError(400, 'Choose an opponent other than your own team.');

  const homeTeam = await teamSeason({ year, schoolId: homeSchoolId, genderId, isJv });
  const awayTeam = await teamSeason({ year, schoolId: awaySchoolId, genderId, isJv });
  const lines = body.lines ?? [];
  const scheduleOnly = body.draft === true && Array.isArray(lines) && !lines.length;
  // Either team can put an unplayed fixture on the shared schedule.
  // Only the home team can enter results, including incomplete scorecards.
  const awayEntry = scheduleOnly && venue === 'home' && Number(body.teamId) === Number(awayTeam.id);
  await requireClaim(coach, awayEntry ? awayTeam.id : homeTeam.id);
  if (!scheduleOnly) validateCard(lines);
  const conference = matchType(body.conference, homeTeam, awayTeam);

  // The natural key mirrors dedupe_meets(), so a dual the other coach already
  // filed collides here rather than becoming a duplicate downstream.
  const [clash] = await sql`
    SELECT id, status FROM dual
     WHERE year = ${year} AND gender_id = ${genderId} AND is_jv = ${isJv}
       AND played_on = ${playedOn}
       AND least(home_school_id, away_school_id) = ${Math.min(homeSchoolId, awaySchoolId)}
       AND greatest(home_school_id, away_school_id) = ${Math.max(homeSchoolId, awaySchoolId)}
  `;
  if (clash) {
    return json({
      error: 'These teams already have a match on that date. Choose another date, or open that match from the dashboard.',
      dualId: Number(clash.id), status: clash.status,
    }, 409);
  }

  await resolvePlayers(lines, homeTeam, awayTeam, coach.id);

  const [dualId] = await nextIds('dual_id_seq', 1);
  const lineIds = await nextIds('dual_line_id_seq', lines.length);
  if (!body.draft && body.confirm !== true) throw new HttpError(409, 'Confirm the score');
  const status = body.draft ? 'draft' : 'reported';

  try {
    await tx([
      sql`
        INSERT INTO dual (id, year, gender_id, is_jv, played_on, home_school_id,
                          away_school_id, is_postseason, venue, event_name, title, status,
                          reported_by, reported_at, conference)
        VALUES (${dualId}, ${year}, ${genderId}, ${isJv}, ${playedOn}, ${homeSchoolId},
                ${awaySchoolId}, ${!!body.isPostseason}, ${venue}, ${body.eventName || null},
                ${`${awayTeam.school_name} at ${homeTeam.school_name}`}, ${status},
                ${coach.id}, ${status === 'draft' ? null : new Date().toISOString()}, ${conference})
      `,
      !body.draft && sql`INSERT INTO dual_confirmation (dual_id, side, coach_id)
        VALUES (${dualId}, 'home', ${coach.id})`,
      ...cardStatements(dualId, lines, lineIds),
      sql`
        INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, after)
        VALUES (${coach.id}, 'dual', ${dualId}, 'create', ${JSON.stringify(body)}::jsonb)
      `,
    ]);
  } catch (err) {
    duplicateDate(err);
  }

  return json({ ok: true, dual: await loadDual(dualId) }, 201);
}

async function replaceCard(req, id) {
  const coach = await requireCoach(req);
  const body = await readJson(req);
  const sql = db();

  const dual = await loadDual(id);
  if (dual.status === 'void') throw new HttpError(409, 'The site administrator removed this match.');
  // Once the other coach has responded, coaches cannot change the card. Only an
  // administrator can reopen it, which requires two fresh confirmations.
  const adminEdit = coach.is_admin && (dual.status === 'confirmed' || dual.status === 'returned');
  if (!coach.is_admin && dual.status === 'confirmed') {
    throw new HttpError(409, 'This match is final. Contact the site administrator to change it.');
  }
  if (!coach.is_admin && dual.status === 'returned') {
    throw new HttpError(409, 'The other coach changed the scores. Approve the result to make it final.');
  }

  const homeTeam = await teamSeason({
    year: dual.year, schoolId: Number(dual.home_school_id),
    genderId: dual.gender_id, isJv: dual.is_jv,
  });
  await requireClaim(coach, homeTeam.id);

  // Optimistic concurrency: the client sends the timestamp it loaded.
  if (body.updatedAt && new Date(body.updatedAt).getTime() !== new Date(dual.updated_at).getTime()) {
    return json({
      error: 'another coach changed this dual — reload before saving',
      updatedAt: dual.updated_at,
    }, 409);
  }

  if (body.draft && dual.status !== 'draft') throw new HttpError(409, 'This match was already posted.');
  const lines = body.lines ?? [];
  if (!body.draft || !Array.isArray(lines) || lines.length || dual.lines.length) validateCard(lines);

  const awayTeam = await teamSeason({
    year: dual.year, schoolId: Number(dual.away_school_id),
    genderId: dual.gender_id, isJv: dual.is_jv,
  });
  const conference = matchType(body.conference ?? dual.conference, homeTeam, awayTeam);
  const playedOn = body.playedOn == null ? null : seasonDate(body.playedOn, dual.year);
  if (playedOn && dual.status !== 'draft') throw new HttpError(409, 'Only a draft can move to another date.');
  await resolvePlayers(lines, homeTeam, awayTeam, coach.id);

  const lineIds = await nextIds('dual_line_id_seq', lines.length);
  const status = adminEdit || body.draft ? 'draft' : 'reported';

  try {
    await signedTransaction([
      ...(status === 'reported' ? sign(dual, coach, 'home', true, body) : [
        sql`DELETE FROM dual_confirmation WHERE dual_id = ${id}`
      ]),
      sql`
        UPDATE dual
           SET confirmed_by = NULL, confirmed_at = NULL, returned_by = NULL, returned_at = NULL,
               status = ${status}, updated_at = now(), conference = ${conference},
               played_on = coalesce(${playedOn}::date, played_on), reported_by = ${adminEdit ? dual.reported_by : coach.id},
               reported_at = CASE WHEN ${status} = 'draft' THEN NULL ELSE coalesce(reported_at, now()) END
         WHERE id = ${id}
      `,
      ...cardStatements(id, lines, lineIds),
      sql`
        INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, before, after)
        VALUES (${coach.id}, 'dual', ${id}, 'update',
                ${JSON.stringify({ lines: dual.lines, conference: dual.conference, playedOn: dual.played_on })}::jsonb,
                ${JSON.stringify({ lines, conference, playedOn: playedOn ?? dual.played_on })}::jsonb)
      `,
    ]);
  } catch (err) {
    duplicateDate(err);
  }

  return json({ ok: true, dual: await loadDual(id) });
}

async function teamsOf(dual) {
  const key = { year: dual.year, genderId: dual.gender_id, isJv: dual.is_jv };
  const [home, away] = await Promise.all([
    teamSeason({ ...key, schoolId: Number(dual.home_school_id) }),
    teamSeason({ ...key, schoolId: Number(dual.away_school_id) }),
  ]);
  return { home, away };
}

/**
 * The away coach checks a reported card and sends back their copy.
 *
 * Changing only their own players approves it. Changing a score returns it to
 * the home coach for one final approval.
 */
async function reviewDual(req, id) {
  const coach = await requireCoach(req);
  const body = await readJson(req);
  const sql = db();
  const dual = await loadDual(id);

  if (!AWAITING_AWAY.has(dual.status)) {
    throw new HttpError(409, dual.status === 'draft'
      ? 'the home coach has not submitted this dual yet'
      : 'this dual is no longer waiting for your review');
  }
  const { home, away } = await teamsOf(dual);
  await requireClaim(coach, away.id);

  if (body.updatedAt && new Date(body.updatedAt).getTime() !== new Date(dual.updated_at).getTime()) {
    return json({ error: 'the home coach changed this dual — reload before saving', updatedAt: dual.updated_at }, 409);
  }

  const lines = body.lines || [];
  validateCard(lines);
  const change = reviewChange(dual.lines, lines);
  if (change.error) throw new HttpError(400, change.error);
  // The home coach could leave the away players blank; the away coach can't.
  for (const line of lines) {
    const awayDefaulted = AWARDED.has(line.finish) && line.homeWon === true;
    if (!awayDefaulted && !(line.awayPlayers || []).length) {
      throw new HttpError(400, `Add your player${line.matchType === 'Doubles' ? 's' : ''} at No. ${line.flight} ${line.matchType.toLowerCase()}.`);
    }
  }

  await resolvePlayers(lines, home, away, coach.id);
  const lineIds = await nextIds('dual_line_id_seq', lines.length);
  const next = change.scoresChanged ? 'returned' : 'confirmed';
  const now = new Date().toISOString();

  await signedTransaction([
    ...sign(dual, coach, 'away', change.scoresChanged, body),
    ...cardStatements(id, lines, lineIds),
    next === 'returned'
      ? sql`UPDATE dual SET status = 'returned', returned_by = ${coach.id},
                            returned_at = ${now}, updated_at = now()
             WHERE id = ${id}`
      : sql`UPDATE dual SET status = 'confirmed', confirmed_by = ${coach.id},
                            confirmed_at = ${now}, updated_at = now()
             WHERE id = ${id}`,
    sql`
      INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, before, after)
      VALUES (${coach.id}, 'dual', ${id}, 'review',
              ${JSON.stringify({ status: dual.status, lines: dual.lines })}::jsonb,
              ${JSON.stringify({ status: next, lines })}::jsonb)
    `,
  ]);
  return json({ ok: true, status: next, dual: await loadDual(id) });
}

/**
 * Approve a dual as it stands.
 *
 * A reported dual is the away coach's to approve; a returned one is the home
 * coach's final approval. Either way it is final afterwards.
 */
async function approveDual(req, id) {
  const coach = await requireCoach(req);
  const sql = db();
  const dual = await loadDual(id);
  const { home, away } = await teamsOf(dual);

  if (AWAITING_AWAY.has(dual.status)) await requireClaim(coach, away.id);
  else if (dual.status === 'returned') await requireClaim(coach, home.id);
  else if (dual.status === 'confirmed') throw new HttpError(409, 'This match is already final.');
  else throw new HttpError(409, 'This match is not waiting for approval.');

  const body = await readJson(req);
  await signedTransaction([
    ...sign(dual, coach, dual.status === 'returned' ? 'home' : 'away', false, body),
    sql`UPDATE dual SET status = 'confirmed', confirmed_by = ${coach.id},
                        confirmed_at = now(), updated_at = now()
         WHERE id = ${id}`,
    sql`
      INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, before, after)
      VALUES (${coach.id}, 'dual', ${id}, 'approve',
              ${JSON.stringify({ status: dual.status })}::jsonb,
              ${JSON.stringify({ status: 'confirmed' })}::jsonb)
    `,
  ]);
  return json({ ok: true, status: 'confirmed' });
}

// Private working copy. A partially entered set must never reach the export.
// Compare both the published card timestamp and the per-coach revision.
async function workspace(req, id) {
  const coach = await requireCoach(req);
  const dual = await loadDual(id);
  const { home, away } = await teamsOf(dual);
  const teamId = Number(new URL(req.url).searchParams.get('team'));
  if (![Number(home.id), Number(away.id)].includes(teamId)) throw new HttpError(403, 'This match belongs to another team.');
  await requireClaim(coach, teamId);
  const sql = db();
  if (req.method === 'GET') {
    const [row] = await sql`SELECT version, base_at, cells FROM dual_workspace
      WHERE dual_id = ${id} AND coach_id = ${coach.id}`;
    return json({ version: row?.version || 0, cells: row?.cells || null, base: row?.base_at });
  }
  const body = await readJson(req);
  const version = Number(body.version);
  if (!Number.isInteger(version) || version < 0 || typeof body.cells !== 'object' ||
      !body.cells || Array.isArray(body.cells) || JSON.stringify(body.cells).length > 32768 ||
      Object.values(body.cells).some(s => typeof s !== 'string' || s.length > 2000)) {
    throw new HttpError(400, 'Invalid worksheet');
  }
  const stamp = new Date(dual.updated_at);
  if (new Date(body.base).getTime() !== stamp.getTime()) throw new HttpError(409, 'Someone else changed this match. Reload the page to see the latest version.');
  const [row] = await sql`
    INSERT INTO dual_workspace (dual_id, coach_id, base_at, cells)
    SELECT id, ${coach.id}, updated_at, ${JSON.stringify(body.cells)}::jsonb FROM dual
    WHERE id = ${id} AND date_trunc('milliseconds', updated_at) = ${stamp.toISOString()}::timestamptz
    ON CONFLICT (dual_id, coach_id) DO UPDATE SET cells = EXCLUDED.cells,
      base_at = EXCLUDED.base_at, version = dual_workspace.version + 1
    WHERE dual_workspace.version = ${version}
    RETURNING version`;
  if (!row) throw new HttpError(409, 'Someone else changed this match. Reload the page to see the latest version.');
  return json({ version: row.version });
}

async function changeSchedule(req, id, discard) {
  const coach = await requireCoach(req);
  const body = await readJson(req);
  const dual = await loadDual(id);
  const { home, away } = await teamsOf(dual);
  const visiting = Number(body.teamId) === Number(away.id);
  await requireClaim(coach, visiting ? away.id : home.id);
  if (dual.status !== 'draft' || (dual.lines.length && (visiting || !discard))) {
    throw new HttpError(409, 'This match already has results. Open the scorecard.');
  }
  const stamp = new Date(dual.updated_at);
  if (!body.updatedAt || new Date(body.updatedAt).getTime() !== stamp.getTime()) {
    throw new HttpError(409, 'Someone else changed this match. Reload the page before you save.');
  }
  const sql = db();
  const playedOn = discard ? null : seasonDate(body.playedOn, dual.year);
  const conference = matchType(body.conference ?? dual.conference, home, away);
  // Match the version again in SQL so a concurrent score submission wins.
  const update = discard
    ? sql`WITH removed AS (
            DELETE FROM dual WHERE id = ${id} AND status = 'draft'
              AND date_trunc('milliseconds', updated_at) = ${stamp.toISOString()}::timestamptz
            RETURNING id
          ) INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, before)
            SELECT ${coach.id}, 'dual', id, 'discard', ${JSON.stringify(dual)}::jsonb FROM removed
            RETURNING entity_id`
    : sql`WITH moved AS (
            UPDATE dual SET played_on = ${playedOn}, conference = ${conference}, updated_at = now()
              WHERE id = ${id} AND status = 'draft'
                AND date_trunc('milliseconds', updated_at) = ${stamp.toISOString()}::timestamptz
            RETURNING *
          ) INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, before, after)
            SELECT ${coach.id}, 'dual', id, 'schedule', ${JSON.stringify(dual)}::jsonb, to_jsonb(moved) FROM moved
            RETURNING entity_id`;
  const rows = await update.catch(duplicateDate);
  if (!rows.length) throw new HttpError(409, 'Someone else changed this match. Reload the page before you save.');
  return json(discard ? { ok: true } : { ok: true, dual: await loadDual(id) });
}

async function listDuals(req) {
  const url = new URL(req.url);
  const teamSeasonId = Number(url.searchParams.get('team'));
  if (!Number.isFinite(teamSeasonId)) throw new HttpError(400, 'team is required');
  const sql = db();

  const [team] = await sql`SELECT * FROM team_season WHERE id = ${teamSeasonId} AND school_id BETWEEN 500000000 AND 599999999`;
  if (!team) throw new HttpError(404, 'team not found');

  if (url.searchParams.has('opponents')) {
    await requireCoach(req);
    const teams = await sql`
      SELECT id, school_id, school_name, classification, league FROM team_season
       WHERE year = ${team.year} AND gender_id = ${team.gender_id} AND is_jv = ${team.is_jv}
         AND school_id BETWEEN 500000000 AND 599999999
       ORDER BY school_name
    `;
    return json({ teams });
  }

  const rows = await sql`
    SELECT d.*,
           hs.league AS home_league, aws.league AS away_league,
           hs.classification AS home_class, aws.classification AS away_class,
           (d.home_school_id = ${team.school_id}) AS is_home,
           hs.school_name AS home_name, aws.school_name AS away_name,
           (SELECT count(*)::int FROM dual_line dl WHERE dl.dual_id = d.id) AS flight_count,
           (SELECT count(*)::int FROM dual_line dl
             WHERE dl.dual_id = d.id AND dl.home_won IS TRUE) AS home_flights,
           (SELECT count(*)::int FROM dual_line dl
             WHERE dl.dual_id = d.id AND dl.home_won IS FALSE) AS away_flights
      FROM dual d
      LEFT JOIN team_season hs ON hs.year = d.year AND hs.school_id = d.home_school_id
                              AND hs.gender_id = d.gender_id AND hs.is_jv = d.is_jv
      LEFT JOIN team_season aws ON aws.year = d.year AND aws.school_id = d.away_school_id
                              AND aws.gender_id = d.gender_id AND aws.is_jv = d.is_jv
     WHERE d.year = ${team.year} AND d.gender_id = ${team.gender_id}
       AND d.is_jv = ${team.is_jv}
       AND (d.home_school_id = ${team.school_id} OR d.away_school_id = ${team.school_id})
       AND d.status <> 'void'
     ORDER BY d.played_on DESC, d.id DESC
  `;
  // Waiting on this team: a reported dual is the away coach's to review, and a
  // returned one is the home coach's to give final approval.
  const awaiting = rows
    .filter((r) => (!r.is_home && AWAITING_AWAY.has(r.status)) || (r.is_home && r.status === 'returned'))
    .map((r) => Number(r.id));
  for (const d of rows) {
    d.conference ??= sameLeague(
      { classification: d.home_class, league: d.home_league },
      { classification: d.away_class, league: d.away_league });
  }
  return json({ team, duals: rows, awaitingYou: awaiting });
}

export default async function handler(req) {
  return route(async () => {
    const parts = segments(req, 'duals');
    if (parts[0] === '__ping') return json({ ok: true });
    await ensureSchema();

    if (!parts.length) {
      if (req.method === 'GET') return listDuals(req);
      if (req.method === 'POST') return createDual(req);
      throw new HttpError(405, 'method not allowed');
    }

    const id = Number(parts[0]);
    if (!Number.isFinite(id)) throw new HttpError(400, 'bad dual id');
    const action = parts[1];

    if (action === 'workspace' && ['GET', 'PUT'].includes(req.method)) return workspace(req, id);
    if (req.method === 'GET' && !action) {
      const dual = await loadDual(id);
      if (dual?.status === 'returned') dual.reported_lines = await reportedLines(id);
      const coach = await currentCoach(req);
      return json({ dual, signedIn: !!coach });
    }
    if (req.method === 'PUT' && !action) return replaceCard(req, id);
    if (req.method === 'POST' && ['schedule', 'discard'].includes(action)) {
      return changeSchedule(req, id, action === 'discard');
    }
    if (req.method === 'POST' && action === 'review') return reviewDual(req, id);
    // `confirm` is the old name for approving, kept so an open page still works.
    if (req.method === 'POST' && (action === 'approve' || action === 'confirm')) {
      return approveDual(req, id);
    }

    if (req.method === 'POST' && action === 'resolve') {
      const admin = await requireAdmin(req);
      const body = await readJson(req);
      const status = String(body.status || '');
      if (status !== 'void' && status !== 'draft') {
        throw new HttpError(400, 'Reopen as a draft or void the match');
      }
      await db()`
        UPDATE dual SET status = ${status}, resolved_by = ${admin.id},
                        resolved_at = now(), updated_at = now()
         WHERE id = ${id}
      `;
      await db()`
        INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, after)
        VALUES (${admin.id}, 'dual', ${id}, 'resolve', ${JSON.stringify({ status })}::jsonb)
      `;
      return json({ ok: true, status });
    }

    if (req.method === 'DELETE' && !action) {
      const admin = await requireAdmin(req);
      await db()`
        UPDATE dual SET status = 'void', resolved_by = ${admin.id},
                        resolved_at = now(), updated_at = now()
         WHERE id = ${id}
      `;
      return json({ ok: true });
    }

    throw new HttpError(405, 'method not allowed');
  });
}

// Both forms: the collection endpoint has no trailing segment, so a bare
// '/api/duals/*' would never match a list or a create.
export const config = { path: ['/api/duals', '/api/duals/*'] };
