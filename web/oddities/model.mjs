// The generated CSV has a restricted alphabet (validated IDs and ISO dates).
export function dates(csv) {
  const [header, ...rows] = csv.trimEnd().split(/\r?\n/);
  if (header !== "permitnumber,issuedate_november_copy,issuedate_city_2027-01-01" || !rows.length) {
    throw new Error("Unexpected permit comparison");
  }
  return rows.map(line => {
    if (!/^[A-Z0-9-]+,\d{4}-\d\d-\d\d,\d{4}-\d\d-\d\d$/.test(line)) throw new Error("Bad row");
    return line.split(",");
  });
}

export function filterDates(rows, input, where) {
  const key = input.trim().toUpperCase();
  return rows.filter(([id, a, b]) => {
    if (!id.includes(key)) return false;
    switch (where) {
      case "month": return a.slice(0,7) !== b.slice(0,7);
      case "year": return a.slice(0,4) !== b.slice(0,4);
      case "same": return a.slice(0,7) === b.slice(0,7);
      case "earlier": return b < a;
      case "later": return b > a;
      default: return true;
    }
  });
}
