import { csv } from "./model.mjs";

// A narrow export for the two approved aggregate searches. The archive key
// 1900-01 means every year from 1900 to 1909, never just January 1900.
export function totals(id, points, checked) {
  if (!["images", "newspapers"].includes(id) || !Number.isFinite(Date.parse(checked)) ||
      points.length !== 17) throw Error("Invalid DigitalNZ selection");
  return points.map((row, i) => {
    const year = 1850 + 10 * i;
    if (row.length !== 2 || row[0] !== year + "-01" || !Number.isSafeInteger(row[1]) || row[1] < 0)
      throw Error("Invalid DigitalNZ decade");
    return { decade_start: year, decade_end: year + 9, [id + "_records"]: row[1], checked_utc: checked };
  });
}

export function totalsCSV(id, points, checked) {
  const data = totals(id, points, checked);
  return csv([Object.keys(data[0]), ...data.map(Object.values)]);
}
