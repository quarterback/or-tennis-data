// The one place the product's identity is defined.
//
// The platform is not "oregontennis.org". It runs there, and the public rankings
// site keeps that name, but the scoring-input and evaluation system is its own
// product — so it can be pointed at another state, or stand on its own domain,
// without a rename.
//
// The wordmark and its face are in js/shell.js and css/site.css.

export const BRAND = {
  // The short form is for running text, tab titles and the app name. The
  // wordmark is always the full name.
  name: 'ORMatchbook',
  fullName: 'Oregon Matchbook',

  // Shown on printed artifacts, where a reader has no URL bar.
  host: 'oregontennis.org',

  // Suffix for <title>. Keep it short — it is the browser tab.
  titleSuffix: 'ORMatchbook',
};

/** `document.title` for a page, e.g. "Selection Board — Matchbook". */
export function pageTitle(page) {
  return page ? `${page} — ${BRAND.titleSuffix}` : BRAND.titleSuffix;
}

/** Set the browser tab title. js/shell.js draws the header. */
export function applyBrand(page) {
  document.title = pageTitle(page);
}

export function leagueLabel(classification, league) {
  const name = String(league || '').trim();
  const district = name.match(/^(?:(.+?)[ -])?(?:SD|Special District\s*)(\d+)(?: Special District \d+)?$/i);
  if (!district) return name.replace(/^\d+A-\d+\s+/, '');
  const cls = String(classification || district[1] || '').trim().replace('4A/3A/2A/1A', '4A-1A');
  return (cls ? cls + ' ' : '') + 'SD' + district[2];
}

/** Use stable keys for matching. The display name is never the team id. */
export function leagueKey(classification, league) {
  return `${String(classification || '').trim()}|${String(league || '').trim()}`;
}

export function sameLeague(home, away) {
  if (!home?.league || !away?.league) return null;
  return leagueKey(home.classification, home.league) === leagueKey(away.classification, away.league);
}
