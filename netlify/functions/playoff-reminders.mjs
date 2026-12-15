// Sends the team playoff lineup emails that are due. Runs every hour.
//
// A coach gets the request once their team is in a finalized field, a reminder
// the day before the deadline and another on the deadline day. Each is sent
// once per coach; see emailDue() in lib/playoff.mjs.

import { databaseUrl } from './lib/db.mjs';
import { ensureSchema } from './lib/schema.mjs';
import { sendDueEmails } from './lib/playoff.mjs';

export default async function handler() {
  if (!databaseUrl() || !process.env.URL) return new Response('not configured');
  await ensureSchema();
  const year = new Date().getFullYear();
  const result = await sendDueEmails(process.env.URL, year);
  console.log(`[playoff] ${year}: ${JSON.stringify(result)}`);
  return new Response('ok');
}

export const config = { schedule: '@hourly' };
