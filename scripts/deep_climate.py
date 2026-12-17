"""Reproduce the fixed Antarctic ice-core exhibit from the reviewed NCEI files.

    python3 scripts/deep_climate.py [directory_with_source_files]
    python3 scripts/deep_climate.py --check

This is an independent years-before-1950 scale. It must never be imported as
civil years or merged by row position. Review the metadata, sparse values,
chronologies, limits, credits and links before changing either edition pin.
"""
import argparse
import csv
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'web/deep-climate/records.json'
BASE = 'https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/'
SOURCES = {
    'gas': {
        'study': '17975',
        'url': BASE + 'antarctica2015co2composite-noaa.txt',
        'doi': '10.25921/n8y4-bp27',
        'article': '10.1002/2014GL061957',
        'modified': '2024-08-16',
        'sha256': '40c9c175ab754530be3ecc53d2ac833c1979804f8a1bcccae185af66679ac08f',
        'columns': ['age_gas_calBP', 'co2_ppm', 'co2_1s_ppm'],
    },
    'ice': {
        'study': '6080',
        'url': BASE + 'epica_domec/edc3deuttemp2007-noaa.txt',
        'doi': '10.25921/8t7e-z147',
        'article': '10.1126/science.1141038',
        'modified': '2024-04-29',
        'sha256': 'b32246a1f1a91cecca059b8c2af7c0d66cf2dd1053ad78d306d2b06b9dc196ec',
        'columns': ['Bag', 'depth_top_m', 'age_calBP', 'Deuterium', 'Temperature'],
    },
}
COUNTS = {'gas': 1901, 'ice': 5800}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_source(src, directory):
    if directory:
        raw = (directory / src['url'].rsplit('/', 1)[1]).read_bytes()
    else:
        req = Request(src['url'], headers={'User-Agent': 'CoolCode.ca Data Drawer reference review'})
        with urlopen(req, timeout=60) as response:
            require(response.status == 200 and not response.headers.get('Content-Range'), 'Partial file')
            raw = response.read(1_000_001)
    require(sha256(raw).hexdigest() == src['sha256'], 'Changed or incomplete NOAA file. Review its edition.')
    return raw


def parse(kind, raw):
    src = SOURCES[kind]
    lines = raw.decode('utf-8-sig').splitlines()
    tags = [
        '# Dataset_DOI: ' + src['doi'], '#   DOI: ' + src['article'],
        '# NOAA_Landing_Page: https://www.ncei.noaa.gov/access/paleo-search/study/' + src['study'],
        '#   Date: ' + src['modified'],
    ]
    require(all(line in lines for line in tags), 'Unexpected study or publication')
    content = csv.reader((s for s in lines if not s.startswith('#')), delimiter='\t', strict=True)
    require(next(content, None) == src['columns'], 'Unexpected measurement order')
    rows = []
    for row in content:
        require(len(row) == len(src['columns']), 'Incorrect field count')
        if kind == 'gas':
            rows.append(list(map(float, row)))
        else:
            rows.append([int(row[0]), float(row[1]), float(row[2]),
                         *(None if v == 'NA' else float(v) for v in row[3:])])
    validate_rows(kind, rows)
    return rows


def numeric(value):
    return type(value) in (int, float) and math.isfinite(value)


def validate_rows(kind, rows):
    require(len(rows) == COUNTS[kind], 'Unexpected number of samples')
    previous = -math.inf
    for pos, row in enumerate(rows):
        require(len(row) == len(SOURCES[kind]['columns']), 'Malformed sample')
        if kind == 'gas':
            age, ppm, sigma = row
            require(numeric(ppm) and 150 <= ppm <= 400 and numeric(sigma) and 0 < sigma < 20,
                    'Check CO2 and sigma units')
        else:
            bag, depth, age, isotope, temp = row
            require(type(bag) is int and bag == pos+1 and numeric(depth) and depth == round(0.55*pos, 2),
                    'Check ice sample identity and depth')
            if bag in {170, 219, 536} or bag <= 12:
                require(isotope is None, 'Missing deuterium observation replaced')
            else:
                require(numeric(isotope) and -500 < isotope < -300, 'Check deuterium')
            if bag <= 12:
                require(temp is None, 'Missing temperature replaced')
            else:
                require(numeric(temp) and -20 < temp < 10, 'Check temperature anomaly')
        require(numeric(age) and age > previous, 'Duplicate, invalid or disordered sample age')
        previous = age
    time = 0 if kind == 'gas' else 2
    endpoints = (-51.03, 805668.87) if kind == 'gas' else (-50, 801662)
    require((rows[0][time], rows[-1][time]) == endpoints, 'Unexpected dated coverage')


def digest(rows):
    return sha256(json.dumps(rows, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def validate(doc):
    require(doc['schema'] == 1 and date.fromisoformat(doc['checked']) >=
            max(date.fromisoformat(src['modified']) for src in SOURCES.values()), 'Invalid review')
    count = 0
    for kind, src in SOURCES.items():
        series = doc[kind]
        require(series['source'] == src, 'Wrong record provenance')
        validate_rows(kind, series['rows'])
        require(series['digest'] == digest(series['rows']), 'Record checksum mismatch')
        usable = sum(row[1 if kind == 'gas' else 4] is not None for row in series['rows'])
        require(usable == series['count'], 'Invalid number of numeric observations')
        count += usable
    require(count == doc['count'], 'Review totals')


def build(directory=None):
    snapshot = dict(schema=1, checked=datetime.now(timezone.utc).date().isoformat(), count=0)
    for kind, src in SOURCES.items():
        rows = parse(kind, read_source(src, directory))
        usable = sum(row[1 if kind == 'gas' else 4] is not None for row in rows)
        snapshot[kind] = dict(source=src, count=usable, digest=digest(rows), rows=rows)
        snapshot['count'] += usable
    validate(snapshot)
    return snapshot


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, nargs='?')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        snapshot = json.loads(DEST.read_text(encoding='utf-8'))
        validate(snapshot)
    else:
        snapshot = build(args.directory)
        payload = json.dumps(snapshot, separators=(',', ':'), allow_nan=False)
        with tempfile.NamedTemporaryFile(dir=DEST.parent, mode='w', delete=False) as stream:
            stream.write(payload + '\n')
        pending = Path(stream.name)
        pending.chmod(0o644)
        pending.replace(DEST)
    print(f"Verified {snapshot['gas']['count']:,} gas readings and {snapshot['ice']['count']:,} temperature estimates")
