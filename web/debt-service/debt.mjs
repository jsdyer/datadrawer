import { $, download, el, get, select, svg } from '../shared.mjs';
import { csv } from '../model.mjs';
import { files, historyRows, measures, quarter, selection, dollars, movement, links, feed } from './model.mjs';

const green='#17574e', coral='#a44224';
const text=(x,y,v,anchor='middle')=>svg('text',{x,y,'text-anchor':anchor,'font-size':12,fill:'#415d55'},v);
const line=(x1,y1,x2,y2,stroke='#ccd9cc')=>svg('line',{x1,y1,x2,y2,stroke});
const money=n=>'$'+n.toLocaleString('en-CA')+' million';

function chart(rows,{first,last,id}){
  const node=$('plot'), w=Math.max(205,node.clientWidth), h=206;
  const values=rows.map(r=>r.byID[id].value), low=Math.min(...values), high=Math.max(...values);
  const bottom=Math.floor(low-.1),top=Math.ceil(high+.1),size=values.length;
  const x=i=>40+i/(size-1)*(w-54), y=v=>17+(top-v)/(top-bottom)*(h-48);
  node.setAttribute('viewBox','0 0 '+w+' '+h);
  node.setAttribute('aria-label',measures[id][0]+', share of income. '+$('history').textContent);
  node.replaceChildren(svg('rect',{x:x(first),y:17,width:x(last)-x(first),height:h-48,fill:'#deede3'}));
  const step=Math.ceil((top-bottom)/5);
  for(let v=bottom;v<=top;v+=step)node.append(line(40,y(v),w-14,y(v)),text(34,y(v)+4,v+'%','end'));
  for(let i=0;i<size;i+=40){
    if(x(size-1)-x(i)>=55 && (i===0 || w>=360 || i%80===0))node.append(text(x(i),h-6,rows[i].period.slice(0,4)));
  }
  node.append(text(x(size-1),h-6,rows.at(-1).period.slice(0,4),'end'));
  const d=values.map((v,i)=>(i?'L':'M')+x(i).toFixed(2)+' '+y(v).toFixed(2)).join(' ');
  node.append(svg('path',{d,fill:'none',stroke:green,'stroke-width':'2','stroke-linejoin':'round'}));
  for(const [i,stroke] of [[first,coral],[last,green]]){
    node.append(line(x(i),17,x(i),h-31,stroke),
      svg('circle',{cx:x(i),cy:y(values[i]),fill:stroke,stroke:'white','stroke-width':1.6,r:5}));
  }
}

function start(index,rows){
  const view=selection(rows,location.search);
  const labels=rows.map(r=>quarter(r.period));
  const dateOptions=rows.map((r,i)=>[r.period,labels[i]]);
  const entries=Object.entries(measures);
  $('loading').hidden=true;$('ready').hidden=false;
  select('measure',entries.map(([id,[title]])=>[id,title]),view.id);
  select('from',dateOptions.slice(0,-1),rows[view.first].period);
  select('to',dateOptions.slice(1),rows[view.last].period);
  const coverage=labels[0]+' – '+labels.at(-1);
  $('coverage').textContent=coverage+' · '+rows.length+' quarters';
  $('checked').textContent='Last successful check '+index.checked.slice(0,10)+'. Historical estimates may be revised.'+
    (index.errors?.length?' A newer check failed. This page uses the earlier verified figures.':'');
  $('credit').textContent='Adapted from Statistics Canada, Debt service indicators of households, national balance sheet accounts, Table 11-10-0065-01, '+coverage+'. This does not constitute an endorsement by Statistics Canada of this product.';
  const cells=entries.map(([key,[name]],i)=>{
    const tr=el('tr'),th=el('th'),button=el('button',name);
    th.scope='row';th.append(button);
    if(i===0 || i===3)tr.className='group';
    button.onclick=()=>{
      view.id=key;render(true);
      $('measure').focus();
      $('measure').scrollIntoView({block:'center'});
    };
    const values=[el('td'),el('td'),el('td')];
    tr.append(th,...values);
    $('table').append(tr);
    return {key,button,values};
  });
  function render(sync){
    const {first,last,id}=view, earlier=rows[first].byID[id], later=rows[last].byID[id];
    const [title,,explain]=measures[id], urls=links(rows,view);
    if(sync)history.replaceState(null,'',urls.page);
    $('copied').textContent='';
    $('measure').value=id;
    $('from').value=rows[first].period;
    $('to').value=rows[last].period;
    // Keep both menus useful. Changing a date onto or past its neighbour
    // moves the other date to the closest valid adjacent quarter.
    $('caption').textContent=labels[last]+' · '+title;
    $('total').textContent=dollars(later.value);
    $('change').textContent=movement(earlier.value,later.value)+' than in '+labels[first];
    if(earlier.value===later.value)$('change').textContent='Unchanged since '+labels[first];
    $('earlier').textContent=labels[first]+' · '+dollars(earlier.value)+' per $100';
    $('explain').textContent=explain;
    $('left-date').textContent=labels[first];
    $('right-date').textContent=labels[last];
    $('first-mark').textContent=labels[first]+' · '+earlier.value.toFixed(2)+'%';
    $('last-mark').textContent=labels[last]+' · '+later.value.toFixed(2)+'%';
    const series=rows.map(r=>r.byID[id].value), low=Math.min(...series), high=Math.max(...series);
    $('history').textContent='Since 1990, the share ranged from '+low.toFixed(2)+'% ('+labels[series.indexOf(low)]+') to '+high.toFixed(2)+'% ('+labels[series.indexOf(high)]+').';
    $('archive').href=urls.archive;
    $('math').textContent='In '+labels[last]+', '+title.toLowerCase()+' came to '+money(later.payment_millions)+
      ' ('+later.payment_vector+'). Divide by '+money(later.income_millions)+' of disposable income before interest (v1001696803) and multiply by 100. That gives '+later.value.toFixed(2)+'% of income ('+id+'). Both amounts are annual rates in Canadian dollars.';
    for(const {key,button,values} of cells){
      const a=rows[first].byID[key].value,b=rows[last].byID[key].value;
      button.setAttribute('aria-pressed',String(key===id));
      values[0].textContent=dollars(a);values[1].textContent=dollars(b);
      values[2].textContent=(a===b?'':b>a?'+':'−')+dollars(Math.abs(b-a));
    }
    chart(rows,view);
  }
  $('measure').onchange=()=>{view.id=$('measure').value;render(true)};
  $('from').onchange=()=>{
    view.first=$('from').selectedIndex;
    view.last=Math.max(view.last,view.first+1);render(true);
  };
  $('to').onchange=()=>{
    view.last=$('to').selectedIndex+1;
    view.first=Math.min(view.first,view.last-1);render(true);
  };
  for(const b of document.querySelectorAll('[data-back]'))b.onclick=()=>{
    view.last=rows.length-1;
    view.first=b.dataset.back==='0'?0:view.last-Number(b.dataset.back);
    render(true);
  };
  $('copy').onclick=async()=>{
    const url=new URL(links(rows,view).page,location.href).href;
    try{await navigator.clipboard.writeText(url);$('copied').textContent='Link copied.'}
    catch{$('copied').textContent=url}
  };
  $('csv').onclick=()=>{
    const grid=[['quarter','quarter_start','ratio_vector','measure','percent','payment_vector','payment_millions_cad_saar',
      'income_before_interest_vector','income_millions_cad_saar','observed_utc','source','credit']];
    for(const r of rows)for(const [id] of entries){
      const v=r.byID[id];
      grid.push([quarter(r.period),r.period,id,v.name,v.value.toFixed(2),v.payment_vector,v.payment_millions,
        'v1001696803',v.income_millions,r.observed,feed,$('credit').textContent]);
    }
    download('canada-household-debt-service.csv',csv(grid),'text/csv;charset=utf-8');
  };
  render(false);
  new ResizeObserver(()=>chart(rows,view)).observe($('plot'));
}

async function load(){
  const path='../data/debtservice/';
  const index=await get(path+'index.json');
  const buckets=await Promise.all(files(index).map(f=>get(path+f)));
  start(index,historyRows(index,buckets));
}
load().catch(()=>{
  $('ready').hidden=true;$('loading').hidden=false;
  $('loading').textContent='The quarterly figures could not be verified. Reload or open the official table below.';
});
