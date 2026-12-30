import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dualScore, tennisScore } from '../../public/js/tennis-score.js';

test('two players keep their set scores and a losing tiebreak stays on the correct row', () => {
  const html = tennisScore([{
    slot: 'S2', home_players: ['A & B'], away_players: ['<D>'],
    home_won: false, away_won: true, sets: [
      { home: 6, away: 4 }, { home: 6, away: 7, tie: 0 }, { home: 8, away: 10 },
    ],
  }], ['Riverdale', 'Baker']);
  assert.match(html, /A &amp; B/);
  assert.match(html, /&lt;D&gt;/);
  assert.match(html, /6<sup>.*0<\/sup>/);
  assert.match(html, /took-flight[^]*&lt;D&gt;[^]*winner[^]*set-won">10/);
  assert.doesNotMatch(html, />[WL]</);
  assert.equal(html.match(/<tbody>/g).length, 1);
});

test('a gap fill with no roster or set details still identifies the two sides', () => {
  const html = tennisScore([{
    slot: 'D4', home_players: [], away_players: [], home_won: true, sets: [],
  }], ['Baker', 'Powder Valley']);
  assert.match(html, /Baker[^]*winner[^]*Powder Valley/);
  assert.doesNotMatch(html, /undefined|>0</);
});

test('a school schedule keeps the selected team first even on losses and tied flight scores', () => {
  assert.match(dualScore({ scoreline: '2-6', result: 'L' }), /2–<strong>6/);
  assert.match(dualScore({ scoreline: '4-4', h2h: 'L', result: 'T' }), /4–<strong>4/);
  assert.doesNotMatch(dualScore({ scoreline: '4-4', h2h: 'T' }), /strong/);
});
