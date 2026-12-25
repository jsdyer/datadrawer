// Measured in the public metadata reader on 2026-12-25. No response bodies stored.
export const samples = [
  {name:"Care Compass", body:1873250, decoded:17691416},
  {name:"Gov Tracker Census", body:864832, decoded:9510987},
];
export function sizes(files) {
  const body = files.reduce((n,file) => n + file.body, 0);
  const decoded = files.reduce((n,file) => n + file.decoded, 0);
  return {body, decoded, reduction:1-body/decoded};
}

const utcDay = 86_400_000;
const key = t => new Date(t).toISOString().slice(0,10);
const stamp = d => Date.parse(d + "T00:00:00Z");
const valid = d => typeof d === "string" && Number.isFinite(stamp(d)) && key(stamp(d)) === d;

// Use only the delayed, already published family totals. Never infer hidden groups.
export function readDays(data, now=Date.now()) {
  const days = new Map(), families = new Set();
  const cutoff = key(now - 2*utcDay);
  if (!valid(data.start) || !Array.isArray(data.days) ||
      (data.through !== null && (!valid(data.through) || data.through > cutoff))) {
    throw new Error("Unexpected archive coverage");
  }
  for (const row of data.days) {
    if (!data.through || !valid(row.day) || row.day < data.start || row.day > data.through ||
        days.has(row.day) || typeof row.sampled !== "boolean" || typeof row.partial !== "boolean" ||
        !Array.isArray(row.bots)) throw new Error("Invalid day");
    const bots = new Map();
    for (const {family, requests, bytes} of row.bots) {
      if (typeof family !== "string" || !family.trim() || family.length > 100 || bots.has(family) ||
          !Number.isSafeInteger(requests) || requests < 10) throw new Error("Invalid label");
      if (bytes == null) continue;
      if (!Number.isSafeInteger(bytes) || bytes < 0) throw new Error("Invalid byte count");
      families.add(family);
      bots.set(family, {requests, bytes, mean:bytes/requests, sampled:row.sampled, partial:row.partial});
    }
    days.set(row.day, bots);
  }
  return {days, families:[...families].sort(), start:data.start, through:data.through};
}

export function trend(archive, name, end) {
  const rows = [];
  for (let days=13; days>=0; days--) {
    const day = key(stamp(end) - days*utcDay);
    if (day >= archive.start) rows.push({day, value:archive.days.get(day)?.get(name)});
  }
  return rows;
}
