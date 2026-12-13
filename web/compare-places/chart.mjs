import {label} from './model.mjs';

const compact = new Intl.NumberFormat('en-GB', {notation:'compact',maximumSignificantDigits:3});
const svg = (tag, attrs, text='') => {
  const shape = document.createElementNS('http://www.w3.org/2000/svg',tag);
  for (const [k,v] of Object.entries(attrs)) shape.setAttribute(k,v);
  shape.textContent = text;
  return shape;
};

// Render one path per place, restarting after each gap. Use the same scale for both.
export function plot(el, series, index, percent, homes, tick=label, points=false) {
  const w = el.clientWidth, h = el.clientHeight;
  if (!w || !series.length) return;
  const rows = series.map(row => percent ? row.changes : row.amounts);
  const values = rows.flat().filter(Number.isFinite);
  const min = Math.min(0,...values), max = Math.max(0,...values);
  const approx = (max - min || 1) / 4;
  const magnitude = 10 ** Math.floor(Math.log10(approx));
  const step = magnitude * [1,2,2.5,5,10].find(s => magnitude*s >= approx);
  const bottom = Math.floor(min / step);
  const top = Math.max(bottom + 1, Math.ceil(max / step));
  const marks = Array.from({length: top-bottom+1}, (_,i) => {
    const v = compact.format((i+bottom)*step);
    return percent ? v+(points?' pp':'%') : (homes ? '£' : '') + v;
  });
  const left = Math.max(...marks.map(s => s.length))*7+12, right = w - 10;
  const x = i => left + (right-left)*i/(series.length-1);
  const y = v => 10 + (top - v/step)*(h-40)/(top-bottom);
  el.parentElement.style.setProperty('--axis', left+'px');
  el.replaceChildren();
  const text = (a,b,str,anchor) => el.append(svg('text',{x:a,y:b,fill:'#38565a','text-anchor':anchor},str));
  marks.forEach((mark,i) => {
    const v = (i+bottom)*step;
    el.append(svg('line',{x1:left,x2:right,y1:y(v),y2:y(v),stroke:v ? '#d3dfde' : '#779895'}));
    text(left-7,y(v)+4,mark,'end');
  });
  const labels = Math.max(1,Math.min(series.length-1,Math.floor((right-left)/105)));
  for (let i=0; i<=labels; i++) {
    const n = Math.round(i*(series.length-1)/labels);
    text(x(n),h-5,tick(series[n].n), i===0?'start':i===labels?'end':'middle');
  }
  el.append(svg('line',{x1:x(index),x2:x(index),y1:7,y2:h-25,stroke:'#243944','stroke-dasharray':'3 3'}));
  for (const i of [0,1]) {
    let d = '', penDown = false;
    rows.forEach((row,n) => {
      if (row[i]===null) { penDown = false; return; }
      d += (penDown ? 'L' : 'M') + x(n).toFixed(1) + ',' + y(row[i]).toFixed(1);
      penDown = true;
      if (rows[n-1]?.[i]==null && rows[n+1]?.[i]==null) d += 'h0.1';
    });
    const colour = i ? 'var(--b)' : 'var(--a)';
    el.append(svg('path',{d,fill:'none',stroke:colour,'stroke-width':'2.4','stroke-linejoin':'round',
      'stroke-linecap':'round','stroke-dasharray':i ? '6 5' : 'none'}));
    if (rows[index][i]!==null) el.append(svg('circle',{cx:x(index),cy:y(rows[index][i]),r:i?4:5,fill:colour,stroke:'white','stroke-width':1.6}));
  }
}
