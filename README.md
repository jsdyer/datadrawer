# [Data Drawer](https://coolcode.ca/datadrawer/)

Explore Canadian records that change over time. Pick a collection, compare dates and download the observations behind the chart.

<!-- coolcode:guide -->
Start with Job Bank postings, then try Victoria parking or BC property records. Each collection keeps its own dates and downloadable evidence.
<!-- /coolcode:guide -->

By Jeffrey Dyer. Free access without an account. The public interface reads saved files. Searches stay in the browser. Shared URLs can contain the selection.

## Expand or customize

Data Drawer is a permanent home for independent small archives. A dedicated repository becomes useful when a collection needs a distinct search, interface or schedule. A long history alone does not require a move. Start at web/data/status.json. Each folder in web/data has its own about.json with source, reuse terms, coverage and units, an index.json with check times and errors, and self-contained JSON history files. Code lives in scripts/drawers beside its source-specific fixtures or configuration.

### Current collections

* jobbank counts posting rows by province or territory in monthly English Job Bank exports from January 2023. English files have used UTF-16 tab-separated, UTF-8 CSV and Windows-1252 CSV. Publisher modification markers trigger reimports. Counts include repeated postings and locations.
* licences groups Vancouver licence records by licence year, local area and published status. January is an internal year key only. City totals overlap neighbourhood rows. Legacy data ends in 2023 here to avoid double counting the overlapping file.
* provincialland starts with BC’s owned and leased property inventory. Identifiers, tenure and source units travel with each row. Assess Ontario separately before combining coverage.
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

The GitHub Actions schedule is `13,43 * * * *` in UTC. Manual runs use the same writer lock. A push builds the saved archive offline. Pull requests cannot update the archive. The workflow checks out current main after acquiring the lock, validates the files, tests the site, then pushes the archive without force. A conflicting push fails safely and the recovery artifact preserves the attempted files. Review and merge only missing observations against the current archive. A skipped or delayed run cannot establish what happened during a gap.

Install Python 3.12, Node 24 and the dependencies in `requirements.txt`. Run `python scripts/collect.py` for an online update. Review changes in `web/data`. Run `python -m unittest discover -s tests`, `node --test tests/*.test.mjs`, then `python scripts/build.py`. Install `tests/browser-requirements.txt` and Playwright Chromium and run `python tests/browser_smoke.py`. Serve `dist/` locally with `python -m http.server -d dist`. GitHub Pages publishes the validated main build. Keep Pages set to GitHub Actions and grant the existing CoolCode watchdog App repository access if its installation is selective.

Source records retain their publishers’ terms. CoolCode is independent of the publishers. Status times describe the checks. The dates shown beside individual records describe the evidence.
