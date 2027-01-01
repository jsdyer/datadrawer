// Download the same public history for every lookup. Never send the search term.
let saved;
export function trail(log, permit) {
  if (log.version !== 1 || !log.editions?.length) throw new Error("Missing permit history");
  const id = permit.trim().toUpperCase();
  const events = [];
  for (const { observed, changes } of log.editions) {
    const change = changes.find(([number]) => number === id);
    if (change) events.push({ observed, issuedate: change[1], area: change[2] });
  }
  return events;
}

async function loadLog() {
  const response = await fetch(new URL("../data/vanpermits/permit-log.json", import.meta.url));
  if (!response.ok) throw new Error("Permit history unavailable");
  return response.json();
}

export async function lookup(permit) {
  saved ??= loadLog();
  try {
    return trail(await saved, permit);
  } catch (error) {
    saved = undefined;
    throw error;
  }
}
