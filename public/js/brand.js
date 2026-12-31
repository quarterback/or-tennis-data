// The one place the product's identity is defined.
//
// The platform is not "oregontennis.org". It runs there, and the public rankings
// site keeps that name, but the scoring-input and evaluation system is its own
// product — so it can be pointed at another state, or stand on its own domain,
// without a rename.
//
// The wordmark face is set in the @font-face block in css/brand.css and picked
// up by --brand-font; this file and that block are the only two places the
// identity lives.

export const BRAND = {
  // The wordmark is the full name, Oregon Matchbook, set in --brand-font and
  // uppercase. ORMatchbook is the short form for running text, tab titles and
  // the app name, where its capitals show.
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

/**
 * The masthead used across the branded pages.
 *
 * `links` is an array of {href, label}. The wordmark leads; the rankings site is
 * always reachable, because this product sits inside it for now.
 */
export function masthead({ links = [], current = '' } = {}) {
  const nav = links.map((l) =>
    `<a class="mast-link${l.label === current ? ' current' : ''}" href="${l.href}">${l.label}</a>`
  ).join('');
  return `
    <div class="mast-inner">
      <a class="wordmark" href="matchbook.html">${BRAND.fullName}</a>
      <nav class="mast-nav">${nav}</nav>
    </div>`;
}

/** Apply the brand to a page: title, masthead, and the document language. */
export function applyBrand(page, { links, current } = {}) {
  document.title = pageTitle(page);
  const mast = document.querySelector('.mast');
  if (mast) mast.innerHTML = masthead({ links, current });
}


/** Use OSAA names for leagues and qualify only numbered special districts. */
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
