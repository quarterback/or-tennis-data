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
const NEWEST_TABLE = 'playoff_deadline';

/** The schema as single statements, without comments or BEGIN and COMMIT. */
export function schemaStatements(sql = SCHEMA_SQL) {
  return sql
    .replace(/--[^\n]*/g, '')
    .split(';')
    .map((s) => s.trim())
    .filter((s) => s && !/^(BEGIN|COMMIT)$/i.test(s));
}

let ready = null;

export function ensureSchema() {
  if (!ready) {
    ready = (async () => {
      const sql = db();
      const [{ found }] = await sql(`SELECT to_regclass('public.${NEWEST_TABLE}') IS NOT NULL AS found`);
      if (found) return;
      await sql.transaction(schemaStatements().map((s) => sql(s)));
    })().catch((err) => {
      ready = null; // try again on the next request
      throw err;
    });
  }
  return ready;
}
