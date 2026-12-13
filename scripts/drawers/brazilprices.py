"""Published year-over-year IPCA changes by Brazilian area and national spending group."""

import json
import re

from drawers import get, now, row

BASE = "https://servicodados.ibge.gov.br/api/v3/agregados/"
MEASURE = "IPCA - Variação acumulada em 12 meses"


def monthly(series, first):
    """Only the leading months without a year-ago base may be unavailable."""
    readings = {}
    expected = int(first[:4]) * 12 + int(first[4:])
    for stamp, raw in sorted(series.items()):
        if not re.fullmatch(r"[0-9]{4}(0[1-9]|1[012])", stamp):
            raise ValueError("Invalid IPCA month")
        if stamp < first and raw == "...":
            continue
        if int(stamp[:4]) * 12 + int(stamp[4:]) != expected:
            raise ValueError(f"Gap or unexpected start in IPCA before {stamp}")
        if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", str(raw)) or float(raw) <= -100:
            raise ValueError(f"Missing or invalid IPCA change in {stamp}")
        readings[stamp[:4] + "-" + stamp[4:]] = float(raw)
        expected += 1
    if not readings:
        raise ValueError("No IPCA readings")
    return readings


def parse(doc, key, groups):
    # The all-periods endpoint omits the display unit, while the single-period
    # receipts and SIDRA metadata both specify % for variable 2265.
    if (len(doc) != 1 or doc[0]["id"] != "2265" or doc[0]["variavel"] != MEASURE
            or doc[0]["unidade"] not in ("", "%")):
        raise ValueError("Expected 12-month IPCA percentage changes")
    values = {}
    for result in doc[0]["resultados"]:
        classes = result["classificacoes"]
        category = None
        if key == "brazil":
            if classes:
                raise ValueError("Expected unclassified national IPCA")
        else:
            if len(classes) != 1 or classes[0]["id"] != "315" or len(classes[0]["categoria"]) != 1:
                raise ValueError("Unexpected IPCA classification")
            category = next(iter(classes[0]["categoria"]))
            if category not in (groups if key == "categories" else {"7169"}):
                raise ValueError("Unexpected IPCA category")
        for item in result["series"]:
            area = item["localidade"]
            code, level = area["id"], area["nivel"]["id"]
            place = "BR" if code == "1" else "BR-" + code
            if place == "BR":
                if level != "N1":
                    raise ValueError("Expected national IPCA")
            elif key != "regional" or level not in ("N6", "N7"):
                raise ValueError("Unexpected IPCA area")
            label = groups[category] if key == "categories" else place
            if label in values:
                raise ValueError("Duplicate IPCA series " + label)
            values[label] = monthly(item["serie"], "198012" if key == "brazil" else "202012")
    return values


def receipt(period, label, groups):
    """A one-cell public request links each figure to its original table."""
    code = label.removeprefix("BR-")
    area = "1" if label == "BR" or label in groups else code
    level = "N1" if area == "1" else "N7" if len(area) == 4 else "N6"
    table = "1737" if label == "BR" else "7060"
    stamp = period.replace("-", "")
    url = f"{BASE}{table}/periodos/{stamp}/variaveis/2265?localidades={level}%5B{area}%5D"
    if table == "7060":
        url += f"&classificacao=315%5B{groups.get(label, '7169')}%5D"
    return url


def collect_source(meta, seed, index, errors):
    captured = now()
    tables = {}
    for spec in meta["sources"]:
        key = spec["key"]
        data = (seed / f"{key}.json").read_bytes() if seed else get(spec["url"])
        tables[key] = parse(json.loads(data), key, meta["categories"])
    labels = meta["labels"]
    national, regional, categories = tables["brazil"], tables["regional"], tables["categories"]
    groups = {code: item for item, code in meta["categories"].items()}
    if (set(national) != {"BR"} or set(categories) != set(groups)
            or set(regional) != set(labels) - set(groups)):
        raise ValueError("Check the published IPCA areas and groups")
    rates = national["BR"]
    if regional.pop("BR") != {m: v for m, v in rates.items() if m >= "2020-12"}:
        raise ValueError("IBGE national IPCA tables disagree")
    detailed = {**regional, **categories}
    if any(max(v) != max(rates) for v in detailed.values()):
        raise ValueError("IPCA areas and groups have different release months")
    for month, rate in rates.items():
        current = {"BR": rate}
        if month >= "2020-12":
            current.update({code: v[month] for code, v in detailed.items()})
        rows = [row(code, labels[code], value, f"{month} · IBGE IPCA · change over 12 months",
                    source=receipt(month, code, groups)) for code, value in current.items()]
        yield month, meta["url"], rows, captured
