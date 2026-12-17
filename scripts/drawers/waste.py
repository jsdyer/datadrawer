"""Four Statistics Canada waste tables. Keep pre-2018 classifications separate."""
import csv
from datetime import date
from io import BytesIO, StringIO
from itertools import product
import json
import re
from zipfile import ZipFile

from drawers import get, now, row, sha

DISPOSAL, DIVERSION, SOURCES, MATERIALS = '38100032', '38100179', '38100033', '38100034'
GEOS = ('11124', '10', '11', '12', '13', '24', '35', '46', '47', '48', '59', '6')
FIELDS = {
    DISPOSAL: ('Sources of waste for disposal',),
    DIVERSION: ('Type of materials diverted', 'Sources of materials prepared for recycling'),
    SOURCES: ('Sources of diverted materials',),
    MATERIALS: ('Type of materials diverted',)
}
HEAD = ['REF_DATE', 'GEO', 'DGUID']
TAIL = 'UOM UOM_ID SCALAR_FACTOR SCALAR_ID VECTOR COORDINATE VALUE STATUS SYMBOL TERMINATED DECIMALS'.split()
FLAGS = {'x':'Suppressed', '..':'Unavailable', '':'', 'r':'Revised', 'p':'Preliminary', 't':'Series ended'}


def require(condition, reason):
    if not condition:
        raise ValueError('Statistics Canada waste: '+reason)


def expected(prod, year):
    if prod == MATERIALS:
        # The official archived file has an irregular start, three terminated
        # paper subcategories and no cells for the two 2018 definitions.
        ids = set(range(1, 17))
        if year == 2002:
            ids -= {9, 10, 12, 16}
        elif year >= 2010:
            ids -= {2, 3, 4}
        keys = set(product(range(1,13), ids))
        if year == 2002:
            keys.remove((6,8))  # Québec mixed metals is absent in this edition.
        return keys
    if prod == DIVERSION:
        return set(product(range(1,13), range(1,19), range(1,4)))
    return set(product(range(1,13),range(1, 4 if prod==DISPOSAL else 3)))


def dimensions(meta, raw):
    # The free-form notes in some tables contain unescaped double quotes.
    # Only read the tabular part before the symbol legend.
    prefix, marker, _ = raw.partition('\nSymbol Legend')
    require(marker, 'missing table dictionary')
    d = list(csv.reader(StringIO(prefix), strict=True))
    title, prod, _, url, _, status, freq, start, through, dims = d[1][:10]
    old = prod in (MATERIALS, SOURCES)
    require((title, prod, url)==(meta['table_title'],meta['product'],meta['url'])
            and status.startswith('ARCHIVED -' if old else 'CURRENT -'), 'wrong source edition')
    names = ['Geography',*FIELDS[prod]]
    require(int(dims)==len(names) and [r[:2] for r in d[4:4+len(names)]]==
            [[str(i),n] for i,n in enumerate(names,1)], 'dimensions changed')
    before, after = date.fromisoformat(start),date.fromisoformat(through)
    require(before==date(2018 if prod==DIVERSION else 2002,1,1) and after.month==after.day==1
            and after<=date.today() and (after.year==2016 if old else after.year>=2024),
            'missing or invalid coverage')
    if prod==DIVERSION:
        require(freq=='Occasional','review new release frequency')
        years={2018,2020,2022,2023,2024}
    else:
        require(freq=='Every 2 years' and after.year%2==0,'unexpected year sequence')
        years=set(range(before.year,after.year+1,2))
    mapping = [{} for n in names]
    first = next(i for i,r in enumerate(d) if r[:2]==['Dimension ID','Member Name'])
    for r in d[first+1:]:
        if not r:
            continue
        pos,label,code,key,_,end = r[:6]
        i,j = int(pos)-1,int(key)
        require(0<=i<len(names) and j>0 and label and j not in mapping[i], 'duplicate or invalid member')
        if i==0:
            require(code=='['+GEOS[j-1]+']','place code changed')
        require(end in ('','t'),'unexpected termination')
        mapping[i][j]=(label,end)
    shape={DISPOSAL:[12,3],MATERIALS:[12,18],SOURCES:[12,2],DIVERSION:[12,18,3]}[prod]
    require(all(set(m)==set(range(1,n+1)) for m,n in zip(mapping,shape)), 'member list changed')
    # The interface interprets sector IDs numerically. If CSV and dictionary
    # change together, still stop before swapping household and other sources.
    if prod in (DIVERSION, MATERIALS):
        require(mapping[1][1] == ('All materials diverted', ''), 'material total changed')
    if prod != MATERIALS:
        kind = 'waste for disposal' if prod == DISPOSAL else 'diverted materials'
        labels = ['All', 'Residential', 'Non-residential']
        if prod == SOURCES:
            labels = labels[1:]
        require(all(mapping[-1][j] == (name+' sources of '+kind, '')
                    for j, name in enumerate(labels, 1)), 'sector order changed')
    return mapping,years,after.year


def decode(meta, binary):
    prod=meta['product']
    with ZipFile(BytesIO(binary)) as z:
        require(sorted(z.namelist())==[prod+'.csv',prod+'_MetaData.csv']
                and sum(m.file_size for m in z.infolist())<12_000_000, 'unexpected ZIP contents')
        m,years,end=dimensions(meta,z.read(prod+'_MetaData.csv').decode('utf-8-sig'))
        source=csv.DictReader(StringIO(z.read(prod+'.csv').decode('utf-8-sig')),strict=True)
        require(source.fieldnames==HEAD+list(FIELDS[prod])+TAIL, 'unexpected CSV header')
        return parse(meta,m,years,end,source)


def parse(meta,m,years,end,source):
    prod=meta['product']
    cells, vectors = {}, {}
    for r in source:
        require(None not in r and None not in r.values(), 'broken CSV record')
        y = int(r['REF_DATE'])
        coord = r['COORDINATE']
        keys = tuple(map(int,coord.split('.')))
        require(len(keys)==len(m) and str(y)==r['REF_DATE'] and y<=end
                and (y in years or (prod==DIVERSION and y>2024)), 'unexpected date or coordinate')
        require(keys not in cells.setdefault(y,{}),'duplicate observation')
        labels=[d[j] for d,j in zip(m,keys)]
        require([r[c] for c in ['GEO',*FIELDS[prod]]]==[item[0] for item in labels]
                and r['TERMINATED']==('t' if any(t for _,t in labels) else ''), 'mislabelled member')
        code=GEOS[keys[0]-1]
        vintage='2016' if prod in (MATERIALS,SOURCES) else '2021'
        prefix={'11124':'A0000','6':'A0001'}.get(code,'A0002')
        require(r['DGUID']==vintage+prefix+code, 'wrong census geography')
        vector=r['VECTOR']
        require(re.fullmatch('v[1-9][0-9]*',vector) and vectors.setdefault(coord,vector)==vector,
                'vector changed within table')
        require([r[c] for c in ('UOM','UOM_ID','SCALAR_FACTOR','SCALAR_ID','DECIMALS')]==
                ['Tonnes','287','units','0','0'], 'unexpected scale or units')
        val,status,symbol=r['VALUE'],r['STATUS'],r['SYMBOL']
        require(symbol in ('','r','p') and ((not status and re.fullmatch('[0-9]+',val)) or
                (status in ('x','..') and not val)), 'unexpected quantity or missing-value flag')
        sector = 0 if prod==MATERIALS else keys[-1]-(0 if prod==SOURCES else 1)
        material = labels[1][0] if prod in (DIVERSION,MATERIALS) else ''
        title=' · '.join(x for x in [r['GEO'],material,('All sources','Residential','Non-residential')[sector]] if x)
        detail=' · '.join([x for x in [FLAGS[status],FLAGS[symbol],FLAGS[r['TERMINATED']],vector] if x])
        cells[y][keys]=row(vector,title,int(val) if val else None,detail,
                           area=code,place=r['GEO'],sector=sector,material=material,
                           status=status,symbol=symbol,ended=bool(r['TERMINATED']))
    require(years<=cells.keys() and max(cells)==end, 'missing survey period')
    require(len(set(vectors.values()))==len(vectors) and sha(json.dumps(vectors,sort_keys=True,separators=(',',':')))==meta['vectors_sha256'],
            'coordinate-to-vector mapping differs from reviewed series')
    for y,block in cells.items():
        require(set(block)==expected(prod,y),'incomplete or shifted year '+str(y))
        require(block[(1,)*len(m)]['value'] is not None,'missing national value')
        if prod==DISPOSAL:
            for place in range(1,13):
                total,home,other=[block[place,c]['value'] for c in (1,2,3)]
                if None not in (total,home,other):
                    require(abs(total-home-other)<=1, 'sector totals outside rounding tolerance')
    return cells


def collect_source(meta, seed, index, errors):
    raw=(seed/('src-'+meta['product']+'.zip')).read_bytes() if seed else get(meta['feed'],2_000_000)
    cells=decode(meta,raw)
    stamp=now()
    for y,records in sorted(cells.items()):
        yield str(y)+'-01',meta['feed'],list(records.values()),stamp
