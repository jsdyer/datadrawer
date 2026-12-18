// Exact overlap between StatCan table 18-10-0004-01 and the public Release Receipt watchlist.
// A city or a spending category cannot stand in for the provincial all-items index.
export const vectors = {
  "CA-AB": "41692327",
  "CA-BC": "41692462",
  "CA-MB": "41692055",
  "CA-NB": "41691648",
  "CA-NL": "41691244",
  "CA-NS": "41691513",
  "CA-ON": "41691919",
  "CA-PE": "41691379",
  "CA-QC": "41691783",
  "CA-SK": "41692191",
  "CA-YFB": "41713432",
  "CA-YXY": "41692598",
  "CA-YZF": "41692722",
  "CAN": "41690973"
};
const firstSavedMonth = "2023-11";
const month = /^\d{4}-(0[1-9]|1[0-2])$/;
const label = new Intl.DateTimeFormat("en-CA", {year: "numeric", month: "long", timeZone: "UTC"});

export function receiptLink(key, id, period, vector, captured, {card, from, pin} = {}) {
  if (key !== "localcpi" || !Object.hasOwn(vectors, id) || vector !== "v" + vectors[id] ||
      !month.test(period) || period < firstSavedMonth || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(captured) ||
      !Number.isFinite(Date.parse(captured)) || period > captured.slice(0, 7)) return null;
  const params = new URLSearchParams({vectorAt: vectors[id], period, captured});
  if (card) {
    params.set("card", card);
    if (month.test(pin)) params.set("pin", pin);
  } else if (month.test(from) && from <= period) params.set("from", from);
  return ["Check " + label.format(new Date(period + "-01T00:00:00Z")) + " in Release Receipt",
    "/releasereceipt/?" + params + "#observed"];
}
