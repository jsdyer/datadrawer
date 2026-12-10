# [Data Drawer](https://coolcode.ca/datadrawer/)

Shuffle illustrated histories by subject or place. Inspect a date, guess the ending or open the full record to compare dates and download the source data.

<!-- coolcode:guide -->
Data Drawer shows charts. Choose a subject above the first chart or leave All subjects selected for a surprise. The Feed is a separate page for tools, news, experiments and pictures.
Play a day in Canada to compare sleep on weekdays and weekends. Follow one point on the Fraser Valley crop map through the years, or compare solar estimates for two towns. Choose All sources in the scroll for Google Books, HTTP Archive and OpenAlex.
Try Ontario births in 2023. Switch to Per calendar day and watch September overtake October. On the Moon chart, compare two almost full Moons on the same scale or pick your birthday. On Seattle’s Fremont Bridge, compare a weekday with a weekend hour by hour. On US bills, switch between counting notes and counting dollars.
Choose Endless scroll and move the slider to read a date. Public sources is the default. Open Filters to search, pick a time scale, see saved charts or include independent collections with All sources. Try Dune. Pin October 2021, jump to High and open Check this number to see the Seattle library records.
Each chart names the publisher. Expand Chart details, links & downloads for related tools. On the Red River chart, select a day and follow Satellite images in The Feed to see that pass. The same idea works for historical grocery receipts, night maps and Toronto pet names.
Search for FRED to find coffee and electricity prices, factory hours, the share of people with jobs, egg and gasoline prices, home construction, women’s participation in the labour force, the Canadian dollar, US unemployment, industrial production and Treasury yields. On the UBC charts, pick a school year to see exactly which computer science numbers changed in that range. Look below zero on the yield chart to find months when two-year yields were higher. Explore 15 Perimeter Institute annual reports. Pick a year to open its source, then try building a quantum circuit in Science Arcade. The report ending in 2025 covers eight months.
Explore planets by discovery year. Compare transits with microlensing, then change the geometry in Science Arcade or inspect observations in Planet Papers.
Play five charts a day. Name a mystery line, guess which of two records peaked first and draw the missing end of a real series. Follow Similar shapes to see what else rose and fell in the same pattern.
Start with Shuffle, or search for Halifax to read a year of ferry traffic across each row. Choose 100+ years for longer stories. Guess first hides the last stretch of eligible charts until you make a prediction. Tap a chart or move its slider to inspect a date. Save keeps a favourite in this browser. Save image includes the source and a link back. Full archive opens the original search and comparisons.
Put two years into the Yearbook to see what changed across collections. Try 2014 and 2024 for Great Lakes ice. Guess how the chart ends, then check the numbers or open the original NOAA table.
Try a tool name and a place together, such as Gov Tracker Census Langley. Follow the link below a search result or open its chart for more CoolCode tools. Compare both Langleys in Census Lens, check departures from the selected Halifax ferry terminal or move the date slider on a government website chart to inspect that exact visit. Choose Surprise me for a mix of places and subjects, or search for coal, select One overtakes another and enter 2016. Open a card to see both readings, the full history and the original source.
Try the Red River radar chart or compare Main Street with West Broadway, then open the same year in Licence Streets. Before you links one company name to five public searches. Monthly discoveries has a free RSS feed.
<!-- /coolcode:guide -->

### Interactive sources without accounts

The existing Pages collection checks each source when its interval in `web/data/<id>/about.json` expires. The thirteen collections in `scripts/drawers/experiments.py` use public downloads or small anonymous queries. Visitors run the comparisons locally. A failed refresh keeps the previous check time and surfaces the error. Review source terms and field definitions before extending coverage.

* Statistics Canada supplies the survey clock (five-minute estimates, gaps and intervals) and quarterly real GDP by release date. Each release describes the same reference quarter.
* Federal data covers modelled solar production, ground velocities and elevation profiles, selected telescope weeks and observed solar radio flux. MSC GeoMet supplies daily highs and lows for the Halifax and Vancouver airport calendars. We keep station IDs separate, including the older 1971–2012 comparison window. The BC catalogue supplies April snow surveys. Agriculture Canada supplies the annual classified maps. Reuse the same bounds when following a pixel through time.
* HTTP Archive supplies crawl percentiles. Google Books supplies unsmoothed English word frequencies. OpenAlex supplies title search counts by publication year. These three independent collections appear in the broader mix only. Anonymous services can throttle or change, particularly the Ngram website endpoint. A missing year cannot be assumed to mean zero.

For a new location, crop window, telescope week or search term, extend the matching list in about.json and run `python scripts/collect.py --only ID --force` with that drawer ID. Review changes before publishing. The five views without a historical time axis keep editions by capture date when content changes. Their cards load the matching archive hash and label the actual survey, model or sampled period. Review the exact publisher URL in web/stories.json before including any new collection in either source list. Both sites load the same saved data and controls.

By Jeffrey Dyer. Free access without an account. The public interface reads saved files. Searches stay in the browser. Shared URLs can contain the selection.

## Expand or customize

### Explore a date inside a chart

Four weekly source checks supply the same interactive views here and in The Feed. Each saved edition keeps its breakdown with the plotted number. Move the slider to change both. Open Check this number to inspect the underlying records. The weekly check does not imply a new observation every week.

- [Ontario births](https://coolcode.ca/datadrawer/?card=ontario-births) and [marriages](https://coolcode.ca/datadrawer/?card=wedding-season) use the Registrar General’s monthly counts. Only complete years appear. Daily averages allow for leap days. Open the comparison above the bars to jump to any year when the leading month changes. The comparison includes ties before rounding. Recent registrations can change.
- [Seattle crossings](https://coolcode.ca/datadrawer/?card=fremont-hours) use both Fremont Bridge paths. We skip clock changes and incomplete days, and require at least 70% of each day type in a finished month. Counters can record the same rider several times. The weekday shortcuts count the months each hour led, including ties. Pick a month when another hour beat the most frequent peak.
- [US bills](https://coolcode.ca/datadrawer/?card=dollar-bills) use the Federal Reserve Board’s separately rounded December 31 counts, face values and totals. A note in circulation can sit in storage.
- [Moon size](https://coolcode.ca/datadrawer/?card=moon-size) draws simplified disks from NASA calculations at noon UTC, as seen from Earth’s centre. The shortcuts compare the nearest and farthest daily samples at least 99.9% illuminated. The collector follows the next annual NASA link when available and reports a missing current year.

The collector validates each full source before adding editions. Missing previously published periods or series require review. Test the readers with `python -m unittest discover -s tests`, the calculations with `node --test tests/*.test.mjs` and the controls with `python tests/browser_smoke.py` after building.

### Perimeter Institute

The four [Waterloo charts](https://coolcode.ca/datadrawer/?card=perimeter-talks) use selected factual counts from Perimeter’s annual reports. Dates label the end year. The report ending in March 2025 spans eight months. Counts are transcribed as printed, except that the 2011–12 talk total adds seminars and colloquia. The collection is reviewed manually. For a new report check the reporting window, names and units. Append the report URL, values and note to web/data/perimeter/about.json. Use PDF file page numbers under pages for each series when needed. Leave unverified values absent. Advance reviewed to the actual UTC review time, then run `python scripts/collect.py --only perimeter --force`, rebuild and run the tests below. Update the latest focus in web/stories.json. The existing Actions deployment publishes the reviewed edition. No report text, graphics or logos are copied.

### Antarctic ozone

NASA Ozone Watch supplies two spring averages. The weekly reader checks date windows and units and emits null values for missing years. Visit the 2019 dip in the area chart, then compare the column minimum. Configure web/data/ozone/about.json and run `python3 scripts/collect.py --only ozone --force`. Keep NASA Ozone Watch attribution on each chart.

### Planet discoveries

The transit chart details link to a separate Canadian example in Science Arcade. The MOST team reported a radius ratio of 0.0195 for 55 Cancri e in its [2011 paper](https://doi.org/10.1088/2041-8205/737/1/L18). The link in web/tools.mjs sets a 1.95% radius ratio and a central crossing. Squaring the ratio gives about 380 parts per million for an evenly lit disc. This illustrates the method independently of the discovery-year counts. Keep the settings, web/stories.json prompt and tests/tools.test.mjs in sync if revising the example.

The weekly collector reads two factual columns from the NASA Exoplanet Archive Planetary Systems table, restricted to default rows. It publishes original counts by discovery year and method through the last completed UTC year. A zero means no matching catalogue entries. Later revisions can move counts. NASA Exoplanet Archive is operated by Caltech under contract with NASA through the Exoplanet Exploration Program. See [archive citations](https://exoplanetarchive.ipac.caltech.edu/docs/acknowledge.html). Configure web/data/planets/about.json, run `python3 scripts/collect.py --only planets --force`, test and build as below. The regular Actions collection picks it up automatically.

### Five charts a day and new collections

[Play](https://coolcode.ca/datadrawer/play/) draws from the same archive as the wall. The UTC date seeds five different collections, so a revised archive can change the deal. Shared question links carry a mode and card. Guesses stay in memory. Draw with a pointer or use the three keyboard sliders. The initial scale uses visible readings only. The score is the mean absolute difference across all hidden readings, in original units, alongside a flat continuation. A peak means the first maximum within that series. Only regularly spaced complete single lines qualify.

For similar shapes, scripts/pictures.py samples 32 evenly spaced positions using linear interpolation and rounds the normalized height to a byte. web/play-model.mjs ranks squared distances and takes one result per other collection. The overlay draws the original readings on independent scales and shows the nearest actual value in each record at the chosen relative position. Shape matching ignores units and calendar alignment. No causal relationship is implied. Change the daily pattern and round rendering together in web/play-model.mjs and web/play.mjs.

The islands collection checks Toronto Island ticket records weekly, holding back the newest source month and counting only reported intervals. The christmassnow collection checks the dated Weather Archive station edition weekly. Add stations in Weather Archive and the next successful collection imports them.

The usual Actions collector checks pantry (Statistics Canada food availability before losses), hadcet (Met Office Central England temperatures), clocks and glow weekly. The latter two read the reviewed Clock Changes and City Glow editions. Their check dates indicate when this mirror was inspected. To expand, edit zones or countries in the corresponding web/data/<id>/about.json and run `python scripts/collect.py --only clocks --force` or substitute the collection ID. Review the status, area labels, source notes and web/tools.mjs destinations, then build, test and publish as below. Historical revisions remain available. The two negative 1984 residual food entries retain their published signs. Missing readings stay empty.


Data Drawer is a permanent home for independent small archives. A dedicated repository becomes useful when a collection needs a distinct search, interface or schedule. A long history alone does not require a move. Start at web/data/status.json. Each folder in web/data has its own about.json with source, reuse terms, coverage and units, an index.json with check times and errors, and self-contained JSON history files. Code lives in scripts/drawers beside its source-specific fixtures or configuration.

### Data Drawer and the site feed

The grid and scroll display charts, publisher links and source checks. The data-no-coolcode-discovery attribute keeps the shared random fact and example prompts off the chart wall. The subject selector stays above the chart and Filters holds the source and time controls. Links to related tools sit inside the chart details. The separate [CoolCode Feed](https://coolcode.ca/feed/) displays maps, rankings and receipts alongside the matching charts. The link carries the selected date when the view supports it. The homepage reads publicSource entries from feed/index.json, opens individual chart files on demand and optionally imports web/feed-card.mjs and companion-views.css for source checks and extra views. Keep this interface compatible when updating chart fields. The Feed never writes into this archive.

### Charts from other CoolCode tools

Some charts use records collected by another CoolCode project. They remain ordinary historical charts here, with the original publisher visible. Earlier via=tools and via=PROJECT bookmarks still filter those collections. Clear filters returns to the full public selection.

* The Red River view requests the matching processed Sentinel-1 image from Radar Scenes. Weak returns can have several causes. The City Glow divider requests its map index and two NASA composites for matched places only. Those fixed images cover different years and an area that can differ from the annual regional series below. Both views use public files on CoolCode. If images are unavailable the chart still works.
* Pet Name Waves and Yesterday’s Groceries use the selected saved edition for the small ranking or the receipt. Toronto’s list can change membership. We require both full lists for each year, save revisions and leave unlisted names blank. The grocery links open the scanned table at its page. Prices are nominal.
* Park Visits uses the April start year. Tuition Trail uses the academic start year and flags preliminary data. The usual collector checks these four exports weekly. A check date records when Data Drawer read the export. The publisher may update on a different schedule.

To include another tool, add its export URL, original publisher, terms and interval in web/data/ID/about.json. For annual files like parkcounts use the historical adapter and tool_exports reader. Add validation and conversion in scripts/drawers/tool_exports.py with a source per row and a test for missing values. Register the supplying ID, title and destination in web/tools.mjs. Keep suggestions in guides. In web/stories.json choose the topic and optional featured questions, and review public eligibility below. Add any optional visual to web/companion-views.mjs with credits and a fallback. Run python scripts/collect.py --only ID --force, review editions, run the tests and build below, and try a dated link in the supplier. Publish the reviewed archive and code together on main. The existing schedule picks up the configured interval.

### Endless scroll and checking a number

[Endless scroll](https://coolcode.ca/datadrawer/?stream=1) deals one chart per available topic each round and rotates collections inside each topic. It mixes hand-picked questions with other charts and varies chart styles when possible. A large collection gets more turns once smaller ones run out. The order is shuffled locally, with no recommendations based on reader behaviour. The last matching chart offers a new shuffle. Pause scroll lets you reach the footer and request batches manually. Browsers without intersection observation use the manual button. The ordinary two-column wall and Guess first remain available.

The scroll keeps nearby charts loaded and remembers the order, approximate position and nearby selected dates in the tab’s history for Back. A shared chart opens at the selected date. A pinned comparison is temporary and can reset when its chart leaves the loaded area. Low and High select the first occurrence of an extreme in the displayed series. Pin date compares a second reading with that baseline in the chart’s own units. Each chart has its own scale.

Public sources uses the explicit publicSources list in web/stories.json. After reviewing the actual publisher, collection method and reuse terms, add the collection ID and exact publisher URL there to opt it in. A changed URL or unlisted source stays in All sources pending review. The selection includes public agencies, libraries, observatories and intergovernmental publishers. CoolCode draws the charts and may calculate counts, means or other measures from those records. The filter identifies provenance. Estimates, model results and projections still have limitations.

Check this number fetches the saved index and edition on demand. It verifies the plotted values against the selected rows, then shows the record keys, publisher inputs, saved file, observation time and edition hash prefix. If a new deployment no longer agrees, reload. A publisher can revise a linked file. The full archive keeps earlier editions. The check date describes collection and may be much later than the observation period.

### Canadian fields and Seattle reading

[Wheat and canola](https://coolcode.ca/datadrawer/?card=wheat-canola) uses Statistics Canada table 32-10-0359-01. Filter to Canada, Seeded area (hectares) and the crop. Match the vector shown under Check this number. All wheat starts in 1908. Canola (rapeseed) starts in 1943. Add another vector and its exact crop label to crops in web/data/sown/about.json. The reader checks country, measure, units, scale and crop name.

[Seattle e-books](https://coolcode.ca/datadrawer/?stream=1&group=seattle) uses The Seattle Public Library’s public-domain Checkouts by Title dataset. Add a stable key and an exact title and author pair under books in web/data/seattle/about.json. The reader sums checkouts for matching EBOOK rows by checkout year and month. For example, the two October 2021 Dune rows total 162 loans. Alternate spellings, formats and separately catalogued titles can have different histories. Gaps remain unknown. The selected source link repeats the filters on the original rows.

Both collections use the existing scheduled collector, with a seven-day check interval and no API keys. To check immediately run `python3 scripts/collect.py --only sown --force` or `python3 scripts/collect.py --only seattle --force`. Inspect errors and editions in web/data, run the tests and offline build below, then commit the configuration and validated archive changes to main. A missing previously recorded series or month fails validation and leaves the previous edition available. Prefer adding a new key to changing the meaning of an old one.

### The scrolling chart feed

The root opens the chart grid. [Full archive](https://coolcode.ca/datadrawer/?view=archive#find) keeps the original explorer, including old query and fragment links. Filter words and selected dates can appear in URLs. Only explicitly saved chart IDs use local storage (coolcode:datadrawer:prints). The feed shuffles by collection to give small archives a turn. Hand-picked stories appear among automatically illustrated records. Each card links to the full series, publisher, terms and related tools where available.

The normal offline build runs scripts/pictures.py and scripts/plots.py on the gallery’s selected editions. Three varying numeric readings with consistent units qualify. Single snapshots, flat series and other omitted rows remain in the full archive. Fast checks use the latest saved month. Lines break at missing readings and known date gaps. Time axes use observation dates. Calendars run January to December and leave missing cells empty. Each plot has its own labelled scale. Captions use full readings before display rounding. The website and exported images use the latest saved edition, so a link can show revised data later.

Edit web/stories.json to assign a topic, add context or feature a specific row. Copy a story with a similar plot, give it a permanent slug and set k and id from the archive. Optional other and names compare same-unit rows. Set next to another story slug for a suggested next chart. Other cards can continue to a matching place or another story on the subject. Check the dates, units, colour key, story text and credits against the publisher. Run the normal tests and build below, then publish to main. The existing Actions build regenerates illustrations and the small feed/front.json selection used by CoolCode. No separate refresh job is needed.

[Guess first](https://coolcode.ca/datadrawer/?guess=1) takes continuous single series with at least eight observations on a regular schedule. It hides roughly the final quarter. The initial scale and starting estimate use only visible clues. A guess stays in memory. Shared challenges follow the latest edition. For fixed questions and answers use the reviewed Yearbook rounds below.

### Yearbook and questions

[Compare two years](https://coolcode.ca/datadrawer/yearbook/). Each build writes one small file per reporting year from the selected archive editions. A new numeric collection with `period: year` enters automatically. Annual dates use YYYY-01 as the year key. Both endpoints must match on collection, identifier and unit. One-sided results are optional. There is no interpolation. Search terms and selections go in the URL. Guesses stay in memory.

[Guess the ending](https://coolcode.ca/datadrawer/yearbook/#guess) uses a fixed reviewed edition so published questions remain reproducible after revisions. In scripts/questions.json append an array in this order: stable slug, collection, row ID, title, first year shown, last visible year, answer year, scale maximum, slider step, divisor, displayed unit, question, finding with {a} and {b}, context and three plausible alternative numbers. Run `python scripts/rounds.py --write` in the checkout with the intended archive, review every statement, rounding, licence and chart, then commit web/endings.json. The same command without --write checks that checkout. Keep earlier published editions available and use a new slug if the answer changes. The saved samples contain the reporting year, original value and archive edition hash. Each question links to the current chart, which can change. The hub imports this reviewed edition separately for its homepage, questions, facts and quiz. Follow the Data Drawer instructions in its facts README.

NOAA GLERL supplies annual maximum Great Lakes ice coverage since 1973. The importer checks the six named columns, percentages and complete years. Fixed telephone and broadband subscriptions come from ITU via World Development Indicators. Each of these three collections reuses the weekly historical checks inside the existing scheduled workflow. Source links and adaptation terms are in each about.json and on the chart.

### Mobile, fixed telephone and broadband

[Open Canada in 2006](https://coolcode.ca/datadrawer/yearbook/?place=CAN&at=2006#phones) or choose any economy in the World Bank files. The build joins the three annual ITU indicators by economy code and year, checks units and preserves gaps. Additional codes enter the selector on the next successful build. A mobile lead requires both observations. A switch between consecutive years also needs both observations in the prior year. The table, slider and links use the same values. The phone chart follows new archive editions independently of the reviewed quiz. No new schedule is needed.

### Links from charts

`web/tools.mjs` maps each collection to reviewed destinations. The full archive shows links beneath previews. The grid and endless scroll keep them in expandable details. Pass only supported public identifiers. The BC crosswalk uses reviewed 2021 census subdivision codes, with leading zeroes restored. Unincorporated aggregates have no direct match. Check the destination and its filters when adding a collection. Free-text searches stay in Data Drawer.

### Finding charts

The offline build creates a search index from the selected edition for each period. Search matches a record, collection, publisher or keyword. Results interleave collections. Preview plots scale independently and show the latest numeric reading. For dense series the preview retains interval minima, maxima and endpoints. Open a result for all points, source links and exact values. Fast feeds preview their newest month. Shared comparison links preserve their original month, including links made before a second month existed. Annual series store January as a sorting key. One-date collections show a ranked comparison in a common unit. When a matching name appears in another collection, its chart appears below the detail plot. Compare two compatible records in the same collection on one axis. Shared links and CSV downloads retain both records. The selected dates mark comparison endpoints on the full chart. Select “Show only the selected dates” to zoom. CSV keeps the complete series for the loaded archive window. Related charts match place names at the same geographic level or library branches by name. A provincial series can lead to migration, jobs, agriculture and vital statistics for that province. County records stay separate from province totals. Search favours a matching collection title and exact phrases.

### Exploring by change

Choose **Surprise me** for six discoveries, then **Shuffle** for another selection. Choose **Shuffle charts** to include short series, categorical predictions and single observations. Clear the search to explore everything. The URL saves the filter and shuffle seed. The order is reproducible for the same archive. Results alternate collections before repeating one.

The offline build writes data/discoveries.json from full observations before simplifying chart previews. The browser requests it when someone uses a discovery filter. A high or low uses all available numeric observations in that series. A rise or drop is measured in the original units over one expected reporting interval. These four modes require five readings and some variation. Ties use the latest occurrence. Gold dots mark the selected dates. Each card opens those dates in the full record. The year filter matches the later date.

Overtakes use explicit comparable pairs in scripts/findings.py, including births and deaths within one county and arrivals and departures within one province. Both series must have the same units and switch order strictly between consecutive observations. A tie or missing period breaks the comparison. The two points bound the change. They cannot identify its exact timing or cause. Survey changes, reporting revisions, seasonal effects and incomplete coverage can all affect a result.

To expand the comparisons, add stable record IDs to PAIRS or a same-geography rule to pairs(). Use interval_months in about.json for a regular survey that skips calendar years. Add link-only sources to references in web/findings.mjs with searchable terms and a precise page or table. The 1974 Halifax radio link points to Table 8.3 on PDF page 149. The BBM figures stay outside the archive pending reuse clarification. The SSC link opens the separate consumption chart in Cloud Ledger.

### When the archive updates

[Updates, sources and reuse terms](https://coolcode.ca/datadrawer/#updates) shows each collection’s observation range, target interval, most recent successful retrieval, publisher and terms. Filter by subject, publisher, licence or frequency. A linked run identifies the particular Actions collection that last succeeded. Older imports without recorded run IDs have no run link. CSV downloads include credits and the terms URL. Reuse conditions vary, including CATSA’s non-commercial reproduction terms.

A scheduled or manually dispatched run checks due collections, tests and rebuilds the gallery, saves revisions and publishes via GitHub Pages. A code push builds from the committed observations. The independent VPS watchdog can dispatch a missed run. Neither a rebuild nor a skipped source check advances the individual source’s retrieval date. A successful retrieval can return unchanged data. An unsuccessful check keeps the previous successful time and its evidence visible. New sources still need a reviewed reader, attribution and coverage notes.

### Current collections

* Canadian radio and TV industry accounts, historical drive-ins, cinema operations and two separate recorded music surveys use Statistics Canada tables. The configuration in each about.json identifies the table, terms and reporting conventions. Amounts expand the published scale and stay in nominal dollars. Two-year drive-in labels use the starting year. Suppression stays blank. Some radio headcounts have a suspect thousands multiplier and are withheld with the published input in the notes. Streaming sales are missing in 2015, so the first reported lead over CDs cannot date the crossover.
* Nova Scotia supplies Shubenacadie Sam’s Groundhog Day predictions. The shadow indicator codes the prediction only. NASA’s five century files supply worldwide solar eclipse predictions for 1601 through 2100. Eclipse Predictions by Fred Espenak (NASA's GSFC). Each class total must agree with NASA before zero-event years are accepted. The list of centuries in web/data/eclipse/about.json can be extended with complete centuries from the same catalogue.

* Statistics Canada tables 32-10-0354-01 and 32-10-0353-01 cover maple products and beekeeping back to 1924. The reader expands thousands to units, distinguishes syrup equivalents and keeps suppression flags.
* Service Nova Scotia supplies county marriages, births, deaths and published rates. The marriage series has a 2023 registration backlog. When births minus deaths disagree with the published natural increase, the increase is left blank and the reported figures stay in the detail. A conflicting birth count is also withheld when its implied rate differs by more than one per thousand. This catches the Cape Breton 2020 discrepancy without guessing a replacement.
* Calgary Transit supplies historical monthly trips, fare categories and boardings, plus annual station boardings. Empty rows are excluded. The two measures cannot share a comparison axis.
* The UK Department for Transport supplies vehicle miles by region and local authority in Great Britain. The US Energy Information Administration supplies annual net generation by source. Only EIA period 13 is annual. One million kWh equals one GWh.

New readers for these files are in scripts/drawers/public_series.py. Use the historical adapter with reader set to public_series and add a case in read_series. Set minimum_periods to 1 only for sources that can legitimately begin with one snapshot. Calgary station counts also use rolling_history so a newer annual file can retire old years while the archive retains them.

* Statistics Canada table 17-10-0009-01 supplies quarterly population estimates. Table 17-10-0020-01 supplies moves between provinces and territories from 1961. The archive keeps both directions and calculates net moves. BC Stats supplies municipal estimates, excluding projections. The City of Vancouver supplies monthly permit counts by area. Halifax Regional Municipality supplies hourly ferry counts, summed by direction and Atlantic month. Toronto Public Library publishes branch visits, circulation and registrations separately.
* Bank of Canada Valet supplies four monthly exchange rates. World Development Indicators supplies Internet use, mobile subscriptions, renewable electricity shares, forest cover, life expectancy, fertility, airline passengers, rail travel and international arrivals for economies and overlapping aggregates. These World Bank indicators are adapted under CC BY 4.0. Each drawer links the original indicator and identifies the underlying provider. Reporting dates vary, especially for transport and tourism.
* NOAA nClimDiv provides monthly statewide estimates for the United States. Annual temperature averages and precipitation totals require all twelve months. The source link opens the current directory because NOAA rotates its dated filenames. State codes follow state-readme.txt.
* NASA GISTEMP v4 supplies annual temperature anomalies. NOAA GML and Scripps supply atmospheric CO₂ measurements. SILSO at the Royal Observatory of Belgium supplies annual sunspot numbers from 1700. Each collection links its own terms and methods.

Longer series use the shared historical adapter and decade files. Its feed URL, keywords, display period, signed-value setting and attribution live in each about.json. For a new format add a parser in scripts/drawers/historical.py or a dedicated adapter. Rebuild after collecting to regenerate the chart index. Source downloads happen during collection only.


* jobbank counts posting rows by province or territory in monthly English Job Bank exports from January 2023. English files have used UTF-16 tab-separated, UTF-8 CSV and Windows-1252 CSV. Publisher modification markers trigger reimports. Counts include repeated postings and locations.
* licences groups Vancouver licence records by licence year, local area and published status. January is an internal year key only. City totals overlap neighbourhood rows. Legacy data ends in 2023 here to avoid double counting the overlapping file.
* provincialland starts with BC’s owned and leased property inventory. Identifiers, tenure and source units travel with each row. Assess Ontario separately before combining coverage.
* The government homepage charts let you switch between requests, distinct outside domains and cookies while keeping both websites and dates. Each measure links to the same saved visit in Gov Tracker Census. Failed visits have no value. The three collections share a parser and archive checks.
* webeditions verifies decompressed SHA-256 values from Gov Tracker Census. Fresh-browser measurements can change between visits. This is measurement history, without copying third-party page designs or images.
* parkingspaces retains Victoria’s separate parkade counters and capacities, including unavailable readings.
* checkpointtime records the range shown by the Canadian Air Transport Security Authority at each monitored checkpoint. This is an unofficial non-commercial reproduction without endorsement. The series uses the upper endpoint, preserves the lower endpoint and displayed wording, and records each page read time. Consult CATSA for current estimates. See its Important Notices before reuse.
* dropday groups CIRA’s latest completed .ca release results by registrar and session. The archive keeps aggregate counts only. No list of domain names or registrant details is stored.

### Add or move a collection

1. Add web/data/SLUG/about.json following a neighbour. Set the question, attribution, terms link, unit, notes, default record and minimum minutes between successful checks. Zero checks every run. Add scripts/drawers/SLUG.py exposing collect(seed, index, errors). The optional seed is for a reviewed local import. Normal scheduled collection uses public sources directly.
2. Yield (period, HTTPS source URL, rows, observed UTC, optional publisher revision). Use YYYY-MM, YYYY-MM-DD or UTC seconds. Each row has a stable id, name, numeric value or null and detail. Optional unit, source and read_at override defaults. Keep unavailable observations null. Supply a test for the publisher’s format and meaningful failure cases.
3. Run python scripts/collect.py --only SLUG --force and review the dates, first edition, links and tests. Add the slug to the preferred order in web/app.mjs if useful. The UI discovers all published folders automatically. Revisions append within a bucket. The index selects the latest hash for each period. Higher frequency records are grouped by month. Errors stay with the affected drawer. A partial collection can publish healthy sources while flagging the workflow.
4. To split later, copy the folder with its full Git history, source adapter, tests and shared archive helpers. Keep the original selection links resolving to the new location. Retain attribution, edition keys and the last successful check. Avoid running both collectors against the same feed.

### Further leads

A future drawer can preserve public consultation deadlines, provincial property editions, public website redesign metadata or course calendar changes. Check the publisher, reuse conditions, stable identifiers and existing CoolCode coverage first. Warning Replay, Document Trail and CRTC File have their own specialist views. Link to their evidence instead of polling them again here.

The two frequent sources are sampled on a best-effort half-hour schedule. Delays and partial airport checks are possible. No ten-minute history is implied. For CATSA use the individual row read time. Aggregate totals overlap their components. Licence, property and domain histories start with the first available edition. An old session can remain the latest published result for several checks.

## Collection and publication

When a code push lands during a collection, the runner retries once if it can verify that main advanced and the archived files stayed identical. It applies the capture to the newer code, rebuilds and repeats the checks before an ordinary push. If the data changed too, history is uncertain or another push intervenes, inspect the recovery artifact and compare hashes before importing any missing editions. Keep the original observation and source-check times. On December 8 the airport and parking observations from [run 48183817216](https://github.com/jsdyer/datadrawer/actions/runs/48183817216) were recovered this way after its push was rejected.

The GitHub Actions schedule is `13,43 * * * *` in UTC. Manual runs use the same writer lock. A push builds the saved archive offline. Pull requests cannot update the archive. The workflow checks out current main after acquiring the lock, validates the files, tests the site, then pushes the archive without force. A conflicting push fails safely and the recovery artifact preserves the attempted files. Review and merge only missing observations against the current archive. A skipped or delayed run cannot establish what happened during a gap.

Install Python 3.12, Node 24 and the dependencies in `requirements.txt`. Run `python scripts/collect.py` for an online update. Review changes in `web/data`. Run `python -m unittest discover -s tests`, `node --test tests/*.test.mjs`, then `python scripts/build.py`. Install `tests/browser-requirements.txt` and Playwright Chromium and run `python tests/browser_smoke.py`. Serve `dist/` locally with `python -m http.server -d dist`. GitHub Pages publishes the validated main build. Keep Pages set to GitHub Actions and grant the existing CoolCode watchdog App repository access if its installation is selective.

Source records retain their publishers’ terms. CoolCode is independent of the publishers. Status times describe the checks. The dates shown beside individual records describe the evidence.

### Monthly discoveries and new collections

The build generates `changes/feed.xml` and a feed for each collection. One item per capture month and collection favours a revision to a saved period. Otherwise it compares successive available dates. The item keeps its identifier as the month develops. The raw edition link preserves the evidence.

The scheduled collector checks provisional BC PM2.5 daily and federal hiring, service performance and the reviewed IX Ledger export weekly. A station day needs 18 distinct hours. The newest unfinished day and the rolling edge are excluded. Fire Footprints provides context. Concentration alone cannot identify smoke. Federal years start in April. The open fiscal year may be partial.

Pool and virtual server prices and UBC calendar counts are dated manual reviews. Edit the figures, source links and reviewed timestamp in the relevant about.json, then run `python scripts/collect.py --only NAME --force`. The review date stays fixed between reviews. Course counts use distinct CPSC codes at the start of course headings in each linked Vancouver calendar. A missing code can return. No descriptions are copied.

The Before you company field constructs five independent searches in the browser. Following a link passes the name to the selected tool. Check identities independently.

Selecting an air calendar day also offers a NASA Worldview link. It opens true-colour imagery and VIIRS NOAA-20 thermal anomaly layers for the chosen date around the latest listed station coordinates. Older station positions may differ. Compare adjacent UTC dates and check wind, clouds and other evidence before attributing smoke. No satellite data is copied into the station record.

## Following a chart into a tool

The companions adapter reads published CoolCode exports. Radar Scenes uses eight fixed Sentinel-1 passes. Licence Streets provides counts for a fixed selection of Vancouver streets. Merger Diary counts concluded review rows. Petition Pulse provides the last recorded count per petition per UTC day. Power Return counts matched records in a sampled edition, under Hydro-Québec’s non-commercial licence. Source notes and reuse links travel with the charts. Follow a selected point to compare the radar pass, street year, review outcome or petition. Doctor Compass and Market Weekend are in the practical collections.

To add another export, define its about.json, implement its period grouping in scripts/drawers/companions.py, add a reviewed destination in web/tools.mjs and test the selected record. Run python3 scripts/collect.py --only NAME --force and inspect the saved dates and credits before building.

## Economic history from FRED

Search for FRED to compare twelve charts. Coffee (APU0000717311) and electricity (APU000072610) are nominal US city average prices. AWHMAN tracks weekly factory hours and EMRATIO the share of the civilian noninstitutional population aged 16 and over who are employed. APU0000708111 and APU000074714 show nominal US city average prices for eggs and regular gasoline. HOUST is the annualized pace of housing starts in thousands. LNS11300002 measures women’s labour force participation. Monthly observations come from INDPRO and UNRATE. For DEXCAUS we average available daily quotes. For DGS10 and DGS2 we subtract on matching dates before averaging. A partial month can change. Each source panel records the publisher, series, units and last successful check. Initial editions came from FRED graph CSV downloads. The daily update uses the FRED API in GitHub Actions. This product uses the FRED® API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.

Set the repository Actions secret FRED_API_KEY for this application. Only the dedicated download step receives it. Scheduled runs and dispatches (including watchdog retries) use the same daily interval. A failed collection retries on the next run, even if the last successful check was less than a day ago. The download step records the selected collections for that run, so the collector checks exactly those inputs. Review observation counts in the download log when a series is due. Downloads go to temporary runner storage. Invalid or incomplete editions retain the last good data. Review rights, units and transformations before extending the allowlist in scripts/drawers/fred.py. The thirteen selected series are marked public domain with citation requested. No S&P index data is included.

## Reading the UBC calendars

One point counts distinct Computer Science course numbers listed at UBC Vancouver in the academic year starting on the axis date. Pick a year for additions and omissions within that chart’s number range. Open the list beneath the slider to see the exact numbers behind each total. The review script writes these numeric identifiers to scripts/course_numbers.json. The build checks each count against its list. A listing says nothing about enrolment, sections taught or permanent cancellation. The first calendar is a baseline.

To extend the review, append a consecutive year, verified URL, empty object and empty object to figures in web/data/courses/about.json. Run `python scripts/review_courses.py` to recount headings and compare each band, inspect the diff against the calendars and check the editorial examples in web/stories.json. Then run `python scripts/collect.py --only courses --force`, rebuild and publish as above. Older archived editions retain their original department-wide notes.
