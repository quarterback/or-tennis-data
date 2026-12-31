// Each row keeps its team's side. Flight scores and tiebreaks never swap
// places when a different school wins the next set.
const esc = value => String(value ?? '').replace(/[&<>"]/g,
  ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[ch]);

function abbreviation(name) {
  const words = name.trim().split(/\s+/);
  return (words.length > 1 ? words.map(w => w[0]).join('').slice(0, 4)
    : name.slice(0, 3)).toUpperCase();
}

function games(set, side) {
  if (!set) return '<td></td>';
  const n = set[side], other = set[side === 'home' ? 'away' : 'home'];
  const tie = set.tie != null && n < other
    ? `<sup><span class="sr-only"> Tiebreak </span>${esc(set.tie)}</sup>` : '';
  return `<td${n > other ? ' class="set-won"' : ''}>${esc(n)}${tie}</td>`;
}

export function tennisScore(flights, schools, playerLink = esc) {
  const codes = schools.map(abbreviation);
  if (codes[0] === codes[1]) codes.splice(0, 2, ...schools);
  const groups = [['S', 'Singles'], ['D', 'Doubles']].map(([letter, title]) => {
    const rows = flights.filter(f => f.slot.startsWith(letter));
    if (!rows.length) return '';
    const columns = Array.from({ length: Math.max(3, ...rows.map(f => f.sets.length)) }, (_, i) => i);
    return `<table class="tennis-score" aria-label="${title}">
      <colgroup><col class="position"><col><col class="games" span="${columns.length}"></colgroup>
      <thead><tr><th scope="col"><span class="sr-only">Position</span></th>
      <th scope="col">${title}</th>${columns.map(i =>
        `<th scope="col"><span class="sr-only">Set </span>${i + 1}</th>`).join('')}</tr></thead>
      ${rows.map(f => `<tbody>${['home', 'away'].map((side, i) => {
        const names = f[side + '_players'].filter(Boolean).map(n => playerLink(n, i)).join(' / ');
        const won = f[side + '_won'];
        const note = !won && ({ retired: 'Ret.', default: 'Default', forfeit: 'Forfeit' })[f.finish];
        return `<tr>${i ? '' : `<th scope="rowgroup" rowspan="2">${esc(f.slot.slice(1))}</th>`}
          <th scope="row" class="${won ? 'took-flight' : ''}">
          ${names ? `<span class="sr-only">${esc(schools[i])}, </span>${names} <small aria-hidden="true">${esc(codes[i])}</small>` : esc(schools[i])}
          ${won ? '<span class="sr-only">, winner</span>' : ''}${note ? `<small>${esc(note)}</small>` : ''}</th>
          ${columns.map(j => games(f.sets[j], side)).join('')}</tr>`;
      }).join('')}</tbody>`).join('')}</table>`;
  });
  return groups.join('') || '<p>Scores for each flight are not on file for this match.</p>';
}

// Schedules and matrices always read from the row team's perspective.
export function dualScore(result) {
  const outcome = result.h2h || result.result;
  const score = esc(result.scoreline).replace(/(\d+)-(\d+)/g, (_, a, b) => {
    const first = +a > +b || (+a === +b && outcome === 'W');
    const second = +b > +a || (+a === +b && outcome === 'L');
    return `${first ? '<strong>' + a + '</strong>' : a}–${second ? '<strong>' + b + '</strong>' : b}`;
  });
  const label = { W: 'Won', L: 'Lost', T: 'Tied' }[outcome] || '';
  return `<span class="sr-only">${label} </span>${score}`;
}
