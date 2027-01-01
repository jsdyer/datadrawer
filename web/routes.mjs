// A date is eligible only if the verified archive has two or more editions.
const periods = /* period index */ {};
const commodities = {
  CU:["copper"], NI:["nickel"], FE:["iron"], AL:["aluminum"],
  152:["copper","152"], 322:["copper","322"], 153:["nickel","153"],
  323:["nickel","323"], 151:["iron","151"], 321:["aluminum","321"]
};
export function exhibits(k, id, t, from, dates=periods) {
  const links=[];
  function add(label,path,params={}) {
    const q=new URLSearchParams(params).toString();
    links.push([label,"./"+path+"/"+(q ? "?"+q : "")]);
  }
  if(Object.hasOwn(dates,k) && dates[k].includes(t))
    add("Compare saved editions","revisions",{drawer:k,period:t,id});
  if(k==="eclipse") add("Follow Ontario’s eclipse on the power grid","new-charts/eclipse");
  const year=t.slice(0,4);
  if(k==="caemissions") add("Compare seven sectors","emissions",{id,to:year,...(from<t?{from:from.slice(0,4)}:{})});
  if(k==="dayclock") add("Compare two clocks","life-in-minutes");
  if(k==="socialtime"||k==="dayminutes") add("Explore survey results","life-in-minutes",{id,view:k==="socialtime"?"alone":"minutes"});
  if(k==="co2") add("Go back 800,000 years","deep-climate",{year});
  if(k==="debtservice") add("Break down debt payments","debt-service",{id,to:t,...(from<t?{from}:{})});
  if(k==="railfreight" && /^(ca|ea|we)\d+$/.test(id)) add("Explore the freight seasons","rail-freight",{commodity:String(+id.slice(2)),month:t});
  if(k==="cametals"||k==="camineraltrade"){
    const code=k==="camineraltrade"?id.slice(1):id;
    if(Object.hasOwn(commodities,code)){
      const [metal,form]=commodities[code];
      add("Compare production and trade","minerals",{metal,month:t,...(form?{form}:{})});
    }else add("Explore four metals","minerals");
  }
  if(k==="onbuildingenergy"||k==="onbuildingghg") add("Compare individual properties","building-energy",{type:id,year,metric:k==="onbuildingenergy"?"energy":"ghg"});
  if(k==="measures") add("See how many devices were checked","measurement",{sector:id,year});
  if(["wastedisposal","wastediversion","wastesectors","wasteearlier"].includes(k))
    add("Compare disposal and diversion","waste",{year,id});
  return links;
}
