// The functions carry their own copy of db/schema.sql so they can create the
// tables on first use. These tests keep the copy honest.
//
//   node --test tests/functions/*.test.mjs

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';

const { SCHEMA_SQL } = await import('../../netlify/functions/lib/schema-sql.mjs');
const { schemaStatements } = await import('../../netlify/functions/lib/schema.mjs');

describe('embedded schema', () => {
  it('matches db/schema.sql (run node scripts/embed-schema.mjs if not)', () => {
    const file = readFileSync(new URL('../../db/schema.sql', import.meta.url), 'utf8');
    assert.equal(SCHEMA_SQL, file);
  });

  it('splits into statements that are each safe to run twice', () => {
    const stmts = schemaStatements();
    assert.ok(stmts.length > 30);
    for (const s of stmts) {
      assert.match(s, /^CREATE (UNIQUE )?(TABLE|INDEX|SEQUENCE) IF NOT EXISTS /, s.slice(0, 60));
    }
  });

  it('ends with the table the check looks for', () => {
    const tables = schemaStatements().filter((s) => s.startsWith('CREATE TABLE'));
    assert.match(tables.at(-1), /^CREATE TABLE IF NOT EXISTS dual_confirmation /);
  });
});
