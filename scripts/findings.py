"""Find dates using every saved observation, before preview downsampling."""

from decimal import Decimal

PAIRS = {
    "eia": [("CLETPUS", "NGETPUS"), ("CLETPUS", "NUETPUS"), ("WDETPUS", "HYETPUS")],
    "cal": [("Bus Boarding Passengers", "CTrain Boarding Passengers")],
    "halifax": [("FerryDH", "FerryWH")],
    "bcmun": [("15001", "15002")],
    "internet": [("CAN", "USA"), ("CAN", "GBR"), ("CAN", "AUS")],
    "music": [("v1045572999", "v98179223"), ("v98179223", "v98179226")],
}


def pairs(k, rows):
    yield from PAIRS.get(k, [])
    for key in rows:
        if k == "nsbirth" and key.endswith("-live births"):
            yield key, key.removesuffix("-live births") + "-deaths"
        if k == "move" and key.endswith("-in"):
            yield key, key.removesuffix("-in") + "-out"


def find(k, dates, rows, units, step, categorical=False):
    """Return [kind, id, start, end, before, after, ...optional other series].
    A record tie goes to the most recent observation. Changes are absolute
    differences in original units within one series, never across subjects.
    """
    if not step or categorical:
        return []
    month = [int(d[:4]) * 12 + int(d[5:7]) for d in dates]
    adjacent = {i for i in range(1, len(dates)) if month[i] - month[i - 1] == step}
    result = []
    for key, values in rows.items():
        if len(values) < 5 or max(values.values()) == min(values.values()):
            continue
        for kind, sign in [("high", 1), ("low", -1)]:
            j = max(values, key=lambda i: (sign * values[i], i))
            result.append([kind, key, dates[j], dates[j], values[j], values[j]])
        diffs = {
            j: Decimal(str(v)) - Decimal(str(values[j - 1]))
            for j, v in values.items()
            if j in adjacent and j - 1 in values
        }
        if not diffs:
            continue
        for kind, sign in [("rise", 1), ("fall", -1)]:
            j = max(diffs, key=lambda i: (sign * diffs[i], i))
            if sign * diffs[j] > 0:
                result.append(
                    [kind, key, dates[j - 1], dates[j], values[j - 1], values[j]]
                )
    for a, b in pairs(k, rows):
        if a not in rows or b not in rows or units[a] != units[b]:
            continue
        x, y = rows[a], rows[b]
        for j in sorted(adjacent & x.keys() & y.keys()):
            i = j - 1
            if i not in x or i not in y:
                continue
            if x[i] < y[i] and x[j] > y[j]:
                result.append(
                    ["cross", a, dates[i], dates[j], x[i], x[j], b, y[i], y[j]]
                )
            elif y[i] < x[i] and y[j] > x[j]:
                result.append(
                    ["cross", b, dates[i], dates[j], y[i], y[j], a, x[i], x[j]]
                )
    return result
