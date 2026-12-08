from drawers import *


def collect_source(meta, seed, index, errors):
    for period, url, values, note in meta["figures"]:
        rows = [row(k, meta["labels"][k], v, note) for k, v in values.items()]
        yield period, url, rows, meta["reviewed"], sha(dump([values, note]))
