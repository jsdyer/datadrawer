"""Reconcile a local Public APIs Live export with the CoolCode registers.

Never executes input, visits submitted URLs or infers access from a status code.
Use the source pinned in docs/public-apis-live.md for the published counts.
"""
import argparse
import hashlib
import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = '837b2cc2c73fe6208570005713d1b113e70c663dc030d87b1850bc277ab318ee'

# Each entry describes the feature actually checked, independent of a directory
# health badge. A related source can cover a different geography or API product.
PICKS = {
    'datasetexplorer': ('city-new-york-open-data city-new-york-city-opendata open-government-act '
                        'humanitarian-data-exchange open-government-canada open-government-france open-government-germany '
                        'open-government-luxembourg open-government-queensland-government '
                        'open-government-slovenia open-government-south-australian-government '
                        'open-government-switzerland open-government-uk open-government-west-australia'),
    'weatherwindow': 'open-meteo-ensemble',
    'researchledger': 'europe-pmc',
    'sunledger': 'pvgis',
    'holidayclock': 'openholidays-api',
    'tidereceipt': 'noaa-co-ops',
    'gridpulse': 'uk-carbon-intensity',
    'packagepulse': 'hex nuget packagist',
    'setlistatlas': 'phishin itunes-search itunes-search-developer',
    'bookgraveyard': 'poetrydb',
    'carbench': 'fueleconomy',
    'maplegarage': 'nhtsa',
}
ALTERNATIVES = {
    'nhtsa-vehicle-recalls': ('carbench', 'NHTSA directly, skipping the listed reseller'),
    'gutendex': ('bookgraveyard', 'Project Gutenberg catalogue feed'),
    'open-government-argentina': ('datasetexplorer', 'City of Buenos Aires only'),
    'open-government-colombia': ('datasetexplorer', 'datos.gov.co catalogue, different from DANE'),
    'nager-date-nagerholidays': ('holidayclock', 'Use OpenHolidays for school breaks'),
}
# A match here identifies an existing feature, never a new addition.
KNOWN = {
    'urlhaus':'malwarelineage', 'wikipedia-en':'commonslens',
    'digitalocean-status':'statusledger', 'endoflife-date':'rackexpiry',
    'open-food-facts':'labelcompare', 'bclaws':'lawdelta', 'represent-by-open-north':'civiclookup',
    'usaspending-gov':'datadrawer', 'art-institute-of-chicago-api':'arttimeline',
    'cloudflare-trace-cloudflare':'colocheck', 'setlist-fm':'setlistatlas',
    'recreation-information-database':'recreationatlas', 'tranco':'ispreportcard',
    'wikidata':'screenplaces', 'canada-holidays-api':'holidayclock',
    'drivebc-s-open511-api':'roadpulse', 'gbif-api':'museumdrawer',
    'inaturalist':'mushroomcalendar', 'semantic-scholar':'researchledger',
    'usgs-earthquake-hazards-program':'quakeecho', 'worms':'marinenames',
    'epss':'patchsignal', 'shodan-internetdb':'ipsnapshot', 'uk-police':'datadrawer',
    'city-bikes':'dockdiary', 'transitland':'transitreceipt',
    'transport-for-london-england':'transitreceipt', 'aviationweather':'flightweather',
    'nasa-power':'sunledger',
    'bc-ferries': 'ferryrecord', 'musicbrainz': 'formatshift',
    'xeno-canto': 'dawnchorus', 'launch-library-2': 'launchledger',
    'uk-bank-holidays': 'holidayclock', 'airportmiles': 'planehere',
    'open-meteo-marine': 'oceanobservatory', 'crossref-metadata-search': 'researchledger',
    'open-library': 'bookgraveyard', 'art-institute-of-chicago': 'arttimeline',
    'metropolitan-museum-of-art': 'arttimeline', 'macrostrat': 'fossilneighbours',
    'obis': 'marinenames', 'datacite': 'researchledger', 'gbif': 'saraatlas',
}
GENERIC = {'github.com','gitlab.com','rapidapi.com','postman.com','google.com','microsoft.com'}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def host(url):
    try:
        target = urlsplit(url)
        if target.scheme in ('http', 'https') and target.hostname:
            return target.hostname.removeprefix('www.')
    except (ValueError, TypeError):
        pass
    return ''


def inventory(root=ROOT):
    other = load(root / 'scripts/tool-sources.json')['tools']
    seen = defaultdict(set)
    for slug, record in other.items():
        for service in record['services']:
            seen[service['host'].removeprefix('www.')].add(slug)
    charts = load(root / 'dist/data/api-register.json')['active']
    for service in charts:
        for c in service['collections']:
            requests = [c.get('request') or {}, *(c.get('additional_requests') or [])]
            for req in requests:
                origin = host(req.get('url') or c['url'])
                if origin:
                    seen[origin].add('datadrawer')
    return seen


def decisions(root=ROOT):
    result = {}
    def mark(key, status, tool, note=''):
        if key in result:
            raise ValueError('Conflicting decisions for '+key)
        result[key] = dict(decision=status, tool=tool, note=note)
    for tool, ids in PICKS.items():
        for key in ids.split():
            mark(key, 'feature', tool)
    for key, (tool, note) in ALTERNATIVES.items():
        mark(key, 'alternative', tool, note)
    for key, tool in KNOWN.items():
        mark(key, 'existing', tool)
    for row in load(root / 'web/data/source-guides.json'):
        spec = row.get('candidate_api', {})
        if spec.get('directory_id'):
            mark(spec['directory_id'], 'registration', spec['tool'], spec['access'])
    for row in load(root / 'web/data/companion-apis.json'):
        if row.get('batch') == 'tool-launch':
            mark(row['directory_id'], row['kind'], row['tool'], row['refresh'])
    for idea in load(root / 'web/data/tool-proposals.json'):
        mark(idea['directory_id'], 'proposal', idea['proposal'], idea['access'])
    return result


STOP = set("""and any are use for into new that about the this from show one two only your can has all
    explore compare tools from other key free service api data public get list records search using
    global open online live world how available real time web provides official all more information
    access developer allows simple see find official database retrieve site integration available source
    json xml return based rest services endpoints used check openapi read link have each api""".split())


def words(value):
    s = unicodedata.normalize('NFKD', value.casefold()).encode('ascii', 'ignore').decode()
    return {w for w in re.findall('[a-z][a-z0-9]{2,}',s) if w not in STOP}


def make_index(catalogue):
    """Rank suggestions by distinctive phrases in a local catalogue. No network access."""
    index = defaultdict(list)
    for t in catalogue:
        name = words(t['title']+' '+' '.join(t.get('tags', [])))
        text = words(t['description'])
        for key in name | text:
            index[key].append((t['id'], 2 if key in name else 1))
    def find(row):
        votes = defaultdict(dict)
        name = words(row['name'])
        for word in sorted(name | words(row.get('description') or '')):
            items = index.get(word, [])
            if not items or len(items)>len(catalogue)/10:
                continue
            weight = math.log((len(catalogue)+1)/(len(items)+1))
            for tool, mult in items:
                votes[tool][word] = weight * mult * (2 if word in name else 1)
        candidates = [(sum(v.values()), tool, sorted(v)) for tool,v in votes.items()
                      if len(v)>=2 or (name.intersection(v) and max(v.values())>=18)]
        return [dict(tool=tool, terms=terms) for _,tool,terms in sorted(candidates,reverse=True)[:3]]
    return find


def review(raw, seen, choices, suggest=None):
    rows = json.loads(raw)
    digest = hashlib.sha256(raw).hexdigest()
    matches = []
    keys = set()
    for row in rows:
        key = row['id']
        if not key or key in keys:
            raise ValueError('Missing or duplicate directory ID')
        keys.add(key)
        domain = host(row.get('url', ''))
        same = sorted(seen.get(domain, ())) if domain and domain not in GENERIC else []
        status = choices.get(key, dict(decision='check_host' if same else 'unassessed'))
        matches.append(dict(id=key, category=row['category'], listed_auth=row['auth'],
                            listed_status=row['status'], same_host=same,
                            possible_matches=suggest(row) if suggest else [], **status))
    missing = sorted(set(choices) - keys)
    if missing and digest == SNAPSHOT:
        raise ValueError('Unexpected missing decisions '+str(missing))
    totals = {k:dict(sorted(Counter(row[k] for row in matches).items()))
              for k in ('listed_auth','listed_status','decision')}
    return dict(sha256=digest, pinned=digest == SNAPSHOT, rows=len(rows),
                categories=len({r['category'] for r in matches}),
                with_text_matches=sum(bool(r['possible_matches']) for r in matches),
                totals=totals, missing_ids=missing, entries=matches)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('export', type=Path, help='Local copy of data/apis.json')
    parser.add_argument('--output', type=Path, help='Optional JSON file with individual directory IDs')
    parser.add_argument('--tools', type=Path, help='Optional local copy of the hub data/tools.json')
    args = parser.parse_args()
    parser_tools = load(args.tools) if args.tools else None
    report = review(args.export.read_bytes(), inventory(), decisions(),
                    make_index(parser_tools) if parser_tools else None)
    if args.output:
        if args.output.resolve() == args.export.resolve():
            parser.error('Choose a separate output file')
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'entries'}, indent=2))
