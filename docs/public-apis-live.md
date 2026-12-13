# Public APIs Live review · 12 December 2026

[Try the comparisons](https://coolcode.ca/datadrawer/tool-apis/?scope=picks) · [Optional registrations](https://coolcode.ca/datadrawer/tool-apis/?scope=access) · [From ideas to tools](https://coolcode.ca/datadrawer/tool-apis/?scope=ideas) · [Earlier directory review](directory-review.md)

I screened all 5,493 entries in 127 categories in [Public APIs Live](https://manavarya09.github.io/public-apis-live/). Its [source file](https://github.com/manavarya09/public-apis-live/blob/1f487695c18b80826961bf2ae8c33ad522b76e78/data/apis.json) lists 1,524 with no authentication, 1,387 with an API key, 184 with OAuth and 2,398 with access unknown. These labels describe the directory on that date. A reachable documentation page or an authentication error can both come from a working server.

The screen compared hosts, names and descriptions with the CoolCode catalogue and source registers. I tested shortlisted features with public responses. I did not make requests to every listed site. The selection favours a question the visitor can answer with their own inputs, clear credit and terms, usable records and an appropriate way to refresh them. Related public sources fill gaps where the directory links to a demo, an intermediary or another jurisdiction.

## Twelve comparisons

| Tool | Try this | Source and limitations |
| --- | --- | --- |
| [Dataset Explorer](https://coolcode.ca/datasetexplorer/portals/#a=OT&b=QC&q=flood&r=inondation) | Look for flood records in Ontario and Québec with different search words. Pin two results and compare formats and licences. | 27 public catalogues over CKAN, Socrata, Opendatasoft and udata. Eight domains use one Socrata endpoint. Search totals depend on cataloguing practices. |
| [Sun Ledger](https://coolcode.ca/sunledger/rooftop/?a=langley&b=glasgow&kw=5&month=12) | Is the gap between Langley and Glasgow wider in winter? Change capacity and roof direction. | European Commission JRC PVGIS. The collector saves 2005–2023 estimates for 16 places and three directions. [PVGIS limits direct browser use](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en). |
| [Weather Window](https://coolcode.ca/weatherwindow/outlook/) | Enter your city and see when Canadian forecast members disagree about rain or freezing. | Open-Meteo geocoding and Ensemble API. The fraction of forecasts on one side of a threshold measures model agreement. |
| [Tide Receipt](https://coolcode.ca/tidereceipt/us/) | Replay Hurricane Sandy in New York and inspect the largest departure from prediction. | NOAA CO-OPS station metadata and water level products. Match on time, units and datum. A difference can have several causes. |
| [Holiday Clock](https://coolcode.ca/holidayclock/school-breaks.html) | Compare school holidays in Bavaria and South Africa and inspect the shared days. | OpenHolidays. Check which group or district applies. Coverage varies by region and year. |
| [Grid Pulse](https://coolcode.ca/gridpulse/carbon/) | Move a two-hour charge to a different time or region in Britain. | NESO regional Carbon Intensity API. The calculator uses forecasts and shows the generation mix. |
| [Book Graveyard](https://coolcode.ca/bookgraveyard/poetry/) | Find a poem by one line and compare its shape with another poem. Explore E. Pauline Johnson’s books. | PoetryDB search and a monthly Project Gutenberg catalogue. The official feed avoids reliance on the Gutendex demo. |
| [Setlist Atlas](https://coolcode.ca/setlistatlas/#phish) | Compare the Phish shows of 30 and 31 December 1997. Switch to [Albums](https://coolcode.ca/setlistatlas/#albums) to look up artists and tracks. | Phish.in v2 and Apple iTunes search and lookup. Spelling and medleys affect exact matches. |
| [Package Pulse](https://coolcode.ca/packagepulse/registries/) | Compare Laravel and Phoenix by release count and number of publishing days. | Packagist, Hex and NuGet alongside npm. Multiple versions can be published on one day. |
| [Maple Garage](https://coolcode.ca/maplegarage/#panel=models&make=448&first=2008&last=2025&type=0) | Compare Toyota model lists in 2008 and 2025. | NHTSA vPIC. Model IDs give US listings. The Canadian collection separately documents where a car was assembled. |
| [Car Bench](https://coolcode.ca/carbench/us/#a=45931&b=46131) | Compare a Corolla and a hybrid at your mileage and fuel price, then look up campaigns. | FuelEconomy.gov ratings with a dated Opendatasoft fallback. The monthly job retries EPA. NHTSA campaigns use make, model and year. Confirm individual recalls with the manufacturer or regulator. |
| [Research Ledger](https://coolcode.ca/researchledger/?view=citations) | Find the paper about ship noise and orcas. Follow its references backward or citing papers forward. | Europe PMC. Metadata coverage and reference indexing vary. A citation alone does not imply agreement. |

## Keeping the counts straight

The [chart register](https://coolcode.ca/datadrawer/chart-apis/) only counts direct Data Drawer sources. The [companion register](https://coolcode.ca/datadrawer/tool-apis/) records one use per service per tool with pinned code evidence. A reference file and a live endpoint have different roles. Reuse notes cover both. This review includes another route to the existing federal CKAN service. That does not increase its service count.

## From ideas to tools · 13 December 2026

[Explore all four](https://coolcode.ca/datadrawer/tool-apis/?scope=ideas). The original shortlist link now leads to the working tools and explains each data source.

| Tool | Try this | Source and how it counts |
| --- | --- | --- |
| [Prize Paths](https://coolcode.ca/prizepaths/) | Search for insulin and compare birthplaces with institutions at award time. | The weekly [Nobel Prize API](https://data.nobelprize.org/) collection counts once. Repeated awards and multiple affiliations can refer to one laureate. |
| [Chord Steps](https://coolcode.ca/chordsteps/) | Change from C to G and see which fingers move. | Two [Open Guitar Chords files](https://openguitarchords.com/data) supply a local reference. Fixed files stay outside API and feed totals. |
| [Opening Diary](https://coolcode.ca/openingdiary/) | Compare openings by colour and time control for a public username or a local PGN. | The [Chess.com public API](https://support.chess.com/en/articles/9650547-what-is-the-pubapi-and-how-do-i-use-it) archive index and monthly requests count as one service. |
| [Pinball Years](https://coolcode.ca/pinballyears/) | Compare manufacturers across decades using selected collection lists or your own CSV. | Pinball Map access is pending. Its records are absent from the tool and its API stays outside the counts. |

The [registration options](https://coolcode.ca/datadrawer/tool-apis/?scope=access) have their own list. None is required to use the comparisons. Review the provider’s display permissions before enabling a new service. In particular, [Schiphol’s conditions](https://developer.schiphol.nl/apis/flight-api/conditions) restrict retention and distribution, [Flickr requires Pro](https://www.flickrhelp.com/hc/en-us/articles/4404070036884-Flickr-API) for a new key and [Pinball Map requires a token](https://pinballmap.com/api_token).

## Repeat the screen

Use a local export or the pinned file below. For a current review, substitute the latest export and current hub catalogue. Run from the Data Drawer repository with Python 3.12.

```sh
curl -fsSL https://raw.githubusercontent.com/manavarya09/public-apis-live/1f487695c18b80826961bf2ae8c33ad522b76e78/data/apis.json -o /tmp/public-apis.json
curl -fsSL https://raw.githubusercontent.com/jsdyer/jsdyer.github.io/main/data/tools.json -o /tmp/coolcode-tools.json
python3 scripts/build.py
python3 scripts/review_public_apis.py /tmp/public-apis.json --tools /tmp/coolcode-tools.json --output /tmp/review.json
```

The report includes the SHA-256, directory IDs, categories, listed authentication and status, exact host matches, and up to three possible matches using distinctive words in tool names, tags and descriptions. Its pinned input digest is `837b2cc2c73fe6208570005713d1b113e70c663dc030d87b1850bc277ab318ee`. It never requests URLs from the directory.

Use the decisions to locate examples. Duplicate entries and intermediaries can lead to the same feature. An automated match remains a suggestion. Unassessed means there is no individual decision recorded. A missing ID on a later run needs review. Check the provider, a representative response, CORS or a scheduled fetch, redistribution rights and any quota before adding a new source.

Maintain tool evidence in `scripts/tool-sources.json`, reuse notes in `web/data/companion-apis.json`, optional access in `web/data/source-guides.json` and proposed tools in `web/data/tool-proposals.json`. Update the explicit ID mappings and test the appropriate register. Keep tokens and private requests out of all four files.
