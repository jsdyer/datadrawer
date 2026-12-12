// Use integer months so missing values retain their position in the calendar.
export const key = n => Math.floor(n / 12) + '-' + String(1 + n % 12).padStart(2, '0');
export function month(value) {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(value)) return NaN;
  return Number(value.slice(0, 4)) * 12 + Number(value.slice(5)) - 1;
}
const format = new Intl.DateTimeFormat('en-GB', {month:'short', year:'numeric', timeZone:'UTC'});
export const label = n => format.format(new Date(key(n) + '-01T00:00:00Z'));
export const change = (now, base) => Number.isFinite(now) && base > 0 ? (now - base) * 100 / base : null;
export const value = (place, n) => place.values[n - place.start] ?? null;
export const fold = s => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
export const range = (a, b) => Array.from({length:b-a+1}, (_,i) => a+i);

export function places(data, homes) {
  const list = homes
    ? Object.entries(data.areas).map(([id, a]) => ({...a, id, start:month(a.start)}))
    : data.airports.map(a => ({
        id:String(a.id), name:a.name, vector:a.vectors[0],
        start:month(data.months[0]), values:a.values.map(row => row?.[0] ?? null)
      }));
  return list.sort((a,b) => a.name.localeCompare(b.name, 'en'));
}

export function overlap(pair) {
  const months = range(Math.max(...pair.map(a => a.start)),
    Math.min(...pair.map(a => a.start + a.values.length - 1)));
  const reported = months.filter(m => pair.every(a => Number.isFinite(value(a,m))));
  const starts = reported.slice(0,-1).filter(m => pair.every(a => value(a,m) > 0));
  return {starts, ends:reported.filter(m => m > starts[0])};
}
export function windowFor({starts, ends}, requestedStart, requestedEnd) {
  if (!starts.length) return null;
  const end = ends.includes(requestedEnd) ? requestedEnd : ends.at(-1);
  const valid = starts.filter(m => m < end);
  const start = valid.includes(requestedStart) ? requestedStart :
    valid.find(m => m >= end - 60 && (end - m) % 12 === 0) ??
    valid.find(m => m >= end - 60) ?? valid.at(-1);
  return [start,end];
}
export function rows(pair, from, to) {
  return range(from, to).map(n => {
    const amounts = pair.map(p => value(p, n));
    const changes = amounts.map((amount, i) => change(amount, value(pair[i],from)));
    return {n, amounts, changes};
  });
}
export function csv(series, pair, homes) {
  const unit = homes ? 'average price GBP' : 'total movements';
  const header = ['Month', ...pair.map(p => p.name + ' ' + unit + ' (' + (p.vector || p.id) + ')'),
    ...pair.map(p => p.name + ' change from ' + key(series[0].n) + ' (%)')];
  return [header, ...series.map(row => [key(row.n), ...row.amounts, ...row.changes.map(x => x?.toFixed(4))])]
    .map(line => line.map(x => '"' + String(x ?? '').replaceAll('"','""') + '"').join(',')).join('\r\n');
}
