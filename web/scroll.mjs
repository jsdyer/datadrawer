import { $, el } from "./shared.mjs";

// Leave lightweight, measured spaces behind. Only nearby charts retain images,
// data, listeners or requests. A focused card stays usable for keyboard readers.
export function mountStream(order, fill, restart, state = {}) {
  const grid = $("prints"),
    more = $("loadMore"),
    pause = $("pauseStream"),
    end = $("streamEnd");
  const capacity = 6,
    able = "IntersectionObserver" in window;
  const dates = new Map(Object.entries(state.dates || {}));
  const sizes = new Map(state.sizes || []);
  const active = new Map();
  let count = 0,
    paused = !!state.paused,
    closed = false,
    timer,
    near,
    bottom;
  const anchor = Math.max(
    0,
    order.findIndex((c) => c.slug === state.anchor),
  );
  function unload(a) {
    const ctrl = active.get(a);
    if (!ctrl || a.contains(document.activeElement)) return;
    const h = a.getBoundingClientRect().height;
    sizes.set(+a.dataset.index, Math.round(h));
    a.style.height = h + "px";
    ctrl.abort();
    active.delete(a);
    placeholder(a);
  }
  function placeholder(a) {
    const c = order[+a.dataset.index];
    const button = el("button", "Show " + c.title, "placeholder");
    button.onclick = () => {
      a.focus();
      hydrate(a);
    };
    a.replaceChildren(button);
  }
  function hydrate(a) {
    if (closed || active.has(a)) return;
    const ctrl = new AbortController();
    active.set(a, ctrl);
    const c = order[+a.dataset.index];
    a.replaceChildren(el("p", "Loading " + c.title + "…", "ink"));
    fill(a, c, {
      signal: ctrl.signal,
      date: dates.get(c.slug),
      select: (t) => {
        dates.set(c.slug, t);
        track();
      },
      next: advance,
    }).finally(() => {
      if (!ctrl.signal.aborted) a.style.height = "";
    });
  }
  function current() {
    let lo = 0,
      hi = count;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (grid.children[mid].getBoundingClientRect().bottom < 80) lo = mid + 1;
      else hi = mid;
    }
    return Math.min(lo, count - 1);
  }
  function remember(opened) {
    if (closed || !count) return;
    const i = opened ? +opened.dataset.index : current(),
      a = grid.children[i];
    const top = Math.round(a.getBoundingClientRect().top);
    const recent = order.slice(Math.max(0, i - 12), i + 13);
    const heights = [];
    for (let j = Math.max(0, i - 12); j < Math.min(count, i + 13); j++)
      heights.push([
        j,
        Math.round(grid.children[j].getBoundingClientRect().height),
      ]);
    history.replaceState(
      {
        ...history.state,
        anchor: a.dataset.slug,
        // A title near the bottom can share the screen with the preceding
        // card. On Back, leave room to see the chart the reader actually opened.
        top: opened ? Math.min(top, Math.round(innerHeight / 4)) : top,
        paused,
        count,
        sizes: heights,
        dates: Object.fromEntries(
          recent.map((c) => [c.slug, dates.get(c.slug)]),
        ),
      },
      "",
    );
  }
  function releaseFocus(e) {
    const a = e.target.closest("article");
    if (!a || !active.has(a)) return;
    queueMicrotask(() => {
      const box = a.getBoundingClientRect();
      if (
        !closed &&
        able &&
        (box.bottom < -1250 || box.top > innerHeight + 1250)
      )
        unload(a);
    });
  }
  function track() {
    if (closed || !count) return;
    $("position").textContent =
      (current() + 1).toLocaleString() + " / " + order.length.toLocaleString();
    clearTimeout(timer);
    timer = setTimeout(remember, 180);
  }
  function controls() {
    more.hidden = count >= order.length;
    more.textContent = "Load more charts ↓";
    end.hidden = !order.length || count < order.length;
    pause.hidden = !able || !order.length;
    pause.textContent = paused ? "Resume scroll" : "Pause scroll";
    pause.setAttribute("aria-pressed", String(paused));
  }
  function add(limit = count + capacity) {
    for (; count < Math.min(limit, order.length); count++) {
      const c = order[count],
        a = el("article", null, "printCard");
      a.dataset.slug = c.slug;
      a.dataset.index = count;
      a.setAttribute(
        "aria-label",
        "Chart " + (count + 1) + " of " + order.length,
      );
      a.tabIndex = -1;
      a.style.height =
        (sizes.get(count) || Math.min(innerWidth * 0.48 + 500, 865)) + "px";
      placeholder(a);
      grid.append(a);
      if (near) near.observe(a);
      else hydrate(a);
    }
    controls();
    track();
    // A fast scroll can reach the new end before the observer ever sees
    // the button leave its margin. Request a fresh intersection for this batch.
    if (bottom && !paused) {
      bottom.unobserve(more);
      if (!more.hidden) bottom.observe(more);
    }
  }
  function advance(i) {
    if (i >= order.length) {
      $("restartStream").focus();
      return;
    }
    if (i >= count) add();
    const a = grid.children[i];
    hydrate(a);
    a.focus({ preventScroll: true });
    a.scrollIntoView({ block: "start" });
  }
  if (able) {
    near = new IntersectionObserver(
      (entries) => {
        if (closed) return;
        for (const e of entries)
          if (e.isIntersecting) hydrate(e.target);
          else unload(e.target);
      },
      { rootMargin: "1250px 0px" },
    );
    bottom = new IntersectionObserver(
      (entries) => {
        if (
          !closed &&
          !paused &&
          count < order.length &&
          entries.some((e) => e.isIntersecting)
        )
          add();
      },
      { rootMargin: "1000px 0px" },
    );
  }
  more.onclick = () => advance(count);
  pause.onclick = () => {
    paused = !paused;
    controls();
    remember();
    if (bottom) {
      bottom.disconnect();
      if (!paused) bottom.observe(more);
    }
  };
  $("restartStream").onclick = restart;
  add(able ? Math.max(capacity, anchor + 2, state.count || 0) : capacity);
  if (state.anchor && order[anchor]?.slug === state.anchor && able) {
    const a = grid.children[anchor];
    hydrate(a);
    window.scrollBy(0, a.getBoundingClientRect().top - state.top);
  }
  // Save synchronously before following a link, even during a fast scroll.
  function leaving(e) {
    const link = e.target.closest("a");
    if (!link) return;
    clearTimeout(timer);
    remember(link.closest("h2") && link.closest("#prints > article[data-index]"));
  }
  grid.addEventListener("focusout", releaseFocus);
  document.addEventListener("click", leaving, true);
  window.addEventListener("scroll", track, { passive: true });
  track();
  return () => {
    closed = true;
    clearTimeout(timer);
    grid.removeEventListener("focusout", releaseFocus);
    document.removeEventListener("click", leaving, true);
    window.removeEventListener("scroll", track);
    near?.disconnect();
    bottom?.disconnect();
    for (const ctrl of active.values()) ctrl.abort();
    end.hidden = true;
  };
}
