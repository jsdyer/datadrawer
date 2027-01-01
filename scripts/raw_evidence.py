"""Retain selected original GET bodies and a compact check history, offline on build."""
from datetime import datetime
import gzip
from io import BytesIO
import json
from pathlib import Path
import re
import zlib
from urllib.parse import urlsplit
from zipfile import ZipFile, BadZipFile

from archive import _unique_fields, read, save, sha
from vanpermits import SOURCE, CATALOGUE


# An individual permission to save a particular public source, never an entire host.
WDI = {
    'internet': 'IT.NET.USER.ZS', 'lifecsv': 'SP.DYN.LE00.IN', 'renew': 'EG.ELC.RNEW.ZS',
    'mobile': 'IT.CEL.SETS.P2', 'fertility': 'SP.DYN.TFRT.IN', 'air': 'IS.AIR.PSGR',
    'forest': 'AG.LND.FRST.ZS', 'rail': 'IS.RRS.PASG.KM', 'visitors': 'ST.INT.ARVL',
    'phones': 'IT.MLT.MAIN.P2', 'broadband': 'IT.NET.BBND.P2', 'worldpop': 'SP.POP.TOTL',
    'poweraccess': 'EG.ELC.ACCS.ZS', 'urban': 'SP.URB.TOTL.IN.ZS', 'infantmortality': 'SP.DYN.IMRT.IN',
    'homiciderate': 'VC.IHR.PSRC.P5', 'dptcoverage': 'SH.IMM.IDPT', 'importtariffs': 'TM.TAX.MRCH.WM.AR.ZS',
    'seaparks': 'ER.MRN.PTMR.ZS', 'under15': 'SP.POP.0014.TO.ZS', 'older65': 'SP.POP.65UP.TO.ZS',
    'remittances': 'BX.TRF.PWKR.DT.GD.ZS', 'manufacturing': 'NV.IND.MANF.ZS',
    'density': 'EN.POP.DNST', 'annualcpi': 'FP.CPI.TOTL.ZG',
}
STATCAN = {"honey": "32100353", "maple": "32100354"}
REVIEWED = {
    "vanpermits": {
        "permits.json": SOURCE,
        "catalogue.json": CATALOGUE,
        "groups.json": CATALOGUE + "/exports/json?select=yearmonth%2Cgeolocalarea%2Ccount%28%2A%29+as+n&group_by=yearmonth%2Cgeolocalarea&limit=-1",
    },
    "planets": {"discovery.csv": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+disc_year%2Cdiscoverymethod+from+ps+where+default_flag%3D1&format=csv"},
    "co2": {"annual.txt": "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_annmean_mlo.txt"},
    **{k: {num + ".zip": f"https://www150.statcan.gc.ca/n1/tbl/csv/{num}-eng.zip"} for k, num in STATCAN.items()},
    **{k: {code + ".zip": f"https://api.worldbank.org/v2/en/indicator/{code}?downloadformat=csv"} for k, code in WDI.items()},
}
LIMIT = 12 * 1024 * 1024
PRIVATE = re.compile(r"(?i)(?:^|[?&])(?:key|api[-_]?key|password|email|username|token|access_token|signature|auth)=")
UNEXPECTED = re.compile(rb"(?i)(?:<\s*(?:!doctype|html|script|iframe|form)\b|(?:api[-_]?key|access_token|password|authorization)\s*[\x22']?\s*[:=]|Bearer\s+[\w\-]+|\x00)")
CODES = ("date", "duplicate", "missing", "definition", "download", "format", "validation")


def allowed_zip(key, raw):
    with ZipFile(BytesIO(raw)) as z:
        names = z.namelist()
        if key in WDI:
            # Exclude new attachments, paths, executable content and different indicators.
            files = [name for name in names if re.fullmatch(
                "API_" + re.escape(WDI[key]) + r"_DS2_(?:en|EN)_csv_v[0-9_]+\.csv", name)]
            if len(files) != 1:
                return False
            required = [prefix + files[0] for prefix in ("", "Metadata_Country_", "Metadata_Indicator_")]
        else:
            required = [STATCAN[key] + suffix for suffix in (".csv", "_MetaData.csv")]
        if sorted(names) != sorted(required) or sum(i.file_size for i in z.infolist()) > LIMIT:
            return False
        for item in z.infolist():
            if item.flag_bits & 1 or item.is_dir() or (item.external_attr >> 28) == 10:
                return False
            data = z.read(item)
            data.decode("utf-8-sig")
            if UNEXPECTED.search(data) or not data:
                return False
        return True


def safe_original(key, kind, raw):
    """Only structured data from reviewed public projections can become downloads.

    A duplicate identifier or a malformed day is still useful evidence.
    """
    if not 0 < len(raw) <= LIMIT:
        return False
    try:
        if kind.endswith(".zip"):
            return allowed_zip(key, raw)
        if UNEXPECTED.search(raw):
            return False
        text = raw.decode("utf-8-sig")
        if key == "co2":
            return text.startswith("#") and bool(re.search(r"(?m)^\s*\d{4}\s+[\d.]+\s+[\d.]+", text))
        if key == "planets":
            return text.splitlines()[:1] == ["disc_year,discoverymethod"] and all(
                re.fullmatch(r'[\d]*,"?[A-Za-z /-]+"?', row) for row in text.splitlines()[1:])
        data = json.loads(text, object_pairs_hook=_unique_fields)
        if kind == "catalogue.json":
            return (data["dataset_id"] == "issued-building-permits" and "fields" in data
                    and "records_count" in data["metas"]["default"])
        # The City's full export contains contact fields. The public projection cannot.
        fields = {"geolocalarea", "yearmonth"} | ({"n"} if kind == "groups.json" else {"permitnumber", "issuedate"})
        return isinstance(data, list) and all(
            isinstance(r, dict) and r.keys() == fields
            and (r["geolocalarea"] is None or re.fullmatch(r"[A-Za-z -]{0,48}", r["geolocalarea"]))
            and re.fullmatch(r"[0-9-]{0,10}", r["yearmonth"])
            and (type(r["n"]) is int if "n" in fields else
                 re.fullmatch(r"[A-Z0-9 -]{0,36}", r["permitnumber"])
                 and re.fullmatch(r"[0-9-]{0,12}", r["issuedate"])) for r in data)
    except (KeyError, ValueError, TypeError, BadZipFile, OSError, RuntimeError, EOFError, zlib.error):
        return False


def failure_code(errors):
    text = " ".join(map(str, errors)).lower()
    for code, pattern in (
        ("date", r"out of range for month|isoformat|day is out|invalid date|invalid time|date does not match|calendar|timestamp"),
        ("duplicate", r"duplicat|repeated"),
        ("download", r"http error|urlopen|timed? out|timeout|connection|unreachable|too many requests|certificate"),
        ("definition", r"unit |schema|column|header|label|changed name|definition|identifier moved"),
        ("missing", r"missing|absent|incomplete|fewer|no (?:data|usable)|dropped|gap|partial|too small"),
        ("format", r"format|parse|decode|expecting value|bad zip|not a zip|malformed|not valid json"),
    ):
        if re.search(pattern, text):
            return code
    return "validation"


class Capture:
    """One complete collector attempt. Record hashes before adapter transformations."""
    def __init__(self, key):
        self.key = key
        self.responses = []
        self.originals = {}

    def __call__(self, url, body):
        if not url.startswith("https://") or urlsplit(url).username or PRIVATE.search(url):
            return
        digest = sha(body)
        self.responses.append((digest, len(body)))
        for kind, source in REVIEWED.get(self.key, {}).items():
            if source == url and len(body) <= LIMIT:
                self.originals[kind] = (source, digest, body)

    def record(self, root, ledger, when, errors, changed):
        key = self.key
        accepted = not errors
        active = next((e for e in reversed(ledger["failures"]) if e["drawer"] == key and not e["resolved"]), None)
        code = failure_code(errors) if errors else None
        repeated = active and active["code"] == code
        if repeated:
            active["last"] = when
            active["count"] += 1
        else:
            if active:
                active["resolved"] = when
            if errors:
                ledger["failures"].append(dict(drawer=key, code=code, first=when, last=when, count=1, resolved=None))

        # No receipt for a routine no-change poll. Keep the first body for each
        # rejection episode rather than repeatedly retaining changing error pages.
        if repeated:
            return
        files = ledger["files"]
        previous = {f["kind"]: f for f in files if f["drawer"] == key}
        new_file = False
        for kind, (source, digest, body) in self.originals.items():
            prior = previous.get(kind)
            if prior and prior["accepted"] == accepted and (not changed or prior["sha256"] == digest):
                continue
            if not safe_original(key, kind, body):
                print(f"::warning::{key} {kind} could not be retained as a reviewed download. Check the input format.")
                continue
            path = f"evidence/{digest}.gz"
            target = root / path
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                temp = target.with_suffix(".tmp")
                temp.write_bytes(gzip.compress(body, compresslevel=6, mtime=0))
                temp.replace(target)
            files.append(dict(drawer=key, kind=kind, source=source, observed=when, sha256=digest,
                              bytes=len(body), path=path, accepted=accepted))
            new_file = True
        if self.responses and (new_file or changed or active or errors):
            digests, sizes = zip(*self.responses)
            ledger["checks"].append(dict(drawer=key, observed=when, sha256=sha("\n".join(sorted(digests))),
                                         responses=len(digests), bytes=sum(sizes), accepted=accepted))


def save_evidence(root, ledger, status):
    if not any(ledger[k] for k in ("files", "checks", "failures")):
        return
    path = root / "evidence/ledger.json"
    save(path, ledger)
    status["evidence_sha256"] = sha(path.read_bytes())


def audit_evidence(root):
    root = Path(root)
    path = root / "evidence/ledger.json"
    expected = read(root / "status.json", {}).get("evidence_sha256")
    if not path.exists() and expected is None and not path.parent.exists():
        return dict(version=1, files=[], checks=[], failures=[])
    if not path.is_file() or expected != sha(path.read_bytes()):
        raise ValueError("Missing or modified evidence ledger")
    ledger = read(path)
    if ledger["version"] != 1 or set(ledger) != {"version", "files", "checks", "failures"}:
        raise ValueError("Unknown evidence ledger")
    checked = set()
    for section in ("files", "checks", "failures"):
        for item in ledger[section]:
            if not re.fullmatch("[a-z0-9-]+", item["drawer"]):
                raise ValueError("Bad evidence drawer")
            if section == "failures":
                dates = [item["first"], item["last"], item["resolved"] or item["last"]]
                if (set(item) != {"drawer", "code", "first", "last", "count", "resolved"}
                        or item["code"] not in CODES or item["count"] < 1 or dates != sorted(dates)):
                    raise ValueError("Invalid failure history")
                for date in dates:
                    datetime.strptime(date, "%Y-%m-%dT%H:%M:%SZ")
                continue
            datetime.strptime(item["observed"], "%Y-%m-%dT%H:%M:%SZ")
            digest = item["sha256"]
            shared = {"drawer", "observed", "sha256", "bytes", "accepted"}
            if not re.fullmatch("[a-f0-9]{64}", digest) or type(item["accepted"]) is not bool or item["bytes"] < 1:
                raise ValueError("Invalid evidence hash or size")
            if section == "checks":
                if set(item) != shared | {"responses"} or item["responses"] < 1:
                    raise ValueError("Invalid response check")
                continue
            if (set(item) != shared | {"source", "path", "kind"} or item["bytes"] > LIMIT
                    or REVIEWED[item["drawer"]][item["kind"]] != item["source"]
                    or item["path"] != f"evidence/{digest}.gz"):
                raise ValueError("Invalid evidence source or path")
            if digest not in checked:
                with gzip.open(root / item["path"], "rb") as stream:
                    original = stream.read(LIMIT + 1)
                if len(original) != item["bytes"] or sha(original) != digest:
                    raise ValueError("Damaged original download")
                checked.add(digest)
    if {p.name for p in path.parent.iterdir()} != {"ledger.json"} | {f"{h}.gz" for h in checked}:
        raise ValueError("Unlisted evidence files")
    return ledger
