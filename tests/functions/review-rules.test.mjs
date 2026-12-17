// The away coach's review of a reported dual: what they may change, and when
// a change sends the dual back to the home coach.
//
//   node --test tests/functions/*.test.mjs

import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

const { reviewChange, statusFor } = await import('../../public/js/review-rules.js');
const { DUAL_STATUS_MIGRATION, schemaStatements } = await import('../../netlify/functions/lib/schema.mjs');

// The card as the API stores it.
const stored = [
  { match_type: 'Singles', flight: 1, home_won: true, finish: null,
    homePlayers: [{ id: 1 }], awayPlayers: [],
    sets: [{ number: 1, homeGames: 6, awayGames: 3, tiePoints: null },
      { number: 2, homeGames: 6, awayGames: 4, tiePoints: null }] },
  { match_type: 'Doubles', flight: 1, home_won: false, finish: null,
    homePlayers: [{ id: 2 }, { id: 3 }], awayPlayers: [{ id: 50 }, { id: 51 }],
    sets: [{ number: 1, homeGames: 4, awayGames: 6 }, { number: 2, homeGames: 3, awayGames: 6 }] },
];

// The same card as the page sends it back.
const wire = () => stored.map((l) => ({
  matchType: l.match_type, flight: l.flight, homeWon: l.home_won, finish: l.finish,
  homePlayers: l.homePlayers.map((p) => ({ ...p })),
  awayPlayers: l.awayPlayers.map((p) => ({ ...p })),
  sets: l.sets.map((s) => ({ ...s })),
}));

describe('away coach review', () => {
  it('approves when nothing changed', () => {
    assert.deepEqual(reviewChange(stored, wire()), { scoresChanged: false });
  });

  it('approves when the away coach only names their own players', () => {
    const card = wire();
    card[0].awayPlayers = [{ firstName: 'Ada', lastName: 'Whitfield' }];
    card[1].awayPlayers = [{ id: 60 }, { id: 61 }];
    assert.deepEqual(reviewChange(stored, card), { scoresChanged: false });
  });

  it('sends the dual back when a score changes', () => {
    const card = wire();
    card[0].sets[1].awayGames = 7;
    card[0].sets[1].homeGames = 5;
    assert.deepEqual(reviewChange(stored, card), { scoresChanged: true });
  });

  it('sends the dual back when the winner or finish changes', () => {
    const card = wire();
    card[1].finish = 'retired';
    assert.equal(reviewChange(stored, card).scoresChanged, true);
  });

  it("refuses a change to the home team's players", () => {
    const card = wire();
    card[0].homePlayers = [{ id: 9 }];
    assert.match(reviewChange(stored, card).error, /not the home team/);
  });

  it('refuses adding or dropping a flight', () => {
    assert.match(reviewChange(stored, wire().slice(0, 1)).error, /which flights/);
    const card = wire();
    card.push({ matchType: 'Singles', flight: 2, homeWon: true, homePlayers: [{ id: 4 }], awayPlayers: [], sets: [] });
    assert.match(reviewChange(stored, card).error, /which flights/);
  });
});

describe('dual status in words', () => {
  it('asks the right coach to act', () => {
    assert.equal(statusFor('reported', 'away').yourTurn, true);
    assert.equal(statusFor('reported', 'home').yourTurn, false);
    assert.equal(statusFor('returned', 'home').yourTurn, true);
    assert.equal(statusFor('returned', 'away').yourTurn, false);
    assert.equal(statusFor('confirmed', 'home').label, 'Final');
  });
});

describe('returned status migration', () => {
  it('allows the same statuses as a fresh schema', () => {
    const fresh = schemaStatements().find((s) => s.startsWith('CREATE TABLE IF NOT EXISTS dual '));
    const list = (txt) => txt.match(/CHECK \(status IN \(([^)]*)\)/)[1].replace(/\s+/g, ' ').trim();
    const added = DUAL_STATUS_MIGRATION.find((s) => s.includes('ADD CONSTRAINT'));
    assert.equal(list(added), list(fresh));
    assert.match(added, /'returned'/);
  });

  it('adds the columns a fresh schema has', () => {
    for (const col of ['returned_by', 'returned_at']) {
      assert.ok(DUAL_STATUS_MIGRATION.some((s) => s.includes(`ADD COLUMN IF NOT EXISTS ${col}`)), col);
    }
  });
});
