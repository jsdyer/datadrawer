"""Fixed Ontario BPS panels. Only like-for-like reporting calendars share a series."""
from collections import Counter
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from math import isfinite
from pathlib import Path
import re
from statistics import median
from typing import NamedTuple

from openpyxl import load_workbook

from drawers import dump, get, now, row, sha

PACKAGE = 'https://data.ontario.ca/dataset/energy-use-and-greenhouse-gas-emissions-for-the-broader-public-sector'
BASE = 'https://data.ontario.ca/dataset/5e976319-9769-4f77-aab9-d170e0131efe/resource/'
# Each digest is the complete English workbook. A replacement triggers review
# before it can change the five-year comparison population for every year.
BOOKS = {
    2021: (15232, '4727e0fb-d020-4ea8-b27a-20f383d05199/download/2021_final_bps_dataset.xlsx',
           '8a23c0ba1ebe9d5c3f04cfc366aca5c466a780d17051738e2e0c230c71b899c4'),
    2022: (13965, '88c3efde-5bd5-4645-811d-ef1ffe3d05cc/download/2022_final_data_set.xlsx',
           '132d145093fa131d3fb48bdb8faf5ada48fd2b30a7000b91825a807f358bcdec'),
    2023: (14075, 'a2fdbdb2-3cc9-4d30-a60f-58c70f6e3f5a/download/2023_final_data_set.xlsx',
           '345509f5443ed2b1d03a12082b94a1153b0d684990fea58440bd8fe82d007aa2'),
    2024: (16717, 'b6b569cf-5d3a-4b96-9972-ea428c316278/download/2024_final_data_set.xlsx',
           '22313e67070aa2be6291b6c4c59079c6d490076b70c44acf37dce2553f3e2647'),
    2025: (12180, 'ed6cf29c-4bd2-4ed1-b5ac-83c44eae1123/download/2025_final_data_set.xlsx',
           '53701601cc91bcb3079b9446644ebc8f780cee9f4064e430bfb84527f27b39ef'),
}
TYPES = {
    'Library': 'library',
    'K-12 School': 'school',
    'Fire Station': 'fire',
    'Indoor Arena': 'arena',
    'Ice/Curling Rink': 'ice',
    'Museum': 'museum',
    'Performing Arts': 'arts',
    'Hospital (General Medical & Surgical)': 'hospital',
    'College/University': 'college',
    'Police Station': 'police',
    'Office': 'office',
    'Fitness Center/Health Club/Gym': 'fitness',
}
# Baseline from the complete reviewed files, independent of the category
# medians. Do not lower a count without accounting for any lost IDs.
EXPECTED = {
    'library': 179, 'school': 2275, 'fire': 379, 'arena': 87, 'ice': 154, 'museum': 35,
    'arts': 16, 'hospital': 56, 'college': 110, 'police': 67, 'office': 293, 'fitness': 13,
}
# Reviewed TPL name, street, postal code, unchanged area, then Portfolio
# Manager IDs in 2021, 2022–24 and 2025. TPL's BranchCode is the crosswalk.
# 2026-12-17 physical directory, SHA-256 7d8cd731775f94076bfd17d10d1e36f1019587f9189a9837f65c9116f1731c8c
# https://ckan0.cf.opendata.inter.prod-toronto.ca/datastore/dump/7420a950-e62b-41da-826c-32d31c46e8f8
BRANCHES = {
    'AB': ('Albion', '1515 ALBION RD', 'M9V 1B2', 2694.2, 28033140, 35000294, 95830928),
    'FO': ('Fort York', '190 FORT YORK BLVD', 'M5V 0E7', 1487.2, 28033777, 35000323, 95829227),
    'SC': ('Scarborough Civic Centre', '156 BOROUGH DR', 'M1P 4N7', 1347.1, 28034369, 35000367, 95830026),
    'SL': ('St. Lawrence', '171 FRONT ST E', 'M5A 4H3', 449, 28034438, 35000370, 95829830),
    'WS': ('Woodside Square', '1571 SANDHURST CRCL', 'M1V 1V2', 909.7, 28034666, 35000377, 95826973),
    'CL': ('North York Central', '5120 YONGE ST', 'M2N 5N9', 15609.8, 28034182, 35000350, 95828171),
    'AG': ('Agincourt', '155 BONIS AVE', 'M1T 3W6', 2508.4, 28033133, 35000292, 95828654),
    'RD': ('Riverdale', '370 BROADVIEW AVE', 'M4K 2M8', 897.3, 28034320, 35000363, 95827605),
}


class Report(NamedTuple):
    sector: str
    org: str
    name: str
    kind: str
    pid: int
    parent: str
    end: datetime
    address: str
    city: str
    postcode: str
    area: float
    buildings: int
    energy: float
    eui: float
    tonnes: float
    intensity: float


FIELDS = (
    'Sector', 'Organization', 'Property Name', 'Primary Property Type - Self Selected',
    'Portfolio Manager Property ID', 'Portfolio Manager Parent Property ID',
    'Year Ending', 'Address', 'City', 'Postal Code', 'Property GFA - Self-Reported (m²)',
    'Number of Buildings', 'Site Energy Use (GJ)', 'Site EUI (GJ/m²)',
    'Total (Location-Based) GHG Emissions (Metric Tons CO2e)',
    'Total (Location-Based) GHG Emissions Intensity (kgCO2e/m²)',
)


def require(ok, msg):
    if not ok:
        raise ValueError('Ontario building reports · ' + msg)


def reports(year, raw):
    expected, _, pin = BOOKS[year]
    require(sha(raw) == pin, f'review the revised {year} workbook')
    wb = load_workbook(BytesIO(raw), read_only=True, data_only=True)
    try:
        expected_sheet = 'ODC Final Dataset' if year == 2021 else f'{year} BPS ODC final data set'
        require(wb.sheetnames == [expected_sheet], 'unexpected sheet')
        rows = wb.active.values
        columns = next(rows)
        require(all(columns.count(field) == 1 for field in FIELDS), 'field or unit changed')
        fields = [columns.index(field) for field in FIELDS]
        require(columns.count('Year') == (year != 2021), 'year column')
        count = 0
        for count, r in enumerate(rows, 1):
            if year != 2021:
                require(r[columns.index('Year')] == year, 'unexpected source year')
            x = Report(*(r[j] for j in fields))
            require(type(x.pid) is int and x.pid > 0, 'invalid property ID')
            require(x.end in (datetime(year, 12, 31), datetime(year + 1, 8, 31)), 'unknown year end')
            yield x
        require(expected == count, 'row count changed')
    finally:
        wb.close()


def canonical(text):
    return re.sub(r'[\W_]+', '', str(text or '').casefold())


def key_for(x, year):
    for code, (name, street, postal, area, a, b, c) in BRANCHES.items():
        if x.pid != (a if year == 2021 else c if year == 2025 else b):
            continue
        require(x.org == 'City of Toronto' and x.kind == 'Library' and
                canonical(x.name) == canonical(name + ' Library') and
                (x.address, x.postcode, x.area) == (street, postal, area), f'branch mismatch {code}')
        return 'tpl-' + code
    return str(x.pid)


def rejection(x, year, duplicates):
    if x.pid in duplicates:
        return 'ambiguous'
    if x.sector == 'Non-BPS' or x.kind not in TYPES:
        return 'outOfScope'
    if (x.kind == 'K-12 School') != (x.end.month == 8):
        return 'differentCalendar'
    if x.parent != 'Not Applicable: Standalone Property' or x.buildings != 1:
        return 'multi'
    if not all(canonical(z) for z in (x.org, x.name, x.address, x.postcode, x.city)):
        return 'identity'
    if not isinstance(x.area, (int, float)) or x.area < 100:
        return 'small'
    values = (x.energy, x.eui, x.tonnes, x.intensity)
    if 'Not Available' in values:
        return 'unavailable'
    require(all(type(n) in (int, float) and isfinite(n) for n in values), 'unknown value marker')
    # Analysis boundaries, not universal limits or an assessment of accuracy.
    if not (x.energy > 0 and 0 < x.eui <= 25 and x.tonnes >= 0 and x.intensity >= 0):
        return 'range'
    # Allow half a displayed increment per quantity. The emission columns
    # switched from tenths to hundredths for the 2024 release.
    if abs(x.energy - x.eui*x.area) > 0.05 + 0.005*x.area + 0.05*x.eui + 0.0003:
        return 'energyDiscrepancy'
    precision = .05 if year < 2024 else .005
    if abs(1000*x.tonnes - x.intensity*x.area) > precision*(1000 + x.area + .05) + .05*x.intensity + .0001:
        return 'ghgDiscrepancy'
    return ''


def inspect(year, rows):
    seen = Counter(r.pid for r in rows)
    duplicates = {k: n for k, n in seen.items() if n > 1}
    require(duplicates == ({24319621: 2} if year == 2024 else {}), 'unexpected repeated ID')
    accepted, reasons = {}, Counter()
    for x in rows:
        key = key_for(x, year)
        reason = rejection(x, year, duplicates)
        if reason:
            reasons[reason] += 1
            if not (reason == 'unavailable' and key.startswith('tpl-')):
                continue
            x = x._replace(energy=None, eui=None, tonnes=None, intensity=None)
        require(key not in accepted, 'one-to-many property match')
        accepted[key] = x
    return accepted, dict(reasons)


def comparable(records):
    signatures = {(canonical(x.name), x.kind, canonical(x.address), canonical(x.postcode),
                   canonical(x.city), canonical(x.org)) for x in records}
    areas = [x.area for x in records]
    return len(signatures) == 1 and max(areas) <= 1.05 * min(areas)


def panel(by_year):
    histories = {}
    years = sorted(by_year)
    for kind, code in TYPES.items():
        window = years[:-1] if code == 'school' else years
        keys = set.intersection(*({k for k, x in by_year[y].items() if x.kind == kind} for y in window))
        group = {}
        for key in sorted(keys):
            values = [by_year[y][key] for y in window]
            if comparable(values):
                group[key] = values
        require(sum(all(x.eui is not None for x in series) for series in group.values()) >= 10,
                'too few matched properties in ' + code)
        histories[code] = group
    require({k for k in histories['library'] if k.startswith('tpl-')} == {'tpl-'+b for b in BRANCHES},
            'review the Toronto library crosswalk')
    return histories


@lru_cache(maxsize=1)
def imported(seed):
    by_year, audit = {}, {}
    for year, (_, tail, _) in BOOKS.items():
        raw = (Path(seed)/f'{year}.xlsx').read_bytes() if seed else get(BASE + tail, limit=9000000)
        by_year[year], audit[year] = inspect(year, list(reports(year, raw)))
    groups = panel(by_year)
    for code, histories in groups.items():
        eligible = sum(all(x.eui is not None for x in series) for series in histories.values())
        require(eligible == EXPECTED[code], f'review changed {code} coverage')
    return groups, audit, now()


def collect_source(meta, seed, index, errors):
    require(meta['id'] in ('onbuildingenergy', 'onbuildingghg'), 'unknown measure')
    sites = meta['id'] == 'onbuildingenergy'
    groups, audit, observed = imported(seed)
    for ending in BOOKS:
        entries = []
        for kind, code in TYPES.items():
            source_year = ending - int(code=='school')
            if source_year not in BOOKS:
                continue
            j = source_year - min(BOOKS)
            ids = groups[code]
            members = [[k, seq[-1].name, seq[-1].city, seq[j].pid, seq[j].area, seq[j].energy, seq[j].eui,
                        seq[j].tonnes, seq[j].intensity, all(t.eui is not None for t in seq)]
                       for k, seq in ids.items()]
            usable = [v for v in members if v[-1]]
            label = 'August' if code=='school' else 'December'
            source = BASE + BOOKS[source_year][1]
            n = len(usable)
            summary = f'{n:,} matched properties · year ending {label} {ending} · Ontario {source_year} file'
            value = round(median(v[6 if sites else 8] for v in usable), 4)
            entries.append(row(code, f'{kind} · median', value, summary,
                               end=f'{ending}-{8 if code=="school" else 12:02d}', count=n, source=source,
                               rawCount=BOOKS[source_year][0], exclusions=audit[source_year],
                               memberHash=sha(dump(members)), **({'members':members} if sites else {})))
        yield f'{ending}-01', PACKAGE, entries, observed, 'Ontario BPS · 2021–2025 workbooks'
