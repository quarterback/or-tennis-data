/* The match page: one dual, as a box score.
 *
 * The two schools and the total sit above one card per flight, Singles then
 * Doubles. Tapping a card opens its dialog: the players, the sets, how it
 * ended, a note. Every change saves to the dual's worksheet at once
 * (PUT /api/duals/<id>/workspace), so a coach can close the page and come
 * back; the one primary button names what is still missing and, once nothing
 * is, posts the result to the other coach.
 *
 * The worksheet is a flat map of cells, the same shape the scoring grid used,
 * so drafts saved by either page open in the other:
 *   <i>-<s>-p0 / p1   player names (flight i, side s: 0 home, 1 away)
 *   <i>-<s>-<j>       games in set j
 *   <i>-tb<j>         the loser's tiebreak points in set j
 *   <i>-finish        "retired:<s>" / "default:<s>" / "forfeit:<s>", s = the side that lost
 *   <i>-note          free text
 *   conference        "yes" / "no"
 */
import {
  api,
  requireSession,
  renderChrome,
  lastTeam,
  isDemo,
  FLIGHTS,
  fmtDate,
  escapeHtml as esc,
} from './coach-common.js';
import { sameLeague } from './brand.js';
import { changedFlights, workflow } from './coach-queue.js';
import { statusFor } from './review-rules.js';

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const sides = ['home', 'away'];
const name = (p) => [p.firstName ?? p.first_name, p.lastName ?? p.last_name].filter(Boolean).join(' ');
const code = (n) =>
  (n.includes(' ') ? n.split(/\s+/).map((x) => x[0]).join('') : n.slice(0, 3)).toUpperCase().slice(0, 3);
const day = (date) => String(date).slice(0, 10);
const sameTime = (x, y) => new Date(x).getTime() === new Date(y).getTime();
const key = (i, s, c) => i + '-' + s + '-' + c;
const send = (path, body, method = 'POST') =>
  api(path, { method, body: JSON.stringify(body), keepalive: true });
const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

const rosters = [[], []];
const titles = [];
const cells = Object.create(null);
let changed = new Map();
let team, session, schools, duals, dual, mode, endpoint, base, localKey;
let version = 0, dirty = false, saving, timer, own = 0;

const get = (k) => cells[k] || '';
const editable = () => ['edit', 'review', 'admin'].includes(mode);
const reported = (i) =>
  dual.lines.some((l) => l.match_type === FLIGHTS[i].matchType && +l.flight === FLIGHTS[i].flight);
/* What this coach may change on flight i. */
const canOpen = (i) => editable() && (mode !== 'review' || reported(i));
const canName = (i, s) => canOpen(i) && (mode !== 'review' || s === own);

function showError(e) {
  const el = $('fault');
  el.textContent = e.message || String(e);
  el.hidden = false;
  el.scrollIntoView({ block: 'nearest' });
}
const guard = (fn) => async (e) => {
  try {
    $('fault').hidden = true;
    await fn(e);
  } catch (err) {
    showError(err);
  }
};

/* ---------- the model ---------- */

function line(i) {
  const sets = [];
  const finish = get(i + '-finish');
  const forced = finish.split(':');
  const awarded = ['default', 'forfeit'].includes(forced[0]);
  let lead = 0, partial = false;
  for (let j = 0; j < 3 && !awarded; j++) {
    const h = get(key(i, 0, j)), a = get(key(i, 1, j)), tie = get(i + '-tb' + j);
    if (!h && !a) continue;
    if (!h || !a) { partial = true; continue; }
    lead += Math.sign(+h - +a);
    sets.push({ number: j + 1, homeGames: +h, awayGames: +a, tiePoints: tie === '' ? null : +tie });
  }
  const winner = finish ? 1 - Number(forced[1]) : partial || !lead ? null : lead > 0 ? 0 : 1;
  return { sets, finish: forced[0] || null, awarded, winner, partial };
}

function people(i, s) {
  return ['p0', 'p1'].map((c) => get(key(i, s, c)).trim()).filter(Boolean);
}

function touched(i) {
  const { sets, finish, partial } = line(i);
  return partial || sets.length > 0 || !!finish || people(i, 0).length > 0 || people(i, 1).length > 0;
}

function payload() {
  return FLIGHTS.flatMap((f, i) => {
    const { sets, finish, awarded, winner, partial } = line(i);
    const players = sides.map((_, s) => {
      if (awarded && winner !== s) return [];
      return people(i, s).map((n) => {
        const person = rosters[s].find((p) => name(p) === n);
        if (person) {
          return { id: person.id, firstName: person.firstName ?? person.first_name, lastName: person.lastName ?? person.last_name };
        }
        const [firstName, ...rest] = n.split(/\s+/);
        return { firstName, lastName: rest.join(' ') };
      });
    });
    if (!touched(i)) return [];
    if (winner === null || partial) throw new Error(f.label + ': the score is not complete. Open that flight to finish it.');
    return [{ matchType: f.matchType, flight: f.flight, homeWon: winner === 0, sets, finish, homePlayers: players[0], awayPlayers: players[1] }];
  });
}

/* Flights still waiting on this coach: an open result or an empty slot. */
function needs() {
  const out = { flights: [], slots: 0, unfinished: 0 };
  FLIGHTS.forEach((_, i) => {
    if (!canOpen(i)) return;
    const { winner, partial, awarded } = line(i);
    const want = i < 4 ? 1 : 2;
    let missing = false;
    if (mode === 'review') {
      if (people(i, own).length < want && !(awarded && winner !== own)) { out.slots += want - people(i, own).length; missing = true; }
    } else {
      if (winner === null || partial) { out.unfinished += 1; missing = true; }
      else if (people(i, own).length < want && !(awarded && winner !== own)) { out.slots += want - people(i, own).length; missing = true; }
    }
    if (missing) out.flights.push(i);
  });
  return out;
}

/* ---------- saving ---------- */

function storeLocal() {
  try { localStorage.setItem(localKey, JSON.stringify({ version, base, cells })); } catch { /* private mode */ }
}
function queue() {
  dirty = true;
  storeLocal();
  setSync('Saving…');
  clearTimeout(timer);
  timer = setTimeout(() => flush().catch(showError), 150);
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
        if (dirty) storeLocal(); else localStorage.removeItem(localKey);
        setSync('Draft saved');
      } catch (e) {
        dirty = true;
        setSync('Not saved');
        throw e;
      }
    }
  })();
  try { await saving; } finally { saving = null; }
}
function setSync(text) {
  const el = $('sync');
  if (el) el.textContent = text;
}
function mutate(k, value) {
  if (get(k) === value) return;
  if (value === '') delete cells[k]; else cells[k] = value;
  queue();
}

/* ---------- rendering ---------- */

function status(i) {
  if (mode === 'review' && !reported(i)) return ['Not reported', true];
  const { winner, partial, finish, sets } = line(i);
  if (finish) return [{ retired: 'Retired', default: 'Default', forfeit: 'Forfeit' }[finish], false];
  if (winner !== null) return ['Final', false];
  if (partial || sets.length) return ['In progress', false];
  return ['Not entered', true];
}

function setCell(i, s, j) {
  const v = get(key(i, s, j)), o = get(key(i, 1 - s, j)), tb = get(i + '-tb' + j);
  if (!v && !o) return '<td class="mb-set"></td>';
  if (!v) return '<td class="mb-set"><abbr class="mb-uf" title="Unfinished">UF</abbr></td>';
  let sup = '';
  if (tb !== '' && o) sup = '<sup>' + esc(+v > +o ? String(Math.max(7, +tb + 2)) : tb) + '</sup>';
  return '<td class="mb-set">' + esc(v) + sup + '</td>';
}

function card(i) {
  const f = FLIGHTS[i];
  const { winner, awarded } = line(i);
  const [text, quiet] = status(i);
  const order = own === 0 ? [0, 1] : [1, 0];
  const n = Math.max(2, [0, 1, 2].filter((j) => get(key(i, 0, j)) || get(key(i, 1, j))).length);
  const rows = order.map((s, k) => {
    const won = winner === s;
    const names = people(i, s);
    const want = i < 4 ? 1 : 2;
    let who;
    if (names.length) who = esc(names.join(' / '));
    else if (awarded && winner !== s) who = '<span class="mb-slot mb-slot-quiet">No players</span>';
    else if (canName(i, s)) who = '<span class="mb-slot">' + (want === 2 ? 'Add pair' : 'Add player') + '</span>';
    else if (s === own) who = '<span class="mb-slot mb-slot-quiet">No players yet</span>';
    else who = '<span class="mb-slot mb-slot-quiet">Opponent pending</span>';
    if (names.length && names.length < want && canName(i, s)) who += ' <span class="mb-slot">Add partner</span>';
    const cellsHtml = [...Array(n).keys()].map((j) => setCell(i, s, j)).join('');
    return (
      '<tr class="' + (won ? 'mb-won' : '') + (k ? ' mb-bottom' : '') + '">' +
      '<th scope="row" class="mb-name"><span><span class="mb-tri" aria-hidden="true"></span>' +
      '<span class="mb-abbr">' + esc(code(titles[s])) + '</span>' +
      '<span class="mb-nm">' + who + '</span>' +
      (won ? '<span class="mb-sr">, winner</span>' : '') + '</span></th>' + cellsHtml + '</tr>'
    );
  });
  const heads = [...Array(n).keys()].map((j) => '<th scope="col" class="mb-setno"><span class="mb-sr">Set </span>' + (j + 1) + '</th>').join('');
  const open = canOpen(i);
  const missing = open && needs().flights.includes(i);
  return (
    '<button type="button" class="mb-flight' + (missing ? ' mb-needs' : '') + '" data-flight="' + i + '"' +
    (open ? '' : ' disabled') + '>' + (open ? '<span class="mb-sr">Edit </span>' : '') +
    '<table><thead><tr><th scope="col" colspan="' + (n + 1) + '" class="mb-head">No. ' + f.flight + ' ' + f.matchType + '</th></tr>' +
    '<tr><th scope="col" class="mb-status' + (quiet ? ' mb-dim' : '') + '">' + text + '</th>' + heads + '</tr></thead>' +
    '<tbody>' + rows.join('') + '</tbody></table>' +
    (changed.has(f.matchType + f.flight) ? '<span class="mb-changed">Score changed. First reported, ' + esc(titles[0]) + ' first: ' + esc(changed.get(f.matchType + f.flight)) + '</span>' : '') +
    '</button>'
  );
}

function statusWord() {
  return statusFor(dual.status, own === 0 ? 'home' : 'away').label;
}

function actionLabel() {
  if (mode === 'view') return null;
  if (mode === 'approve') return 'Approve result';
  if (mode === 'admin') return 'Reopen';
  const n = needs();
  if (mode === 'review' && !n.slots && reviewChanges()) return 'Send change to ' + titles[0];
  if (n.slots) return 'Add ' + plural(n.slots, 'player');
  if (n.unfinished) return 'Finish ' + plural(n.unfinished, 'flight');
  return mode === 'review' ? 'Approve result' : 'Post result';
}

/** True when this review changes a score, so it goes back to the home coach. */
function reviewChanges() {
  try { return changedFlights(dual.lines, payload()).size > 0; } catch { return false; }
}

function render() {
  const total = [0, 0];
  FLIGHTS.forEach((_, i) => { const { winner } = line(i); if (winner !== null) total[winner]++; });
  const order = own === 0 ? [0, 1] : [1, 0];
  const side = (s) => '<span class="mb-side"><span class="mb-abbr mb-abbr-lg">' + esc(code(titles[s])) + '</span><span class="mb-team">' + esc(titles[s]) + '</span></span>';
  $('total').innerHTML =
    side(order[0]) +
    '<strong class="mb-num"><span class="mb-home">' + total[order[0]] + '</span>–<span class="mb-away">' + total[order[1]] + '</span></strong>' +
    side(order[1]);
  $('total').setAttribute('aria-label', titles[order[0]] + ' ' + total[order[0]] + ', ' + titles[order[1]] + ' ' + total[order[1]]);
  const where = dual.venue === 'neutral' ? 'neutral site' : own === 0 ? 'home' : 'at ' + titles[0];
  $('meta').innerHTML =
    '<button type="button" id="fixture">' + esc(fmtDate(day(dual.played_on))) + '</button>, ' + esc(where) + ', ' +
    (get('conference') === 'no' ? 'nonconference' : 'conference') + '. ' + esc(statusWord()) + '.' +
    (editable() ? ' <span id="sync" role="status">Changes save as you go</span>' : '');
  $('fixture').onclick = fixture;
  const label = actionLabel();
  const flow = workflow(dual.status, own === 0 ? 'home' : 'away', titles[1 - own]);
  $('flow').innerHTML = '<ol>' + flow.steps.map((t, k) =>
    '<li class="' + (k < flow.step ? 'done' : '') + '"' + (k === flow.step ? ' aria-current="step"' : '') + '><span>' + t + '</span></li>').join('') + '</ol>' +
    '<p><strong>' + esc(flow.who) + '.</strong> ' + esc(flow.next) + '</p>' +
    '<div class="mb-total-action">' + (label ? '<button type="button" id="post" class="mb-btn-default">' + esc(label) + '</button>' : '') + '</div>';
  if (label) $('post').onclick = guard(primary);
  $('singles').innerHTML = [0, 1, 2, 3].map(card).join('');
  $('doubles').innerHTML = [4, 5, 6, 7].map(card).join('');
  document.querySelectorAll('.mb-flight').forEach((b) => { b.onclick = () => openFlight(+b.dataset.flight); });
}

function showTab(which) {
  document.querySelectorAll('.mb-tab').forEach((t) => t.setAttribute('aria-pressed', String(t.dataset.tab === which)));
  document.querySelectorAll('.mb-sec').forEach((s) => s.classList.toggle('mb-on', s.dataset.sec === which));
}

/* ---------- the flight dialog ---------- */

function playerField(i, s, c, fieldId) {
  const current = get(key(i, s, c));
  const locked = !canName(i, s);
  const label = titles[s] + (i < 4 ? '' : c === 'p0' ? ', first player' : ', partner');
  if (!rosters[s].length) {
    return (
      '<label class="mb-field"><span class="mb-label">' + esc(label) + '</span>' +
      '<input type="text" id="' + fieldId + '" maxlength="110" autocomplete="off" value="' + esc(current) + '"' + (locked ? ' readonly' : '') + '>' +
      (locked ? '' : '<span class="mb-help">' + esc(titles[s]) + ' has no roster yet. Enter the player\'s first and last name.</span>') + '</label>'
    );
  }
  const names = [...new Set(rosters[s].map(name))];
  if (current && !names.includes(current)) names.push(current);
  const options = names.map((n) => '<option' + (n === current ? ' selected' : '') + '>' + esc(n) + '</option>').join('');
  return (
    '<div class="mb-field"><label class="mb-label" for="' + fieldId + '">' + esc(label) + '</label>' +
    '<select id="' + fieldId + '" data-side="' + s + '"' + (locked ? ' disabled' : '') + '>' +
    '<option value="">' + (current ? 'No one' : 'Choose a player') + '</option>' + options +
    (locked ? '' : '<option value="__new">Add a player…</option>') + '</select>' +
    '<div class="mb-new" id="' + fieldId + '-new" hidden>' +
    '<label class="mb-field"><span class="mb-help">First name</span><input type="text" autocomplete="off"></label>' +
    '<label class="mb-field"><span class="mb-help">Last name</span><input type="text" autocomplete="off"></label>' +
    '<label class="mb-field"><span class="mb-help">Grade</span><input type="text" autocomplete="off" inputmode="numeric" maxlength="2"></label></div>' +
    '<span class="mb-error" id="' + fieldId + '-err"></span></div>'
  );
}

async function addPlayer(s, fieldId) {
  const box = $(fieldId + '-new');
  const [first, last, grade] = [...box.querySelectorAll('input')].map((el) => el.value.trim());
  const err = $(fieldId + '-err');
  if (!first || !last) { err.textContent = 'Enter both a first and last name.'; return null; }
  const t = s === own ? team : schools.find((x) => +x.school_id === +[dual.home_school_id, dual.away_school_id][s]);
  const teamId = s === own ? team.id : t?.id;
  if (!teamId) { err.textContent = 'That team has no roster yet, so you can\'t add a player to it.'; return null; }
  const r = await api('/api/roster/' + teamId, { method: 'POST', body: JSON.stringify({ firstName: first, lastName: last, grade }) });
  rosters[s] = (r.players || []).filter((p) => p.active !== false);
  err.textContent = '';
  return first + ' ' + last;
}

function openFlight(i) {
  if (!canOpen(i)) return;
  const f = FLIGHTS[i];
  const dlg = $('flight');
  const order = own === 0 ? [0, 1] : [1, 0];
  const finish = get(i + '-finish');
  const finishOptions = ['retired', 'default', 'forfeit'].flatMap((type) =>
    order.map((s) => {
      const v = type + ':' + s;
      const word = { retired: 'retired', default: 'defaulted', forfeit: 'forfeited' }[type];
      return '<option value="' + v + '"' + (finish === v ? ' selected' : '') + '>' + esc(titles[s]) + ' ' + word + '</option>';
    }),
  ).join('');
  const setRow = (j) =>
    '<div class="mb-rowhead">Set ' + (j + 1) + (j === 2 ? '<span class="mb-opt"> or 10-point tiebreak</span>' : '') + '</div>' +
    order.map((s) => '<input type="text" inputmode="numeric" maxlength="2" id="g' + s + j + '" aria-label="Set ' + (j + 1) + ' games, ' + esc(titles[s]) + '" value="' + esc(get(key(i, s, j))) + '">').join('') +
    '<input type="text" inputmode="numeric" maxlength="2" id="tb' + j + '" aria-label="Set ' + (j + 1) + ' tiebreak, loser\'s points" value="' + esc(get(i + '-tb' + j)) + '">' +
    '<span class="mb-error mb-seterr" id="seterr' + j + '" role="alert"></span>';
  dlg.innerHTML =
    '<form method="dialog" id="flightForm">' +
    '<h2 id="dlg-h">No. ' + f.flight + ' ' + f.matchType.toLowerCase() + '</h2>' +
    order.map((s) =>
      i < 4 ? playerField(i, s, 'p0', 'pl' + s + '0') : '<div class="mb-two">' + playerField(i, s, 'p0', 'pl' + s + '0') + playerField(i, s, 'p1', 'pl' + s + '1') + '</div>',
    ).join('') +
    '<div class="mb-sets"><span></span><span class="mb-colhead">' + esc(code(titles[order[0]])) + '</span><span class="mb-colhead">' + esc(code(titles[order[1]])) + '</span><span class="mb-colhead">Tiebreak</span>' +
    [0, 1, 2].map(setRow).join('') + '</div>' +
    '<span class="mb-help">Games for each side. For a 7-6 set, enter the loser\'s points under Tiebreak.</span>' +
    '<label class="mb-field"><span class="mb-label">How it ended</span><select id="finish"><option value="">Completed</option>' + finishOptions + '</select></label>' +
    '<label class="mb-field"><span class="mb-label">Note <span class="mb-opt">(optional)</span></span><textarea id="note" maxlength="2000" rows="2">' + esc(get(i + '-note')) + '</textarea></label>' +
    '<span class="mb-error" id="flightErr" role="alert"></span>' +
    '<div class="mb-dialog-footer">' +
    (touched(i) && mode !== 'review' ? '<button type="button" class="mb-btn-destructive mb-left" id="clear">Clear this result</button>' : '') +
    '<button type="button" class="mb-btn-outline" id="cancel">Cancel</button><button type="submit" class="mb-btn-default">Save flight</button></div></form>';
  dlg.querySelectorAll('select[data-side]').forEach((sel) => {
    sel.onchange = () => { $(sel.id + '-new').hidden = sel.value !== '__new'; if (sel.value === '__new') $(sel.id + '-new').querySelector('input').focus(); };
  });
  const games = (s, j) => dlg.querySelector('#g' + s + j);
  [0, 1, 2].forEach((j) => order.forEach((s) => {
    const el = games(s, j);
    el.oninput = () => { if (!/^\d{0,2}$/.test(el.value)) el.value = el.value.replace(/\D/g, '').slice(0, 2); };
  }));
  $('cancel').onclick = () => dlg.close();
  if ($('clear')) $('clear').onclick = () => {
    if (!confirm('Clear the players, score and note for No. ' + f.flight + ' ' + f.matchType.toLowerCase() + '?')) return;
    for (const k of Object.keys(cells)) if (k.startsWith(i + '-')) mutate(k, '');
    dlg.close();
    render();
  };
  $('flightForm').onsubmit = (e) => {
    e.preventDefault();
    dlg.querySelectorAll('.mb-seterr').forEach((el) => { el.textContent = ''; });
    dlg.querySelectorAll('[aria-invalid]').forEach((el) => el.removeAttribute('aria-invalid'));
    guard(async () => {
      const values = {};
      for (const s of order) {
        for (const c of i < 4 ? ['p0'] : ['p0', 'p1']) {
          const el = $('pl' + s + c[1]);
          if (!el || el.disabled || el.readOnly) continue;
          let v = el.value.trim();
          if (v === '__new') { v = await addPlayer(s, el.id); if (v === null) return; }
          values[key(i, s, c)] = v;
        }
      }
      for (let j = 0; j < 3; j++) {
        order.forEach((s) => { values[key(i, s, j)] = games(s, j).value.trim(); });
        values[i + '-tb' + j] = dlg.querySelector('#tb' + j).value.trim();
      }
      values[i + '-finish'] = $('finish').value;
      values[i + '-note'] = $('note').value.trim();
      // Check the score before keeping it: a half result would show on the card.
      const saved = { ...cells };
      Object.assign(cells, values);
      for (const [k, v] of Object.entries(values)) if (v === '') delete cells[k];
      const { winner, partial, sets, finish: how } = line(i);
      const any = sets.length || partial || how;
      if (any && (partial || (winner === null && !how))) {
        for (const k of Object.keys(cells)) delete cells[k];
        Object.assign(cells, saved);
        // Say which set, next to that set, and leave everything the coach typed.
        const bad = [0, 1, 2].filter((j) => !!games(0, j).value.trim() !== !!games(1, j).value.trim());
        for (const j of partial ? bad : []) {
          $('seterr' + j).textContent = 'Enter games for both teams in set ' + (j + 1) + '.';
          for (const s of [0, 1]) if (!games(s, j).value.trim()) { games(s, j).setAttribute('aria-invalid', 'true'); games(s, j).setAttribute('aria-describedby', 'seterr' + j); }
        }
        if (!partial) $('seterr2').textContent = 'The sets are even. Add the deciding set, or say how the match ended.';
        (dlg.querySelector('[aria-invalid="true"]') || games(order[0], 2)).focus();
        return;
      }
      queue();
      dlg.close();
      render();
    })();
  };
  // The card is redrawn on save, so put the keyboard back where it was.
  dlg.onclose = () => document.querySelector('[data-flight="' + i + '"]')?.focus();
  dlg.showModal();
}

/* ---------- the match itself ---------- */

function fixture() {
  const dlg = $('flight');
  const canMove = dual.status === 'draft' && !dual.lines.length;
  const canType = canMove || mode === 'edit' || mode === 'admin';
  dlg.innerHTML =
    '<form method="dialog" id="fixtureForm"><h2 id="dlg-h">Match details</h2>' +
    '<label class="mb-field"><span class="mb-label">Date</span><input type="date" id="date" required min="' + team.year + '-01-01" max="' + team.year + '-12-31" value="' + esc(day(dual.played_on)) + '"' + (canMove ? '' : ' disabled') + '></label>' +
    (canMove ? '' : '<span class="mb-help">The date is set once a flight is entered. To move this match, contact the site administrator.</span>') +
    '<label class="mb-field"><span class="mb-label">Type</span><select id="conference"' + (canType ? '' : ' disabled') + '><option value="yes"' + (get('conference') !== 'no' ? ' selected' : '') + '>Conference</option><option value="no"' + (get('conference') === 'no' ? ' selected' : '') + '>Nonconference</option></select></label>' +
    '<div class="mb-dialog-footer">' +
    (dual.status === 'draft' && (canMove || mode === 'edit') ? '<button type="button" class="mb-btn-destructive mb-left" id="discard">Delete match</button>' : '') +
    '<button type="submit" class="mb-btn-default">' + (canType ? 'Save details' : 'Close') + '</button></div></form>';
  dlg.onclose = () => $('fixture')?.focus();
  $('fixtureForm').onsubmit = (e) => {
    e.preventDefault();
    guard(async () => {
      if (canType) mutate('conference', $('conference').value);
      if (canMove && $('date').validity.valid && $('date').value !== day(dual.played_on)) {
        await flush();
        const r = await send('/api/duals/' + dual.id + '/schedule', { teamId: team.id, updatedAt: base, playedOn: $('date').value, conference: get('conference') === 'yes' });
        dual = r.dual;
        base = dual.updated_at;
        queue();
      }
      dlg.close();
      render();
    })();
  };
  if ($('discard')) $('discard').onclick = guard(async () => {
    if (!confirm('Delete this match? Nothing has been sent to ' + titles[1 - own] + '.')) return;
    await flush();
    await send('/api/duals/' + dual.id + '/discard', { teamId: team.id, updatedAt: base });
    location.assign('coach.html?team=' + team.id);
  });
  dlg.showModal();
}

async function primary() {
  const n = needs();
  if (['edit', 'review'].includes(mode) && n.flights.length) { openFlight(n.flights[0]); return; }
  await flush();
  const lines = payload();
  const path = '/api/duals/' + dual.id;
  const sending = mode === 'review' && reviewChanges();
  if (mode === 'review' && !confirm(sending
    ? 'Send your score change to ' + titles[0] + '? The home coach approves it before the result is final.'
    : 'Approve this result? It becomes final.')) return;
  if (mode === 'approve' && !confirm('Approve the changed score? The result becomes final.')) return;
  if (mode === 'edit' && !confirm('Post this result to ' + titles[1 - own] + '? They add their players and approve it.')) return;
  if (mode === 'approve') await send(path + '/approve', { updatedAt: base, confirm: true });
  else {
    const body = { confirm: true, lines, teamId: team.id, updatedAt: base, conference: get('conference') === 'yes', draft: false };
    if (mode === 'review') await send(path + '/review', body);
    else await send(path, body, 'PUT');
  }
  const done = mode === 'edit' ? 'Result posted. ' + titles[1] + ' reviews it next.'
    : mode === 'admin' ? 'Match reopened.'
    : sending ? 'Change sent. ' + titles[0] + ' approves it next.' : 'Result approved. This match is final.';
  try { sessionStorage.setItem('mb_flash', done); } catch { /* the status line still shows the new step */ }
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

/* ---------- a new match ---------- */

function createForm() {
  const opponents = schools.filter((t) => Number(t.school_id) !== Number(team.school_id));
  const today = new Date().toLocaleDateString('sv-SE');
  $('app').innerHTML =
    '<nav class="mb-crumbs"><a href="coach.html?team=' + team.id + '">Coach dashboard</a><span>' + esc(team.school_name) + '</span></nav>' +
    '<div class="mb-add"><form id="createForm"><h1>Report a match</h1>' +
    '<label class="mb-field"><span class="mb-label">Opponent</span><select id="opp" required><option value="">Choose a school</option>' +
    opponents.map((t) => '<option value="' + t.school_id + '">' + esc(t.school_name) + '</option>').join('') + '</select></label>' +
    '<div class="mb-two"><label class="mb-field"><span class="mb-label">Site</span><select id="site"><option>Home</option><option>Away</option><option>Neutral</option></select></label>' +
    '<label class="mb-field"><span class="mb-label">Date</span><input type="date" id="date" required min="' + team.year + '-01-01" max="' + team.year + '-12-31" value="' + (today.startsWith(String(team.year)) ? today : '') + '"></label></div>' +
    '<label class="mb-field"><span class="mb-label">Type</span><select id="conference"><option value="yes">Conference</option><option value="no">Nonconference</option></select></label>' +
    '<label class="mb-check"><input type="checkbox" id="postseason"> Postseason match</label>' +
    '<div class="mb-dialog-footer"><a class="mb-btn mb-btn-outline" href="coach.html?team=' + team.id + '">Cancel</a><button type="submit" class="mb-btn-default">Start scorecard</button></div>' +
    '</form></div><div id="fault" class="mb-alert mb-alert-loss" role="alert" hidden></div>';
  $('opp').onchange = () => {
    $('conference').value = sameLeague(team, opponents.find((t) => Number(t.school_id) === Number($('opp').value))) ? 'yes' : 'no';
  };
  $('createForm').onsubmit = (e) => {
    e.preventDefault();
    guard(async () => {
      const ids = [Number(team.school_id), Number($('opp').value)];
      if ($('site').value === 'Away') ids.reverse();
      const result = await send('/api/duals', {
        teamId: team.id, year: team.year, genderId: team.gender_id, isJv: !!team.is_jv,
        homeSchoolId: ids[0], awaySchoolId: ids[1],
        venue: $('site').value === 'Neutral' ? 'neutral' : 'home',
        isPostseason: $('postseason').checked, conference: $('conference').value === 'yes',
        playedOn: $('date').value, draft: true, lines: [],
      });
      const url = new URL(location.href);
      url.searchParams.set('team', team.id);
      url.searchParams.set('dual', result.dual.id);
      location.assign(url);
    })();
  };
}

/* ---------- boot ---------- */

async function boot() {
  renderChrome({ title: 'Match' });
  document.querySelector('.pagehead')?.remove();
  session = await requireSession();
  if (!session) return;
  const wanted = Number(params.get('team'));
  team = session.teams.find((t) => +t.id === wanted) || session.teams.find((t) => +t.id === lastTeam.get()) || session.teams[0];
  if (!team) throw new Error('No team is linked to your email yet. Contact the site administrator.');
  lastTeam.set(team.id);
  const path = '/api/duals?team=' + team.id;
  const [directory, schedule] = await Promise.all([api(path + '&opponents=1'), api(path)]);
  schools = directory.teams.sort((a, b) => a.school_name.localeCompare(b.school_name));
  duals = schedule.duals;
  $('app').hidden = false;
  const id = Number(params.get('dual'));
  if (!id) { createForm(); return; }
  dual = (await api('/api/duals/' + id)).dual;
  base = dual.updated_at;
  const ids = [dual.home_school_id, dual.away_school_id];
  if (!ids.some((x) => +x === +team.school_id)) throw new Error('This match belongs to another team. Go back to the dashboard and choose one of yours.');
  const home = +dual.home_school_id === +team.school_id;
  own = home ? 0 : 1;
  const teams = ids.map((sid) => (+sid === +team.school_id ? team : schools.find((t) => +t.school_id === +sid) || { school_name: 'Opponent' }));
  titles.push(...teams.map((t) => t.school_name));
  mode =
    (dual.status === 'draft' && home) || (dual.status === 'reported' && home) ? 'edit'
      : dual.status === 'reported' ? 'review'
      : dual.status === 'returned' && home ? 'approve'
      : session.coach.isAdmin && dual.status === 'confirmed' ? 'admin'
      : 'view';
  endpoint = '/api/duals/' + id + '/workspace?team=' + team.id;
  localKey = ['matchbook-grid', isDemo(), session.coach.id, team.id, id].join(':');
  const work = await Promise.all([
    api(endpoint),
    ...teams.map(async (t, s) => {
      if (t.id) rosters[s] = (await api('/api/roster/' + t.id)).players.filter((p) => p.active !== false);
    }),
  ]).then((x) => x[0]);
  loadCells();
  if (dual.status === 'returned') changed = changedFlights(dual.reported_lines, dual.lines);
  version = work.version;
  for (const [k, v] of Object.entries(work.cells || {})) {
    if ((editable() && sameTime(base, work.base)) || k.endsWith('-note')) cells[k] = v;
  }
  const pending = JSON.parse(localStorage.getItem(localKey) || 'null');
  if (pending && sameTime(pending.base, base) && pending.version === version) {
    Object.assign(cells, pending.cells);
    queue();
  }
  document.title = titles[own] + ' vs. ' + titles[1 - own] + ' — ORMatchbook' + (isDemo() ? ' demo' : '');
  $('crumbs').innerHTML =
    '<a href="coach.html?team=' + team.id + '">Coach dashboard</a><a href="coach-roster.html?team=' + team.id + '">Roster</a>' +
    '<span class="mb-push">' + esc(team.school_name) + (team.gender_id === 2 ? ' girls' : ' boys') + ' ' + esc(String(team.year)) + '</span>';
  document.querySelectorAll('.mb-tab').forEach((t) => { t.onclick = () => showTab(t.dataset.tab); });
  showTab('Singles');
  render();
  try {
    const flash = sessionStorage.getItem('mb_flash');
    sessionStorage.removeItem('mb_flash');
    if (flash) { $('flash').textContent = flash; $('flash').hidden = false; }
  } catch { /* nothing to show */ }
}

window.addEventListener('online', () => flush().catch(showError));
window.addEventListener('pagehide', () => { flush().catch(() => {}); });
guard(boot)();
