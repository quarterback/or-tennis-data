// Creates the database tables on first use, so nobody has to run db/schema.sql
// by hand. Every statement in it is CREATE ... IF NOT EXISTS, so running it
// against a database that already has the tables changes nothing.
//
// One query per warm function instance checks for the newest table. Only when
// it is missing does the whole schema run, as one transaction.

import { db } from './db.mjs';
import { SCHEMA_SQL } from './schema-sql.mjs';

// The last table the schema creates. Add a new table to the end of
// db/schema.sql and name it here, so existing databases pick it up.
const NEWEST_TABLE = 'dual_confirmation';

/** The schema as single statements, without comments or BEGIN and COMMIT. */
export function schemaStatements(sql = SCHEMA_SQL) {
  return sql
    .replace(/--[^\n]*/g, '')
    .split(';')
    .map((s) => s.trim())
    .filter((s) => s && !/^(BEGIN|COMMIT)$/i.test(s));
}

// Changes to tables that already exist, which CREATE ... IF NOT EXISTS cannot
// make. Each one checks first, so it runs once per database, not once per
// request.
//
// 2027 pilot: a dual can be `returned` to the home coach for final approval.
// The old confirm/dispute flow had a `contested` status. There are no
// disputes now, so any such row goes back to waiting on the away coach.
export const DUAL_STATUS_MIGRATION = [
  'ALTER TABLE dual DROP CONSTRAINT IF EXISTS dual_status_check',
  "UPDATE dual SET status = 'reported' WHERE status = 'contested'",
  "ALTER TABLE dual ADD CONSTRAINT dual_status_check CHECK (status IN ('draft', 'reported', 'returned', 'confirmed', 'void'))",
  'ALTER TABLE dual ADD COLUMN IF NOT EXISTS returned_by BIGINT REFERENCES coach(id)',
  'ALTER TABLE dual ADD COLUMN IF NOT EXISTS returned_at TIMESTAMPTZ',
  // A match can be at a neutral site. The old 'away' value was never written.
  'ALTER TABLE dual DROP CONSTRAINT IF EXISTS dual_venue_check',
  "UPDATE dual SET venue = 'home' WHERE venue NOT IN ('home', 'neutral')",
  "ALTER TABLE dual ADD CONSTRAINT dual_venue_check CHECK (venue IN ('home', 'neutral'))",
];

async function migrate(sql) {
  const [column] = await sql("SELECT 1 FROM pg_attribute WHERE attrelid = 'dual'::regclass AND attname = 'conference' AND NOT attisdropped");
  if (!column) await sql("ALTER TABLE dual ADD COLUMN IF NOT EXISTS conference BOOLEAN");
  const rows = await sql(
    "SELECT conname, pg_get_constraintdef(oid) AS def FROM pg_constraint WHERE conname IN ('dual_status_check', 'dual_venue_check')");
  const def = (name) => String((rows.find((r) => r.conname === name) || {}).def || '');
  if (def('dual_status_check').includes("'returned'") && def('dual_venue_check').includes("'neutral'")) return;
  await sql.transaction(DUAL_STATUS_MIGRATION.map((s) => sql(s)));
}

let ready = null;

export function ensureSchema() {
  if (!ready) {
    ready = (async () => {
      const sql = db();
      const [{ found }] = await sql(`SELECT to_regclass('public.${NEWEST_TABLE}') IS NOT NULL AS found`);
      if (!found) await sql.transaction(schemaStatements().map((s) => sql(s)));
      await migrate(sql);
    })().catch((err) => {
      ready = null; // try again on the next request
      throw err;
    });
  }
  return ready;
}
