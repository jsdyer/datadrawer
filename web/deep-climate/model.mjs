// All ages use calendar years before 1950. A gas age never identifies an ice row.
import { latest } from '../model.mjs';

export const MAX_AGE = 800000;
export const SPANS = [MAX_AGE, 160000, 40000];
export const clamp = (n, a, b) => Math.min(b, Math.max(a, n));
export const yearLabel = n => n.toLocaleString('en-CA', {maximumFractionDigits: 0});
export const sign = n => (n > 0 ? '+' : '') + n.toFixed(2).replace('-', '−');

function check(condition) {
  if (!condition) throw Error('Unverified climate record');
}

export function cores(doc) {
  check(doc.schema === 1 && /^\d{4}-\d{2}-\d{2}$/.test(doc.checked));
  check(doc.gas.source.study === '17975' && doc.ice.source.study === '6080');
  check(doc.count === doc.gas.count + doc.ice.count);
  const gas = [], ice = [];
  let last = -Infinity;
  for (const [x, value, sigma] of doc.gas.rows) {
    check(Number.isFinite(x) && x > last && Number.isFinite(value) && value >= 150 && value <= 400);
    check(Number.isFinite(sigma) && sigma > 0 && sigma < 20);
    if (x >= 0 && x <= MAX_AGE) gas.push({x, value, sigma});
    last = x;
  }
  last = -Infinity;
  let valid = 0;
  doc.ice.rows.forEach(([id, depth, x, isotope, value], i) => {
    check(id === i+1 && Number.isFinite(depth) && depth === Math.round(55*i)/100);
    check(Number.isFinite(x) && x > last);
    last = x;
    if (id <= 12) {
      check(value === null && isotope === null);
      return;
    }
    check([170,219,536].includes(id) ? isotope === null : Number.isFinite(isotope) && isotope < -300 && isotope > -500);
    check(Number.isFinite(value) && value > -20 && value < 10);
    if (x >= 0 && x <= MAX_AGE) ice.push({x, value, depth, id, isotope});
    valid++;
  });
  check(valid === doc.ice.count && valid === 5788 && ice.length === 5786);
  check(doc.gas.rows.length === doc.gas.count && doc.gas.count === 1901 && gas.length === 1832);
  return {gas, ice};
}

export function nearest(rows, age) {
  let left = 0, right = rows.length - 1;
  if (!rows.length || !Number.isFinite(age)) throw Error('No age');
  while (right - left > 1) {
    const mid = (left+right) >> 1;
    if (age < rows[mid].x) right = mid;
    else left = mid;
  }
  return Math.abs(rows[left].x-age) <= Math.abs(rows[right].x-age) ? rows[left] : rows[right];
}

function integer(text, max=MAX_AGE) {
  return /^\d{1,6}$/.test(text) && Number(text) <= max ? Number(text) : null;
}

export function bounds(age, span) {
  const older = clamp(Math.round(age + span/2), span, MAX_AGE);
  return {older, span, younger:older-span};
}

export function settings(query) {
  const p = new URLSearchParams(query);
  const age = integer(p.get('age')) ?? 21000;
  const pin = integer(p.get('pin'));
  const span = SPANS.includes(integer(p.get('span'))) ? Number(p.get('span')) : MAX_AGE;
  const limit = integer(p.get('older'));
  const range = limit !== null && limit >= span && age <= limit && age >= limit-span
    ? {older:limit, span, younger:limit-span} : bounds(age, span);
  return {age, pin, range};
}

export function address({age, pin, range}) {
  const p = new URLSearchParams({age});
  if (pin !== null) p.set('pin',pin);
  if (range.span < MAX_AGE) {
    p.set('span', range.span);
    p.set('older', range.older);
  }
  return '?' + p;
}

export function files(index) {
  const names = new Set();
  const periods = Object.keys(index.latest).sort();
  check(periods.length > 1 && periods[0] === '1959-01');
  periods.forEach((period,i) => {
    const year = 1959+i;
    const meta = index.latest[period];
    check(period === year+'-01' && meta.file === Math.floor(year/10)+'0s.json');
    check(meta.count === 1 && /^[a-f0-9]{64}$/.test(meta.hash));
    names.add(meta.file);
  });
  return [...names];
}

export function modern(index, buckets) {
  const names = files(index);
  check(names.length === buckets.length);
  const chosen = latest(buckets.flat(), index.latest);
  check(chosen.length === Object.keys(index.latest).length);
  return chosen.map(entry => {
    const year = Number(entry.period.slice(0,4)), row = entry.rows[0];
    check(entry.rows.length === 1 && row.id === 'mlo' && Number.isFinite(row.value) && row.value > 200 &&
      entry.source === 'https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_mlo.txt');
    check(buckets[names.indexOf(index.latest[entry.period].file)].filter(e =>
      e.period === entry.period && e.hash === entry.hash).length === 1);
    return {year, value:row.value, detail:row.detail};
  });
}

export function maunaLink(first, last) {
  return '../?drawer=co2&id=mlo&from='+first+'-01&to='+last+'-01#explore';
}
