# Public API directory review · 12 December 2026

[Open new connections](https://coolcode.ca/datadrawer/tool-apis/?scope=recent) · [Consider registrations](https://coolcode.ca/datadrawer/tool-apis/?scope=signup) · [Explore 19 country indicators](https://coolcode.ca/datadrawer/compare-places/?topic=world)

| Catalogue reviewed | API table rows | README blob |
| --- | ---: | --- |
| [public-apis/public-apis](https://github.com/public-apis/public-apis) | 2,669 | `fc7bc1f10523c33c693b47c8635ed66f6fb916bc` |
| [public-api-lists/public-api-lists](https://github.com/public-api-lists/public-api-lists) | 837 | `8a5decf75743ead6198f3e131dd19cb92b93be0e` |
| [marcelscruz/public-apis](https://github.com/marcelscruz/public-apis) | 2,345 | `e1473c9cd70617eb9cd29c9bc0fe60845309180e` |
| [n0shake/Public-APIs](https://github.com/n0shake/Public-APIs) | 481 | `aaf816db0eab0c81fdaf17915f9b315e07946ebb` |

We screened 6,332 rows against the CoolCode catalogue and source inventory. Grouping repeated names at the same documentation host gave 4,348 name and host pairs. Several documentation hosts can describe one service, and the lists use different authentication labels. We tested shortlisted integrations. Many directory entries remain untested.

We prioritized a useful comparison or search that visitors can control. Before adding a service, check the publisher’s access rules, coverage and units. For live calls, try a browser request from the site origin. For a saved collection, check the refresh workflow and how it handles missing data. A directory’s free label alone establishes neither anonymous access nor reuse rights.

## What visitors can try

| Tool | Connection | Example |
| --- | --- | --- |
| [Plane Here](https://coolcode.ca/planehere/world-airports/?a=YVR&b=GLA) | [AirportMiles](https://airportmiles.com/api) | Distance, elevation and runway length in Vancouver and Glasgow. Use the Canadian traffic view for aircraft movements and Terminal Pulse for people. |
| [Holiday Clock](https://coolcode.ca/holidayclock/#vancouver-scotland) | [GOV.UK bank holidays](https://www.gov.uk/bank-holidays.json) | Find shared working dates across B.C. and Scotland. |
| [Marine Names](https://coolcode.ca/marinenames/#coasts) | [OBIS](https://manual.obis.org/access) and [Open-Meteo](https://open-meteo.com/en/docs/geocoding-api) | Compare recorded sightings or samples across equal-sized coastal areas, then check who contributed them. Sampling varies. |
| [Fossil Neighbours](https://coolcode.ca/fossilneighbours/#rocks-28069) | [Macrostrat](https://macrostrat.org/api) | Does the mapped surface rock overlap a fossil collection’s age? |
| [Research Ledger](https://coolcode.ca/researchledger/?view=datasets) | [DataCite](https://support.datacite.org/docs/api-queries) | Try a phrase and compare dataset DOIs by institutional affiliation. A paper can have collaborators from more than one country. |
| [Trip Brief](https://coolcode.ca/tripbrief/#money) | [Frankfurter](https://frankfurter.dev/) | Apply different reference rates to the same budget. All amounts stay in the browser. |
| [Sun Ledger](https://coolcode.ca/sunledger/daylight/) | [SunriseSunset.io](https://sunrisesunset.io/api/) | Compare daylight curves and jump to the dates the longer day switches cities. We chose this alternative for its year-range requests. |
| [Word Weave](https://coolcode.ca/wordweave/#dictionary) | [FreeDictionaryAPI.com](https://freedictionaryapi.com/) | Pin a word and compare definitions and pronunciation in a second language. This service adapts Wiktionary data. |
| [Housing Pulse](https://coolcode.ca/housing-pulse/international/) | [Statistics Canada](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810020501) and UK HPI | Compare new-build changes from a common month. Canadian houses and UK sales including flats have different coverage. |
| [Weather Archive](https://coolcode.ca/weatherarchive/climate/cities/) | [GeoNames public city files](https://download.geonames.org/export/dump/) and existing ERA5 grids | Compare monthly temperatures near two cities. Sun Ledger reuses the same GeoNames IDs. [Met Office model schedules](https://coolcode.ca/weatherarchive/uk/#runs) use a separate authenticated service. |
| [Data Drawer](https://coolcode.ca/datadrawer/compare-places/?topic=world&metric=internet&a=KEN&b=IND) | Existing [World Bank Indicators](https://data.worldbank.org/) | Compare Kenya and India over common years. Share a challenge or download the underlying annual points. |

## Keeping the lists separate

- [Chart APIs](https://coolcode.ca/datadrawer/chart-apis/) lists direct calls with saved data. A new way of exploring World Bank observations adds no extra service.
- [Other tools](https://coolcode.ca/datadrawer/tool-apis/) cites the calling code. A use is one service in one tool. The companion notes include fixed downloads, scheduling, matching fields and examples. A second tool can read saved data without calling the publisher.
- [Optional registrations](https://coolcode.ca/datadrawer/tool-apis/?scope=signup) is a shortlist from this review, within the larger research queue. Only consider registration when the proposed feature justifies the plan and its conditions. Move a proposal into the evidence-backed directory once it works. Check availability and terms again at that point.

For the next review, reconcile the source inventory with the catalogue, then check the feature in the published tool. Add code permalinks in `scripts/tool-sources.json` and refresh information in `web/data/companion-apis.json`. Retain unconnected ideas in `web/data/source-guides.json`. See [maintenance instructions](../README.md#two-separate-source-directories).
