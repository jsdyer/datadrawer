"""Publish an illustrated feed from the selected archive editions, without extra requests."""

from datetime import datetime
from hashlib import sha256
from html import escape
import json
from urllib.parse import urlencode
from pathlib import Path
from review_courses import groups as course_groups
from plots import draw, INK


def dump(path, value):
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()
    path.write_bytes(payload)
    return sha256(payload).hexdigest()[:24]


def fingerprint(points):
    values = [p[1] for p in points]
    lo, hi = min(values), max(values)
    if hi == lo:
        raise ValueError("A constant line has no shape")
    out = []
    for n in range(32):
        i, fraction = divmod(n * (len(values) - 1), 31)
        v = (
            values[i]
            + (values[min(i + 1, len(values) - 1)] - values[i]) * fraction / 31
        )
        out.append(round(255 * (v - lo) / (hi - lo)))
    return [out, points[values.index(hi)][0]]


def number(v):
    if v == int(v):
        return f"{v:,.0f}"
    return f"{v:,.2f}".rstrip("0").rstrip(".") if abs(v) >= 1 else f"{v:.4g}"


def date_label(t, rate):
    if rate == "decade":
        return t[:4] + "s"
    if rate == "year":
        return t[:4]
    if rate == "quarter":
        return t[:4] + " Q" + str(1 + (int(t[5:7]) - 1) // 3)
    if "T" in t:
        return t[:16].replace("T", " ")
    return t


def instant(t):
    dt = datetime.fromisoformat(
        (t + "-01" if len(t) == 7 else t).replace("Z", "+00:00")
    )
    return dt.toordinal() * 86400 + dt.hour * 3600 + dt.minute * 60 + dt.second


def gaps(dates, step, rate, indices):
    month = lambda s: 12 * int(s[:4]) + int(s[5:7])
    return {
        i
        for i in range(1, len(dates))
        if indices[i] != indices[i - 1] + 1
        or (step and month(dates[i]) - month(dates[i - 1]) != step)
        or (rate == "day" and instant(dates[i]) - instant(dates[i - 1]) != 86400)
    }


def credit(d):
    if d.get("stat_product"):
        return f'Adapted from Statistics Canada, {d["stat_product"]}, {d["first"]} to {d["last"]}. This does not constitute an endorsement by Statistics Canada of this product.'
    return d.get("attribution") or d["publisher"]


def world_fact(k, name, points, labels):
    """Use the same observations as the selected chart, including revised months."""
    last = points[-1][1]
    if k == "banknotes" and len(points[-1]) == 3:
        t, ca, jp = next(p for p in reversed(points) if None not in p)
        return (f"At the end of {t[:4]}, $100 bills accounted for {ca:.2f}% of Canadian banknote value "
                f"and ¥10,000 bills for {jp:.2f}% of Japanese banknote value.")
    if k == "municipalshare" and len(points[-1]) == 3:
        t, ca, za = next(p for p in reversed(points) if None not in p)
        return (f"In {t[:4]}, the last shared year, employees accounted for {ca:.2f}% of Vancouver’s "
                f"expenses and {za:.2f}% of Cape Town’s. Fiscal periods and city responsibilities differ.")
    if k == "localcpi" and len(points[-1]) == 3:
        return (f"In {labels[-1]}, prices changed by {last:+.1f}% in Halifax and "
                f"{points[-1][2]:+.1f}% in Vancouver over the previous year.")
    if k in ("islandstats", "oilpace", "estsales") and len(points[-1]) == 3:
        t, left, right = next(p for p in reversed(points) if None not in p)
        if k == "islandstats":
            return (f"In {t[:4]}, Canadian landings were {left-100:+.1f}% relative to 2015 and Faroese wet fish "
                    f"landings were {right-100:+.1f}%. Weighing methods differ.")
        if k == "oilpace":
            return (f"In {labels[-1]}, daily oil output was {left-100:+.1f}% from the 2016 average in Newfoundland "
                    f"and Labrador and {right-100:+.1f}% on Norway’s continental shelf.")
        return (f"In {t[:4]}, {left:.2f}% of Estonian reports with positive sales by destination named Canada "
                f"and {right:.2f}% named the United States. The latest year is provisional.")
    if k == "drcmines" and len(points[-1]) == 3:
        t, left, right = next(p for p in reversed(points) if None not in p)
        return (f"By {t[:4]}, Canadian recoverable copper output had changed by {left-100:+.1f}% "
                f"and DR Congo’s copper output by {right-100:+.1f}% from 2019.")
    if k == "mycars" and len(points[-1]) == 3:
        return (f"In {labels[-1]}, electric cars made up {last:.2f}% of registrations "
                f"and hybrids {points[-1][2]:.2f}%.")
    if k == "jplaws" and name == "All catalogue entries":
        i = max(range(len(points)), key=lambda j: points[j][1])
        return f"The catalogue has {points[i][1]:,.0f} entries first issued in {labels[i][:4]}, the most for any one year."
    if k == "onlinesales":
        i = max(range(len(points)), key=lambda j: points[j][1])
        peak = datetime.strptime(labels[i], "%Y-%m").strftime("%B %Y")
        latest = datetime.strptime(labels[-1], "%Y-%m").strftime("%B %Y")
        return (f"The highest online share shown was £{points[i][1]:.2f} per £100 in {peak}. "
                f"In {latest}, £{last:.2f} of every £100 went online.")
    if k == "usagencies":
        if len(points[-1]) == 3:
            return (f"In fiscal {labels[-1]}, NASA paid out US${last/1000:,.2f} billion "
                    f"and recorded US${points[-1][2]/1000:,.2f} billion in net commitments.")
        return (f"{name} came to US${last/1000:,.2f} billion in fiscal {labels[-1]}, "
                f"compared with US${points[0][1]/1000:,.2f} billion in {labels[0]}. "
                "These amounts include the effects of inflation.")
    if k == "leavinghome":
        return (f"{name} · Eurostat puts the average age of leaving home "
                f"at {number(last)} years in {labels[-1]}.")
    if k == "hotdays":
        baseline = [v for t, v in points if "1991" <= t[:4] <= "2020"]
        if len(baseline) == 30:
            return (f"Near {name}, ERA5 estimates an average of {sum(baseline)/30:.1f} "
                    f"days a year reaching 30 °C from 1991 to 2020. "
                    f"The count in {labels[-1]} was {number(last)}.")


def insight(points, labels, unit, slug, legend, breaks=(), variant=0):
    # Specific comparisons are recomputed from the selected edition.
    first, last = points[0][1], points[-1][1]
    if slug == "federal-it-target":
        pairs = [(a, b) for _, a, b in points if a is not None and b is not None]
        met = sum(a >= b for a, b in pairs)
        return f"SSC met or exceeded the target in {met} of {len(pairs)} months with a reported rate."
    if slug == "iqaluit-eggs":
        i = max((j for j, (_, a, b) in enumerate(points) if a is not None and b is not None),
                key=lambda j: abs(points[j][1] - points[j][2]))
        _, a, b = points[i]
        return (f"The largest price difference was ${abs(a-b):.2f} in March {labels[i]}. "
                f"A dozen cost ${a:.2f} in Iqaluit and ${b:.2f} in the territorial survey.")
    if slug in {"brazil-city-prices", "south-africa-canada-policy", "peace-arch-standard"}:
        i = max((j for j, (_, a, b) in enumerate(points) if a is not None and b is not None),
                key=lambda j: abs(points[j][1]-points[j][2]))
        _, a, b = points[i]
        return (f"The widest gap was {abs(a-b):.2f} percentage points in {labels[i]}. "
                f"{legend[0]} was at {a:.2f}% and {legend[1]} at {b:.2f}%.")
    if slug == "morocco-guest-nights":
        for j in range(1, len(points)):
            _, a, b = points[j]
            if b > a and points[j-1][1] > points[j-1][2]:
                return (f"{legend[0]} led by {points[j-1][1]-points[j-1][2]:,} nights in {labels[j-1]}. "
                        f"One year later, {legend[1]} led by {b-a:,}.")
    if slug == "kenya-survey-electricity":
        return (f"Electricity rose from {first:g}% of households in the {labels[0]} survey "
                f"to {last:g}% in {labels[-1]}. The dots mark separate surveys.")
    if slug in {"inflation-canada-germany", "argentina-food-prices"}:
        peaks = [max(range(len(points)), key=lambda i: points[i][j]) for j in (1, 2)]
        return " ".join(f"{legend[j-1]} reached {points[i][j]:.1f}% in {labels[i]}."
                        for j, i in enumerate(peaks, 1))
    if slug == "canada-peru-rates":
        ties = [i for i, (_, a, b) in enumerate(points) if a == b]
        if ties:
            return (f"The two rates matched in {len(ties)} of {len(points)} months. "
                    f"The latest tie was {points[ties[-1]][1]:.2f}% in {labels[ties[-1]]}.")
    if slug == "nordic-birth-seasons":
        i = max(range(len(points)-12, len(points)), key=lambda i: points[i][1])
        return (f"In {labels[i]}, Canada recorded {points[i][1]-100:.1f}% more births per day "
                "than its average that year. Recent Canadian figures can be provisional.")
    if slug in ("airport-local-flying", "canola-by-province"):
        for label, (_, left, right) in reversed(list(zip(labels, points))):
            if left is None or right is None:
                continue
            if slug == "airport-local-flying":
                return (f"In {label}, local flying accounted for {left:.1f}% of movements "
                        f"at Langley and {right:.1f}% at Vancouver International.")
            return (f"In {label}, Saskatchewan produced {left:.1f}% of Canada’s canola "
                    f"and Alberta produced {right:.1f}%.")
    if slug == "canada-eu-projects":
        return (f"In {labels[-1]}, {points[-1][2]:,} of {last:,} projects starting with "
                "Canadian participation listed at least two Canadian organisations.")
    if slug == "us-lobbying-disclosures":
        return (f"In {labels[-1]}, {last:,} filings declared no activity. "
                f"The register also lists {points[-1][2]:,} standard amendments for that quarter.")
    if slug == "ferry-months":
        readings = dict(points)
        a, b = readings.get("2019-04"), readings.get("2020-04")
        if a and b is not None:
            return (f"US agencies reported {number(a)} ferry boardings in April 2019 "
                    f"and {number(b)} a year later, a change of {(b/a-1)*100:+.1f}%.")
    if slug == "routing-table":
        return (f"By January {labels[-1]}, CAIDA saw {last/100:.2f} times as many IPv4 prefixes "
                f"and {points[-1][2]/100:.2f} times as many network numbers as in January 2012.")
    if slug == "area-code-years":
        return (f"Of the {number(sum(p[1] for p in points))} Canadian geographic codes in service "
                f"in this file, {number(first)} have a start year of {labels[0]}.")
    if slug == "release-days":
        i = max(range(len(points)), key=lambda j: points[j][1])
        return f"In {labels[i]}, React had a matching release on {number(points[i][1])} separate days."
    if slug == "money-relief":
        return (f"For every 1,000 published complaints received in {labels[-1]}, "
                f"about {round(last * 10)} carried the monetary relief label.")
    if slug == "treasury-debt":
        i = min(range(len(points)), key=lambda j: points[j][1])
        return f"The smallest balance shown was US${points[i][1]:,.2f} in {labels[i]}."
    if slug == "bank-failures" and "2008" in labels and "2010" in labels:
        i = max(range(len(points)), key=lambda j: points[j][1])
        counts = dict(zip(labels, (p[1] for p in points)))
        return (f"The peak was {number(points[i][1])} failures in {labels[i]}. "
                f"The FDIC counted {number(counts['2008'])} in 2008 and {number(counts['2010'])} in 2010.")
    if slug == "money-complaints":
        return (f"The database lists {number(points[-2][1])} complaints received in "
                f"{labels[-2]} and {number(last)} in {labels[-1]}.")
    if slug == "bread-bananas":
        for label, (_, bread, bananas) in zip(labels, points):
            if bread and bananas:
                return (f"In {label}, US$10 bought about {10/bread:.1f} pounds of white bread "
                        f"or {10/bananas:.1f} pounds of bananas at average prices.")
    if slug == "texas-failures":
        peaks = [max(range(len(points)), key=lambda i: points[i][j]) for j in (1, 2)]
        return " ".join(
            f"{legend[j-1]} peaked at {number(points[i][j])} failures in {labels[i]}."
            for j, i in enumerate(peaks, 1)
        )
    if slug == "norway-power":
        i = max(range(len(points)), key=lambda j: points[j][1])
        return (f"In {labels[i]}, Norway counted {number(points[i][1])} units of renewable "
                "electricity for every 100 units of electricity used.")
    if slug == "eclipses":
        five = [label for label, p in zip(labels, points) if p[1] == 5]
        if len(five) == 2:
            return f"Only {five[0]} and {five[1]} have five solar eclipses in this entire catalogue."
    if slug == "warming":
        start = len(points)
        while start and points[start - 1][1] > 0:
            start -= 1
        if start < len(points):
            return f"Every year from {labels[start]} through {labels[-1]} was above the reference average."
    if slug == "ice":
        i = max(range(len(points)), key=lambda j: points[j][1])
        return f"Even in {labels[i]}, the iciest winter shown, {number(100-points[i][1])}% of the surface was still open at the peak."
    if slug == "landlines":
        i = max(range(len(points)), key=lambda j: points[j][1])
        return f"Canada had {number(first)} fixed lines per 100 people in {labels[0]}, reached {number(points[i][1])} in {labels[i]} and had {number(last)} in {labels[-1]}."
    if slug == "music" and all(v and v > 0 for v in points[-1][1:]):
        return f"In {labels[-1]}, reported streaming sales were {points[-1][1]/points[-1][2]:.1f} times CD sales."
    if slug in ("maple", "honey") and first:
        return f"The {labels[-1]} harvest was {last/first:.1f} times the size of the {labels[0]} harvest."
    if slug == "langley" and points[-1][2]:
        return f"In {labels[-1]}, the Township had about {last/points[-1][2]:.1f} residents for every one in the City."
    if slug == "ferry":
        by_date = dict(points)
        if by_date.get("2019-04") and "2020-04" in by_date:
            return f"April boardings fell from {number(by_date['2019-04'])} in 2019 to {number(by_date['2020-04'])} a year later."
    if variant == 1 and first != last:
        return f"From {number(first)} {unit} in {labels[0]} to {number(last)} in {labels[-1]}."
    if variant == 2:
        steps = [i for i in range(1, len(points)) if i not in breaks]
        if steps:
            i = max(steps, key=lambda j: abs(points[j][1] - points[j - 1][1]))
            a, b = points[i - 1][1], points[i][1]
            if a != b and number(a) != number(b):
                return f"The biggest step was {'up' if b > a else 'down'}, from {number(a)} {unit} in {labels[i-1]} to {number(b)} in {labels[i]}."
    if variant == 3:
        i = min(range(len(points)), key=lambda j: points[j][1])
        j = max(range(len(points)), key=lambda j: points[j][1])
        return f"The low was {number(points[i][1])} {unit} in {labels[i]}. The high was {number(points[j][1])} in {labels[j]}."
    if slug == "groundhog":
        return f"Sam saw a shadow in {sum(p[1] for p in points)} of the {len(points)} years shown."
    if legend:
        both = [i for i, p in enumerate(points) if None not in p[1:]]
        if both:
            i = both[-1]
            a, b = points[i][1:]
            return (
                f"{labels[i]}  ·  {legend[0]} {number(a)}   /   {legend[1]} {number(b)}"
            )
    peak = max(p[1] for p in points)
    hits = [labels[i] for i, p in enumerate(points) if p[1] == peak]
    extra = (
        f" and {len(hits)-1} other " + ("date" if len(hits) == 2 else "dates")
        if len(hits) > 1
        else ""
    )
    return f"Highest shown  ·  {number(peak)} {unit} ({hits[0]}{extra})"


def static_card(r, prefix=""):
    base = prefix or "./"
    e = escape
    return f"""<article class="printCard"><div class="ink"><div class="caption">{e(r['topic'])} · {e(r['range'])}</div>
    <h2><a href="{prefix}?card={r['slug']}">{e(r['title'])}</a></h2><div>{e(r['label'])}</div></div>
    <img width="540" height="260" src="{base}feed/{r['slug']}.svg" alt="Chart for {e(r['range'])}. Open the full record for individual values.">
    <div class="ink"><strong>{e(r['fact'])}</strong><p>{e(r['note'])}</p>
    <a href="{prefix}{e(r['record'])}">Open full record</a> · <a href="{e(r['source'])}">{e(r['publisher'])}</a>
    <small>{e(r['credit'])} · <a href="{e(r['licence'])}">{e(r['terms'])}</a></small></div></article>"""


def milestone(points, labels, target, unit, legend):
    """Return the first observed crossing, without interpolating missing years."""
    if target == "overtake":
        for i, (_, a, b) in enumerate(points):
            if a is not None and b is not None and a > b:
                return i, (f"{labels[i]} is the first year shown with {legend[0]} ahead "
                           f"of {legend[1]} in the midyear estimates.")
    elif target is not None:
        for i, (_, a, *_) in enumerate(points):
            if a is not None and a >= target:
                level = f"{number(target)}%" if unit.startswith("%") else f"{number(target)} {unit}"
                return i, f"{labels[i]} is the first year shown at or above {level}."
    return None


class Pictures:
    def __init__(self, stage):
        self.stage = stage
        path = stage / "stories.json"
        self.cfg = json.loads(path.read_text()) if path.exists() else {}
        self.folder = stage / "feed"
        self.folder.mkdir(exist_ok=True)
        self.cards = []
        self.front = {}
        self.shapes = {}
        self.groups = {}
        self.used = set()

    def exhibit(self, k, d, t, ref):
        # A survey clock or geographic profile has no time-series x axis.
        # Point directly to the selected edition, never invent a calendar date.
        slug = d["exhibit"]
        if slug in self.used:
            raise ValueError("Duplicate exhibit " + slug)
        self.used.add(slug)
        g = {key: d[key] for key in (
            "name", "publisher", "question", "keywords", "url", "unit",
            "notes", "terms", "licence", "checked", "topic"
        )}
        g.update(rate="snapshot", credit=credit(d), incomplete=bool(d.get("errors")),
                 publicSource=self.cfg["publicSources"].get(k) == d["url"])
        if d.get("independent"):
            g["independent"] = self.cfg["independentSources"].get(k) == d["url"]
        self.groups[k] = g
        self.cards.append(dict(k=k, id=d["default"], slug=slug, style="interactive",
            **({"world": True} if d.get("world") else {}),
            title=d["question"], start=t, end=t, game=False, featured=True, interactive=True, words=d["span"]))
        self.cards[-1]["rev"] = dump(self.folder / (slug + ".json"), dict(
            slug=slug, exhibit=k, range=d["span"], title=d["question"],
            archive=ref["file"], period=t, hash=ref["hash"],
            feed=d["feed"] if k in ("dayclock", "solarplaces") else ""
        ))

    def add(self, k, d, periods, rows, names, units, step, changed, documents=None, profiles=None, *, cpi_editions=None):
        if not self.cfg:
            return
        topic = next(
            (t for t, keys in self.cfg["topics"].items() if k in keys), "Other"
        )
        rate = (
            "year"
            if k == "licences"
            else d.get("period") or ("check" if "T" in periods[0] else "month")
        )
        if k == "nzdecades":
            rate = "decade"
        if rate == "year" and not step:
            step = 12
        stories = {r["id"]: r for r in self.cfg["stories"] if r["k"] == k}
        comparison = self.cfg.get("comparisons", {}).get(k)
        if comparison:
            if changed or set(units.values()) != {d["unit"]} or comparison["default"] not in rows:
                raise ValueError("Check comparison units or default in " + k)
            # One optional file per collection. Bind it to this edition so that
            # cached cards can never silently compare against a different release.
            series = {
                key: [names[key]["name"], {periods[i]: v for i, v in values.items()}]
                for key, values in rows.items() if values
            }
            digest = sha256(json.dumps(series, sort_keys=True).encode()).hexdigest()[:20]
            file = f"compare-{k}-{digest}.json"
            dump(self.folder / file, series)
            comparison = dict(**comparison, file=file)
            if d.get("flags"):
                comparison["flags"] = d["flags"]
            if k == "leavinghome":
                comparison["flags"] = {}
                for key, readings in profiles.items():
                    for t, profile in readings.items():
                        flag = profile["notes"].get("T")
                        if flag:
                            comparison["flags"].setdefault(t, {})[key] = flag
            if d.get("provisional"):
                comparison["provisional"] = {
                    t: ids for t, ids in d["provisional"].items() if ids
                }
        for key, values in rows.items():
            story = stories.get(key, {})
            if (
                key in changed
                or len(values) < 3
                or min(values.values()) == max(values.values())
                or (d.get("categorical") and not story)
            ):
                continue
            other = story.get("other")
            if other and (
                other in changed or not rows.get(other) or units[key] != units[other]
            ):
                continue
            h = sha256(json.dumps([k, key]).encode()).hexdigest()
            slug = story.get("slug", "p-" + h[:16])
            if slug in self.used:
                raise ValueError("Duplicate picture " + slug)
            self.used.add(slug)
            keys = [key, other] if other else [key]
            indices = sorted(set().union(*(rows[q] for q in keys)))
            if k in ("municipalshare", "banknotes", "islandstats", "oilpace", "estsales") and other:
                indices = sorted(set(rows[key]).intersection(rows[other]))
            points = [[periods[i], *(rows[q].get(i) for q in keys)] for i in indices]
            dates = [p[0] for p in points]
            labels = [date_label(t, rate) for t in dates]
            breaks = gaps(dates, step, rate, indices)
            clock = [instant(t) for t in dates]
            seed = int(h[:8], 16)
            style = "line"
            if rate in ("check", "irregular") or len(breaks) > len(points) / 4:
                style = "dots"
            elif (
                rate == "month"
                and 36 <= len(points)
                and (clock[-1] - clock[0]) < 25 * 366 * 86400
                and seed % 3 == 0
            ):
                style = "calendar"
            elif min(values.values()) < 0 < max(values.values()) and seed % 2:
                style = "balance"
            elif rate == "year" and len(values) <= 24 and seed % 2 and not breaks:
                style = "lollipops"
            elif len(values) < 12 or seed % 3 == 0:
                style = "bars"
            style = story.get("style", style)
            palette = story.get("palette", list(INK)[seed // 11 % len(INK)])
            legend = story.get("names", [])
            graphic, pos = draw(
                style,
                palette,
                points,
                clock,
                breaks,
                labels,
                slug,
                legend,
                whole=k == "courses",
                share=k in ("webprotocol", "webfetch", "weblanguages"),
            )
            unit = units[key]
            name = names[key]["name"]
            title = story.get("title", f"{d['name']} · {name}" if comparison else name)
            note = story.get("note", self.cfg["context"].get(k, ""))
            fact_labels = labels
            if k in ("fees", "parkcounts"):
                fact_labels = [
                    label
                    + "–"
                    + str(int(label) + 1)[-2:]
                    + (" preliminary" if date in d.get("preliminary", []) else "")
                    for date, label in zip(dates, labels)
                ]
            elif k == "petlicences":
                fact_labels = [
                    label + (" (possibly partial)" if t == periods[-1] else "")
                    for t, label in zip(dates, labels)
                ]
            fact = insight(
                points,
                fact_labels,
                unit,
                slug,
                legend,
                breaks,
                0 if story or rate in ("check", "irregular") else seed // 37 % 4,
            )
            fact = story.get("takeaway", world_fact(k, name, points, labels) or fact)
            peak = max(values, key=values.get)
            if k == "nzdecades":
                fact = f"DigitalNZ tags {values[peak]:,} {key[:-1]} records with the {labels[peak]}, the highest count shown."
            if slug == "bank-doors" and "1984-01" in dates:
                old, latest = profiles[key]["1984-01"], profiles[key][dates[-1]]
                fact = (
                    f"In 1984, {number(old['Commercial banks'])} commercial banks had "
                    f"{number(old['Offices'])} offices. In {dates[-1][:4]}, "
                    f"{number(latest['Commercial banks'])} banks had {number(latest['Offices'])} offices."
                )
            focus = story.get("focus", dates[-1] if story.get("recent") or k in ("leavinghome", "usagencies") else periods[peak])
            crossing = milestone(points, labels, story.get("milestone"), unit, legend)
            if crossing:
                i, fact = crossing
                focus = dates[i]
            if focus not in dates:
                focus = periods[peak]
            record = (
                "?"
                + urlencode(
                    dict(
                        drawer=k,
                        id=key,
                        **({"compare": other} if other else {}),
                        **{"from": dates[0], "to": dates[-1]},
                    )
                )
                + "#explore"
            )
            span = labels[0] + " – " + labels[-1] + (" UTC" if rate == "check" else "")
            self.groups[k] = {
                f: d.get(f, "")
                for f in (
                    "name",
                    "question",
                    "keywords",
                    "publisher",
                    "notes",
                    "url",
                    "terms",
                    "licence",
                    "checked",
                    "unit",
                )
            }
            if d.get("preliminary"):
                self.groups[k]["preliminary"] = d["preliminary"]
            if d.get("coverage_source"):
                self.groups[k]["coverage_source"] = d["coverage_source"]
            self.groups[k].update(
                topic=topic, rate=rate, credit=credit(d),
                publicSource=bool(d.get("url")) and self.cfg.get("publicSources", {}).get(k) == d["url"],
                incomplete=bool(d.get("errors")),
            )
            if d.get("independent"):
                self.groups[k]["independent"] = self.cfg.get("independentSources", {}).get(k) == d["url"]
            self.cards.append(
                dict(
                    slug=slug,
                    k=k,
                    id=key,
                    title=title,
                    start=dates[0],
                    end=dates[-1],
                    style=style,
                    featured=bool(story),
                    **({"recent": True} if story.get("recent") else {}),
                    **({"world": True} if story.get("world") else {}),
                    **({"interactive": True} if profiles else {}),
                    **({"next": story["next"]} if story.get("next") else {}),
                    game=rate in ("year", "quarter", "month", "day")
                    and len(points) >= 8
                    and not breaks
                    and style != "log"
                    and not d.get("categorical")
                    and not other,
                    # Keep the actual series names separate from story notes. A note
                    # about Iqaluit's coverage should not make it a Halifax series.
                    **({"seriesNames": [name] + ([names[other]["name"]] if other else [])}
                       if k in ("carents", "cavacancy", "localcpi") else {}),
                    words=" ".join(
                        [
                            unit,
                            *(
                                [name, names[other]["name"]]
                                if other
                                else [name] if story else []
                            ),
                            *(["IODA Georgia Tech internet outages routing signals"] if k in ("netnumbers","routegrowth") else []),
                            *legend,
                            note if story else "",
                        ]
                    ),
                )
            )
            info = dict(
                slug=slug,
                title=title,
                label=story.get("label", unit),
                note=note,
                fact=fact,
                range=span,
                topic=topic,
                record=record,
            )
            data = dict(
                **info,
                other=other,
                legend=legend,
                points=points,
                name=name,
                pos=pos,
                focus=focus,
                unit=unit,
            )
            if cpi_editions:
                # Use each plotted edition’s own timestamp, never the last refresh check.
                data["receipts"] = {
                    t: [row["vector"], cpi_editions[t]["observed"]]
                    for t in dates if t >= "2023-11"
                    for row in cpi_editions[t]["rows"] if row["id"] == key and row.get("vector")
                }
            if comparison:
                data["comparison"] = comparison
            if d.get("adapter") == "experiments":
                data["explore"] = True
            if profiles:
                data["profiles"] = [profiles[key][t] for t in dates]
                if k == "moonlight":
                    data["pages"] = profiles["pages"]
                    # The two almost-full disks make a fair size comparison.
                    near_full = [i for i, p in enumerate(data["profiles"]) if p[1] >= 99.9]
                    if len(near_full) < 2:
                        raise ValueError("Need two nearly full Moon samples")
                    by_distance = sorted(near_full, key=lambda i: data["profiles"][i][0])
                    data["near"], data["far"] = by_distance[0], by_distance[-1]
                    if key == "distance":
                        data["focus"] = dates[data["near"]]
                if k == "usnotes" and key == "100":
                    first = next(t for t, a, b in points if a > b)
                    info["fact"] = data["fact"] = (
                        f"{first[:4]} was the first year shown with more US $100 bills than $1 bills in circulation at year end."
                    )
                    data["focus"] = first
            if k == "courses" and key in ("all", "lower", "upper", "graduate"):
                by_year = json.loads(
                    Path(__file__).with_name("course_numbers.json").read_text()
                )
                data["numbers"] = {}
                for period, count in points:
                    codes = sorted(course_groups(set(by_year[period]))[key])
                    if len(codes) != count:
                        raise ValueError(
                            f"Calendar list disagrees with chart for {key} in {period}"
                        )
                    data["numbers"][period] = codes
            if documents and key in documents:
                if not other:
                    data["documents"] = documents[key]
                elif d.get("reader") == "agency_series" or k in (
                    "inflation", "realgrowth", "treasuryrates", "usagencies", "fcastats", "farareports"
                ):
                    # Link the shared download and credit both lines when present.
                    docs = {}
                    for date in dates:
                        refs = [documents[q][date] for q in keys if date in documents.get(q, {})]
                        if len({url for url, _ in refs}) != 1:
                            raise ValueError("Check shared download for " + slug)
                        details = " / ".join(dict.fromkeys(note for _, note in refs))
                        docs[date] = [refs[0][0], details]
                    data["documents"] = docs
            if self.cards[-1]["game"]:
                self.shapes[slug] = fingerprint(points)
            if story:
                (self.folder / (slug + ".svg")).write_text(graphic)
                self.front[slug] = dict(
                    **info,
                    game=self.cards[-1]["game"],
                    source=d["url"],
                    publisher=d["publisher"],
                    credit=credit(d),
                    licence=d["licence"],
                    terms=d["terms"],
                )
            # Keep the drawing and its readings in one verified response.
            # Standalone images still serve static previews and The Feed.
            data["svg"] = graphic
            self.cards[-1]["rev"] = dump(self.folder / (slug + ".json"), data)

    def finish(self):
        if not self.cfg:
            return
        front = [
            self.front[s["slug"]]
            for s in self.cfg["stories"]
            if s["slug"] in self.front
        ]
        shelf = self.stage / "new-charts" / "index.html"
        if shelf.exists():
            sections = []
            for story in self.cfg["stories"]:
                if not story.get("new_chart"):
                    continue
                key, slug = story["k"], story["slug"]
                meta = json.loads((self.stage / "data" / key / "about.json").read_text())
                if slug in self.front:
                    card = static_card(self.front[slug], "../")
                    links = [f'<a href="../?drawer={key}&amp;id={code}#explore">{escape(name)}</a>'
                             for code, name in meta.get("labels", {}).items()]
                    if not links and story.get("exhibit"):
                        links = [f'<a href="../?drawer={key}&amp;id={story["id"]}#explore">Inspect the numbers</a>',
                                 f'<a href="../{escape(story["exhibit"])}{"" if "?" in story["exhibit"] else "/"}">Try the interactive exhibit →</a>']
                    if not links:
                        links = [f'<a href="../?drawer={key}&amp;id={code}#explore">{escape(name)}</a>'
                                 for code,name in zip([story["id"],story["other"]],story["names"])]
                    body = " · ".join(links)
                    card += (f"<details><summary>Explore all {len(links)} series</summary><p>{body}</p></details>"
                             if len(links) > 9 else '<p>Explore individual records · ' + body + '</p>')
                else:
                    card = (f'<h2>{escape(story["title"])}</h2><p>Awaiting a verified chart series. '
                            f'<a href="{escape(meta["url"])}">{escape(meta["publisher"])}</a></p>')
                if key == "dhshomes":
                    card += '<p><a href="../households/">Compare household possessions and electricity by survey →</a></p>'
                elif story.get("world") == "countries":
                    card += f'<p><a href="../compare-places/?topic=world&amp;metric={key}&amp;a={story["id"]}&amp;b={story["other"]}&amp;view=amount">Choose your own countries →</a></p>'
                elif story.get("world") in ("oil", "sales", "fisheries", "mines", "cars", "rates", "prices", "births", "morocco", "policy", "cape", "municipal", "banknotes"):
                    topic = story["world"]
                    ids = f'&amp;a={story["id"]}&amp;b={story["other"]}' if story.get("other") else ""
                    card += f'<p><a href="../world/?topic={topic}{ids}">Explore this comparison →</a></p>'
                if key == "localcpi":
                    card += '<p><a href="../world/?topic=prices&amp;a=CA-VAN&amp;b=HK&amp;range=60">Compare Vancouver with Hong Kong →</a></p>'
                if key == "nordicbirths":
                    card += ('<p><a href="../world/?topic=births&amp;a=CAN&amp;b=HKG">Canada and Hong Kong</a> · '
                             '<a href="../world/?topic=births&amp;a=CA-ON&amp;b=KOR">Registrations in Ontario and South Korea</a></p>')
                if key == 'landsatscenes':
                    from earth_pictures import gallery
                    card += gallery(self.stage, meta['labels'])
                sections.append(f'<section class="chart-entry" id="{key}">{card}</section>')
            shelf.write_text(shelf.read_text().replace("<!-- source-chart-cards -->", "".join(sections)))
        dump(self.folder / "shapes.json", self.shapes)
        dump(self.folder / "front.json", front)
        dump(self.folder / "index.json", dict(groups=self.groups, cards=self.cards))
        path = self.stage / "index.html"
        if path.exists():
            path.write_text(
                path.read_text().replace(
                    "<!-- chart-feed -->", "".join(map(static_card, front[:4]))
                )
            )
