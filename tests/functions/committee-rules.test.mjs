// Unit tests for the state team tournament field rules.
//
//   node --test tests/functions/

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

const {
  atLargeBids, finalizeProblems, pickProblems, scope,
} = await import('../../netlify/functions/lib/committee-rules.mjs');

describe('at-large bids', () => {
  it('is the field less one bid per league', () => {
    assert.equal(atLargeBids('6A', 7), 5);
    assert.equal(atLargeBids('5A', 4), 4);
    assert.equal(atLargeBids('4A/3A/2A/1A', 5), 3);
  });
  it('never goes below zero', () => assert.equal(atLargeBids('5A', 9), 0));
  it('knows no classification it was not given', () => assert.equal(atLargeBids('7A', 3), null));
});

describe('at-large picks', () => {
  const base = { bids: 2, autoBidSchools: new Set([1]), classSchools: new Set([1, 2, 3, 4]) };
  it('accepts picks within the bid count', () => {
    assert.deepEqual(pickProblems({ ...base, picks: [2, 3] }), []);
  });
  it('accepts fewer picks than bids while the committee is still choosing', () => {
    assert.deepEqual(pickProblems({ ...base, picks: [2] }), []);
  });
  it('rejects more picks than bids', () => {
    assert.equal(pickProblems({ ...base, picks: [2, 3, 4] }).length, 1);
  });
  it('rejects a team that already has an automatic bid', () => {
    assert.match(pickProblems({ ...base, picks: [1] })[0], /automatic bid/);
  });
  it('rejects a team from another classification', () => {
    assert.match(pickProblems({ ...base, picks: [9] })[0], /classification/);
  });
  it('rejects a duplicate pick', () => {
    assert.match(pickProblems({ ...base, picks: [2, 2] })[0], /more than once/);
  });
});

describe('finalizing the field', () => {
  it('needs every league confirmed and every bid filled', () => {
    const problems = finalizeProblems({
      leagues: ['A', 'B'], confirmedLeagues: new Set(['A']), picks: 1, bids: 3,
    });
    assert.deepEqual(problems, ['Confirm the automatic qualifier for B.', 'Pick two more at-large teams.']);
  });
  it('passes when everything is in place', () => {
    assert.deepEqual(finalizeProblems({
      leagues: ['A'], confirmedLeagues: new Set(['A']), picks: 3, bids: 3,
    }), []);
  });
});

describe('request scope', () => {
  it('reads year, classification and gender', () => {
    assert.deepEqual(scope({ year: '2027', classification: '4A/3A/2A/1A', gender: 'Girls' }),
      { year: 2027, classification: '4A/3A/2A/1A', genderId: 2 });
  });
  it('rejects an unknown classification', () => {
    assert.ok(scope({ year: 2027, classification: '7A', gender: 'boys' }).error);
  });
});
