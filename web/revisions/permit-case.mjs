// Candidate dates are evidence for a reconstruction only. Never load them into the permit log.
const spring = "https://github.com/mehmetimga/individual-building-permits/blob/115a214a519c0e585af1cbfaa5c10779fe446d01/data/raw/issued-building-permits.csv#L";
const early = "https://github.com/camposdiego/Vancouver-building-permits-issued/blob/13296f7926736f7b4b5c516e33348c4b09e5a1bf/issued-building-permits.csv#L";
const notes = "https://opendata.vancouver.ca/api/explore/v2.1/catalog/datasets/issued-building-permits/records?where=permitnumber%3D%22BP-2018-04621%22";

export const candidates = [
  // ID, possible date in December's totals, issue date in January's file, evidence for possible date
  ["BU467876", "2017-03-23", "2019-09-18", spring + "50028"],
  ["BP-2017-01331", "2017-12-11", "2018-02-01", early + "338393"],
  ["BP-2017-04038", "2018-03-02", "2018-07-27", spring + "484444"],
  ["BP-2018-04621", "2019-06-27", "2019-03-22", notes],
  ["BP-2019-04525", "2020-08-18", "2020-11-02", spring + "505717"],
  ["BP-2021-03085", "2022-02-09", "2022-05-13", spring + "326731"],
  ["BP-2023-04189", "2025-12-05", "2024-07-26", spring + "473785"],
];
