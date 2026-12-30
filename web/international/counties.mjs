// U.S. Census Bureau, Washington. Table 4 is the 2010 edition, including its revised 2000 figures.
// Published counts only. Choices run north to south by county in the picker.
const history = {
  source: "U.S. Census Bureau, Washington: 2010, CPH-2-49, Table 4, printed page 6",
  url: "https://www2.census.gov/library/publications/decennial/2010/cph-2/cph-2-49.pdf#page=36",
};
const redistricting = {
  source: "U.S. Census Bureau, Washington 2020 Census P.L. 94-171, wageo2020.pl, SUMLEV 050, POP100 and HU100",
  url: "https://www2.census.gov/programs-surveys/decennial/2020/data/01-Redistricting_File--PL_94-171/Washington/wa2020.pl.zip",
};
export const counties = [
  ["53073", "Whatcom", [81983, 106701, 127780, 166826, 201140, 226847], [30423, 47479, 55742, 73897, 90665, 100064]],
  ["53057", "Skagit", [52381, 64138, 79545, 102979, 116901, 129523], [19575, 27775, 33575, 42681, 51473, 55744]],
  ["53061", "Snohomish", [265236, 337720, 465628, 606024, 713335, 827957], [89425, 131206, 183938, 236205, 286659, 321523]],
  ["53033", "King", [1159369, 1269898, 1507305, 1737044, 1931249, 2269675], [424837, 525562, 647339, 742239, 851261, 969234]],
  ["53053", "Pierce", [412344, 485667, 586203, 700818, 795225, 921130], [133716, 187443, 228842, 277060, 325375, 359489]],
].map(([fips, name, people, homes]) => ({ fips, name, people, homes }));

export const years = [1970, 1980, 1990, 2000, 2010, 2020];

export function series(fips, start) {
  const county = counties.find(c => c.fips === fips);
  if (!county || !years.slice(0, -1).includes(start)) throw new RangeError("Unknown county or start year");
  return years.map((year, i) => ({
    county: county.name + " County, WA", fips, year,
    population: county.people[i], housing_units_including_vacant: county.homes[i],
    ...year === 2020 ? redistricting : history,
  })).filter(row => row.year >= start);
}

export function growth(rows, key) {
  return rows.map(row => (row[key] / rows[0][key] - 1) * 100);
}

export function asCSV(rows) {
  const escape = value => typeof value === "number" ? value : '"' + value.replaceAll('"', '""') + '"';
  return [Object.keys(rows[0]).join(","), ...rows.map(row => Object.values(row).map(escape).join(","))].join("\r\n") + "\r\n";
}
