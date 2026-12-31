// The password gate in front of Matchbook's match reporting.
//
//   node --test tests/functions/*.test.mjs

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

const { matchbookGate, config, COOKIE } = await import('../../netlify/edge-functions/matchbook-gate.js');
const tools = await import('../../netlify/edge-functions/tools-gate.js');

const PAGE = 'https://oregontennis.org/coach.html';
const passed = () => new Response('the page', { status: 200 });
const run = (request, password = 'tiebreak') => matchbookGate(request, { password, next: passed });
const cookieFrom = (res) => (res.headers.get('set-cookie') || '').split(';')[0];

describe('matchbook gate', () => {
  it('is open while no password is set', async () => {
    assert.equal((await run(new Request(PAGE), '')).status, 200);
  });

  it('shows a Matchbook password form to a new visitor', async () => {
    const res = await run(new Request(PAGE));
    assert.equal(res.status, 401);
    const body = await res.text();
    assert.match(body, /Password required - ORMatchbook/);
    assert.match(body, /class="wordmark"/);
  });

  it('lets in the right password with its own cookie', async () => {
    const form = new FormData();
    form.set('password', 'tiebreak');
    const res = await run(new Request(PAGE, { method: 'POST', body: form }));
    assert.equal(res.status, 303);
    const cookie = cookieFrom(res);
    assert.ok(cookie.startsWith(`${COOKIE}=`));
    assert.equal((await run(new Request(PAGE, { headers: { cookie } }))).status, 200);
  });

  it('refuses a sign-in request without the cookie, as JSON', async () => {
    const res = await run(new Request('https://oregontennis.org/api/auth/request', {
      method: 'POST', body: JSON.stringify({ email: 'coach@example.com' }),
    }));
    assert.equal(res.status, 401);
    assert.match(res.headers.get('content-type'), /application\/json/);
  });

  it('lets a sign-in request through with the cookie', async () => {
    const ok = await run(new Request(PAGE + '?key=tiebreak'));
    const cookie = cookieFrom(ok);
    const res = await run(new Request('https://oregontennis.org/api/auth/request', {
      method: 'POST', headers: { cookie }, body: '{}',
    }));
    assert.equal(res.status, 200);
  });

  it('does not accept the tools cookie', async () => {
    const ok = await tools.gate(new Request('https://oregontennis.org/tools?key=tiebreak'),
      { password: 'tiebreak', next: passed });
    const cookie = cookieFrom(ok);
    assert.equal((await run(new Request(PAGE, { headers: { cookie } }))).status, 401);
  });

  it('covers the reporting pages and sign-in, and leaves the public pages open', () => {
    for (const p of ['/coach.html', '/coach-dual.html', '/coach-inbox.html', '/coach-roster.html', '/api/auth/request']) {
      assert.ok(config.path.includes(p), p);
    }
    for (const p of ['/matchbook', '/matchbook.html', '/scoreboard.html', '/teams.html', '/api/auth/callback']) {
      assert.ok(!config.path.includes(p), p);
    }
  });
});
