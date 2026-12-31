// Team rosters for the reporting system.
//
//   GET   /api/roster/<teamSeasonId>          -> {team, players}   (public)
//   POST  /api/roster/<teamSeasonId>          -> add one player
//   POST  /api/roster/<teamSeasonId>/import   -> bulk add, one name per line
//   PATCH /api/roster/player/<id>             -> rename / regrade / archive
//   DELETE /api/roster/player/<id>            -> remove a player with no results
//   GET   /api/roster/__ping
//
// Matchbook assigns the player ID when a coach adds a roster entry.
// Reading a roster needs no session — the site already publishes who played.
// Writing needs a claim on the team.

import { ensureSchema } from './lib/schema.mjs';
import {
  HttpError, currentCoach, db, json, nextIds, readJson, requireClaim,
  requireCoach, route, segments, tx,
} from './lib/db.mjs';

const MAX_IMPORT_LINES = 60;

function cleanName(value, field) {
  const s = String(value ?? '').trim().replace(/\s+/g, ' ');
  if (!s) throw new HttpError(400, `${field} is required`);
  if (s.length > 60) throw new HttpError(400, `${field} is too long`);
  return s;
}

/** Split "Last, First" or "First Last" into parts. */
function splitName(line) {
  const s = line.trim().replace(/\s+/g, ' ');
  if (!s) return null;
  if (s.includes(',')) {
    const [last, first] = s.split(',', 2);
    if (!last.trim() || !first.trim()) return null;
    return { first: first.trim(), last: last.trim() };
  }
  const parts = s.split(' ');
  if (parts.length < 2) return null;
  return { first: parts.slice(0, -1).join(' '), last: parts[parts.length - 1] };
}

async function listPlayers(teamSeasonId) {
  return db()`
    SELECT id, first_name, last_name, grade, active
      FROM roster_player
     WHERE team_season_id = ${teamSeasonId}
     ORDER BY active DESC, lower(last_name), lower(first_name)
  `;
}

/**
 * Find or create players on a team, returning ids in the order given.
 *
 * Also used by duals.mjs when a home coach records opponents who are not yet on
 * the away team's roster — the alternative is free-text opponent names, which
 * would fork player identity the first time anyone typed "Maddie" for "Madison".
 * The unique index on (team, lower(first), lower(last)) makes this idempotent.
 */
export async function ensurePlayers(teamSeasonId, people, coachId) {
  if (!people.length) return [];
  const sql = db();
  const existing = await sql`
    SELECT id, lower(first_name) AS f, lower(last_name) AS l
      FROM roster_player WHERE team_season_id = ${teamSeasonId}
  `;
  const index = new Map(existing.map((r) => [`${r.f}|${r.l}`, r.id]));

  const missing = [];
  for (const p of people) {
    const key = `${cleanName(p.firstName, 'first name').toLowerCase()}|` +
                `${cleanName(p.lastName, 'last name').toLowerCase()}`;
    if (!index.has(key) && !missing.some((m) => m.key === key)) {
      missing.push({ key, person: p });
    }
  }

  if (missing.length) {
    const ids = await nextIds('roster_player_id_seq', missing.length);
    await tx(missing.map(({ person }, i) => sql`
      INSERT INTO roster_player (id, team_season_id, first_name, last_name, grade, created_by)
      VALUES (${ids[i]}, ${teamSeasonId}, ${cleanName(person.firstName, 'first name')},
              ${cleanName(person.lastName, 'last name')},
              ${String(person.grade ?? '').trim()}, ${coachId})
      ON CONFLICT (team_season_id, lower(first_name), lower(last_name)) DO NOTHING
    `));
    missing.forEach(({ key }, i) => index.set(key, ids[i]));

    // A concurrent insert can win the ON CONFLICT race, leaving our reserved id
    // unused and the real id different. Re-read so callers get the row that
    // actually exists.
    const after = await sql`
      SELECT id, lower(first_name) AS f, lower(last_name) AS l
        FROM roster_player WHERE team_season_id = ${teamSeasonId}
    `;
    for (const r of after) index.set(`${r.f}|${r.l}`, r.id);
  }

  return people.map((p) => index.get(
    `${String(p.firstName).trim().replace(/\s+/g, ' ').toLowerCase()}|` +
    `${String(p.lastName).trim().replace(/\s+/g, ' ').toLowerCase()}`
  ));
}

// A coach links returning players explicitly. Never join records by name.
async function returningPlayers(teamId) {
  return db()`
    SELECT p.id, p.first_name, p.last_name, old.year
    FROM team_season t
    JOIN team_season old ON old.school_id=t.school_id AND old.gender_id=t.gender_id
      AND old.year<t.year
    JOIN roster_player p ON p.team_season_id=old.id
    LEFT JOIN roster_return r ON r.previous_id=p.id
    WHERE t.id=${teamId} AND r.previous_id IS NULL
    ORDER BY old.year DESC, p.last_name, p.first_name
  `;
}

async function playerResults(id) {
  return db()`
    WITH RECURSIVE seasons(id) AS (
      SELECT id FROM roster_player WHERE id=${id}
      UNION
      SELECT r.previous_id FROM roster_return r JOIN seasons s ON s.id=r.player_id
    )
    SELECT d.year, to_char(d.played_on,'YYYY-MM-DD') AS date,
      l.flight || left(l.match_type,1) AS slot,
      t.school_name AS opponent, lp.side, l.home_won AS "homeWon", l.finish,
      (SELECT string_agg(p.first_name || ' ' || p.last_name, ' / ' ORDER BY other.position)
       FROM line_player other JOIN roster_player p ON p.id=other.roster_player_id
       WHERE other.dual_line_id=l.id AND other.side<>lp.side) AS players,
      (SELECT p.first_name || ' ' || p.last_name
       FROM line_player other JOIN roster_player p ON p.id=other.roster_player_id
       WHERE other.dual_line_id=l.id AND other.side=lp.side AND other.position<>lp.position) AS partner,
      (SELECT json_agg(json_build_object('homeGames',home_games,'awayGames',away_games,
        'tiePoints',tie_points) ORDER BY set_number) FROM line_set WHERE dual_line_id=l.id) AS sets
    FROM seasons s JOIN line_player lp ON lp.roster_player_id=s.id
    JOIN dual_line l ON l.id=lp.dual_line_id
    JOIN dual d ON d.id=l.dual_id
    JOIN team_season t ON t.year=d.year AND t.gender_id=d.gender_id AND t.is_jv=d.is_jv
      AND t.school_id=CASE WHEN lp.side='home' THEN d.away_school_id ELSE d.home_school_id END
    WHERE d.status='confirmed' AND d.result_status='completed' AND l.home_won IS NOT NULL
      AND (SELECT count(*) FROM dual_confirmation c WHERE c.dual_id=d.id)=2
    ORDER BY d.played_on DESC, d.id DESC
  `;
}

export default async function handler(req) {
  return route(async () => {
    const parts = segments(req, 'roster');
    if (parts[0] === '__ping') return json({ ok: true });
    await ensureSchema();
    if (!parts.length) throw new HttpError(400, 'team required');

    const sql = db();

    // PATCH /api/roster/player/<id>
    if (parts[0] === 'player') {
      const playerId = Number(parts[1]);
      if (!Number.isFinite(playerId)) throw new HttpError(400, 'bad player id');
      if (req.method === 'GET' && parts[2] === 'results') {
        await requireCoach(req);
        return json({ results: await playerResults(playerId) });
      }
      if (!['PATCH', 'DELETE'].includes(req.method)) throw new HttpError(405, 'method not allowed');

      const coach = await requireCoach(req);
      const [player] = await sql`
        SELECT id, team_season_id, first_name, last_name, grade, active
          FROM roster_player WHERE id = ${playerId}
      `;
      if (!player) throw new HttpError(404, 'This player is no longer on the roster. Reload the page.');
      await requireClaim(coach, player.team_season_id);

      // DELETE /api/roster/player/<id>: only a player with no results. One who
      // has played stays on the record and can only be archived.
      if (req.method === 'DELETE') {
        const [{ n }] = await sql`SELECT count(*)::int AS n FROM line_player WHERE roster_player_id = ${playerId}`;
        if (n > 0) throw new HttpError(409, 'This player has results, so they can be archived but not deleted.');
        await tx([
          sql`DELETE FROM roster_player WHERE id = ${playerId}`,
          sql`
            INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, before, after)
            VALUES (${coach.id}, 'roster_player', ${playerId}, 'delete', ${JSON.stringify(player)}::jsonb, NULL)
          `,
        ]);
        return json({ ok: true, players: await listPlayers(player.team_season_id) });
      }

      const body = await readJson(req);
      const next = {
        first_name: body.firstName !== undefined
          ? cleanName(body.firstName, 'first name') : player.first_name,
        last_name: body.lastName !== undefined
          ? cleanName(body.lastName, 'last name') : player.last_name,
        grade: body.grade !== undefined ? String(body.grade).trim() : player.grade,
        active: body.active !== undefined ? !!body.active : player.active,
      };

      await tx([
        sql`
          UPDATE roster_player
             SET first_name = ${next.first_name}, last_name = ${next.last_name},
                 grade = ${next.grade}, active = ${next.active}, updated_at = now()
           WHERE id = ${playerId}
        `,
        sql`
          INSERT INTO audit_log (actor_coach_id, entity, entity_id, action, before, after)
          VALUES (${coach.id}, 'roster_player', ${playerId}, 'update',
                  ${JSON.stringify(player)}::jsonb, ${JSON.stringify(next)}::jsonb)
        `,
      ]);
      return json({ ok: true, player: { id: playerId, ...next } });
    }

    const teamSeasonId = Number(parts[0]);
    if (!Number.isFinite(teamSeasonId)) throw new HttpError(400, 'bad team id');

    if (req.method === 'GET') {
      const [team] = await sql`
        SELECT id, year, school_id, school_name, gender_id, is_jv, league,
               classification, entry_enabled
          FROM team_season WHERE id = ${teamSeasonId} AND school_id BETWEEN 500000000 AND 599999999
      `;
      if (!team) throw new HttpError(404, 'team not found');
      const coach = await currentCoach(req);
      if (parts[1] === 'returning') {
        await requireClaim(await requireCoach(req), teamSeasonId);
        return json({ players: await returningPlayers(teamSeasonId) });
      }
      const players = await listPlayers(teamSeasonId);
      return json({
        team,
        players,
        canEdit: !!coach && (coach.is_admin || (await claims(coach.id)).has(teamSeasonId)),
      });
    }

    if (req.method !== 'POST') throw new HttpError(405, 'method not allowed');

    const coach = await requireCoach(req);
    await requireClaim(coach, teamSeasonId);
    const body = await readJson(req);

    // POST /api/roster/<id>/import — a pasted list, one name per line.
    if (parts[1] === 'import') {
      const lines = String(body.text || '').split('\n')
        .map(splitName).filter(Boolean).slice(0, MAX_IMPORT_LINES);
      if (!lines.length) throw new HttpError(400, 'No names were recognized. Enter one player per line, as First Last.');
      await ensurePlayers(
        teamSeasonId,
        lines.map((n) => ({ firstName: n.first, lastName: n.last, grade: '' })),
        coach.id
      );
      return json({ ok: true, added: lines.length, players: await listPlayers(teamSeasonId) });
    }

    const previous = Number(body.previousId);
    if (body.previousId && !(await returningPlayers(teamSeasonId)).some(p => Number(p.id) === previous)) {
      throw new HttpError(409, 'Previous roster entry unavailable');
    }
    const [id] = await ensurePlayers(teamSeasonId, [{
      firstName: body.firstName, lastName: body.lastName, grade: body.grade,
    }], coach.id);
    if (previous) {
      const linked = await sql`
        INSERT INTO roster_return (player_id, previous_id) VALUES (${id}, ${previous})
        ON CONFLICT DO NOTHING RETURNING player_id
      `;
      if (!linked.length) throw new HttpError(409, 'Roster entry already linked');
    }
    return json({ ok: true, id, players: await listPlayers(teamSeasonId) });
  });
}

async function claims(coachId) {
  const rows = await db()`
    SELECT team_season_id FROM team_claim WHERE coach_id = ${coachId}
  `;
  return new Set(rows.map((r) => Number(r.team_season_id)));
}

export const config = { path: '/api/roster/*' };
