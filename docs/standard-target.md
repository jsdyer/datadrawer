# How did two results change with the same number of applications?

The Canadian Nuclear Safety Commission reports how often a licensing administrator processes an import or export application and acknowledges it within two business days. The [federal Service Inventory](https://open.canada.ca/data/en/dataset/3ac0d080-6149-499a-8b06-7ce5f00ec56c) identifies it as organization `cnsc-ccsn`, service 918, standard 766. This measures an administrative response time.

| Fiscal year | Applications within the standard, both copies | December 17, 2026 · 90% target | January 1, 2027 · 95% target |
| --- | ---: | --- | --- |
| 2023–24 | 978 of 1,079 (90.64%) | Met | Missed |
| 2024–25 | 1,022 of 1,111 (91.99%) | Met | Missed |
| 2025–26 | 1,216 of 1,441 (84.39%) | Missed | Missed |

The federal file's target changed in all three years. The first two assessments changed with it. The [Commission’s own service standards](https://www.cnsc-ccsn.gc.ca/eng/acts-and-regulations/service-standards/) also show a 95% target alongside older results. The copies do not establish when the policy took effect or whether a publishing correction explains the difference.

## Evidence

- Data Drawer first recorded a difference in the [2023–24](https://coolcode.ca/datadrawer/revisions/?drawer=standards&period=2023-01&id=520010b48a145e&earlier=0&later=1) and [2024–25](https://coolcode.ca/datadrawer/revisions/?drawer=standards&period=2024-01&id=520010b48a145e&earlier=0&later=1) departmental counts between December 8 and December 23. Those summaries alone cannot tell us which standard changed.
- The first individual observation comes from [Service Promise’s December 17 inventory](https://github.com/jsdyer/servicepromise/blob/f0931a6612b6c3ad9a9cbeb38b3b28ed61bb6492/web/inventory.json#L353). Its [status file](https://github.com/jsdyer/servicepromise/blob/f0931a6612b6c3ad9a9cbeb38b3b28ed61bb6492/web/status.json) gives the UTC check time and original CSV checksum. The same checksum occurs in Data Drawer's December 16 [2025–26 aggregate edition](../web/data/standards/2025.json).
- The second observation comes directly from the January 1 download of [service-std.csv](https://open.canada.ca/data/dataset/3ac0d080-6149-499a-8b06-7ce5f00ec56c/resource/8736cd7e-9bf9-4a45-9eee-a6cb3c43c07e/download/service-std.csv). That URL is a live feed. These dates are checks in UTC. The exact day of the revision is unknown.
- The [target history](../web/data/standards/target-log.json) preserves both selected observations and SHA-256 checksums. It includes each year’s service name, wording, channel, target, reported performance, assessment, qualifying count and total. Fractions use a 0 to 1 scale. The assessment is the publisher’s flag. The log excludes unrelated services and free-text comments. A checksum can identify a matching file but cannot restore the complete original CSV.

Adapted from the Treasury Board of Canada Secretariat’s Service Inventory under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). This independent comparison does not imply government endorsement.

## Refresh and validation

The existing weekly standards collector passes the same CSV bytes to [the target check](../scripts/standard_target.py). The separate 2018–23 file uses a different schema. The first appearance of a fiscal year adds a baseline. The log appends a snapshot only when selected data change. Review flags cover target, assessment, wording or channel changes, absent years and returning years. An absent row alone does not establish that a standard was withdrawn.

Run `python3 scripts/collect.py --only standards --force` for a manual refresh. Keep the published identity and pinned evidence intact. A change of source filename, schema or identity calls for a review of the matching rule and tests. Replaying a malformed source or log must preserve earlier observations. Run `python3 -m unittest discover -s tests -p 'test_standard_target.py'` and the normal build and browser checks before publishing.
