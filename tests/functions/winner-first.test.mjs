// Scores are typed and shown winner first, as tennis writes them, and stored
// home team first. Dates use AP style.
//
//   node --test tests/functions/*.test.mjs

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

const {
  cardProblems, FLIGHTS, fmtDate, lineTouched, orientSets, OUTCOMES, parseScore, resultText,
} = await import('../../public/js/coach-common.js');

const set = (n, h, a, t = null) => ({ number: n, homeGames: h, awayGames: a, tiePoints: t });

describe('winner-first scores', () => {
  it('turns a winner-first score around when the away team won', () => {
    const { sets } = parseScore('6-3, 7-6(4)');
    assert.deepEqual(orientSets(sets, false), [set(1, 3, 6), set(2, 6, 7, 4)]);
    assert.deepEqual(orientSets(sets, true), sets);
  });

  it('shows a stored score from the winner side', () => {
    assert.equal(resultText([set(1, 3, 6), set(2, 2, 6)], false, null), '6-3, 6-2');
    assert.equal(resultText([set(1, 6, 4), set(2, 1, 3)], false, 'retired'), '4-6, 3-1 ret.');
    assert.equal(resultText([], true, 'default'), 'Default');
    assert.equal(resultText([], false, 'forfeit'), 'Forfeit');
  });

  it('lets a retired match end on a level set, and only a retired match', () => {
    assert.equal(parseScore('6-4, 2-2 ret.', { retired: true }).error, null);
    assert.match(parseScore('6-4, 2-2').error, /no winner/);
    assert.match(parseScore('2-2, 6-4', { retired: true }).error, /no winner/);
  });

  it('offers the four results coaches use', () => {
    assert.deepEqual(OUTCOMES.map((o) => o.label), ['Completed', 'Retired', 'Default', 'Forfeit']);
  });
});

describe('smaller lineups', () => {
  const blank = () => ({ homePlayers: [], awayPlayers: [], sets: [], scoreText: '', homeWon: null, outcome: 'played' });
  const played = () => ({ ...blank(), homePlayers: [{ id: 1 }], homeWon: true, scoreText: '6-0, 6-0' });

  it('treats an untouched flight as not played', () => {
    assert.equal(lineTouched(blank()), false);
    assert.equal(lineTouched(played()), true);
  });

  it('accepts a short lineup and points out a gap', () => {
    const lines = FLIGHTS.map(() => blank());
    lines[0] = played(); lines[1] = played();
    assert.deepEqual(cardProblems(lines), []);
    lines[1] = blank(); lines[2] = played();
    assert.match(cardProblems(lines)[0], /No\. 2 singles is blank, but No\. 3 singles/);
  });
});

describe('AP dates', () => {
  it('abbreviates the right months and spells out the day', () => {
    assert.equal(fmtDate('2027-09-07'), 'Sept. 7');
    assert.equal(fmtDate('2027-03-02'), 'March 2');
    assert.equal(fmtDate('2027-04-10', { day: true }), 'Saturday, April 10');
  });
});
