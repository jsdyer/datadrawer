"""Deterministic review queue. Only read the validated archive, never edit it."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from math import isclose
import csv
import os
import re

from archive import read, save
from revisions import classify, rows_by_id

RULES = {
    'standard_target': 'Service target changed', 'standard_met': 'Service assessment changed',
    'standard_missing': 'Service standard absent', 'standard_back': 'Service standard returned',
    'standard_wording': 'Service wording changed',
    'permit_date': 'Permit date moved', 'permit_area': 'Permit area moved',
    'permit_missing': 'Permit number absent', 'permit_back': 'Permit number returned',
    'space': 'Spacing in identifiers', 'missing': 'Row absent', 'blank': 'Number became blank',
    'definition': 'Name or unit changed', 'zero': 'To or from zero', 'sign': 'Sign changed',
    'scale': 'Tenfold or more', 'large': 'At least 25% change',
    'return': 'Earlier value returned', 'old': 'At least 10 years later',
}
THRESHOLDS = dict(years=10, factor=10, percent=25)
CAUTION = re.compile(r'\b(provisional|preliminary|partial|incomplete)\b', re.I)


def period_end(period, rate):
    start = date.fromisoformat(period + '-01' if len(period) == 7 else period[:10])
    months = {'month': 1, 'quarter': 3, 'year': 12, 'decade': 120}.get(rate)
    if not months or len(period) > 7:
        return start
    year, month = divmod(start.month - 1 + months, 12)
    return date(start.year + year, month + 1, 1) - timedelta(days=1)


def day(stamp):
    return datetime.fromisoformat(stamp).astimezone(timezone.utc).date()


def numeric_reasons(x, y, historic, previous):
    if isclose(x, y, rel_tol=1e-12, abs_tol=0):
        return []
    tags = []
    if x == 0 or y == 0:
        tags.append('zero')
    elif (x < 0) != (y < 0):
        tags.append('sign')
    else:
        a, b = sorted((abs(x), abs(y)))
        if b >= THRESHOLDS['factor'] * a:
            tags.append('scale')
        elif abs(y - x) * 100 >= abs(x) * THRESHOLDS['percent']:
            tags.append('large')
    if y in previous:
        tags.append('return')
    if historic:
        tags.append('old')
    return tags


def record(id_, x, y, unit, tags, **other):
    return dict(id=id_, name=(y or x)['name'], unit=(y or x).get('unit', unit),
                x=x and x['value'], y=y and y['value'], flags=tags, **other)


def spacing(rows):
    keys = defaultdict(list)
    for key in rows:
        keys[' '.join(key.split())].append(key)
    return {key for group in keys.values() if len(group) > 1 for key in group}


def compare_period(key, period, meta, versions, counts):
    """Match only equal IDs under the same definition, within one observation period."""
    default = meta.get('unit', '')
    rate = 'decade' if key == 'nzdecades' else meta.get('period', 'year' if key == 'licences' else 'month')
    end = period_end(period, rate)
    seen = defaultdict(set)
    current = rows_by_id(versions[0])
    for n, after in enumerate(versions):
        before = versions[n-1] if n else None
        old = current if n else {}
        current = rows_by_id(after) if n else current
        collisions = spacing(current) - spacing(old)
        if not before and not collisions:
            continue
        saved = day(after['observed'])
        historical = (saved.year - THRESHOLDS['years'], saved.month, saved.day) >= (end.year, end.month, end.day)
        hits = []
        for i in sorted((current.keys() | old.keys()) if n else collisions):
            a, b = old.get(i), current.get(i)
            kind = classify(a, b, default)
            tags, extra = [], {}
            if i in collisions:
                tags.append('space')
            if kind == 'changed':
                counts['numeric'] += 1
                tags += numeric_reasons(a['value'], b['value'], historical, seen[i])
                seen[i].add(a['value'])
            elif kind == 'availability':
                if b['value'] is None:
                    tags.append('blank')
                seen.pop(i, None)
            elif kind == 'removed':
                tags.append('missing')
                seen.pop(i, None)
            elif kind == 'definition':
                tags.append('definition')
                extra.update(old_name=a['name'], old_unit=a.get('unit', default))
                seen.pop(i, None)
            if tags:
                if any(CAUTION.search((r or {}).get('detail', '') or '') for r in (a, b)):
                    extra['provisional'] = True
                hits.append(record(i, a, b, default, tags, **extra))
        if hits:
            book = dict(drawer=key, period=period, later=n, saved=after['observed'], hits=hits,
                        after=after['hash'], source=after['source'], edition=after.get('revision',''))
            if n:
                book.update(earlier=n-1, observed=before['observed'], before=before['hash'],
                            prior_source=before['source'], prior_edition=before.get('revision',''),
                            open_period=day(before['observed']) <= end)
            yield book


def permit_changes(log):
    """The original January baseline and prior outside comparisons are not new changes."""
    state, known = {}, set()
    for n, edition in enumerate(log['editions']):
        hits = []
        for number, issued, area in edition['changes']:
            prior = state.get(number)
            tags = []
            if issued is None:
                del state[number]
                tags.append('permit_missing')
            else:
                if prior:
                    if prior[0] != issued:
                        tags.append('permit_date')
                    if prior[1] != area:
                        tags.append('permit_area')
                elif number in known:
                    tags.append('permit_back')
                state[number] = (issued, area)
                known.add(number)
            if n and tags:
                hits.append(dict(id=number, name='Vancouver permit', x=prior and prior[0], y=issued,
                                 old_area=prior and prior[1], area=area, unit='', flags=tags))
        if len(state) != edition['count']:
            raise ValueError('Unreplayable permit edition')
        if hits:
            last = log['editions'][n-1]
            yield dict(drawer='vanpermits', period='permits', earlier=n-1, later=n,
                       observed=last['observed'], saved=edition['observed'], hits=hits,
                       source=log['source'], before=last['source_sha256'], after=edition['source_sha256'],
                       file='permit-log.json')


def scan(root, coverage=None):
    status = read(root / 'status.json')
    totals = Counter(drawers=len(status['drawers']), numeric=0, editions=0, periods=0, pairs=0, rows=0)
    groups, names = [], {}
    for key, meta in sorted(status['drawers'].items()):
        names[key] = dict(name=meta['name'], publisher=meta.get('publisher',''), url=meta['url'])
        folder = root / key
        latest = read(folder / 'index.json')['latest']
        for filename in sorted({entry['file'] for entry in latest.values()}):
            by_period = defaultdict(list)
            for e in read(folder / filename):
                if coverage is not None:
                    entry = coverage[key, e["observed"][:7]]
                    entry["editions"] += 1
                    entry["rows"] += len(e["rows"])
                    entry["revisions"] += int(bool(by_period[e["period"]]))
                by_period[e['period']].append(e)
                totals['rows'] += len(e['rows'])
            for t, editions in sorted(by_period.items()):
                totals.update(periods=1, editions=len(editions), pairs=len(editions)-1)
                for group in compare_period(key, t, meta, editions, totals):
                    group['file'] = filename
                    groups.append(group)
        if key == 'vanpermits' and (folder / 'permit-log.json').exists():
            groups.extend(permit_changes(read(folder / 'permit-log.json')))
        if key == 'standards' and (folder / 'target-log.json').exists():
            from standard_target import changes
            groups.extend(changes(read(folder / 'target-log.json')))
    groups.sort(key=lambda g: g['saved'], reverse=True)
    tags = Counter(f for g in groups for h in g['hits'] for f in h['flags'])
    totals.update(flagged=sum(len(g['hits']) for g in groups), affected=len({g['drawer'] for g in groups}))
    totals['focus'] = sum(h['flags'] != ['old'] for g in groups for h in g['hits'])
    return dict(version=1, checked=status.get('attempted'), totals=totals, labels=RULES,
                thresholds=THRESHOLDS, counts=tags, drawers=names, groups=groups)


def write_coverage(stage, coverage, report, ledger):
    """One line per collection and UTC capture month. A reporting period can be much older."""
    from raw_evidence import REVIEWED
    for g in report["groups"]:
        entry = coverage[g["drawer"], g["saved"][:7]]
        entry["flags"] += len(g["hits"])
        entry["priority"] += sum(h["flags"] != ["old"] for h in g["hits"])
    for name, key in [("files","observed"), ("checks","observed"), ("failures","first")]:
        for item in ledger[name]:
            rec = coverage[item["drawer"], item[key][:7]]
            rec[name] += 1
            if name == "files":
                rec["accepted"] += int(item["accepted"])
    columns = ["editions", "rows", "revisions", "flags", "priority", "files", "accepted", "checks", "failures"]
    def safe(value):
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
    with (stage / "oddities/scan/coverage.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(["capture_month_utc", "collection", "name", "publisher", "source",
                      "current_reviewed_inputs", "period_editions", "archived_rows", "revised_editions",
                      "flagged_rows", "priority_flags", "file_captures", "accepted_file_captures",
                      "response_fingerprints", "failure_episodes_started"])
        for (drawer, month), stats in sorted(coverage.items()):
            meta = report["drawers"][drawer]
            out.writerow([month, drawer, safe(meta["name"]), safe(meta["publisher"]), meta["url"],
                          len(REVIEWED.get(drawer, {})), *(stats[c] for c in columns)])


def generate(stage):
    from raw_evidence import audit_evidence
    root = stage / 'data'
    ledger = audit_evidence(root)
    # Give maintainers time to split long histories well before hosting limits.
    sizes = {p: p.stat().st_size for p in root.rglob("*") if p.is_file()}
    for path, size in sizes.items():
        if size >= 35 * 2**20:
            print(f"::warning::Plan to partition data/{path.relative_to(root)} ({size // 2**20} MiB).")
    if sum(sizes.values()) >= 500 * 2**20:
        print("::warning::Data archive above 500 MiB. Review storage and plan a migration.")
    coverage = defaultdict(Counter)
    report = scan(root, coverage)
    report['originals'] = len(ledger['files'])
    report['failures'] = ledger['failures']
    save(stage / 'oddities/scan/report.json', report)
    save(stage / 'oddities/scan/evidence.json', ledger)
    write_coverage(stage, coverage, report, ledger)
    counts = report['totals']
    print('Checked Data oddities', dict(counts), 'original captures', report['originals'])
    if os.getenv('GITHUB_STEP_SUMMARY') and os.getenv('GITHUB_ACTIONS') == 'true':
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as out:
            print('### [Data oddities](https://coolcode.ca/datadrawer/oddities/scan/)\n', file=out)
            print(f"{counts['flagged']:,} review candidates across {counts['pairs']:,} saved edition pairs "
                  f"and identifier checks. {report['originals']:,} source captures. These are archive totals.", file=out)
