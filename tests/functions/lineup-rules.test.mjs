// The OSAA team-tennis lineup rules, pinned against the committee's four
// example lineups.
//
//   node --test tests/functions/*.test.mjs
//
// If the committee changes a rule, change public/js/lineup-rules.js and these
// tests together. All four committee examples must stay valid.

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

const R = await import('../../public/js/lineup-rules.js');

// Ladder ids are the ladder number as a string, so "5" is ladder #5.
const ladder = (n) => Array.from({ length: n }, (_, i) => String(i + 1));
const L12 = ladder(12);
const L15 = ladder(15);
const names = Object.fromEntries(L15.map((id) => [id, `Player ${id}`]));
const run = (l, lad = L15, absent = []) => R.validateLineup(lad, l, absent, { names });
const failed = (res) => res.checks.filter((c) => !c.ok).map((c) => c.id);
const fixOf = (res, id) => res.checks.find((c) => c.id === id).fix;
const ex = (id) => R.exampleLineups(L12).find((e) => e.id === id).lineup;
const sum = (l, f) => l[f].reduce((a, b) => a + Number(b), 0);

// The committee's example 1 written out, as a base for breaking one rule at a time.
const base = {
  S1: '1', S2: '2', S3: '3', S4: '4',
  D1: ['5', '6'], D2: ['7', '8'], D3: ['9', '10'], D4: ['11', '12'],
};

describe("the committee's four examples", () => {
  it('are all valid', () => {
    const all = R.exampleLineups(L12);
    assert.equal(all.length, 4);
    for (const e of all) assert.equal(run(e.lineup, L12).valid, true, `${e.id}: ${failed(run(e.lineup, L12))}`);
  });
  it('match the committee sheet, combined numbers included', () => {
    const totals = (id) => R.DOUBLES.map((f) => sum(ex(id), f));
    assert.deepEqual(totals('top-four-singles'), [11, 15, 19, 23]);
    assert.deepEqual(totals('top-two-doubles'), [3, 15, 19, 23]);
    assert.deepEqual(totals('spread'), [7, 10, 18, 23]);
    assert.deepEqual(totals('equal-doubles'), [7, 9, 21, 21]);
    assert.deepEqual(R.SINGLES.map((f) => ex('spread')[f]), ['1', '3', '7', '9']);
    assert.deepEqual(R.SINGLES.map((f) => ex('equal-doubles')[f]), ['1', '4', '7', '8']);
  });
  it('are offered only with twelve available', () => {
    assert.equal(R.exampleLineups(ladder(11)).length, 0);
    assert.equal(R.exampleLineups(L15, ['1', '2', '3', '4']).length, 0);
  });
  it('the ladder-built lineup is valid at every size from 6 to 15', () => {
    for (let n = 6; n <= 15; n++) {
      const res = run(R.defaultLineup(ladder(n)), ladder(n));
      assert.equal(res.valid, true, `${n} players: ${failed(res)}`);
    }
  });
});

describe('rule 1: ladder #1 plays No. 1 singles or No. 1 doubles', () => {
  it('#1 at No. 3 singles breaks it', () => {
    assert.ok(failed(run({ ...base, S1: '2', S2: '3', S3: '1' })).includes('top'));
  });
  it('#1 and #2 reversed in singles is one fix, a swap', () => {
    const res = run({ ...base, S1: '2', S2: '1' });
    assert.deepEqual(failed(res).sort(), ['s1s2', 'top']);
    assert.equal(fixOf(res, 'top'), fixOf(res, 's1s2'));
    assert.equal(fixOf(res, 's1s2'), 'Swap No. 1 singles and No. 2 singles: #1 Player 1 to No. 1 singles, #2 Player 2 to No. 2 singles.');
  });
});

describe('rule 2: No. 1 doubles comes from the top six', () => {
  it('#7 on No. 1 doubles breaks it and names who can replace them', () => {
    const res = run({ ...base, S4: '5', D1: ['4', '7'], D2: ['6', '8'] });
    assert.ok(failed(res).includes('d1pool'));
    assert.match(fixOf(res, 'd1pool'), /^Replace #7 Player 7 on No\. 1 doubles with a player ranked #1-#6: /);
  });
});

describe('rule 3: singles in pairs', () => {
  it('the top four may all play singles', () => {
    assert.equal(run(base).valid, true);
  });
  it('No. 3 below No. 4 breaks it, with a swap', () => {
    const res = run({ ...base, S3: '4', S4: '3' });
    assert.deepEqual(failed(res), ['s3s4']);
    assert.equal(fixOf(res, 's3s4'), 'Swap No. 3 singles and No. 4 singles: #3 Player 3 to No. 3 singles, #4 Player 4 to No. 4 singles.');
  });
  it('No. 2 singles may outrank No. 3 singles by any margin, and #7-#9 may play singles', () => {
    assert.equal(run(ex('spread'), L12).valid, true);
  });
});

describe('rule 4: doubles in order, equal allowed', () => {
  it('a stronger pair below a weaker one breaks it, with a swap', () => {
    const res = run({ ...base, D2: ['9', '10'], D3: ['7', '8'] });
    assert.deepEqual(failed(res), ['d2d3']);
    assert.match(fixOf(res, 'd2d3'), /^Swap the two pairs: #7 Player 7 \/ #8 Player 8 to No\. 2 doubles/);
  });
  it('equal combined numbers are valid', () => {
    assert.equal(run(ex('equal-doubles'), L12).valid, true);
    assert.equal(run({ ...base, D3: ['9', '12'], D4: ['10', '11'] }).valid, true);
  });
});

describe('ladder, absences and short lineups', () => {
  it('a player not on the ladder, or used twice, is ineligible', () => {
    assert.ok(failed(run({ ...base, D4: ['11', 'x'] })).includes('eligible'));
    assert.ok(failed(run({ ...base, D4: ['11', '9'] })).includes('eligible'));
  });
  it('an absence moves nobody up: ladder numbers stay as they are', () => {
    const l = R.defaultLineup(L15, ['1']);
    assert.deepEqual(l.D1, ['2', '3']);
    assert.equal(run(l, L15, ['1']).valid, true);
    assert.equal(R.combined(L15, ['10', '12'], ['3']), 22);
    assert.equal(R.effectiveRanks(L15, ['3']).get('4'), 4);
  });
  it('with someone absent the other rules still apply', () => {
    // #2 is out. #7 can't play No. 1 doubles: still outside the top six.
    const l = { S1: '1', S2: '3', S3: '4', S4: '5', D1: ['6', '7'], D2: ['8', '9'], D3: ['10', '11'], D4: ['12', '13'] };
    assert.ok(failed(run(l, L15, ['2'])).includes('d1pool'));
    assert.equal(run(R.defaultLineup(L15, ['2']), L15, ['2']).valid, true);
  });
  it('an absent player in the lineup is ineligible', () => {
    assert.ok(failed(run({ ...base, S2: '2' }, ladder(12).concat('13'), ['2'])).includes('eligible'));
  });
  it('maps players available to defaulted flights', () => {
    assert.deepEqual(R.defaultedFlights(12), []);
    assert.deepEqual(R.defaultedFlights(11), ['S4']);
    assert.deepEqual(R.defaultedFlights(10), ['D4']);
    assert.deepEqual(R.defaultedFlights(9), ['S4', 'D4']);
    assert.deepEqual(R.defaultedFlights(8), ['S3', 'S4', 'D4']);
    assert.deepEqual(R.defaultedFlights(7), ['S4', 'D3', 'D4']);
    assert.deepEqual(R.defaultedFlights(6), ['D2', 'D3', 'D4']);
    assert.equal(R.defaultedFlights(5), null);
  });
  it('11 players: filling No. 4 singles instead of defaulting it breaks the short-lineup rule', () => {
    const l = { S1: '1', S2: '2', S3: '3', S4: '4', D1: ['5', '6'], D2: ['7', '8'], D3: ['9', '10'], D4: ['11', null] };
    assert.ok(failed(run(l, ladder(11))).includes('defaults'));
  });
  it('6 and 7 players still field five flights', () => {
    for (const n of [6, 7]) {
      const l = R.defaultLineup(ladder(n));
      assert.equal(R.FLIGHTS.filter((f) => l[f]).length, 5);
    }
  });
  it('5 or fewer available cannot field a lineup', () => {
    assert.equal(run(R.defaultLineup(ladder(5)), ladder(5)).valid, false);
  });
});

describe('every broken rule says how to fix it', () => {
  it('no failing check is without a fix, and passing checks carry none', () => {
    const broken = [
      { ...base, S3: '4', S4: '3' }, { ...base, S1: '2', S2: '3', S3: '1' },
      { ...base, D1: ['5', '9'], D3: ['6', '10'] }, { ...base, D2: ['9', '11'], D3: ['7', '8'] },
      { ...base, D4: ['11', '9'] }, { ...base, D4: null },
    ];
    for (const l of broken) {
      for (const c of run(l, L15, ['14']).checks) {
        if (c.ok) assert.equal(c.fix, '', `${c.id} passed but has a fix`);
        else assert.ok(c.fix.length > 10, `${c.id} failed with no fix`);
      }
    }
  });
  it('an empty flight lists who is free to fill it', () => {
    const res = run({ ...base, D4: null });
    assert.match(fixOf(res, 'complete'), /^Fill No\. 4 doubles\. Available and not yet in the lineup: #11 Player 11, #12 Player 12/);
  });
});
