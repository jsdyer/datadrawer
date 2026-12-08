"""Freeze a reviewed question edition. Ordinary scheduled builds keep the reviewed answers."""

from pathlib import Path
import json, hashlib, math, argparse
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]


def read(p):
    return json.loads(p.read_text())


def generate(root=ROOT):
    data = root / "web/data"
    out = []
    for (
        slug,
        k,
        id,
        title,
        start,
        cut,
        end,
        top,
        step,
        scale,
        unit,
        question,
        fact,
        note,
        other,
    ) in read(root / "scripts/questions.json"):
        folder = data / k
        m = read(folder / "about.json")
        index = read(folder / "index.json")
        files = {}
        samples = []
        for date, ref in sorted(index["latest"].items()):
            year = int(date[:4])
            if not start <= year <= end:
                continue
            name = ref["file"]
            if name not in files:
                files[name] = read(folder / name)
            edition = next(
                e
                for e in files[name]
                if e["period"] == date and e["hash"] == ref["hash"]
            )
            payload = json.dumps(
                [edition["rows"], edition["source"]],
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode()
            if hashlib.sha256(payload).hexdigest() != ref["hash"]:
                raise ValueError("Damaged archive edition " + date)
            for row in edition["rows"]:
                if row["id"] == id and row["value"] is not None:
                    samples.append([year, row["value"], ref["hash"]])
        values = {y: v for y, v, _ in samples}
        interval = m.get("interval_months", 12) // 12
        if (
            list(values) != list(range(start, end + 1, interval))
            or cut not in values
            or not start < cut < end
            or not all(0 <= v / scale <= top for v in values.values())
        ):
            raise ValueError("Check dates, gaps or scale in " + slug)

        def fmt(v):
            n = f"{v:,.1f}" if step < 1 else f"{v:,.0f}"
            return n.removesuffix(".0") + ("%" if unit == "%" else "")

        a, b = [fmt(values[y] / scale) for y in [cut, end]]
        options = [b, *map(fmt, other)]
        if len(set(options)) != 4 or any(x["slug"] == slug for x in out):
            raise ValueError(slug)
        record = (
            "/datadrawer/?"
            + urlencode(
                dict(drawer=k, id=id, **{"from": f"{cut}-01", "to": f"{end}-01"})
            )
            + "#explore"
        )
        out.append(
            dict(
                slug=slug,
                k=k,
                id=id,
                title=title,
                cut=cut,
                end=end,
                top=top,
                step=step,
                scale=scale,
                unit=unit,
                question=question,
                fact=fact.format(a=a, b=b),
                note=note,
                answer=b,
                options=options,
                record=record,
                publisher=m["publisher"],
                source=m["url"],
                licence=m["licence"],
                terms=m["terms"],
                rawUnit=m["unit"],
                checked=index["checked"],
                samples=samples,
            )
        )
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    p = ROOT / "web/endings.json"
    rows = generate()
    if args.write:
        p.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    elif read(p) != rows:
        raise SystemExit(
            "Compare against the pinned checkout or review the new source editions before publishing"
        )
    for r in rows:
        print(r["fact"])
