"""Published 12-month changes from INDEC's open CPI divisions file."""

import csv
import io
import math
import re
from collections import defaultdict

from drawers import get, now, row


FIELDS = "Codigo Descripcion Clasificador Periodo Indice_IPC v_m_IPC v_i_a_IPC Region".split()
CLASS = "Nivel general y divisiones COICOP"
REGIONS = {
    "Nacional": "ARG", "GBA": "ARGBA", "Pampeana": "ARPAM", "Noreste": "ARNEA",
    "Noroeste": "ARNOA", "Cuyo": "ARCUY", "Patagonia": "ARPAT",
}
DIVISIONS = {
    "0": "Nivel general",
    "01": "Alimentos y bebidas no alcohólicas",
    "02": "Bebidas alcohólicas y tabaco",
    "03": "Prendas de vestir y calzado",
    "04": "Vivienda, agua, electricidad, gas y otros combustibles",
    "05": "Equipamiento y mantenimiento del hogar",
    "06": "Salud",
    "07": "Transporte",
    "08": "Comunicación",
    "09": "Recreación y cultura",
    "10": "Educación",
    "11": "Restaurantes y hoteles",
    "12": "Bienes y servicios varios",
}


def numeric(value):
    if not re.fullmatch(r"-?[0-9]+(?:,[0-9]+)?", value or ""):
        raise ValueError("Missing or invalid INDEC figure")
    result = float(value.replace(",", "."))
    if not math.isfinite(result):
        raise ValueError("Non-finite INDEC figure")
    return result


def history(data, labels):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")
    reader = csv.DictReader(io.StringIO(text), delimiter=";", strict=True)
    if reader.fieldnames != FIELDS:
        raise ValueError("INDEC CPI columns changed")
    observations = defaultdict(dict)
    for record in reader:
        code, region = record["Codigo"], record["Region"]
        if record["Clasificador"] != CLASS:
            continue  # INDEC also groups prices by seasonal status and by goods vs services.
        if (None in record or region not in REGIONS or code not in DIVISIONS
                or record["Descripcion"].casefold() != DIVISIONS[code].casefold()):
            raise ValueError("Unknown INDEC aggregate or region")
        if code == "0":
            key = REGIONS[region]
        elif region == "Nacional":
            key = "ARFOOD" if code == "01" else "AR" + code
        else:
            continue
        period = record["Periodo"]
        if not re.fullmatch(r"[0-9]{4}(?:0[1-9]|1[012])", period):
            raise ValueError("Invalid INDEC period")
        month = int(period[:4]) * 12 + int(period[4:]) - 1
        if key in observations[month]:
            raise ValueError(f"Duplicate INDEC series {key} in {period}")
        level = numeric(record["Indice_IPC"])
        if level <= 0:
            raise ValueError("Invalid INDEC index")
        rate = record["v_i_a_IPC"]
        observations[month][key] = (level, rate, region, code)

    start = 2016 * 12 + 11  # The series base month is December 2016.
    if not observations or min(observations) != start or max(observations) < start + 12:
        raise ValueError("INDEC monthly history is truncated")
    for month in range(start, max(observations) + 1):
        period = f"{month // 12}-{month % 12 + 1:02}"
        if observations[month].keys() != labels.keys():
            raise ValueError(f"Incomplete INDEC series in {period}")
        rates = {}
        for key, (level, rate, region, code) in observations[month].items():
            if month < start + 12:
                if rate != "NA":
                    raise ValueError("Unexpected rate before first full year")
                continue
            # Keep the published one-decimal annual rate. Compare with the
            # index as a scale and column check, allowing 0.1 percentage point.
            value = numeric(rate)
            prior = observations[month - 12][key][0]
            if abs(value - (level / prior - 1) * 100) > 0.1:
                raise ValueError(f"INDEC rate and index disagree for {key} in {period}")
            rates[key] = (value, region, code)
        if rates:
            yield period, rates


def collect_source(meta, seed, index, errors):
    source, = meta["sources"]
    url = source["url"]
    data = (seed / "serie_ipc_divisiones.csv").read_bytes() if seed else get(url)
    captured = now()
    for period, rates in history(data, meta["labels"]):
        items = [
            row(key, meta["labels"][key], value,
                f"{period} · INDEC · {region} · {DIVISIONS[code]} · 12-month change",
                source=url)
            for key, (value, region, code) in rates.items()
        ]
        yield period, url, items, captured
