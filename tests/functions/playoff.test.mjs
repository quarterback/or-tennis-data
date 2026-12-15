// Team playoff lineups: what can be saved, and which email is due when.
//
//   node --test tests/functions/*.test.mjs
//
// Pure functions only; no database.

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

process.env.SESSION_SECRET = 'test-secret-not-used-anywhere-real';

const P = await import('../../netlify/functions/lib/playoff.mjs');
const { safeNext } = await import('../../netlify/functions/auth.mjs');

const ladder = (n) => Array.from({ length: n }, (_, i) => ({ id: String(i + 1), name: `Player ${i + 1}` }));
const full = {
  S1: '1', S2: '2', S3: '3', S4: '4',
  D1: ['5', '6'], D2: ['7', '8'], D3: ['9', '10'], D4: ['11', '12'],
};

describe('a submitted lineup', () => {
  it('is accepted when it passes every rule', () => {
    const r = P.checkSubmission({ ladder: ladder(12), lineup: full });
    assert.deepEqual(r.problems, []);
    assert.equal(r.ladder.length, 12);
  });
  it('is refused when it breaks a rule, and says how to fix it', () => {
    const r = P.checkSubmission({ ladder: ladder(12), lineup: { ...full, S1: '2', S2: '1' } });
    assert.ok(r.problems.length > 0);
    assert.ok(r.problems.every((p) => p.text));
    assert.ok(r.problems.some((p) => /Swap/.test(p.fix)));
  });
  it('is refused with an empty flight', () => {
    assert.ok(P.checkSubmission({ ladder: ladder(12), lineup: { ...full, D4: null } }).problems.length);
  });
  it('is refused with a player who is not on the ladder', () => {
    assert.ok(P.checkSubmission({ ladder: ladder(12), lineup: { ...full, S4: '99' } }).problems.length);
  });
  it('six players play four singles and one doubles', () => {
    const lineup = { S1: '1', S2: '2', S3: '3', S4: '4', D1: ['5', '6'] };
    assert.deepEqual(P.checkSubmission({ ladder: ladder(6), lineup }).problems, []);
  });
  it('seven players play three singles and two doubles', () => {
    const lineup = { S1: '1', S2: '2', S3: '3', D1: ['4', '5'], D2: ['6', '7'] };
    assert.deepEqual(P.checkSubmission({ ladder: ladder(7), lineup }).problems, []);
  });
  it('five players cannot submit', () => {
    assert.ok(P.checkSubmission({ ladder: ladder(5), lineup: {} }).problems.length);
  });
  it('needs a ladder with named players, each listed once', () => {
    assert.ok(P.checkSubmission({ lineup: full }).problems.length);
    assert.ok(P.checkSubmission({ ladder: [...ladder(11), { id: '12', name: '' }], lineup: full }).problems.length);
    assert.ok(P.checkSubmission({ ladder: [...ladder(12), { id: '3', name: 'Again' }], lineup: full }).problems.length);
  });
  it('lists flights with names for the printout', () => {
    const rows = P.lineupRows(ladder(12), full);
    assert.equal(rows.length, 8);
    assert.deepEqual(rows[4], { flight: 'D1', name: 'No. 1 doubles', players: ['Player 5', 'Player 6'] });
  });
});

describe('the deadline', () => {
  // 5 p.m. Pacific on Thursday, May 6, 2027.
  const deadline = new Date('2027-05-07T00:00:00Z');
  const at = (iso) => new Date(iso);

  it('locks lineups once it passes, and not before', () => {
    assert.equal(P.isLocked(deadline, at('2027-05-06T23:59:00Z')), false);
    assert.equal(P.isLocked(deadline, at('2027-05-07T00:00:00Z')), true);
    assert.equal(P.isLocked(null, at('2027-05-07T00:00:00Z')), false);
  });
  it('reads as a Pacific time', () => {
    assert.equal(P.formatDeadline(deadline), 'Thursday, May 6, at 5 p.m. Pacific');
  });
  it('the request goes out first, whenever the team is confirmed', () => {
    assert.equal(P.emailDue([], null, at('2027-04-20T18:00:00Z')), 'request');
    assert.equal(P.emailDue([], deadline, at('2027-05-06T18:00:00Z')), 'request');
    assert.equal(P.emailDue(['request'], deadline, at('2027-05-03T18:00:00Z')), null);
  });
  it('a reminder goes out the day before, once', () => {
    assert.equal(P.emailDue(['request'], deadline, at('2027-05-05T13:00:00Z')), null); // 6 a.m.
    assert.equal(P.emailDue(['request'], deadline, at('2027-05-05T15:00:00Z')), 'day_before');
    assert.equal(P.emailDue(['request', 'day_before'], deadline, at('2027-05-05T20:00:00Z')), null);
  });
  it('a reminder goes out on the deadline day, once', () => {
    assert.equal(P.emailDue(['request', 'day_before'], deadline, at('2027-05-06T15:00:00Z')), 'deadline_day');
    assert.equal(P.emailDue(['request', 'day_before', 'deadline_day'], deadline, at('2027-05-06T20:00:00Z')), null);
  });
  it('nothing is sent after the deadline', () => {
    assert.equal(P.emailDue([], deadline, at('2027-05-07T01:00:00Z')), null);
  });
  it('the emails name the team, the deadline and the page', () => {
    const team = { schoolName: 'Lincoln', genderId: 2, schoolId: 124656, lineup: null };
    const req = P.emailFor('request', team, deadline, 'https://oregontennis.org');
    assert.match(req.subject, /Lincoln girls/);
    assert.match(req.text, /Thursday, May 6, at 5 p\.m\. Pacific/);
    assert.match(req.text, /lineups\.html\?tab=check&team=2124656$/);
    assert.match(P.emailFor('deadline_day', team, deadline, 'x').text, /don't have your lineup yet/);
    assert.match(P.emailFor('deadline_day', { ...team, lineup: {} }, deadline, 'x').text, /We have your lineup/);
  });
});

describe('where sign-in lands', () => {
  it('keeps a page on this site and drops anything else', () => {
    assert.equal(safeNext('/lineups.html?tab=check&team=2124656'), '/lineups.html?tab=check&team=2124656');
    assert.equal(safeNext('//evil.example'), '/coach.html');
    assert.equal(safeNext('https://evil.example'), '/coach.html');
    assert.equal(safeNext('/\\evil.example'), '/coach.html');
    assert.equal(safeNext(undefined), '/coach.html');
  });
});
