// The scoreboard's filtering, grouping and result rows. The landing page uses
// the same rows for its preview, so a result looks the same in both places.
import { recordText } from './standings.js';

import { leagueKey, leagueLabel } from './brand.js';

const esc = (s) => String(s ?? '').replace(/[&<>"']/g,
  (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const TIEBREAK_LABEL = { sets: 'Sets', games: 'Games', flights: 'Flights' };
const ACROSS = 'Across classifications';
const CLASS_ORDER = ['6A', '5A', '4A/3A/2A/1A', ACROSS];

const keyOf = (t) => (t.league ? leagueKey(t.classification, t.league) : '');

export function filterDuals(duals, { gender = '', cls = '', conf = '', q = '' } = {}) {
  const needle = q.trim().toLowerCase();
  return duals.filter((d) => {
    if (gender && d.gender !== gender) return false;
    if (cls && d.a.classification !== cls && d.b.classification !== cls) return false;
    if (conf && keyOf(d.a) !== conf && keyOf(d.b) !== conf) return false;
    return !needle || `${d.a.name} ${d.b.name}`.toLowerCase().includes(needle);
  });
}

/** Gender, then classification, then conference: [{ gender, classes: [{ name, groups: [{ name, duals }] }] }]. */
export function groupDuals(duals) {
  const out = [];
  for (const gender of ['Girls', 'Boys']) {
    const classes = new Map();
    for (const d of duals.filter((x) => x.gender === gender)) {
      const cls = d.a.classification === d.b.classification ? d.a.classification || ACROSS : ACROSS;
      // 1 conference, 2 nonconference, 3 postseason: the order they print in.
      const [rank, name] = d.postseason ? [3, 'Postseason']
        : d.conference ? [1, leagueLabel(d.a.classification, d.a.league) || 'Conference'] : [2, 'Nonconference'];
      if (!classes.has(cls)) classes.set(cls, new Map());
      const groups = classes.get(cls);
      if (!groups.has(name)) groups.set(name, { rank, name, duals: [] });
      groups.get(name).duals.push(d);
    }
    if (!classes.size) continue;
    const at = (c) => { const i = CLASS_ORDER.indexOf(c); return i < 0 ? CLASS_ORDER.length : i; };
    out.push({
      gender,
      classes: [...classes.entries()].sort(([a], [b]) => at(a) - at(b)).map(([name, groups]) => ({
        name,
        groups: [...groups.values()].sort((a, b) => a.rank - b.rank || a.name.localeCompare(b.name)),
      })),
    });
  }
  return out;
}

/** Up to `n` match days around `date`, oldest first. `date` itself may have no matches. */
export function nearbyDates(dates, date, n = 7) {
  const all = [...dates].sort();
  let at = all.findIndex((d) => d >= date);
  if (at < 0) at = all.length - 1;
  const start = Math.max(0, Math.min(at - Math.floor(n / 2), all.length - n));
  return all.slice(start, start + n);
}

/** The match day before (-1) or after (1) `date`, or null at either end. */
export function stepDate(dates, date, by) {
  const all = [...dates].sort();
  return (by < 0 ? all.filter((d) => d < date).at(-1) : all.find((d) => d > date)) || null;
}

const FIELDS = ['gender', 'cls', 'conf', 'q'];
const PARAM = { gender: 'gender', cls: 'class', conf: 'conference', q: 'school' };

export function readState(search) {
  const p = new URLSearchParams(search);
  return { date: p.get('date') || '', ...Object.fromEntries(FIELDS.map((f) => [f, p.get(PARAM[f]) || ''])) };
}

/** The address for a view, keeping any parameter this page does not own. */
export function writeState(search, state) {
  const p = new URLSearchParams(search);
  for (const [name, value] of [['date', state.date], ...FIELDS.map((f) => [PARAM[f], state[f]])]) {
    if (value) p.set(name, value); else p.delete(name);
  }
  const s = p.toString();
  return s ? `?${s}` : '';
}

/**
 * One result: two teams stacked, each with its score, the way a scoreboard
 * prints it. The whole box opens the box score. The export lists the winner
 * first and does not say who was home. `day` adds the date for mixed lists.
 */
export function resultRow(d, date, year, day = '') {
  const g = String(d.gender).toLowerCase();
  const line = (t) => {
    const won = !d.tied && d.winnerId === t.id;
    return `<span class="res-t${won ? ' won' : ''}"><span class="res-who"><a class="res-team" href="team.html?y=${year}&amp;s=${encodeURIComponent(t.id)}&amp;g=${g}">${esc(String(t.name).trim())}</a>`
      + `${won ? '<span class="sr-only">, winner</span>' : ''}${t.record ? ` <span class="res-rec">${esc(recordText(t.record))}</span>` : ''}</span>`
      + `<span class="res-n">${esc(t.score)}</span></span>`;
  };
  const tb = d.tiebreak
    ? `, ${esc(String(TIEBREAK_LABEL[d.tiebreak.basis] || d.tiebreak.basis).toLowerCase())} ${esc(d.tiebreak.a)}-${esc(d.tiebreak.b)}` : '';
  return `<li class="res">${line(d.a)}${line(d.b)}
    <a class="res-box" href="match.html?d=${encodeURIComponent(date)}&amp;id=${encodeURIComponent(d.id)}">Final${d.tied ? ', tie' : ''}${tb}${day ? `, ${esc(day)}` : ''}<span class="sr-only">. Box score, ${esc(d.a.name)} and ${esc(d.b.name)}</span></a>
  </li>`;
}
