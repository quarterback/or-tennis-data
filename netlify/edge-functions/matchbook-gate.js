// A password in front of Matchbook's match reporting.
//
// Matchbook is being piloted with a few OSAA leagues in 2027, so reporting is
// closed to everyone else for now. The reporting pages and the sign-in request
// both sit behind a password; the scoreboard, team, match and player pages
// stay public. Once past the password, a coach still signs in with the emailed
// link as before.
//
//   Password:      the MATCHBOOK_PASSWORD environment variable in Netlify.
//                  If it is not set, the TOOLS_PASSWORD is used instead.
//                  If neither is set, the gate is off.
//   Sharing link:  https://oregontennis.org/coach?key=PASSWORD
//                  The key is removed from the address once it is accepted.
//
// Like the tools gate, this keeps people from wandering in; it is not account
// security. Changing the password signs everyone out of the gate.

import { gate } from './tools-gate.js';

export const COOKIE = 'ort_matchbook';

export const LOOK = {
  title: 'Matchbook',
  stylesheet: '/css/brand.css',
  header: `<header class="mast">
  <div class="mast-inner">
    <a class="wordmark" href="/matchbook">Matchbook</a>
  </div>
</header>`,
};

export function matchbookGate(request, { password, next }) {
  return gate(request, { password, next, cookie: COOKIE, look: LOOK });
}

export default async (request, context) =>
  matchbookGate(request, {
    password: Netlify.env.get('MATCHBOOK_PASSWORD') || Netlify.env.get('TOOLS_PASSWORD'),
    next: () => context.next(),
  });

export const config = {
  path: [
    '/coach', '/coach.html',
    '/coach-dual', '/coach-dual.html',
    '/coach-inbox', '/coach-inbox.html',
    '/coach-roster', '/coach-roster.html',
    '/api/auth/request',
  ],
};
