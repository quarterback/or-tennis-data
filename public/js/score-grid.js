import {
  api,
  requireSession,
  lastTeam,
  isDemo,
  FLIGHTS,
  fmtDate,
  escapeHtml as esc,
} from './coach-common.js';
import { sameLeague } from './brand.js';

const $ = (id) => document.getElementById(id);
const preview = document.body.hasAttribute('data-preview');
const params = new URLSearchParams(location.search);
const sides = ['home', 'away'];
const name = (p) => [p.firstName ?? p.first_name, p.lastName ?? p.last_name].filter(Boolean).join(' ');
const code = (n) =>
  (n.includes(' ')
    ? n
        .split(/\s+/)
        .map((x) => x[0])
        .join('')
    : n.slice(0, 3)
  )
    .toUpperCase()
    .slice(0, 3);
const day = (date) => String(date).slice(0, 10);
const sameTime = (x, y) => new Date(x).getTime() === new Date(y).getTime();
const key = (i, s, c) => i + '-' + s + '-' + c;
const send = (path, body, method = 'POST') =>
  api(path, { method, body: JSON.stringify(body), keepalive: true });
const showError = (e) => {
  $('fault').hidden = false;
  $('fault').textContent = e.message || String(e);
};
const guard = (fn) => async (e) => {
  try {
    $('fault').hidden = true;
    await fn(e);
  } catch (err) {
    showError(err);
  }
};
const rosters = [[], []],
  titles = [],
  history = [],
  redo = [];
const cells = Object.create(null);
let team,
  session,
  schools,
  duals,
  dual,
  mode,
  endpoint,
  base,
  version = 0,
  localKey;
let dirty = false,
  saving,
  timer,
  selected,
  autoStep,
  focusedBefore,
  writing = false;
const sheet = $('sheet'),
  drawer = $('drawer'),
  choices = $('choices');
const get = (k) => cells[k] || '';
const gridInputs = () => [...sheet.querySelectorAll('input')];
const at = (k) => sheet.querySelector('[data-key="' + k + '"]');
const editable = () => ['edit', 'review', 'admin'].includes(mode);

function line(i) {
  const sets = [];
  const finish = get(i + '-finish');
  const forced = finish.split(':');
  const awarded = ['default', 'forfeit'].includes(forced[0]);
  let lead = 0,
    partial = false;
  for (let j = 0; j < 3 && !awarded; j++) {
    const h = get(key(i, 0, j)),
      a = get(key(i, 1, j)),
      tie = get(i + '-tb' + j);
    if (!h && !a) continue;
    if (!h || !a) {
      partial = true;
      continue;
    }
    lead += Math.sign(+h - +a);
    sets.push({ number: j + 1, homeGames: +h, awayGames: +a, tiePoints: tie === '' ? null : +tie });
  }
  const winner = finish ? 1 - Number(forced[1]) : partial || !lead ? null : lead > 0 ? 0 : 1;
  return { sets, finish: forced[0] || null, awarded, winner, partial };
}

function payload() {
  return FLIGHTS.flatMap((f, i) => {
    const { sets, finish, awarded, winner, partial } = line(i);
    const people = sides.map((_, s) => {
      if (awarded && winner !== s) return [];
      return ['p0', 'p1']
        .map((c) => get(key(i, s, c)).trim())
        .filter(Boolean)
        .map((n) => {
          const person = rosters[s].find((p) => name(p) === n);
          if (person)
            return {
              id: person.id,
              firstName: person.firstName ?? person.first_name,
              lastName: person.lastName ?? person.last_name,
            };
          const [firstName, ...rest] = n.split(/\s+/);
          return { firstName, lastName: rest.join(' ') };
        });
    });
    if (!partial && !sets.length && !finish && !people.flat().length) return [];
    if (winner === null || partial) throw new Error(f.label + ' · Score');
    return [
      {
        matchType: f.matchType,
        flight: f.flight,
        homeWon: winner === 0,
        sets,
        finish,
        homePlayers: people[0],
        awayPlayers: people[1],
      },
    ];
  });
}

function paint() {
  const total = [0, 0];
  FLIGHTS.forEach((_, i) => {
    const { winner } = line(i);
    if (winner !== null) total[winner]++;
    sides.forEach((_, s) => {
      const row = $('row' + i + s);
      row.classList.toggle('won', winner === s);
      row
        .querySelector('th[scope=row]')
        .setAttribute('aria-label', titles[s] + (winner === s ? ', winner' : ''));
      for (let j = 0; j < 3; j++) {
        const other = get(key(i, 1 - s, j)),
          n = get(key(i, s, j));
        at(key(i, s, j)).classList.toggle('high', Boolean(n && other && +n > +other));
      }
    });
  });
  $('total').textContent = total.join('–');
  $('total').setAttribute(
    'aria-label',
    titles[0] + ' ' + total[0] + ', ' + titles[1] + ' ' + total[1],
  );
}

function storeLocal() {
  try {
    localStorage.setItem(localKey, JSON.stringify({ version, base, cells }));
  } catch {
    showError('Local storage unavailable');
  }
}
function queue() {
  dirty = true;
  storeLocal();
  clearTimeout(timer);
  timer = setTimeout(() => flush().catch(showError), 120);
}
async function flush() {
  clearTimeout(timer);
  if (saving) await saving;
  if (!dirty) return;
  saving = (async () => {
    while (dirty) {
      dirty = false;
      try {
        const r = await send(endpoint, { version, base, cells }, 'PUT');
        version = r.version;
        if (dirty) storeLocal();
        else localStorage.removeItem(localKey);
      } catch (e) {
        dirty = true;
        throw e;
      }
    }
  })();
  try {
    await saving;
  } finally {
    saving = null;
  }
}
function mutate(k, value, record = true) {
  const old = get(k);
  if (old === value) return;
  if (record) {
    history.push({ k, old, value });
    redo.length = 0;
  }
  cells[k] = value;
  document.querySelectorAll('[data-key="' + k + '"]').forEach((el) => {
    if (el.value !== value) el.value = value;
  });
  paint();
  queue();
}
function undo(reverse = false) {
  const from = reverse ? redo : history,
    to = reverse ? history : redo;
  const change = from.pop();
  if (!change) return;
  to.push(change);
  mutate(change.k, reverse ? change.value : change.old, false);
  autoStep = null;
  const el = document.querySelector('[data-key="' + change.k + '"]');
  if (el && (!drawer.contains(el) || !drawer.hidden)) {
    el.focus();
    if (el.select && el.tagName !== 'SELECT') el.select();
  }
}
function hideList() {
  choices.hidden = true;
  if (selected?.hasAttribute('data-name')) {
    selected.setAttribute('aria-expanded', 'false');
    selected.removeAttribute('aria-activedescendant');
  }
}
function suggest(el) {
  hideList();
  const q = el.value.trim().toLocaleLowerCase();
  if (!q) return;
  const names = [...new Set(rosters[+el.dataset.side].map(name))];
  const matches = names
    .filter((n) => n.toLocaleLowerCase().includes(q))
    .sort((a, b) => a.toLocaleLowerCase().indexOf(q) - b.toLocaleLowerCase().indexOf(q))
    .slice(0, 6);
  if (!matches.length) return;
  const box = el.getBoundingClientRect();
  choices.innerHTML = matches
    .map(
      (n, i) =>
        '<div id="option' + i + '" role="option" aria-selected="' + !i + '">' + esc(n) + '</div>',
    )
    .join('');
  choices.hidden = false;
  const width = Math.min(innerWidth, Math.max(200, Math.min(box.width, 380)));
  choices.style.width = width + 'px';
  choices.style.left = Math.min(box.left, innerWidth - width) + 'px';
  choices.style.top =
    (innerHeight - box.bottom >= choices.offsetHeight
      ? box.bottom
      : Math.max(0, box.top - choices.offsetHeight)) + 'px';
  el.setAttribute('aria-expanded', 'true');
  el.setAttribute('aria-activedescendant', 'option0');
}
function commit(el, bind = false) {
  if (!el || !sheet.contains(el) || el.readOnly) return;
  if (el.hasAttribute('data-name') && writing) {
    if (bind && !choices.hidden) el.value = choices.querySelector('[aria-selected=true]').textContent;
    mutate(el.dataset.key, el.value.trim());
    el.value = get(el.dataset.key);
  }
  writing = false;
  hideList();
}
choices.onpointerdown = (e) => {
  const option = e.target.closest('[role=option]');
  if (!option) return;
  e.preventDefault();
  selected.value = option.textContent;
  commit(selected);
  selected.select();
};
function focus(el, from = null) {
  if (!el) return;
  el.focus();
  el.select();
  autoStep = from;
}
function advance(el) {
  const [i, s, j] = el.dataset.key.split('-').map(Number);
  let next = s === 0 ? at(key(i, 1, j)) : j < 2 ? at(key(i, 0, j + 1)) : at(key(i + 1, 0, 0));
  if (s === 1 && j === 1 && line(i).winner !== null) next = at(key(i + 1, 0, 0));
  focus(next || el, el);
}
function navigate(el, e) {
  const k = e.key;
  if (k === 'Escape') {
    if (writing) {
      el.value = focusedBefore;
      writing = false;
      hideList();
      el.select();
    } else if (autoStep) {
      const last = autoStep;
      autoStep = null;
      undo();
      focus(last);
    } else {
      el.value = get(el.dataset.key);
      el.select();
    }
    return;
  }
  if (!['Enter', 'Tab', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(k)) return;
  const all = gridInputs(),
    x = all.indexOf(el),
    row = el.closest('tr');
  let next;
  if (k === 'Tab' || k === 'ArrowLeft' || k === 'ArrowRight') {
    next = all[x + (e.shiftKey || k === 'ArrowLeft' ? -1 : 1)];
    if (!next && k === 'Tab') return;
  } else {
    const target = row.rowIndex + (k === 'ArrowUp' || e.shiftKey ? -1 : 1);
    const dest = $('grid').rows[target];
    const c = el.dataset.key.split('-')[2];
    next = dest?.querySelector('[data-key$="-' + c + '"]') || dest?.querySelector('input');
  }
  e.preventDefault();
  commit(el, k === 'Enter' || k === 'Tab');
  focus(next || el);
}
function mount() {
  const input = (i, s, c) => {
    const player = c[0] === 'p',
      k = key(i, s, c);
    const restricted =
      !editable() ||
      (mode === 'review' &&
        ((player && s === 0) ||
          !dual.lines.some(
            (l) => l.match_type === FLIGHTS[i].matchType && +l.flight === FLIGHTS[i].flight,
          )));
    const field = player ? 'player ' + (+c[1] + 1) : 'set ' + (+c + 1);
    return (
      '<td ' +
      (player && i < 4 ? 'colspan="2"' : '') +
      '><input data-key="' +
      k +
      '" data-side="' +
      s +
      '" ' +
      (player
        ? 'data-name aria-keyshortcuts="F2" role="combobox" aria-autocomplete="list" aria-controls="choices" aria-expanded="false" maxlength="110"'
        : 'data-set inputmode="numeric" maxlength="2"') +
      (restricted ? ' readonly' : '') +
      ' autocomplete="off" spellcheck="false" aria-label="' +
      esc(FLIGHTS[i].label + ' ' + titles[s] + ' ' + field) +
      '" value="' +
      esc(get(k)) +
      '"></td>'
    );
  };
  sheet.innerHTML =
    '<table id="grid" aria-label="Match score"><colgroup><col class="pos"><col class="school"><col span="2"><col class="set" span="3"></colgroup>' +
    '<thead><tr><th aria-label="Flight"></th><th aria-label="School"></th><th colspan="2" aria-label="Players"></th><th>1</th><th>2</th><th>3</th></tr></thead>' +
    FLIGHTS.map(
      (f, i) =>
        '<tbody>' +
        sides
          .map(
            (_, s) =>
              '<tr id="row' +
              i +
              s +
              '">' +
              (s ? '' : '<th scope="rowgroup" rowspan="2">' + f.label + '</th>') +
              '<th scope="row" title="' +
              esc(titles[s]) +
              '">' +
              esc(code(titles[s])) +
              '</th>' +
              input(i, s, 'p0') +
              (i >= 4 ? input(i, s, 'p1') : '') +
              [0, 1, 2].map((c) => input(i, s, String(c))).join('') +
              '</tr>',
          )
          .join('') +
        '</tbody>',
    ).join('') +
    '</table>';
  for (const el of gridInputs()) {
    el.onfocus = () => {
      hidePlayer();
      selected = el;
      focusedBefore = el.value;
      autoStep = null;
      writing = false;
      el.select();
    };
    el.onclick = () => {
      if (writing) return;
      el.select();
      if (el.hasAttribute('data-name')) playerCard(el);
    };
    el.onblur = () => commit(el);
    el.onkeydown = (e) => {
      if (!e.isComposing && !e.metaKey && !e.ctrlKey && !e.altKey) navigate(el, e);
    };
    el.oninput = (e) => {
      hidePlayer();
      if (el.readOnly || e.isComposing) return;
      autoStep = null;
      if (el.hasAttribute('data-name')) {
        writing = true;
        suggest(el);
        return;
      }
      if (!/^\d{0,2}$/.test(el.value) || +el.value > 30) {
        el.value = get(el.dataset.key);
        el.select();
        return;
      }
      mutate(el.dataset.key, el.value);
      if (el.value) advance(el);
    };
    el.oncompositionend = () => {
      if (el.hasAttribute('data-name')) {
        writing = true;
        suggest(el);
      }
    };
  }
  sheet.oncontextmenu = (e) => {
    const row = e.target.closest('tr');
    if (!row || !row.querySelector('input')) return;
    e.preventDefault();
    focus(e.target.closest('input') || row.querySelector('input'));
    inspect();
  };
  paint();
  const first = FLIGHTS.findIndex(
    (_, i) => !at(key(i, 0, 0)).readOnly && !get(key(i, 0, 0)) && !get(i + '-finish'),
  );
  focus(
    first >= 0
      ? at(key(first, 0, 0))
      : gridInputs().find((el) => !el.readOnly && !el.value) || at(key(0, 0, 'p0')),
  );
}

function hidePlayer() {
  if (!drawer.hasAttribute('data-player')) return;
  drawer.removeAttribute('data-player');
  drawer.hidden = true;
  drawer.replaceChildren();
}

function resultRow(r) {
  const home = r.side === 'home',
    won = home === r.homeWon;
  const score = (r.sets || [])
    .map((set) => {
      const { homeGames: h, awayGames: a, tiePoints: t } = set;
      return (
        esc(home ? h + '–' + a : a + '–' + h) +
        (t == null ? '' : '<sup>(' + esc(String(t)) + ')</sup>')
      );
    })
    .join(' ');
  const finish = r.finish === 'retired' ? ' RET' : r.finish === 'default' ? ' DEF' : '';
  return (
    '<tr><td>' +
    esc(fmtDate(r.date)) +
    '</td><td>' +
    (r.partner ? '<small>with ' + esc(r.partner) + '</small>' : '') +
    esc(r.opponent) +
    (r.players ? '<small>' + esc(r.players) + '</small>' : '') +
    '</td><td>' +
    (won ? '<strong>' : '') +
    '<span class="sr">' +
    (won ? 'Won' : 'Lost') +
    '</span>' +
    score +
    finish +
    (won ? '</strong>' : '') +
    '</td></tr>'
  );
}

async function playerCard(el, keyboard = false) {
  const player = rosters[+el.dataset.side].find((p) => name(p) === get(el.dataset.key));
  if (!player?.id) return;
  panel(name(player), '<div id="results" aria-live="polite" aria-busy="true"></div>', keyboard);
  drawer.dataset.player = el.getBoundingClientRect().top > innerHeight / 2 ? 'top' : 'bottom';
  const target = $('results');
  try {
    const { results } = await api('/api/roster/player/' + player.id + '/results');
    if (!target.isConnected) return;
    const years = [...new Set([Number(team.year), ...results.map((r) => Number(r.year))])].sort(
      (a, b) => b - a,
    );
    target.innerHTML =
      (years.length > 1
        ? '<select id="season" aria-label="Season">' +
          years.map((y) => '<option>' + y + '</option>').join('') +
          '</select>'
        : '<span>' + years[0] + '</span>') + '<div id="flights"></div>';
    const render = () => {
      const year = Number($('season')?.value || years[0]);
      $('flights').innerHTML =
        FLIGHTS.map(({ label }) => {
          const rows = results.filter((r) => Number(r.year) === year && r.slot === label);
          if (!rows.length) return '';
          return (
            '<table><caption>' +
            label +
            '</caption><thead class="sr"><tr><th>Date</th><th>Opponent</th><th>Score</th></tr></thead><tbody>' +
            rows.map(resultRow).join('') +
            '</tbody></table>'
          );
        }).join('') || '<p>No results</p>';
    };
    if ($('season')) $('season').onchange = render;
    render();
  } catch (err) {
    target.textContent = err.message;
  } finally {
    target.setAttribute('aria-busy', 'false');
  }
}

function closeDrawer() {
  hidePlayer();
  drawer.hidden = true;
  drawer.replaceChildren();
  if (selected) focus(selected);
}
function panel(title, html, moveFocus = true) {
  hidePlayer();
  commit(selected);
  drawer.innerHTML =
    '<h2>' + esc(title) + '<button id="close" aria-label="Close">×</button></h2>' + html;
  drawer.hidden = false;
  $('close').onclick = closeDrawer;
  drawer.setAttribute('aria-label', title);
  if (moveFocus) (drawer.querySelector('input,select,button:not(#close)') || $('close')).focus();
}
function inspect() {
  if (!selected) return;
  const i = +selected.dataset.key.split('-')[0];
  const options = ['retired', 'default', 'forfeit']
    .flatMap((type) =>
      titles.map(
        (n, s) =>
          '<option value="' +
          type +
          ':' +
          s +
          '">' +
          esc(n) +
          ' · ' +
          { retired: 'Ret.', default: 'Default', forfeit: 'Forfeit' }[type] +
          '</option>',
      ),
    )
    .join('');
  const field = (k, label) =>
    '<input type="text" inputmode="numeric" maxlength="2" data-key="' +
    k +
    '" aria-label="' +
    esc(label) +
    '">';
  panel(
    FLIGHTS[i].label,
    '<label>Finish<select data-key="' +
      i +
      '-finish"><option value="">—</option>' +
      options +
      '</select></label>' +
      [0, 1, 2]
        .map((j) => '<label>TB ' + (j + 1) + field(i + '-tb' + j, 'TB ' + (j + 1)) + '</label>')
        .join('') +
      '<label>3<span class="pair">' +
      titles.map((n, s) => field(key(i, s, 2), n + ' set 3')).join('') +
      '</span></label>' +
      '<label>Notes<textarea data-key="' +
      i +
      '-note" maxlength="2000" rows="6"></textarea></label>',
  );
  for (const el of drawer.querySelectorAll('[data-key]')) {
    const k = el.dataset.key;
    el.value = get(k);
    if (el.tagName !== 'TEXTAREA' && at(key(i, 0, 0)).readOnly) el.disabled = true;
    el.oninput = () => {
      if (el.tagName === 'INPUT' && (!/^\d{0,2}$/.test(el.value) || +el.value > 30)) {
        el.value = get(k);
        return;
      }
      mutate(k, el.value);
    };
  }
}
function href(id) {
  const url = new URL(location.href);
  url.searchParams.set('team', team.id);
  if (id) url.searchParams.set('dual', id);
  else url.searchParams.delete('dual');
  return url;
}
async function go(id) {
  await flush();
  location.assign(href(id));
}
function matches() {
  const links = duals
    .map((d) => {
      const opponent = d.is_home ? d.away_name : d.home_name;
      const scores = d.is_home ? [d.home_flights, d.away_flights] : [d.away_flights, d.home_flights];
      return (
        '<button class="pick" data-id="' +
        d.id +
        '" aria-current="' +
        (Number(d.id) === Number(dual?.id)) +
        '"><span>' +
        esc(fmtDate(d.played_on)) +
        '</span><span>' +
        esc(opponent) +
        '</span><span>' +
        (d.status === 'draft' ? 'Draft' : scores.join('–')) +
        '</span></button>'
      );
    })
    .join('');
  panel(
    'Matches',
    '<button id="add">Add match</button> ' +
      (preview
        ? ''
        : '<a href="coach.html?team=' +
          team.id +
          '">Team</a> <a href="coach-roster.html?team=' +
          team.id +
          '">Roster</a>') +
      links,
  );
  $('add').onclick = () => fixture(true);
  drawer.querySelectorAll('[data-id]').forEach((b) => (b.onclick = guard(() => go(b.dataset.id))));
}
function fixture(create = false) {
  const opponents = schools.filter((t) => Number(t.school_id) !== Number(team.school_id));
  const options = opponents
    .map((t) => '<option value="' + t.school_id + '">' + esc(t.school_name) + '</option>')
    .join('');
  const today = new Date().toLocaleDateString('sv-SE');
  const date = create ? (today.startsWith(team.year) ? today : '') : day(dual.played_on);
  const canMove = !create && dual.status === 'draft' && !dual.lines.length;
  const disabled = create || canMove ? '' : ' disabled';
  panel(
    create ? 'Add match' : 'Match',
    '<form id="fixtureForm">' +
      (create
        ? '<label>Opponent<select id="opp" required><option value=""></option>' +
          options +
          '</select></label>' +
          '<label>Site<select id="site"><option>Home</option><option>Away</option><option>Neutral</option></select></label>'
        : '') +
      '<label>Date<input type="date" id="date" required min="' +
      team.year +
      '-01-01" max="' +
      team.year +
      '-12-31" value="' +
      date +
      '"' +
      disabled +
      '></label>' +
      '<label>Type<select id="conference"' +
      (create || canMove || mode === 'edit' || mode === 'admin' ? '' : ' disabled') +
      '><option value="yes">Conference</option><option value="no">Nonconference</option></select></label>' +
      (create
        ? '<label>Postseason<input type="checkbox" id="postseason"></label><button type="submit">Add match</button>'
        : '') +
      '</form>' +
      (!create && dual.status === 'draft' && (canMove || mode === 'edit')
        ? '<button id="discard">Delete match</button>'
        : ''),
  );
  $('fixtureForm').onsubmit = guard(async (e) => {
    e.preventDefault();
    if (!create) {
      closeDrawer();
      return;
    }
    await flush();
    const ids = [Number(team.school_id), Number($('opp').value)];
    if ($('site').value === 'Away') ids.reverse();
    const result = await send('/api/duals', {
      teamId: team.id,
      year: team.year,
      genderId: team.gender_id,
      isJv: !!team.is_jv,
      homeSchoolId: ids[0],
      awaySchoolId: ids[1],
      venue: $('site').value === 'Neutral' ? 'neutral' : 'home',
      isPostseason: $('postseason').checked,
      conference: $('conference').value === 'yes',
      playedOn: $('date').value,
      draft: true,
      lines: [],
    });
    await go(result.dual.id);
  });
  if (create) {
    $('opp').onchange = () => {
      $('conference').value = sameLeague(
        team,
        opponents.find((t) => Number(t.school_id) === Number($('opp').value)),
      )
        ? 'yes'
        : 'no';
    };
    return;
  }
  $('conference').value = get('conference');
  const move = guard(async () => {
    if (!$('date').validity.valid) return;
    mutate('conference', $('conference').value);
    if (!canMove) return;
    await flush();
    const r = await send('/api/duals/' + dual.id + '/schedule', {
      teamId: team.id,
      updatedAt: base,
      playedOn: $('date').value,
      conference: get('conference') === 'yes',
    });
    dual = r.dual;
    base = dual.updated_at;
    $('fixture').textContent = fmtDate(day(dual.played_on));
    queue();
    const old = duals.find((d) => +d.id === +dual.id);
    if (old) old.played_on = dual.played_on;
  });
  $('date').onchange = move;
  $('conference').onchange = move;
  if ($('discard'))
    $('discard').onclick = guard(async () => {
      await flush();
      await send('/api/duals/' + dual.id + '/discard', { teamId: team.id, updatedAt: base });
      location.assign(href(duals.find((d) => +d.id !== +dual.id)?.id));
    });
}
async function post() {
  commit(selected);
  await flush();
  const path = '/api/duals/' + dual.id;
  if (mode === 'approve') await send(path + '/approve', { updatedAt: base, confirm: true });
  else {
    const body = {
      confirm: true,
      lines: payload(),
      teamId: team.id,
      updatedAt: base,
      conference: get('conference') === 'yes',
      draft: false,
    };
    if (mode === 'review') await send(path + '/review', body);
    else await send(path, body, 'PUT');
  }
  location.reload();
}
function loadCells() {
  cells.conference = dual.conference === false ? 'no' : 'yes';
  for (const l of dual.lines) {
    const i = FLIGHTS.findIndex((f) => f.matchType === l.match_type && f.flight === Number(l.flight));
    if (i < 0) continue;
    for (const [s, side] of sides.entries()) {
      (l[side + 'Players'] || []).forEach((p, j) => {
        cells[key(i, s, 'p' + j)] = name(p);
        if (!rosters[s].some((item) => String(item.id) === String(p.id))) rosters[s].push(p);
      });
    }
    for (const set of l.sets || []) {
      const j = Number(set.number) - 1;
      cells[key(i, 0, j)] = String(set.homeGames);
      cells[key(i, 1, j)] = String(set.awayGames);
      if (set.tiePoints != null) cells[i + '-tb' + j] = String(set.tiePoints);
    }
    if (l.finish) cells[i + '-finish'] = l.finish + ':' + (l.home_won ? 1 : 0);
  }
}
async function boot() {
  session = await requireSession();
  if (!session) return;
  team = session.teams.find((t) => +t.id === lastTeam.get()) || session.teams[0];
  if (!team) throw new Error('No team');
  lastTeam.set(team.id);
  const path = '/api/duals?team=' + team.id;
  const [directory, schedule] = await Promise.all([api(path + '&opponents=1'), api(path)]);
  schools = directory.teams.sort((a, b) => a.school_name.localeCompare(b.school_name));
  duals = schedule.duals;
  $('bar').hidden = false;
  $('matches').onclick = matches;
  $('inspect').onclick = inspect;
  const id =
    Number(params.get('dual')) ||
    (preview ? (duals.find((d) => d.is_home && d.status === 'draft') || duals[0])?.id : null);
  $('fixture').onclick = () => fixture(!id);
  if (!id) {
    $('matchup').textContent = team.school_name;
    $('fixture').textContent = 'Add match';
    $('inspect').hidden = true;
    fixture(true);
    return;
  }
  dual = (await api('/api/duals/' + id)).dual;
  base = dual.updated_at;
  const home = +dual.home_school_id === +team.school_id;
  const ids = [dual.home_school_id, dual.away_school_id];
  if (!ids.some((x) => +x === +team.school_id)) throw new Error('Match unavailable');
  const teams = ids.map((id) =>
    +id === +team.school_id ? team : schools.find((t) => +t.school_id === +id),
  );
  titles.push(...teams.map((t) => t.school_name));
  mode =
    (dual.status === 'draft' && home) || (dual.status === 'reported' && home)
      ? 'edit'
      : dual.status === 'reported'
        ? 'review'
        : dual.status === 'returned' && home
          ? 'approve'
          : session.coach.isAdmin && dual.status === 'confirmed'
            ? 'admin'
            : 'view';
  endpoint = '/api/duals/' + id + '/workspace?team=' + team.id;
  localKey = ['matchbook-grid', isDemo(), session.coach.id, team.id, id].join(':');
  const work = await Promise.all([
    api(endpoint),
    ...teams.map(async (t, s) => {
      if (t.id) rosters[s] = (await api('/api/roster/' + t.id)).players.filter((p) => p.active);
    }),
  ]).then((x) => x[0]);
  loadCells();
  version = work.version;
  for (const [k, v] of Object.entries(work.cells || {})) {
    if ((editable() && sameTime(base, work.base)) || k.endsWith('-note')) cells[k] = v;
  }
  const pending = JSON.parse(localStorage.getItem(localKey) || 'null');
  if (pending && sameTime(pending.base, base) && pending.version === version) {
    Object.assign(cells, pending.cells);
    queue();
  }
  $('fixture').textContent = fmtDate(day(dual.played_on));
  $('fixture').setAttribute('aria-label', 'Match · ' + $('fixture').textContent);
  document.title = titles.join(' vs. ') + ' · Matchbook' + (isDemo() ? ' · Demo' : '');
  const teamName = (t) =>
    '<span>' + esc(t) + '</span><abbr title="' + esc(t) + '">' + esc(code(t)) + '</abbr>';
  $('matchup').innerHTML =
    teamName(titles[0]) + '<output id="total" aria-live="off"></output>' + teamName(titles[1]);
  if (mode !== 'view') {
    $('post').hidden = false;
    $('post').textContent = {
      edit: 'Confirm',
      review: 'Confirm',
      approve: 'Confirm',
      admin: 'Reopen',
    }[mode];
    $('post').onclick = guard(post);
  }
  mount();
}
document.addEventListener('pointerdown', (e) => {
  if (!drawer.contains(e.target) && !sheet.contains(e.target)) hidePlayer();
});
document.addEventListener('keydown', (e) => {
  if (!dual) return;
  if (e.key === 'F2' && e.target.hasAttribute('data-name') && !writing) {
    e.preventDefault();
    playerCard(e.target, true);
  } else if (e.key === 'F4' || (e.altKey && e.key === 'Enter')) {
    e.preventDefault();
    if (drawer.hidden || drawer.hasAttribute('data-player')) inspect();
    else closeDrawer();
  } else if (e.key === 'Escape' && !drawer.hidden) {
    e.preventDefault();
    closeDrawer();
  } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z' && !writing) {
    e.preventDefault();
    undo(e.shiftKey);
  }
});
window.addEventListener('online', () => flush().catch(showError));
window.addEventListener('pagehide', () => {
  commit(selected);
  flush().catch(showError);
});
window.addEventListener('scroll', hideList, true);
window.addEventListener('resize', hideList);
guard(boot)();
