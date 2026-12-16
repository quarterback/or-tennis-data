// Team playoff lineups: who is in the playoffs, who coaches them, what a valid
// submission is and which emails are due. Shared by the route
// (playoff-lineups.mjs) and the scheduled sender (playoff-reminders.mjs).
//
// Not a route itself: no `config.path` export.

import { db } from './db.mjs';
import { FLIGHTS, FLIGHT_NAME, MIN_PLAYERS, validateLineup } from '../../../public/js/lineup-rules.js';

export const TIME_ZONE = 'America/Los_Angeles';
export const EMAIL_KINDS = ['request', 'day_before', 'deadline_day'];
const MAX_LADDER = 40;
const REMINDER_HOUR = 7; // reminders go out from 7 a.m. Pacific

// ---------------------------------------------------------------------------
// Submissions
// ---------------------------------------------------------------------------

/**
 * Clean and check a submitted ladder and lineup. Pure.
 *
 * Returns { ladder, lineup, problems }. `problems` is empty when the lineup can
 * be saved; otherwise each entry says what is wrong and, where the rules know,
 * how to fix it.
 */
export function checkSubmission(body) {
  const raw = Array.isArray(body && body.ladder) ? body.ladder : null;
  if (!raw) return { ladder: [], lineup: {}, problems: [{ text: 'The ladder is missing.' }] };
  if (raw.length > MAX_LADDER) {
    return { ladder: [], lineup: {}, problems: [{ text: `A ladder can list at most ${MAX_LADDER} players.` }] };
  }

  const ladder = [];
  const seen = new Set();
  for (const p of raw) {
    const id = String((p && p.id) ?? '').trim();
    const name = String((p && p.name) ?? '').trim().slice(0, 80);
    if (!id || !name) return { ladder: [], lineup: {}, problems: [{ text: 'Every player on the ladder needs a name.' }] };
    if (seen.has(id)) return { ladder: [], lineup: {}, problems: [{ text: `${name} is on the ladder twice.` }] };
    seen.add(id);
    ladder.push({ id, name });
  }
  if (ladder.length < MIN_PLAYERS) {
    return { ladder, lineup: {}, problems: [{ text: `A lineup needs at least ${MIN_PLAYERS} players on the ladder.` }] };
  }

  const given = (body && body.lineup) || {};
  const lineup = {};
  for (const f of FLIGHTS) {
    const v = given[f];
    if (f[0] === 'S') {
      lineup[f] = v === null || v === undefined || v === '' ? null : String(v);
    } else {
      const pair = Array.isArray(v) ? v.slice(0, 2).map((x) => (x === null || x === undefined || x === '' ? null : String(x))) : [];
      lineup[f] = pair.some(Boolean) ? [pair[0] ?? null, pair[1] ?? null] : null;
    }
  }

  const names = Object.fromEntries(ladder.map((p) => [p.id, p.name]));
  const result = validateLineup(ladder.map((p) => p.id), lineup, [], { names });
  const problems = result.checks.filter((c) => !c.ok).map((c) => ({ text: c.text, fix: c.fix }));
  return { ladder, lineup, problems };
}

/** A stored lineup as flight rows with names, for lists and print. */
export function lineupRows(ladder, lineup) {
  const names = new Map((ladder || []).map((p) => [String(p.id), p.name]));
  return FLIGHTS.map((f) => {
    const v = (lineup || {})[f];
    const ids = v ? (Array.isArray(v) ? v : [v]).filter(Boolean) : [];
    return { flight: f, name: FLIGHT_NAME[f], players: ids.map((id) => names.get(String(id)) || '') };
  });
}

// ---------------------------------------------------------------------------
// Deadline
// ---------------------------------------------------------------------------

export async function getDeadline(year) {
  const rows = await db()`SELECT deadline FROM playoff_deadline WHERE year = ${year}`;
  return rows[0] ? new Date(rows[0].deadline) : null;
}

export function isLocked(deadline, now = new Date()) {
  return Boolean(deadline) && now.getTime() >= deadline.getTime();
}

/** Calendar date and hour in Pacific time. */
export function pacific(date) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
    timeZone: TIME_ZONE, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', hourCycle: 'h23',
  }).formatToParts(date).map((p) => [p.type, p.value]));
  return { day: `${parts.year}-${parts.month}-${parts.day}`, hour: Number(parts.hour) };
}

export function formatDeadline(deadline) {
  // AP style: "Thursday, May 6, at 5 p.m."
  const d = new Intl.DateTimeFormat('en-US', {
    timeZone: TIME_ZONE, weekday: 'long', month: 'long', day: 'numeric',
  }).format(deadline);
  const t = new Intl.DateTimeFormat('en-US', {
    timeZone: TIME_ZONE, hour: 'numeric', minute: '2-digit',
  }).format(deadline).replace(':00', '').replace('AM', 'a.m.').replace('PM', 'p.m.');
  return `${d}, at ${t} Pacific`;
}

function dayBefore(day) {
  const d = new Date(`${day}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - 1);
  return d.toISOString().slice(0, 10);
}

/**
 * Which email a coach is due now, or null. Pure.
 *
 * The request goes out as soon as the team is in the field. The two reminders
 * go to every coach, submitted or not, because a lineup can be changed until
 * the deadline. Nothing is sent once the deadline has passed.
 */
export function emailDue(sentKinds, deadline, now = new Date()) {
  if (isLocked(deadline, now)) return null;
  const sent = new Set(sentKinds);
  if (!sent.has('request')) return 'request';
  if (!deadline) return null;
  const today = pacific(now);
  const due = pacific(deadline).day;
  if (today.hour < REMINDER_HOUR) return null;
  if (today.day === due) return sent.has('deadline_day') ? null : 'deadline_day';
  if (today.day === dayBefore(due)) return sent.has('day_before') ? null : 'day_before';
  return null;
}

// ---------------------------------------------------------------------------
// Playoff teams and their coaches
// ---------------------------------------------------------------------------

async function publishedNames(origin, year, classification, genderId) {
  const slug = classification.replace(/[\/\s]/g, '').toLowerCase();
  const gender = genderId === 1 ? 'boys' : 'girls';
  try {
    const res = await fetch(new URL(`/data/committee/${year}/${slug}-${gender}.json`, origin));
    if (!res.ok) return new Map();
    const data = await res.json();
    return new Map((data.teams || []).map((t) => [Number(t.schoolId), { name: t.name, league: t.league || '' }]));
  } catch {
    return new Map();
  }
}

/**
 * Every team in a finalized field for the year, with its coaches, its lineup
 * and the emails already sent.
 */
export async function playoffTeams(origin, year) {
  const sql = db();
  const [field, coaches, lineups, emails] = await Promise.all([
    sql`SELECT f.classification, f.gender_id, t.school_id, ts.school_name, ts.league
          FROM committee_field f
          JOIN (SELECT year, classification, gender_id, school_id FROM auto_bid
                UNION
                SELECT year, classification, gender_id, school_id FROM at_large_pick) t
            ON t.year = f.year AND t.classification = f.classification AND t.gender_id = f.gender_id
          LEFT JOIN team_season ts
            ON ts.year = f.year AND ts.school_id = t.school_id
           AND ts.gender_id = f.gender_id AND NOT ts.is_jv
         WHERE f.year = ${year}`,
    sql`SELECT ts.school_id, ts.gender_id, c.id, c.email, c.name
          FROM team_season ts
          JOIN team_claim tc ON tc.team_season_id = ts.id
          JOIN coach c ON c.id = tc.coach_id
         WHERE ts.year = ${year} AND NOT ts.is_jv
         ORDER BY c.email`,
    sql`SELECT pl.school_id, pl.gender_id, pl.ladder, pl.lineup, pl.submitted_at,
               pl.updated_at, c.email AS submitted_by
          FROM playoff_lineup pl LEFT JOIN coach c ON c.id = pl.submitted_by
         WHERE pl.year = ${year}`,
    sql`SELECT school_id, gender_id, kind, email FROM playoff_email WHERE year = ${year}`,
  ]);

  const key = (r) => `${r.gender_id}:${r.school_id}`;
  const group = (rows) => {
    const m = new Map();
    for (const r of rows) m.set(key(r), [...(m.get(key(r)) || []), r]);
    return m;
  };
  const coachBy = group(coaches);
  const emailBy = group(emails);
  const lineupBy = new Map(lineups.map((r) => [key(r), r]));

  // Names for teams that have no team_season row come from the published data.
  const need = new Set(field.filter((r) => !r.school_name).map((r) => `${r.classification}|${r.gender_id}`));
  const published = new Map();
  await Promise.all([...need].map(async (k) => {
    const [classification, genderId] = k.split('|');
    published.set(k, await publishedNames(origin, year, classification, Number(genderId)));
  }));

  return field.map((r) => {
    const pub = (published.get(`${r.classification}|${r.gender_id}`) || new Map()).get(Number(r.school_id)) || {};
    const l = lineupBy.get(key(r));
    return {
      year,
      schoolId: Number(r.school_id),
      genderId: Number(r.gender_id),
      classification: r.classification,
      schoolName: r.school_name || pub.name || `School ${r.school_id}`,
      league: r.league || pub.league || '',
      coaches: (coachBy.get(key(r)) || []).map((c) => ({ id: Number(c.id), email: c.email, name: c.name })),
      emails: (emailBy.get(key(r)) || []).map((e) => ({ kind: e.kind, email: e.email })),
      lineup: l ? {
        ladder: l.ladder, lineup: l.lineup, submittedAt: l.submitted_at,
        updatedAt: l.updated_at, submittedBy: l.submitted_by,
      } : null,
    };
  }).sort((a, b) => a.classification.localeCompare(b.classification)
    || a.genderId - b.genderId || a.schoolName.localeCompare(b.schoolName));
}

// ---------------------------------------------------------------------------
// Emails
// ---------------------------------------------------------------------------

/** Subject and text for one email. Pure. */
export function emailFor(kind, team, deadline, origin) {
  const gender = team.genderId === 1 ? 'boys' : 'girls';
  const link = `${origin}/lineups.html?tab=check&team=${team.genderId}${team.schoolId}`;
  const due = deadline ? formatDeadline(deadline) : null;
  const have = team.lineup
    ? 'We have your lineup. You can change it until the deadline.'
    : 'We don\'t have your lineup yet.';
  const subject = {
    request: `${team.schoolName} ${gender}: submit your team playoff lineup`,
    day_before: `${team.schoolName} ${gender}: playoff lineups are due tomorrow`,
    deadline_day: `${team.schoolName} ${gender}: playoff lineups are due today`,
  }[kind];
  const lines = kind === 'request'
    ? [
      `${team.schoolName} ${gender} is in the state team tennis playoffs.`,
      '',
      'Submit one lineup for the whole playoffs: No. 1-4 singles and No. 1-4 doubles.',
      due ? `The deadline is ${due}. After that the lineup can't be changed.` : 'The deadline will be announced.',
    ]
    : [
      `Team playoff lineups are due ${due}.`,
      '',
      have,
      'After the deadline the lineup can\'t be changed.',
    ];
  return { subject, text: [...lines, '', link].join('\n') };
}

async function sendEmail(to, { subject, text }) {
  const apiKey = process.env.RESEND_API_KEY;
  if (!apiKey) {
    console.log(`[playoff] no mail configured; would send "${subject}" to ${to}`);
    return false;
  }
  const from = process.env.AUTH_FROM_EMAIL || 'Oregon Tennis Power Index <no-reply@oregontennis.org>';
  const res = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { authorization: `Bearer ${apiKey}`, 'content-type': 'application/json' },
    body: JSON.stringify({ from, to: [to], subject, text }),
  });
  if (!res.ok) {
    console.error(`[playoff] Resend ${res.status}: ${await res.text()}`);
    return false;
  }
  return true;
}

/**
 * Send every email that is due and record it. Safe to run as often as you
 * like: each coach gets each kind once.
 */
export async function sendDueEmails(origin, year, now = new Date()) {
  const deadline = await getDeadline(year);
  const teams = await playoffTeams(origin, year);
  const sql = db();
  const out = { sent: 0, failed: 0, noCoach: [] };

  for (const team of teams) {
    if (!team.coaches.length) {
      out.noCoach.push(`${team.schoolName} ${team.genderId === 1 ? 'boys' : 'girls'}`);
      continue;
    }
    for (const coach of team.coaches) {
      const email = coach.email.toLowerCase();
      const sentKinds = team.emails.filter((e) => e.email === email).map((e) => e.kind);
      const kind = emailDue(sentKinds, deadline, now);
      if (!kind) continue;
      if (await sendEmail(coach.email, emailFor(kind, team, deadline, origin))) {
        await sql`
          INSERT INTO playoff_email (year, school_id, gender_id, kind, email)
          VALUES (${year}, ${team.schoolId}, ${team.genderId}, ${kind}, ${email})
          ON CONFLICT DO NOTHING`;
        out.sent += 1;
      } else {
        out.failed += 1;
      }
    }
  }
  return out;
}
