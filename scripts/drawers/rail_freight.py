"""Read Statistics Canada's entire railway carloadings cube on each check.

Keep monthly tonnes and, when defined, cars. TEUs and intermodal units
are distinct measures used to check the download, never counted as cars.
"""

import csv
from datetime import date
from io import BytesIO, TextIOWrapper
import json
import re
from zipfile import ZipFile

from drawers import get, now, row, save, sha

CUBE = "23100216"
HEADER = ["REF_DATE", "GEO", "DGUID", "Railway carloading components", "Estimates",
          "UOM", "UOM_ID", "SCALAR_FACTOR", "SCALAR_ID", "VECTOR", "COORDINATE",
          "VALUE", "STATUS", "SYMBOL", "TERMINATED", "DECIMALS"]
GEO = {1: ("ca", "Canada"), 2: ("ea", "Eastern division"), 3: ("we", "Western division")}
MEASURES = {
    1: ("Number of rail cars", "Number", "223", range(2, 66)),
    2: ("Tonnes", "Tonnes", "287", range(1, 76)),
    3: ("Units", "Units", "300", (67, 68, 70, 71, 73, 75)),
    4: ("Twenty feet equivalent units", "Twenty feet equivalent units", "295", (67, 70)),
}
KEYS = {f"{g}.{b}.{e}": (g, b, e) for g in GEO for e in MEASURES for b in MEASURES[e][3]}
# Reviewed coordinate -> label, geography, DGUID, measure and vector map.
# A reordered file is acceptable. New classifications require explicit review.
CATALOGUE = "2cc6cd49308c2422cfcdd7a291e47f958e757b4c6cec1f345095ee8ac6917ef0"
METADATA = CUBE+"_MetaData.csv"
FILE = CUBE+".csv"


def months(last):
    end = date.fromisoformat(last)
    if end.day != 1 or end > date.today() or end.year < 1999:
        raise ValueError("Invalid railway end date")
    return [f"{m//12:04}-{m%12+1:02}" for m in range(1999*12, end.year*12+end.month)]


def metadata(lines):
    title, product, _, url, _, state, cadence, start, end, dimensions, *_ = lines[1]
    if not (product == CUBE and title == "Railway carloadings statistics, by total tonnage transported, monthly"
            and url == "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=2310021601"
            and state.startswith("CURRENT -") and cadence == "Monthly"
            and start == "1999-01-01" and dimensions == "3"
            and [r[1] for r in lines[4:7]] == ["Geography", HEADER[3], HEADER[4]]):
        raise ValueError("Unexpected railway cube or dimensions")
    members = {}
    for entry in lines[9:]:
        if not entry:
            break
        dim, name, _, member, parent, closed = entry[:6]
        key = (int(dim), int(member))
        if closed or key in members:
            raise ValueError("Repeated or retired railway category")
        members[key] = name
    if len(members) != 82:
        raise ValueError("Changed railway categories")
    return months(end), members


def check_sum(values, parent, children, offset=0):
    if parent is None or None in children:
        return
    if parent != sum(children) and parent - sum(children) != offset:
        raise ValueError("Railway components disagree with published total "+values)


def reconcile(period, cells):
    if cells.keys() != KEYS.keys():
        raise ValueError("Missing or extra railway reading in "+period)
    def getcell(g,b,e):
        return cells[f"{g}.{b}.{e}"]
    for e, measure in MEASURES.items():
        for b in measure[3]:
            check_sum(period, getcell(1,b,e), [getcell(g,b,e) for g in (2,3)])
    for g in GEO:
        # Check the commodity subtotal separately for cars and tonnes. Never
        # infer a suppressed value by subtracting publicly available parts.
        for e in (1,2):
            check_sum(period, getcell(g,2,e),
                      [getcell(g,b,e) for b in range(3, 66 if e==1 else 67)])
        # Two published historical differences are exactly +/- one tonne
        # in Canada and the eastern division. Accept a future correction too.
        delta = ({"2011-02":1, "2011-04":-1}.get(period,0) if g in (1,2) else 0)
        for b,parts,off in ((1,(2,73,69),delta), (73,(67,68),-delta),
                            (69,(74,75),0), (75,(70,71),0)):
            check_sum(period, getcell(g,b,2), [getcell(g,p,2) for p in parts], off)
        for b,x,y in ((73,67,68),(75,70,71)):
            check_sum(period, getcell(g,b,3), [getcell(g,x,3), getcell(g,y,3)])


def parse(lines, dates, labels):
    if next(lines) != HEADER:
        raise ValueError("Unexpected railway CSV header")
    grid = {p:{} for p in dates}
    schema = {}
    for line in lines:
        p,area,geo,component,measure,unit,unit_id,scale,scale_id,vector,key,value,status,symbol,end,places = line
        if key not in KEYS or p not in grid or key in grid[p]:
            raise ValueError("Unknown or duplicate railway coordinate "+p+" "+key)
        g,b,e = KEYS[key]
        identity = (area,geo,component,measure,vector)
        if (identity != schema.setdefault(key,identity)
                or (area,component,measure) != (labels[1,g],labels[2,b],labels[3,e])
                or (measure,unit,unit_id) != MEASURES[e][:3]
                or (scale,scale_id,end,places) != ("units","0","","0")):
            raise ValueError("Railway vector, category or unit changed at "+key)
        if status == "x" and not value and not symbol:
            quantity = None
        elif not status and symbol in ("","p","r") and re.fullmatch("[0-9]+",value):
            quantity = int(value)
        else:
            raise ValueError("Review missing or flagged railway value at "+key)
        grid[p][key] = quantity
    if sha(json.dumps(schema,sort_keys=True,ensure_ascii=False,separators=(",",":"))) != CATALOGUE:
        raise ValueError("Review Statistics Canada railway vectors and labels")
    for p,cells in grid.items():
        reconcile(p,cells)
    return grid, schema


def read_cube(raw):
    with ZipFile(BytesIO(raw)) as data:
        if sorted(data.namelist()) != [FILE, METADATA] or sum(i.file_size for i in data.infolist()) > 45_000_000:
            raise ValueError("Unexpected railway ZIP contents or volume")
        with TextIOWrapper(data.open(METADATA), encoding="utf-8-sig", newline="") as meta:
            dates, labels = metadata(list(csv.reader(meta,strict=True)))
        with TextIOWrapper(data.open(FILE), encoding="utf-8-sig", newline="") as f:
            return parse(csv.reader(f,strict=True), dates, labels)


def editions(grid, schema, source, checked):
    for p,cells in grid.items():
        rows = []
        for g,(abbr,area) in GEO.items():
            for b in MEASURES[2][3]:
                at = f"{g}.{b}."
                tonnes = cells[at+"2"]
                name = schema[at+"2"][2]+" · "+area
                extra = {}
                detail = "Suppressed" if tonnes is None else ""
                if b in MEASURES[1][3]:
                    cars = cells[at+"1"]
                    extra["cars"] = cars
                    if cars is not None:
                        detail = (detail+" · " if detail else "")+f"{cars:,} rail cars"
                    else:
                        detail = (detail+" · " if detail else "")+"Car count suppressed"
                rows.append(row(abbr+f"{b:02}",name,tonnes,detail,**extra))
        yield p,source,rows,checked


def collect_source(meta, seed, index, errors):
    raw = (seed/"src-railfreight").read_bytes() if seed else get(meta["feed"], limit=8_000_000)
    grid, schema = read_cube(raw)
    if len(grid) < meta["minimum_periods"] or index["latest"].keys()-grid.keys():
        raise ValueError("Railway release is incomplete")
    yield from editions(grid, schema, meta["feed"], now())


def publish(root, k, versions):
    """Build one compact matrix from the very same saved editions as the charts."""
    keys = {abbr+f"{b:02}" for abbr,_ in GEO.values() for b in MEASURES[2][3]}
    result = {}
    dates = sorted(versions)
    if not dates or dates != months(dates[-1]+"-01"):
        raise ValueError("Incomplete railway calendar")
    for period in dates:
        edition = {r["id"]:r for r in versions[period]["rows"]}
        if set(edition) != keys or len(versions[period]["rows"]) != len(keys):
            raise ValueError("Incomplete railway chart month")
        for b in MEASURES[2][3]:
            records = [edition[abbr+f"{b:02}"] for abbr,_ in GEO.values()]
            name = records[0]["name"].rsplit(" · ",1)[0]
            series = result.setdefault(str(b), {"name":name, "tonnes":[]})
            if series["name"]!=name or any(r["name"]!=name+" · "+g[1] for g,r in zip(GEO.values(),records)):
                raise ValueError("Railway chart name mismatch")
            for unit,field in [("tonnes","value"),("cars","cars")]:
                if field=="cars" and b not in MEASURES[1][3]:
                    continue
                vals=[r[field] for r in records]
                if any(v is not None and (type(v)!=int or v<0) for v in vals):
                    raise ValueError("Railway chart has a non-count value")
                check_sum(period,vals[0],vals[1:])
                series.setdefault(unit,[]).append(vals)
    save(root/k/"seasons.json", dict(dates=dates,series=result))
