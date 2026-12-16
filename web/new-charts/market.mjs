const section = document.getElementById('alberta-market');
const output = section.querySelector('output'), select=section.querySelector('select');
const xmlns='http://www.w3.org/2000/svg';
const dollars = new Intl.NumberFormat('en-CA',{style:'currency',currency:'CAD'});
function draw(tag,attrs,text='') {
  const node=document.createElementNS(xmlns,tag);
  for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v);
  node.textContent=text;return node;
}
async function openMarket(){
  const response=await fetch('/gridpulse/market-data/captures/aeso.json',{credentials:'omit'});
  if(!response.ok)throw Error();
  const data=await response.json();
  const table=data.tables.find(t=>t.headers.join('|')==='Alberta date|Mean (CAD/MWh)|Lowest (CAD/MWh)|Highest (CAD/MWh)');
  if(!table?.rows?.length || !table.rows.every(([d,m,l,h])=>/^\d{4}-\d{2}-\d{2}$/.test(d)&&[m,l,h].every(Number.isFinite)&&l<=m&&m<=h))throw Error();
  const rows=table.rows;
  const svg=section.querySelector('svg'),low=Math.min(0,...rows.map(r=>r[2])),high=Math.max(0,...rows.map(r=>r[3]));
  const y=n=>150-(n-low)*128/(high-low||1),x=i=>54+(i+.5)*354/rows.length;
  for(const tick of [low,(high+low)/2,high]){
    svg.append(draw('line',{x1:55,x2:407,y1:y(tick),y2:y(tick),stroke:'#adc2c4'}),draw('text',{x:50,y:y(tick)+4,'text-anchor':'end'},Math.round(tick).toLocaleString('en-CA')));
  }
  rows.forEach(([date,avg,min,max],i)=>{
    select.add(new Option(date,String(i)));
    const group=draw('g',{});group.append(draw('title',{},date+', mean '+dollars.format(avg)+' per MWh'));
    group.append(draw('line',{x1:x(i),x2:x(i),y1:y(max),y2:y(min),stroke:'#46787c','stroke-width':5,'stroke-linecap':'round'}),
      draw('circle',{cx:x(i),cy:y(avg),r:5,fill:'#9e3c21',stroke:'white','stroke-width':1.5}),
      draw('rect',{x:x(i)-18,y:13,width:36,height:140,fill:'transparent'}));
    group.addEventListener('click',()=>{select.selectedIndex=i;read();});svg.append(group);
    if(i===0||i===rows.length-1)svg.append(draw('text',{x:x(i),y:175,'text-anchor':'middle'},date.slice(5)));
  });
  function read(){
    const [date,mean,min,max]=rows[select.selectedIndex];
    output.textContent=date+' · Mean '+dollars.format(mean)+', low '+dollars.format(min)+', high '+dollars.format(max)+' per MWh.';
    const detail=section.querySelector('[data-grid-day]');
    detail.href='https://coolcode.ca/gridpulse/market-data/?date='+encodeURIComponent(date)+'#daily-prices';
    detail.textContent='See '+date+' in Grid Pulse';
  }
  section.querySelector('.market-controls').hidden=false;svg.hidden=false;
  select.onchange=read;select.selectedIndex=rows.length-1;read();
}
openMarket().catch(()=>{output.textContent='The seven-day capture could not load. Follow the Grid Pulse source link for the latest figures.';});
