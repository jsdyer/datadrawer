import {category,change,cropLink,full,label,monthNames,seriesLink,toCSV,trend,unitName,validate} from './model.mjs';

const $=id=>document.getElementById(id);
const el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text});
const pressed=(node,on)=>node.setAttribute('aria-pressed',String(on));
const read=async name=>{
  const r=await fetch('../data/railfreight/'+name+'.json');
  if(!r.ok)throw Error();
  return r.json();
};
function init(d,index){
  const params=new URLSearchParams(location.search);
  const commodity=$('commodity'),unit=$('unit'),month=$('month');
  const groups=new Map();
  for(const [name,i] of Object.entries(d.series).map(([k,v])=>[v.name,Number(k)]).sort((a,b)=>a[0].localeCompare(b[0],'en'))){
    const group=category(i);
    if(!groups.has(group)){
      const opt=document.createElement('optgroup');opt.label=group;groups.set(group,opt);commodity.append(opt);
    }
    groups.get(group).append(new Option(name,i));
  }
  for(const p of [...d.dates].reverse())month.add(new Option(label(p),p));
  const id=params.get('commodity');
  commodity.value=Object.hasOwn(d.series,id)?id:'3';
  unit.value=params.get('unit')==='cars'?'cars':'tonnes';
  month.value=d.dates.includes(params.get('month'))?params.get('month'):d.dates.at(-1);
  $('coverage').textContent=label(d.dates[0])+' to '+label(d.dates.at(-1))+' · '+full(d.dates.length)+' months · Checked '+index.checked.slice(0,10)+' UTC.';
  let playing=false,previous=null;
  function quiz(){
    const data=d.series[commodity.value];
    const years=Array.from(new Set(d.dates.map(x=>x.slice(0,4))));
    const candidates=years.map(year=>trend(d,commodity.value,unit.value,year))
      .filter(v=>v.full&&v.peaks.length===1);
    const available=candidates.filter(v=>v.peaks[0]!==previous);
    const pick=available[Math.floor(Math.random()*available.length)]||candidates[0];
    $('choices').replaceChildren();
    $('openAnswer').hidden=true;
    $('another').hidden=candidates.length<2;
    $('answer').textContent='';
    if(!pick){
      $('question').textContent='No complete year has a single peak. Try another commodity.';
      return;
    }
    const best=pick.peaks[0];previous=best;
    $('question').textContent=data.name+' · Which month led '+best.slice(0,4)+' in '+unitName(unit.value)+'?';
    pick.rows.forEach((r,i)=>{
      const b=el('button',monthNames[i].slice(0,3));
      b.setAttribute('aria-label',monthNames[i]);
      b.onclick=()=>{
        const correct=r.date===best;
        for(const [j,node] of Array.from($('choices').children).entries()){
          node.disabled=true;
          node.className=pick.rows[j].date===best?'correct':node===b?'miss':'';
        }
        $('answer').textContent=(correct?'Correct! ':label(r.date)+' had '+full(r.total)+'. ')+label(best)+' led with '+full(pick.top)+' '+unitName(unit.value)+'.';
        $('openAnswer').hidden=false;
        $('openAnswer').onclick=()=>{month.value=best;mode(false)};
      };
      $('choices').append(b);
    });
  }
  function render(){
    const id=commodity.value,selected=month.value,item=d.series[id];
    $('unit').querySelector('[value="cars"]').disabled=!item.cars;
    if(!item.cars)unit.value='tonnes';
    const u=unit.value;
    $('scope').textContent=category(Number(id))+' · '+(item.cars?'Tonnes and rail cars available.':'Only tonnes shown for this series.');
    const p=new URLSearchParams({commodity:id,unit:u,month:selected});
    if(playing)p.set('play','1');
    history.replaceState(null,'','?'+p);
    if(playing){quiz();return}
    const n=d.dates.indexOf(selected),[total,east,west]=item[u][n];
    $('when').textContent=label(selected)+' · '+item.name+' · Canada';
    $('headline').textContent=total===null?'Suppressed by Statistics Canada':full(total)+' '+unitName(u);
    $('difference').textContent=change(total,item[u][n-12]?.[0]);
    for(const [key,value] of [['east',east],['west',west]]){
      $(key).textContent=full(value)+(value!=null&&total>0?' ('+(value/total*100).toFixed(1)+'%)':'');
    }
    $('balance').hidden=!(total>0&&east!=null&&west!=null);
    if(!$('balance').hidden)$('balance').style.setProperty('--e',east/total*100+'%');
    const year=selected.slice(0,4),v=trend(d,id,u,year);
    $('trendTitle').textContent='Canada · '+year+' vs '+(year-1);
    $('peak').textContent=v.top==null?'No published amounts this year.':
      v.peaks.length===v.rows.length&&v.peaks.length>1?'All published months have the same amount.':
      (v.full?'Peak month':'Highest month')+(v.peaks.length>1?'s':'')+(v.full?'':' reported so far')+' · '+
      v.peaks.map(date=>monthNames[Number(date.slice(5))-1]).join(', ')+' · '+full(v.top)+' '+unitName(u);
    $('caption').textContent='Select a month for the division split. Amounts in '+unitName(u)+'.';
    const heads=$('months').closest('table').querySelectorAll('thead th');
    heads[1].textContent=year;heads[2].textContent=Number(year)-1;
    $('months').replaceChildren(...v.rows.map((r,j)=>{
      const tr=el('tr',''),th=el('th',''),choose=el('button',monthNames[j].slice(0,3));
      th.scope='row';pressed(choose,r.date===selected);
      choose.setAttribute('aria-label','Compare divisions for '+label(r.date));
      choose.onclick=()=>{month.value=r.date;render();$('headline').focus({preventScroll:true});$('when').scrollIntoView({block:'start'})};
      th.append(choose);tr.append(th);
      for(const x of [r.total,r.prior]){
        const td=el('td',full(x)),bar=el('span','');
        bar.style.width=(v.scale>0&&x!=null?100*x/v.scale:0)+'%';
        td.append(bar);tr.append(td);
      }
      return tr;
    }));
    $('scale').textContent=(v.scale>0?'Each bar runs from zero to a shared scale of '+full(v.scale)+' '+unitName(u)+'. ':'')+
      'Dashes show missing or suppressed figures. '+(v.rows.length<12?'This year ends in the last available month.':'');
    const crop=cropLink(id,selected);
    $('cropBox').hidden=!crop;
    if(crop){
      $('cropText').textContent=label(selected)+' falls in the '+crop.year+' Western crop year. '+
        (crop.supported?'Compare '+crop.crop.toLowerCase()+' deliveries for that year.':'That year is outside the linked 2006–07 to 2024–25 edition. Open the latest available crop year instead.');
      $('crop').textContent='Open '+crop.crop.toLowerCase()+' in Prairie Grain →';
      $('crop').href=crop.href;
    }
    $('timeline').href=seriesLink(id,selected);
    $('timeline').textContent='Compare division tonnage from 1999 →';
    $('share').href='?'+p;
    $('export').onclick=()=>{
      const a=el('a',''),url=URL.createObjectURL(new Blob([toCSV(d,id,u)],{type:'text/csv;charset=utf-8'}));
      a.href=url;a.download='rail-'+id+'-'+u+'.csv';a.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    };
  }
  function mode(on){
    playing=on;pressed($('play'),playing);pressed($('explore'),!playing);
    $('analysis').hidden=$('period').hidden=playing;$('challenge').hidden=!playing;render();
  }
  commodity.onchange=unit.onchange=month.onchange=render;
  $('play').onclick=()=>mode(true);$('explore').onclick=()=>mode(false);
  $('another').onclick=quiz;
  $('headline').tabIndex=-1;
  mode(params.get('play')==='1');
  $('loading').hidden=!index.errors?.length;
  if(index.errors?.length)$('loading').textContent='The latest check failed. Showing the last verified figures from '+index.checked.slice(0,10)+'.';
  $('lab').hidden=false;
}
Promise.all([read('seasons'),read('index')]).then(([data,index])=>{
  validate(data);
  if(data.dates.join(',')!==Object.keys(index.latest).sort().join(','))throw Error();
  init(data,index);
}).catch(()=>{$('loading').textContent='The saved railway readings could not be checked. Reload or open the source tables below.'});
