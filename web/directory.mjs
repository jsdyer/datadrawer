import {el, fold} from "./shared.mjs";

const normal = value => fold(value).replaceAll("₂", "2").replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const alpha = new Intl.Collator("en-CA", {numeric:true, sensitivity:"base"});
const nameOrder = (a,b) => alpha.compare(a.name, b.name);
const amount = (n, noun) => n.toLocaleString("en-CA")+" "+noun+(n===1?"":"s");

// Build from exactly the records eligible for the unfiltered wall. A source
// that is only in the full archive must not inflate the directory's totals.
export function directoryIndex(cards) {
  const subjects = new Map(), groups = new Map();
  for (const {k, group} of cards) {
    const {topic, name, publisher} = group;
    if (!subjects.has(topic)) subjects.set(topic, {
      name:topic, text:normal(topic), count:0, groups:[]
    });
    const subject = subjects.get(topic);
    if (!groups.has(k)) {
      const collection = {key:k, topic, name, publisher, count:0,
        text:normal([topic,name,publisher].join(" "))};
      groups.set(k,collection);
      subject.groups.push(collection);
    }
    groups.get(k).count++;
    subject.count++;
  }
  for (const subject of subjects.values()) {
    subject.groups.sort(nameOrder);
    // Short examples make even an unfamiliar category easy to recognise.
    subject.examples = subject.groups.map(g=>g.name)
      .sort((a,b)=>a.length-b.length).slice(0,2).join(" · ");
  }
  return {
    subjects:[...subjects.values()].sort((a,b)=>(a.name==="Other")-(b.name==="Other") || nameOrder(a,b)),
    groups:[...groups.values()].sort(nameOrder), count:cards.length
  };
}

export function directoryMatches(index, subject, query) {
  const terms=normal(query).split(" ").filter(Boolean);
  const matches = item => terms.every(word=>item.text.includes(word));
  return {
    subjects:subject ? [] : index.subjects.filter(matches),
    groups:subject || terms.length ? (subject || index).groups.filter(matches) : []
  };
}

// One compact line drawing per subject, with a folder for future subjects.
const signs = {
  "Everyday life":"M3 10 12 3 21 10 M5 9v12h14V9 M10 21v-7h4v7",
  "Money & public life":"M3 8 12 3 21 8Z M6 11v7m6-7v7m6-7v7M3 21h18",
  "Music & film":"M9 17V6l11-3v12M9 10l11-3 M9 17a3 3 0 1 0-6 0 3 3 0 1 0 6 0 M20 15a3 3 0 1 0-6 0 3 3 0 1 0 6 0",
  "People & places":"M19 10c0 5-7 11-7 11S5 15 5 10a7 7 0 1 1 14 0 M15 10a3 3 0 1 0-6 0 3 3 0 1 0 6 0",
  "Science & research":"M8 3h8 M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3 M8 14h8",
  "Space":"M6 15a7 7 0 1 1 3 3 M5 12q-10 13 9 1T19 8",
  "Technology":"M6 6h12v12H6z M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3M18 9h3m-3 6h3 M10 10h4v4h-4Z",
  "Travel":"M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18 M3 12h18M12 3q-8 9 0 18 8-9 0-18",
  "Weather & nature":"M6 19a4 4 0 0 1-1-8 6 6 0 0 1 12 0 4 4 0 0 1 0 8Z"
};
function sign(name) {
  const ns="http://www.w3.org/2000/svg";
  const icon=document.createElementNS(ns,"svg"), path=document.createElementNS(ns,"path");
  icon.setAttribute("viewBox","0 0 24 24");
  icon.setAttribute("aria-hidden","true");
  path.setAttribute("d",Object.hasOwn(signs,name) ? signs[name] : "M3 5h7l2 3h9v11H3Z M3 11h18");
  icon.append(path);
  return icon;
}
function button(text, cls, action) {
  const b=el("button",text,cls);
  b.type="button";
  b.addEventListener("click",action);
  return b;
}

export function setupDirectory(cards, onChoose) {
  const trigger=document.getElementById("browseIndex");
  if (!trigger) return;
  const drawer=el("dialog");
  drawer.id="chartDirectory";
  drawer.setAttribute("aria-labelledby","directoryTitle");
  trigger.setAttribute("aria-haspopup","dialog");
  trigger.setAttribute("aria-controls",drawer.id);
  const head=el("div",null,"dd-head");
  const heading=el("h2","Browse subjects");
  heading.id="directoryTitle";
  heading.tabIndex=-1;
  const close=button("×","dd-close",()=>drawer.close());
  close.setAttribute("aria-label","Close directory");
  const count=el("p",null,"dd-count");
  const field=el("input");
  field.id="directoryQuery";
  field.type="search";
  field.autocomplete="off";
  field.setAttribute("aria-label","Search subjects, collections and publishers");
  const search=el("div",null,"dd-search");
  search.append(field);
  head.append(heading,close,count,search);
  const actions=el("div",null,"dd-actions");
  const status=el("div",null,"dd-status");
  status.setAttribute("role","status");
  const scroll=el("div",null,"dd-scroll"), rows=el("div",null,"dd-rows");
  scroll.append(status,rows);
  drawer.append(head,actions,scroll);
  document.body.append(drawer);

  let index, subject, previousQuery, previousScroll;
  function choose(filters) {
    drawer.close();
    onChoose(filters);
  }
  function browse(item) {
    previousQuery=field.value;
    previousScroll=scroll.scrollTop;
    subject=item;
    field.value="";
    render();
    actions.querySelector("button").focus({preventScroll:true});
  }
  function back() {
    const previous=subject;
    subject=null;
    field.value=previousQuery;
    render();
    scroll.scrollTop=previousScroll;
    rows.querySelectorAll(".dd-subject")[directoryMatches(index,null,previousQuery)
      .subjects.indexOf(previous)]?.focus({preventScroll:true});
  }
  function render() {
    const results=directoryMatches(index,subject,field.value);
    const searching=!!normal(field.value);
    const source=subject || index;
    heading.textContent=subject?.name || "Browse subjects";
    count.textContent=[amount(source.count,"chart"), amount(source.groups.length,"collection"),
      ...(!subject ? [amount(index.subjects.length,"subject")] : [])].join("  ·  ");
    field.placeholder=subject ? "Collection or publisher" : "Topic, name or publisher";
    actions.hidden=!subject;
    if (subject) actions.replaceChildren(
      button("← All subjects","dd-back",back),
      button("See all "+amount(subject.count,"chart")+" →","dd-apply",()=>choose({topic:subject.name}))
    );
    const content=document.createDocumentFragment();
    if (results.subjects.length) {
      const tiles=el("div",null,"dd-tiles");
      for (const item of results.subjects) {
        const tile=button(null,"dd-subject",()=>browse(item));
        tile.append(sign(item.name),el("strong",item.name),
          el("small",amount(item.count,"chart")+" · "+amount(item.groups.length,"collection")),
          el("span",item.examples,"dd-examples"));
        tiles.append(tile);
      }
      content.append(tiles);
    }
    if (results.groups.length) {
      if (results.subjects.length) content.append(el("h3","Collections"));
      for(const g of results.groups) {
        const row=button(null,"dd-collection",()=>choose({group:g.key}));
        const label=el("span");
        label.append(el("strong",g.name), el("small",g.publisher));
        if (!subject) label.prepend(el("span",g.topic,"dd-topic"));
        row.append(label,el("span",amount(g.count,"chart"),"dd-number"));
        content.append(row);
      }
    }
    let info;
    if (!results.groups.length && !results.subjects.length) {
      info="No matches. Try a shorter name or a different publisher.";
      content.append(button("Clear search","dd-back",()=>{
        field.value="";
        render();
        field.focus();
      }));
    } else if (searching) {
      info=[results.subjects.length && amount(results.subjects.length,"subject"),
        results.groups.length && amount(results.groups.length,"collection")].filter(Boolean).join(" · ");
    } else {
      info=subject ? "Choose a collection to see its charts." : "Choose a subject to explore its collections.";
    }
    status.textContent=info;
    rows.replaceChildren(content);
    scroll.scrollTop=0;
  }
  field.addEventListener("input",render);
  field.addEventListener("keydown",event=>{
    if (!event.isComposing && ["Enter","ArrowDown"].includes(event.key)){
      event.preventDefault();
      rows.querySelector("button")?.focus();
    }
  });
  // Keep the native focus trap and Escape behaviour, including on small screens.
  drawer.addEventListener("click",event=>{
    if(event.target===drawer && event.clientX<drawer.getBoundingClientRect().left) drawer.close();
  });
  trigger.addEventListener("click",()=>{
    index ??= directoryIndex(cards);
    subject=null;
    field.value="";
    render();
    drawer.showModal();
    // Hidden dialogs retain their old scroll position in some browsers.
    scroll.scrollTop=0;
    heading.focus({preventScroll:true});
  });
  trigger.disabled=false;
}
