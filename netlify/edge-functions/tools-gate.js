// A password in front of the committee tools and the lineup validator.
//
// These pages work, but they aren't for the public yet. Anyone with the
// password, or with a link that carries it, gets in; everyone else sees a
// password form. Once in, a cookie keeps them in for 90 days.
//
//   Password:      the TOOLS_PASSWORD environment variable in Netlify.
//                  Until it is set, the gate is off and the pages are open.
//   Sharing link:  any gated page with ?key=PASSWORD, for example
//                  https://oregontennis.org/tools?key=PASSWORD
//                  The key is removed from the address once it is accepted.
//
// This keeps people from wandering in. It is not account security: anyone
// who has the password can pass it on, and the data the pages read stays
// public. Changing the password signs everyone out.

const COOKIE = 'ort_tools';
const MAX_AGE = 90 * 24 * 60 * 60;

// Only the wordmark: someone at a password page has nowhere to go yet.
export const MAST = `<header class="mast">
  <div class="mast-inner">
    <a class="wordmark" href="/matchbook">Oregon Matchbook</a>
  </div>
</header>`;

// The rankings-site look for the password page. Other gates pass their own.
const SITE = {
  title: 'ORMatchbook',
  stylesheet: '/css/site.css',
  header: MAST,
};

async function token(password, cookie = COOKIE) {
  const data = new TextEncoder().encode(`${cookie.replace('_', '-')}:${password}`);
  const hash = await crypto.subtle.digest('SHA-256', data);
  return [...new Uint8Array(hash)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

function cookieValue(request, name) {
  for (const part of (request.headers.get('cookie') || '').split(';')) {
    const [k, ...v] = part.trim().split('=');
    if (k === name) return v.join('=');
  }
  return null;
}

function setCookie(value, cookie = COOKIE) {
  return `${cookie}=${value}; Path=/; Max-Age=${MAX_AGE}; HttpOnly; Secure; SameSite=Lax`;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

export function loginPage(wrong, look = SITE) {
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Password required - ${look.title}</title>
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="${look.stylesheet}">
</head>
<body>
${look.header}
<main class="wrap page-article">
  <div class="page-head"><h1>Password required</h1></div>
  <form method="post" class="panel" style="max-width:26rem">
    <div class="panel-body">
      <label for="password" style="display:block;font-weight:600;margin-bottom:var(--s-2)">Password</label>
      <div class="cluster" style="gap:var(--s-2)">
        <input type="password" id="password" name="password" autocomplete="current-password" required autofocus style="flex:1 1 12rem">
        <button type="submit" class="btn primary">Open</button>
      </div>
      ${wrong ? '<p class="note" role="alert" style="color:#a3222f;margin:var(--s-3) 0 0">That password is not right.</p>' : ''}
    </div>
  </form>
</main>
</body>
</html>`;
}

function html(body, status) {
  return new Response(body, {
    status,
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' },
  });
}

function apiDenied() {
  return new Response(JSON.stringify({ error: 'password required' }), {
    status: 401,
    headers: { 'content-type': 'application/json', 'cache-control': 'no-store' },
  });
}

// The gate itself, free of Netlify globals so it can be tested. `cookie` and
// `look` let another gate (matchbook-gate.js) reuse it with its own cookie and
// its own masthead.
export async function gate(request, { password, next, cookie = COOKIE, look = SITE }) {
  if (!password) return next();

  const expected = await token(password, cookie);
  if (cookieValue(request, cookie) === expected) return next();

  const url = new URL(request.url);

  // An API call without the cookie gets a plain refusal, never the form.
  if (url.pathname.startsWith('/api/')) return apiDenied();

  // A sharing link: ?key=PASSWORD.
  if (url.searchParams.has('key')) {
    const ok = url.searchParams.get('key') === password;
    url.searchParams.delete('key');
    if (ok) {
      return new Response(null, {
        status: 303,
        headers: { location: url.pathname + url.search, 'set-cookie': setCookie(expected, cookie), 'cache-control': 'no-store' },
      });
    }
    return html(loginPage(true, look), 401);
  }

  // The password form posts back to the page it is on.
  if (request.method === 'POST') {
    let given = '';
    try {
      given = String((await request.formData()).get('password') || '');
    } catch {
      given = '';
    }
    if (given === password) {
      return new Response(null, {
        status: 303,
        headers: { location: url.pathname + url.search, 'set-cookie': setCookie(expected, cookie), 'cache-control': 'no-store' },
      });
    }
    return html(loginPage(true, look), 401);
  }

  return html(loginPage(false, look), 401);
}

export default async (request, context) =>
  gate(request, { password: Netlify.env.get('TOOLS_PASSWORD'), next: () => context.next() });

export const config = {
  path: [
    '/tools', '/tools.html',
    '/committee', '/committee.html',
    '/committee-chair', '/committee-chair.html',
    '/committee-packet', '/committee-packet.html',
    '/lineups', '/lineups.html',
    '/playoff-lineups', '/playoff-lineups.html',
  ],
};
