// Copies db/schema.sql into netlify/functions/lib/schema-sql.mjs, so the
// functions can create their own tables without reading files at run time.
//
//   node scripts/embed-schema.mjs
//
// Run it after any change to db/schema.sql. tests/functions/schema.test.mjs
// fails until the copy matches.

import { readFileSync, writeFileSync } from 'node:fs';

const root = new URL('../', import.meta.url);
const sql = readFileSync(new URL('db/schema.sql', root), 'utf8');
const escaped = sql.replace(/\\/g, '\\\\').replace(/`/g, '\\`').replace(/\$\{/g, '\\${');
writeFileSync(
  new URL('netlify/functions/lib/schema-sql.mjs', root),
  '// Generated from db/schema.sql by scripts/embed-schema.mjs. Do not edit.\n\n'
    + `export const SCHEMA_SQL = \`${escaped}\`;\n`,
);
