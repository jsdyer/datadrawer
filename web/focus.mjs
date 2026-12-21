import { el, stamp } from "./shared.mjs";

function button(label, name, action) {
  const control = el("button", label);
  control.type = "button";
  control.setAttribute("aria-label", name);
  control.onclick = action;
  return control;
}

// Use the wall's own controls so links, pins, evidence and exports stay in sync.
function addReadingControls(card, bar) {
  const plot = card.querySelector(".picture");
  const slider = card.querySelector('.lower > input[type="range"]');
  if (!plot || !slider) return () => {}; // Interactive exhibits have their own controls.

  const viewport = el("div", null, "ddViewport");
  const steps = el("div", null, "ddSteps");
  const hint = el("small", "Tap the chart or use the arrow keys on the slider to select a reading.", "ddHint");
  const hover = plot.onpointermove;
  // Crossing the chart on the way to Print should never change the selection.
  plot.onpointermove = null;
  plot.before(viewport);
  viewport.append(plot);
  slider.before(steps, hint);
  const previous = button("‹ Prev", "Previous reading", () => step(-1));
  const next = button("Next ›", "Next reading", () => step(1));
  steps.append(previous, slider, next);

  function step(delta) {
    slider.stepUp(delta);
    slider.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function update() {
    previous.disabled = slider.value === slider.min;
    next.disabled = slider.value === slider.max;
    if (!viewport.classList.contains("zoomed")) return;
    const bounds = viewport.getBoundingClientRect();
    const point = plot.querySelector(".marker").getBoundingClientRect();
    viewport.scrollBy({
      left: point.left + point.width / 2 - bounds.left - bounds.width / 2,
      top: point.top + point.height / 2 - bounds.top - bounds.height / 2,
    });
  }
  const zoom = button("2× zoom", "2× zoom", () => {
    zoom.setAttribute("aria-pressed", String(viewport.classList.toggle("zoomed")));
    update();
  });
  zoom.setAttribute("aria-pressed", "false");
  bar.append(zoom);
  // Jumps and profile buttons also set the slider's accessible reading.
  const readings = new MutationObserver(update);
  readings.observe(slider, { attributeFilter: ["aria-valuetext"] });
  update();
  return () => {
    readings.disconnect();
    plot.onpointermove = hover;
    viewport.replaceWith(plot);
    steps.replaceWith(slider);
    hint.remove();
  };
}

function openChart(card, c, trigger) {
  const grid = card.parentElement;
  const slot = el("div", null, "ddSlot");
  slot.setAttribute("aria-hidden", "true");
  slot.style.height = card.getBoundingClientRect().height + "px";
  card.replaceWith(slot);

  const dialog = el("dialog", null, "ddFocus");
  dialog.setAttribute("aria-label", c.title);
  const bar = el("div", null, "ddFocusBar");
  const close = button("Close ×", "Close chart", () => dialog.close());
  close.autofocus = true;
  bar.append(el("strong", "Chart view"));
  const restore = addReadingControls(card, bar);
  bar.append(button("Print chart", "Print chart", () => window.print()), close);
  const citation = el("footer", null, "ddCitation");
  dialog.append(bar, card, citation);
  document.body.append(dialog);

  const events = new AbortController();
  const { signal } = events;
  window.addEventListener("beforeprint", () => {
    const view = card.querySelector('.actions a[href*="?card="]');
    const checked = c.group.checked && !card.querySelector(".exFoot")
      ? "Checked " + stamp(c.group.checked) + " · " : "";
    citation.textContent = "Data Drawer · " + checked + (view?.href || location.href);
  }, { signal });
  const dismiss = () => dialog.close();
  window.addEventListener("pagehide", dismiss, { signal });
  window.addEventListener("popstate", dismiss, { signal });
  // Removing a saved chart on the saved shelf rebuilds the underlying grid.
  const changes = new MutationObserver(() => {
    if (!slot.isConnected) dismiss();
  });
  changes.observe(grid, { childList: true });
  dialog.onclick = (event) => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) dismiss();
  };
  dialog.onclose = () => {
    changes.disconnect();
    events.abort();
    restore();
    if (slot.isConnected) slot.replaceWith(card);
    dialog.remove();
    const target = trigger.isConnected ? trigger : document.getElementById("savedWall");
    target?.focus({ preventScroll: true });
  };
  dialog.showModal();
}

export function attachFocus(card, c) {
  const expand = button("Expand", "Expand chart", () => openChart(card, c, expand));
  expand.className = "ddExpand";
  expand.setAttribute("aria-haspopup", "dialog");
  expand.setAttribute("aria-description", c.title);
  expand.title = "Expand or print this chart";
  card.querySelector(".caption").append(expand);
}
