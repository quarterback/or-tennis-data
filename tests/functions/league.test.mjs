import assert from 'node:assert/strict';
import { test } from 'node:test';
import { leagueLabel, sameLeague } from '../../public/js/brand.js';
import { demoApi } from '../../public/js/coach-demo.js';
import { readFileSync } from 'node:fs';

test('named leagues use their names and special districts include classification', () => {
  assert.equal(leagueLabel('6A', '6A-2 Metro League'), 'Metro League');
  assert.equal(leagueLabel('5A', '5A-2 Greater Metro Conference'), 'Greater Metro Conference');
  assert.equal(leagueLabel('6A', '6A-SD1 Special District 1'), '6A SD1');
  assert.equal(leagueLabel('5A', '5A-SD1 Special District 1'), '5A SD1');
  assert.equal(leagueLabel('4A/3A/2A/1A', 'Special District 1'), '4A-1A SD1');
  assert.equal(leagueLabel('4A/3A/2A/1A', '4A/3A/2A/1A-SD5 Special District 5'), '4A-1A SD5');
  assert.equal(sameLeague({ league: 'Special District 1', classification: '6A' },
    { league: 'Special District 1', classification: '5A' }), false);
  assert.equal(sameLeague({}, {}), null);
});

test('either coach can schedule, reschedule and remove an unplayed match in the demo', async t => {
  const store = new Map();
  const previous = [globalThis.location, globalThis.localStorage, globalThis.fetch];
  t.after(() => { [globalThis.location, globalThis.localStorage, globalThis.fetch] = previous; });
  globalThis.location = { origin: 'https://example.test' };
  globalThis.localStorage = { getItem: k => store.get(k), setItem: (k, v) => store.set(k, v) };
  globalThis.fetch = async () => new Response(readFileSync(new URL('../../public/data/leagues-2027.json', import.meta.url)));
  const { teams } = await demoApi('/api/duals?team=9001&opponents=1');
  const find = name => teams.find(t => t.school_name === name);
  assert.equal(sameLeague(find('Catlin Gabel'), find('Scappoose')), true);
  assert.equal(sameLeague(find('Catlin Gabel'), find('Churchill')), false);
  assert.ok(find('Powder Valley').school_id >= 500000000);
  const post = (path, body) => demoApi('/api/duals' + path, { method: 'POST', body: JSON.stringify(body) });
  const data = { draft: true, homeSchoolId: find('Riverdale').school_id, awaySchoolId: find('Catlin Gabel').school_id, genderId: 2,
    playedOn: '2027-03-02', conference: true, lines: [] };
  await post('', data);
  const { dual } = await post('', { ...data, playedOn: '2027-04-02', conference: false });
  const change = { playedOn: data.playedOn, updatedAt: dual.updated_at, conference: false };
  await assert.rejects(post('/' + dual.id + '/schedule', change), { status: 409 });
  const { dual: moved } = await post('/' + dual.id + '/schedule', { ...change, playedOn: '2027-04-07' });
  assert.equal(moved.conference, false);
  assert.equal(moved.is_home, false);
  assert.equal(moved.played_on, '2027-04-07');
  await post('/' + dual.id + '/discard', { updatedAt: moved.updated_at });
  const { duals } = await demoApi('/api/duals?team=9001');
  assert.equal(duals.filter(d => d.home_name === 'Riverdale').length, 1);
});
