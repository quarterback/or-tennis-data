// The password gate in front of the committee tools and lineup validator.
//
//   node --test tests/functions/*.test.mjs

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

const { gate, config } = await import('../../netlify/edge-functions/tools-gate.js');

const PAGE = 'https://oregontennis.org/committee-chair.html';
const passed = () => new Response('the page', { status: 200 });
const run = (request, password = 'serve-and-volley') => gate(request, { password, next: passed });
const cookieFrom = (res) => (res.headers.get('set-cookie') || '').split(';')[0];

describe('tools gate', () => {
  it('is open while no password is set', async () => {
    const res = await run(new Request(PAGE), '');
    assert.equal(res.status, 200);
  });

  it('shows the password form to a new visitor', async () => {
    const res = await run(new Request(PAGE));
    assert.equal(res.status, 401);
    const body = await res.text();
    assert.match(body, /Password required/);
    assert.match(body, /<form method="post"/);
    assert.doesNotMatch(body, /not right/);
  });

  it('lets in the right password and remembers it', async () => {
    const form = new FormData();
    form.set('password', 'serve-and-volley');
    const res = await run(new Request(PAGE + '?x=1', { method: 'POST', body: form }));
    assert.equal(res.status, 303);
    assert.equal(res.headers.get('location'), '/committee-chair.html?x=1');
    const cookie = cookieFrom(res);
    assert.match(res.headers.get('set-cookie'), /HttpOnly; Secure; SameSite=Lax/);
    const again = await run(new Request(PAGE, { headers: { cookie } }));
    assert.equal(again.status, 200);
  });

  it('turns away the wrong password', async () => {
    const form = new FormData();
    form.set('password', 'foot-fault');
    const res = await run(new Request(PAGE, { method: 'POST', body: form }));
    assert.equal(res.status, 401);
    assert.match(await res.text(), /not right/);
    assert.equal(res.headers.get('set-cookie'), null);
  });

  it('accepts a sharing link and drops the key from the address', async () => {
    const res = await run(new Request('https://oregontennis.org/lineups.html?tab=check&key=serve-and-volley'));
    assert.equal(res.status, 303);
    assert.equal(res.headers.get('location'), '/lineups.html?tab=check');
    assert.ok(cookieFrom(res).startsWith('ort_tools='));
  });

  it('rejects a sharing link with the wrong key', async () => {
    const res = await run(new Request('https://oregontennis.org/tools?key=nope'));
    assert.equal(res.status, 401);
  });

  it('signs everyone out when the password changes', async () => {
    const ok = await run(new Request(PAGE + '?key=serve-and-volley'));
    const cookie = cookieFrom(ok);
    const res = await run(new Request(PAGE, { headers: { cookie } }), 'new-password');
    assert.equal(res.status, 401);
  });

  it('covers the tools page, the committee pages and the lineup pages', () => {
    for (const p of ['/tools', '/committee.html', '/committee-chair.html', '/committee-packet.html',
      '/lineups', '/lineups.html', '/playoff-lineups.html']) {
      assert.ok(config.path.includes(p), p);
    }
    assert.ok(!config.path.includes('/'), 'the rankings stay public');
  });
});
