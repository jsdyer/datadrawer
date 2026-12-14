import { $, el, link, svg, select } from "../shared.mjs";
import { monthLabel } from "./compare.mjs";
import { regions, sharedMonths, targets, roundFor, challengeLink, clues, limits, gap } from "./challenge-model.mjs";

const rate = v => v.toFixed(1) + "%";
const month = m => new Intl.DateTimeFormat("en-CA", {year:"numeric", month:"long", timeZone:"UTC"})
  .format(new Date(m+"-01T00:00:00Z"));
const url = params => "?" + new URLSearchParams(params);
const title = name => name.split(", ")[0];

function draw(round, guess, revealed) {
  const points = clues(round, revealed);
  const [floor, ceiling] = limits(round);
  const low = Math.min(floor, guess, ...points.map(p => p.local ?? floor));
  const high = Math.max(ceiling, guess, ...points.map(p => p.local ?? ceiling));
  const w = Math.max(258, Math.round($("game-plot").clientWidth));
  const h = w < 490 ? 200 : 282;
  const x = i => 43 + (w-61)*i/(points.length-1);
  const y = n => 16 + (high-n)/(high-low)*(h-52);
  const last = points.length-1, cut = round.index;
  const chart = svg("svg",{viewBox:"0 0 "+w+" "+h, role:"img",
    "aria-label":"Year-over-year inflation. Canada through "+month(round.end)+". "+
      round.name+" through "+month(revealed ? round.end : round.cut)+". Your guess is "+rate(guess)+". Full text in the table below."});
  const line = (x1,y1,x2,y2,stroke,extra={}) => chart.append(svg("line",{x1,y1,x2,y2,stroke,...extra}));
  chart.append(svg("rect",{x:x(cut), y:8, width:x(last)-x(cut), height:h-35, fill:"#e9efee"}));
  for (let i=0; i<=4; i++) {
    const v = low+(high-low)*i/4;
    line(43,y(v),x(last),y(v),Math.abs(v)<0.001 ? "#719994" : "#c9dbd8");
    chart.append(svg("text",{x:37,y:y(v)+4,"text-anchor":"end"},Number(v.toFixed(2))+"%"));
  }
  line(x(cut),8,x(cut),h-27,"#779792",{"stroke-dasharray":"4 4"});
  for (const [i,anchor] of [[0,"start"], [last,"end"]])
    chart.append(svg("text",{x:i ? w-4 : x(i),y:h-6,"text-anchor":anchor},monthLabel(points[i].m)));
  for (const [key, colour] of [["country","#176198"],["local","#a8400c"]]) {
    const data = points.filter(p => p[key] !== null);
    chart.append(svg("polyline",{
      points:data.map((p,i) => x(i)+","+y(p[key])).join(" "),
      stroke:colour,"stroke-width":key==="country" ? 2.6 : 3.3,
      "stroke-linejoin":"round",fill:"none","data-line":key,
    }));
    chart.append(svg("circle",{cx:x(data.length-1),cy:y(data.at(-1)[key]),r:5.3,fill:colour,stroke:"#fff","stroke-width":1.5}));
  }
  line(x(cut),y(points[cut].local),x(last),y(guess),"#243c3d",{"stroke-dasharray":"6 5","stroke-width":2.3});
  chart.append(svg("path",{ d:"M"+x(last)+" "+(y(guess)-8)+"l8 8 -8 8 -8 -8Z",fill:"none",stroke:"#243c3d","stroke-width":2.3}));
  $("game-plot").replaceChildren(chart);
}

function table(round, revealed) {
  const head = el("tr");
  for (const name of ["Month","Canada",title(round.name)]) head.append(el("th",name));
  $("game-table").replaceChildren(head);
  for (const p of clues(round, revealed)) {
    const row = el("tr");
    row.append(el("th",monthLabel(p.m)), el("td",rate(p.country)),
      el("td",p.local === null ? "Hidden" : rate(p.local)));
    $("game-table").append(row);
  }
  $("clue-label").textContent = revealed ? "Read all monthly rates" : "Read the clues as a table";
}

function choices(data, round) {
  const area = $("game-area"), end = $("game-end"), cut = $("game-cut");
  select("game-area",regions(data),round.code);
  let hidden = round.rows.length-1-round.index;
  const updateCut = () => {
    const dates = sharedMonths(data,area.value);
    const stop = dates.indexOf(end.value);
    const options = dates.slice(stop-12,stop).reverse();
    select("game-cut",options.map((m,i) => [m,monthLabel(m)+" · hide "+(i+1)+(i ? " months" : " month")]), options[hidden-1]);
  };
  const updateEnd = wanted => {
    const dates = targets(sharedMonths(data,area.value)).reverse();
    select("game-end",dates.map(m => [m,monthLabel(m)]),wanted);
    updateCut();
  };
  area.onchange = () => updateEnd(end.value);
  end.onchange = updateCut;
  cut.onchange = () => { hidden = cut.selectedIndex+1; };
  updateEnd(round.end);
  $("choose-round").onsubmit = event => {
    event.preventDefault();
    location.assign(url({challenge:area.value,end:end.value,cut:cut.value}));
  };
  const others = regions(data).filter(([code]) =>
    code !== round.code && targets(sharedMonths(data, code)).includes(round.end));
  $("another").hidden = !others.length;
  $("another").onclick = () => {
    const [code] = others[Math.floor(Math.random()*others.length)];
    location.assign(url({challenge:code,end:round.end,cut:round.cut}));
  };
}

function result(round, guess) {
  const {country, local} = round.rows.at(-1);
  const period = month(round.end);
  const prior = month((Number(round.end.slice(0,4))-1)+round.end.slice(4));
  const panel = $("game-answer"), place = title(round.name);
  const sources = el("details");
  sources.append(el("summary","Check the calculation"));
  for (const [label,point] of [[place,local],["Canada",country]]) {
    sources.append(el("p",label+" · "+point[3]+"\n"+prior+" to "+period+"\n("+point[2]+" ÷ "+point[1]+" − 1) × 100 = "+rate(point[0])));
  }
  panel.replaceChildren(
    el("h3",place+" · "+rate(local[0])),
    el("p","Prices changed by "+rate(local[0])+" from "+prior+" to "+period+". The local rate was "+gap(local[0],country[0])+" Canada’s "+rate(country[0])+"."),
    el("p",local[0] === guess ? "You got it exactly right!" : "Your guess of "+rate(guess)+" was "+gap(guess,local[0])+" the recorded rate."),
    sources,
    link("Compare both rates in "+period+" →", url({topic:"prices",a:"CAN",b:round.code,range:"all",month:round.end})+"#question"),
  );
  panel.hidden = false;
  panel.focus({preventScroll:true});
  if (panel.getBoundingClientRect().bottom > innerHeight) panel.scrollIntoView({block:"nearest"});
}

function unavailable(message, href, action) {
  $("status").replaceChildren(message+" ",link(action,href));
}

export async function startChallenge(data, params) {
  const code = params.get("challenge");
  const dates = targets(sharedMonths(data,code));
  const end = params.get("end") ?? dates.at(-1);
  const round = roundFor(data,code,end,params.get("cut"));
  document.title = "Guess local inflation | Data Drawer · CoolCode";
  document.querySelector(".head h1").textContent = "Guess local inflation";
  document.querySelector(".head p").replaceChildren("How much did prices change in a year? ",link("Back to comparisons","?topic=prices"));
  document.querySelector(".topics").remove();
  if (!round || (params.has("edition") && !(params.has("cut") && params.has("end")))) {
    unavailable("That place or time window is unavailable. A round needs 24 consecutive months for both places.",
      "?challenge=CA-HFX", "Try the latest Halifax round");
    return;
  }
  const paramsForRound = await challengeLink(round);
  if (params.has("edition") && params.get("edition") !== paramsForRound.get("edition")) {
    unavailable("The saved data for this challenge has changed. The original round is unavailable.",
      url(paramsForRound), "Play with the updated figures");
    return;
  }
  const pinned = url(paramsForRound);
  history.replaceState(null,"",pinned);
  $("game-link").href = pinned;
  $("copy-round").onclick = async () => {
    try {
      await navigator.clipboard.writeText($("game-link").href);
      $("copy-status").textContent = "Copied. Your guess stays private.";
    } catch {
      $("copy-status").textContent = "Copy the address from your browser instead.";
    }
  };
  const place = title(round.name);
  const last = round.rows[round.index].local[0];
  $("prompt").textContent = "What was "+place+"’s inflation rate in "+month(end)+"?";
  $("clue").textContent = "Canada reached "+rate(round.rows.at(-1).country[0])+" that month. "+place+" was at "+rate(last)+" in "+month(round.cut)+".";
  $("local-key").textContent = place;
  const doc = data.origins.localcpi, src = doc.sources[0];
  $("game-credit").append(
    link("Statistics Canada · Table 18-10-0004-01",src.source)," · ",link(src.terms,src.licence),
    " · Checked "+doc.checked.slice(0,10)+". "+doc.credit,
  );
  $("challenge").hidden = false;
  $("status").hidden = true;
  choices(data,round);
  table(round,false);
  const field = $("guess-rate"), slider = $("guess-slider");
  let guess = last, revealed = false;
  const [lo, hi] = limits(round);
  const paint = () => draw(round,guess,revealed);
  function update(n) {
    guess = n;
    slider.min = Math.min(n,lo);
    slider.max = Math.max(n,hi);
    slider.value = n;
    slider.setAttribute("aria-valuetext",rate(n));
    paint();
  }
  field.value = last.toFixed(1);
  update(last);
  field.oninput = () => { if (field.validity.valid) update(field.valueAsNumber); };
  slider.oninput = () => {
    field.value = slider.valueAsNumber.toFixed(1);
    update(slider.valueAsNumber);
  };
  $("guess-form").onsubmit = event => {
    event.preventDefault();
    guess = field.valueAsNumber;
    revealed = true;
    $("guess-form").hidden = true;
    result(round,guess);
    table(round,true);
    paint();
  };
  new ResizeObserver(paint).observe($("game-plot"));
}
