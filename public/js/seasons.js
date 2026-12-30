// Only offer seasons with published results. Enrollment controls entry separately.
export async function publishedSeason(section, select = null) {
  const response = await fetch('data/seasons.json');
  if (!response.ok) throw new Error('Could not load published seasons.');
  const years = (await response.json())[section];
  if (!years?.length) throw new Error('No published results yet.');
  const params = new URLSearchParams(location.search);
  const requested = Number(params.get('year') || params.get('y'));
  const year = years.includes(requested) ? requested : years[0];
  if (select) {
    select.replaceChildren(...years.map(y => new Option(y, y, false, y === year)));
    select.parentElement.hidden = years.length === 1;
    select.onchange = () => {
      const url = new URL(location.href);
      url.searchParams.set('year', select.value);
      location.assign(url);
    };
  }
  return year;
}
