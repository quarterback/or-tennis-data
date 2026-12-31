// The header, section navigation and footer for every page on the site.
//
// A page holds an empty <header class="mast" data-current="Rankings"></header>
// and loads this module. One file, so the wordmark, the links and the mobile
// menu cannot drift between pages.
//
// Pages in a section with several screens (Rankings, Tools) also get a second
// row of links; name the screen with data-sub="Methodology".

export const LINKS = [
  { href: '/scoreboard.html', label: 'Scoreboard' },
  { href: '/teams.html', label: 'Teams' },
  { href: '/standings.html', label: 'Standings' },
  { href: '/', label: 'Rankings' },
];

export const SECTIONS = {
  Rankings: [
    { href: '/', label: 'Current rankings' },
    { href: '/weekly-rankings.html', label: 'Weekly rankings' },
    { href: '/methodology.html', label: 'Methodology' },
  ],
};

const FOOT = [
  { href: '/methodology.html', label: 'Methodology' },
  { href: '/tools', label: 'Tools' },
  { href: '/changelog.html', label: 'Changelog' },
];

const SIGNED_IN = 'mb_signed_in';

/** Remember a real sign-in so the public pages can offer the dashboard. */
export function markSignedIn(yes) {
  try {
    if (yes) localStorage.setItem(SIGNED_IN, '1'); else localStorage.removeItem(SIGNED_IN);
  } catch { /* storage is off: the button keeps its signed-out label */ }
}

export function signedIn() {
  try { return localStorage.getItem(SIGNED_IN) === '1'; } catch { return false; }
}

/** The coach action: the task when signed out, the destination when signed in. */
export function coachAction({ current = '', isSignedIn = false } = {}) {
  return isSignedIn || current === 'Coach'
    ? { href: '/coach.html', label: 'Coach dashboard' }
    : { href: '/coach.html', label: 'Report a match' };
}

const link = (l, current, cls) =>
  `<a class="${cls}" href="${l.href}"${l.label === current ? ' aria-current="page"' : ''}>${l.label}</a>`;

export function mastheadHtml({ current = '', isSignedIn = false } = {}) {
  const coach = coachAction({ current, isSignedIn });
  return `<div class="mast-inner">
    <a class="wordmark" href="/matchbook.html">Oregon Matchbook</a>
    <button type="button" class="mast-menu" aria-expanded="false" aria-controls="mast-nav">Menu</button>
    <nav class="mast-nav" id="mast-nav" aria-label="Main">
      ${LINKS.map((l) => link(l, current, 'mast-link')).join('')}
      <a class="mast-coach" href="${coach.href}"${current === 'Coach' ? ' aria-current="page"' : ''}>${coach.label}</a>
    </nav>
  </div>`;
}

export function subnavHtml(section, current) {
  const links = SECTIONS[section];
  if (!links) return '';
  return `<div class="wrap">${links.map((l) => link(l, current, 'subnav-link')).join('')}</div>`;
}

function mount(mast) {
  if (mast.firstElementChild) return;
  const { current = '', sub = '' } = mast.dataset;
  mast.innerHTML = mastheadHtml({ current, isSignedIn: signedIn() });

  const button = mast.querySelector('.mast-menu');
  const nav = mast.querySelector('.mast-nav');
  const open = (yes) => {
    nav.classList.toggle('open', yes);
    button.setAttribute('aria-expanded', String(yes));
    button.textContent = yes ? 'Close' : 'Menu';
  };
  button.onclick = () => open(button.getAttribute('aria-expanded') !== 'true');
  mast.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && button.getAttribute('aria-expanded') === 'true') { open(false); button.focus(); }
  });

  const main = document.querySelector('main');
  if (main) {
    if (!main.id) main.id = 'main';
    main.tabIndex = -1;
    const skip = document.createElement('a');
    skip.className = 'skip';
    skip.href = `#${main.id}`;
    skip.textContent = 'Skip to content';
    document.body.prepend(skip);
  }

  if (sub && SECTIONS[current]) {
    const row = document.createElement('nav');
    row.className = 'subnav';
    row.setAttribute('aria-label', current);
    row.innerHTML = subnavHtml(current, sub);
    mast.after(row);
  }

  if (!document.querySelector('.site-foot')) {
    const foot = document.createElement('footer');
    foot.className = 'site-foot';
    document.body.append(foot);
  }
  document.querySelector('.site-foot').innerHTML =
    `<div class="wrap">${FOOT.map((l) => link(l, '', '')).join('')}</div>`;
}

if (typeof document !== 'undefined') {
  const mast = document.querySelector('.mast');
  if (mast) mount(mast);
}
