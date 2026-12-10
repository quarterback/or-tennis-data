// Rules for the state team tournament field, kept free of the database so they
// can be tested directly (tests/functions/committee-rules.test.mjs).
//
// Shared by the server (netlify/functions/committee.mjs, through
// lib/committee-rules.mjs) and the browser demo (committee-demo.js), so the
// demo refuses exactly what the real chair tools refuse.

// Field size per classification. Keep in sync with FIELD_SIZE in
// build_committee_data.py.
export const FIELD_SIZE = { '6A': 12, '5A': 8, '4A/3A/2A/1A': 8 };

export const HOW_DECIDED = ['league record', 'league tournament', 'tiebreaker', 'other'];

export const GENDER_ID = { boys: 1, girls: 2 };

// AP style: spell out one through nine.
const WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];
const num = (n) => (n >= 0 && n < 10 ? WORDS[n] : String(n));

/** At-large bids: the field less one automatic bid per league. */
export function atLargeBids(classification, leagueCount) {
  const field = FIELD_SIZE[classification];
  if (!field) return null;
  return Math.max(0, field - leagueCount);
}

/**
 * Problems with a proposed set of at-large picks, as plain sentences.
 * An empty list means the picks can be saved.
 */
export function pickProblems({ picks, bids, autoBidSchools, classSchools }) {
  const out = [];
  const unique = new Set(picks);
  if (unique.size !== picks.length) out.push('A team is picked more than once.');
  if (unique.size > bids) {
    out.push(`There are ${num(bids)} at-large bids, and ${num(unique.size)} teams are picked.`);
  }
  for (const id of unique) {
    if (autoBidSchools.has(id)) out.push('A team with an automatic bid can’t also take an at-large bid.');
    if (!classSchools.has(id)) out.push('A picked team isn’t in this classification.');
  }
  return [...new Set(out)];
}

/** Why the field can't be finalized yet, as plain sentences. */
export function finalizeProblems({ leagues, confirmedLeagues, picks, bids }) {
  const out = [];
  const missing = leagues.filter((l) => !confirmedLeagues.has(l));
  if (missing.length) {
    const list = missing.length < 2 ? missing[0] : `${missing.slice(0, -1).join(', ')} and ${missing[missing.length - 1]}`;
    out.push(`Confirm the automatic qualifier for ${list}.`);
  }
  if (picks < bids) out.push(`Pick ${num(bids - picks)} more at-large team${bids - picks === 1 ? '' : 's'}.`);
  if (picks > bids) out.push(`Remove ${num(picks - bids)} at-large pick${picks - bids === 1 ? '' : 's'}.`);
  return out;
}

/** Parse and check the year, classification and gender every request names. */
export function scope(input) {
  const year = Number(input.year);
  const classification = String(input.classification || '');
  const gender = String(input.gender || '').toLowerCase();
  if (!Number.isInteger(year) || year < 2020 || year > 2100) return { error: 'Year is missing or not valid.' };
  if (!FIELD_SIZE[classification]) return { error: 'Classification is missing or not valid.' };
  if (!GENDER_ID[gender]) return { error: 'Gender must be boys or girls.' };
  return { year, classification, genderId: GENDER_ID[gender] };
}
