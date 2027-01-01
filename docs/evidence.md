# Preserving source downloads

Data Drawer archives validated observations. Starting January 1, 2027, it also saves selected public downloads in `web/data/evidence/`. An earlier observation or checksum alone cannot recover the original bytes. Missing historical downloads stay missing.

## What the ledger records

`ledger.json` contains three histories. Times are UTC at the end of a collection attempt. The publisher may have processed or published the data earlier.

* **files** gives the exact requested source, suggested filename (`kind`), SHA-256 and length of the original response body, and the archive path relative to `web/data/`. Each file has a lossless gzip wrapper. Unwrapping a ZIP yields the complete ZIP, including its metadata files. Equal bodies share one path.
* **checks** gives a fingerprint of the eligible responses for a drawer, their count and total bytes. For each body, calculate its lowercase hex SHA-256. Sort those strings, keep duplicates, join with LF without a trailing newline, then hash that string with SHA-256. This ignores request order. Even reordering rows within a file can change the fingerprint. A matching fingerprint alone cannot establish when a publisher made a change.
* **failures** groups consecutive unsuccessful attempts by drawer and broad reason. Counts and first and last timestamps describe the observed attempts. A `resolved` timestamp ends that episode on success or a different failure reason. Reason codes are clues from validation and transport messages. The ledger omits error text.

For files and checks, `accepted` describes the entire attempt. A rejected batch leaves the drawer's last good observations in place. An individual file in that batch may be fine. A failed connection may leave no usable response body.

## Coverage and limits

`scripts/raw_evidence.py` lists exact reviewed URLs. Initial coverage includes 25 World Bank indicators, Statistics Canada's honey and maple tables, NOAA's annual Mauna Loa CO₂ series, NASA's discovery year and method query, and three City of Vancouver permit responses. The City files cover catalogue metadata, grouped counts, and the requested projection of permit number, issue date, year-month and local area. The full permit export contains additional fields outside that query. See each drawer's `about.json` for source and attribution details.

The collector saves the first eligible body per reviewed input, changed bodies when a new observation or tracked revision is written, and eligible inputs on rejection or recovery. Identical bodies reuse their existing files. During repeated failures of the same kind, only the episode count and last time advance. Routine checks with unchanged observations skip new copies even when row order or ZIP packaging changes. The archive has no automatic expiry.

The checks history can also cover other public HTTPS GET downloads through `archive.get` when observations change or an episode starts or ends. It excludes seeded imports, credential-provider drawers, authenticated requests, recognized sensitive query parameters, POSTs, incomplete downloads and transfers outside this helper. These fingerprints do not provide downloadable copies.

Public copies must pass source-specific format checks. A malformed date in a correctly shaped response can still be valuable evidence. The size limit is 12 MiB per original and 12 MiB of expanded CSV data per ZIP. Unexpected fields in permit rows, unexpected ZIP members and HTML error pages are examples of reasons to skip a copy. Check collection warnings when a source changes format. Before extending coverage, review redistribution terms, attribution, sensitive fields and expected growth, then add the exact URL, validation and tests. Keep historical source mappings available for the audit.

## Check an original offline

From the repository root, this verifies the ledger against `web/data/status.json`, checks each retained body against its SHA-256 and size, and extracts the first accepted permit export. The output file is opened exclusively to avoid replacing an earlier copy.

```sh
PYTHONPATH=scripts python3 - <<'PY'
from archive import DATA
from raw_evidence import audit_evidence
import gzip

ledger = audit_evidence(DATA)
item = next(f for f in ledger["files"] if f["kind"] == "permits.json" and f["accepted"])
with open("first-permits.json", "xb") as out:
    out.write(gzip.decompress((DATA / item["path"]).read_bytes()))
print(item["observed"], item["sha256"])
PY
```

## Reading the monthly inventory

[Download coverage.csv](https://coolcode.ca/datadrawer/oddities/scan/coverage.csv). Group by collection or by UTC capture month. An archive import can retain an older observation time. A January observation about a past December belongs to January here. Unchanged checks without retained events do not generate entries. A missing month cannot prove the collector was offline.

* **current_reviewed_inputs** counts URLs on the current original-file list. Each month's **file_captures** counts retained receipts, including identical bodies reused across episodes. **accepted_file_captures** counts those saved with successful validations. A response fingerprint can represent several downloads. These are separate from hashes of chart observations.
* **period_editions** counts the saved versions of reporting periods, including the first. **revised_editions** excludes the first. **archived_rows** includes the records in all these editions. The separate individual permit and service logs contribute flags without adding to chart row counts.
* **flagged_rows** counts a record once per comparison. **priority_flags** excludes records flagged only for their age. **failure_episodes_started** counts the first month only, even when a failure spans months.
* The collection name, publisher, source and reviewed URL count describe the current configuration. The file ledger and saved editions carry the specific historical sources.
