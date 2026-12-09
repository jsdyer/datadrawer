"""Recount UBC Vancouver calendar headings. Review the diff before publishing."""

import argparse, datetime, json, re, urllib.request
from pathlib import Path


def numbers(html):
    # Ignore links, prerequisites and cross-references in the description.
    codes = {
        int(n)
        for n in re.findall(
            r"<dt\b[^>]*>\s*(?:<[^>]+>\s*)*CPSC\s+(\d{3})\b", html, re.I
        )
    }
    if not codes or min(codes) < 100:
        raise ValueError("Check the calendar heading format")
    return codes


def session(year):
    return f"{year}–{(year+1)%100:02}"


def groups(codes):
    return dict(
        all=codes,
        lower={n for n in codes if n < 300},
        upper={n for n in codes if 300 <= n < 500},
        graduate={n for n in codes if n >= 500},
    )


def names(codes):
    return ", ".join("CPSC " + str(n) for n in sorted(codes))


def compare(year, current, previous):
    counts, notes = {}, {}
    prefix = session(year) + ". "
    for key, now in groups(current).items():
        counts[key] = len(now)
        if previous is None:
            notes[key] = prefix + "First calendar in this series."
            continue
        old = groups(previous)[key]
        added, missing = now - old, old - now
        text = f" The previous calendar listed {len(old)}."
        if added:
            text += f" Added {names(added)}."
        if missing:
            text += f" No longer listed here — {names(missing)}."
        if not added and not missing:
            text = " The same numbers appeared the year before."
        notes[key] = prefix + text.strip()
    if previous is not None:
        for key, delta, verb in [
            ("added", current - previous, "appeared"),
            ("missing", previous - current, "dropped out"),
        ]:
            counts[key] = len(delta)
            subjects = names(delta) or "No course numbers"
            notes[key] = prefix + f"{subjects} {verb} compared with {session(year-1)}."
    return counts, notes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--saved", type=Path, help="Use calendar HTML files named YYYY-01"
    )
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / "web/data/courses/about.json"
    meta = json.loads(path.read_text())
    lists = {}
    prev = last = None
    for entry in meta["figures"]:
        period, url = entry[:2]
        year = int(period[:4])
        if last and year != last + 1:
            raise ValueError("Need consecutive calendars")
        raw = (
            (args.saved / period).read_bytes()
            if args.saved
            else urllib.request.urlopen(url, timeout=40).read()
        )
        current = numbers(raw.decode("latin1"))
        if len(current) < 50:
            raise ValueError("Unexpectedly few headings. Check source.")
        counts, notes = compare(year, current, prev)
        if entry[2] and counts != entry[2]:
            raise ValueError(f"Review changed totals for {year}: {counts}")
        entry[2:] = [counts, notes]
        lists[period] = sorted(current)
        prev, last = current, year
    meta["reviewed"] = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    Path(__file__).with_name("course_numbers.json").write_text(
        json.dumps(lists, sort_keys=True) + "\n"
    )
    path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
