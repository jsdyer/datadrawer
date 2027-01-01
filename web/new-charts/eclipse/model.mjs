// IESO labels hours in EST. The CSV includes Toronto wall-clock starts,
// so these profiles also work in browsers outside Eastern time.
export const modes = ['solar','demand','mondays'];
export const days = [1,8,15,22,29];

export function readCSV(text) {
  const [header,...entries] = text.trim().split(/\r?\n/);
  if (header !== 'date_edt,hour_start_edt,ieso_date_est,hour_ending_est,grid_solar_mw,ontario_demand_mw')
    throw Error('Unexpected hourly columns');
  const profiles = new Map(days.map(day => [day, []]));
  for (const line of entries) {
    const [date,h,est,he,s,d,...extra] = line.split(',');
    const day = Number(date.slice(-2)), hour = Number(h);
    const profile = profiles.get(day);
    const expected = new Date(Date.UTC(2024,3,day));
    if (!profile || expected.toISOString().slice(0,10) !== date ||
        !/^\d+$/.test(h) || hour >= 24 || profile[hour] ||
        !/^\d+$/.test(s) || !/^[1-9]\d*$/.test(d) || extra.length)
      throw Error('Invalid hourly record');
    if (!hour) expected.setUTCDate(day-1);
    if (est !== expected.toISOString().slice(0,10) || he !== String(hour || 24))
      throw Error('Check EST hour');
    profile[hour] = {day,hour,solar:Number(s),demand:Number(d)};
  }
  if (entries.length !== days.length*24) throw Error('Incomplete profiles');
  return profiles;
}

export function selection(query) {
  const p = new URLSearchParams(query), day = Number(p.get('day'));
  const hour = p.get('hour');
  const view = modes.includes(p.get('view')) ? p.get('view') : 'solar';
  return {day:days.includes(day)?day:8, hour:/^([0-9]|1[0-9]|2[0-3])$/.test(hour)?Number(hour):15, view};
}

export function compare(data,{day,hour,view}) {
  const key = view === 'demand' ? 'demand' : 'solar';
  const profile = data.get(day).map(row=>row[key]);
  const peers = days.filter(other=>other!==day);
  const reference = profile.map((_,i)=>peers.reduce((sum,d)=>sum+data.get(d)[i][key],0)/peers.length);
  // Every Monday has a final hour. Use the last complete pair there.
  const first = Math.min(hour,22);
  const pairs = days.map(d=>{
    const rows=data.get(d);
    return {day:d, start:rows[first].solar, end:rows[first+1].solar,
            change:rows[first+1].solar - rows[first].solar};
  });
  const chosen = data.get(day)[hour];
  const prior = data.get(day)[hour-1];
  const delta = k=>prior?chosen[k]-prior[k]:null;
  const values = [...data.values()].flatMap(rows=>rows.map(row=>row[key]));
  const step = key==='solar'?100:1000;
  const min=key==='solar'?0:Math.floor(Math.min(...values)/step)*step;
  const max=Math.ceil(Math.max(...values)/step)*step;
  return {key,profile,reference,chosen,first,pairs,min,max,
          solarChange:delta('solar'), demandChange:delta('demand')};
}

export function clock(h) {
  return (h%12||12)+(h%24<12?' am':' pm');
}
export const amount = n=>n.toLocaleString('en-CA');
export const difference = value=>value===null?'First hour':value===0?'No change':(value>0?'+':'−')+amount(Math.abs(value))+' MW';
