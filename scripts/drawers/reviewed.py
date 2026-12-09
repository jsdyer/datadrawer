from drawers import *


def collect_source(meta, seed, index, errors):
    for period, url, values, note in meta["figures"]:
        rows = [
            row(k, meta["labels"][k], v, note[k] if isinstance(note, dict) else note)
            for k, v in values.items()
        ]
        for r in rows:
            key = r["id"]
            if key in meta.get("units", {}):
                r["unit"] = meta["units"][key]
            page = meta.get("pages", {}).get(period, {}).get(key)
            if page is not None:
                if not isinstance(page, int) or page < 1:
                    raise ValueError("Expected a positive PDF page")
                r["document"] = url.split("#")[0] + "#page=" + str(page)
        yield period, url, rows, meta["reviewed"], sha(dump([values, note]))
