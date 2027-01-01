"""Small shared helpers. The deployed repositories each carry their own copy."""

from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
import os, json, time, hashlib, urllib.request, urllib.error

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "web/data"


def now():
    return (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )


def due(meta, index, at):
    """Apply the same interval to scheduled and manually dispatched checks."""
    checked = index.get("checked")
    if not checked or index.get("errors"):
        return True
    age = at - datetime.fromisoformat(checked.replace("Z", "+00:00"))
    return age.total_seconds() >= meta["minutes"] * 60


def _unique_fields(pairs):
    # Python otherwise keeps the last value and silently drops earlier keys,
    # including repeated periods in a saved index.
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Repeated JSON field in archive")
        fields[key] = value
    return fields


def read(p, default=None):
    p = Path(p)
    return json.loads(p.read_text(), object_pairs_hook=_unique_fields) if p.exists() else default


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def save(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    b = dump(obj) + "\n"
    if p.exists() and p.read_text() == b:
        return
    tmp = p.with_suffix(".tmp")
    tmp.write_text(b)
    tmp.replace(p)


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


_observer = None


@contextmanager
def observe_public_gets(observer):
    # Drawers run serially. A drawer may share this hook with its download threads.
    global _observer
    prior, _observer = _observer, observer
    try:
        yield
    finally:
        _observer = prior


def get(url, limit=55000000, *, body=None, accept=None):
    headers = {"User-Agent": "CoolCode.ca public archive (+https://coolcode.ca/about/)"}
    if accept:
        headers["Accept"] = accept
    if url.startswith("https://api.github.com/") and os.getenv("GH_READ_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_READ_TOKEN"]
    payload = None
    if body is not None:
        payload = dump(body).encode("utf-8")
        headers.update({"Content-Type": "application/json", "Accept": "application/json"})
    for n in range(3):
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=headers, data=payload), timeout=45
            ) as r:
                # A bounded read can return a valid-looking prefix after a
                # dropped connection, even if the response advertised more.
                length = getattr(r, "headers", {}).get("Content-Length")
                if getattr(r, "status", None) == 206:
                    raise OSError("Partial response to a full download request")
                b = r.read(limit + 1)
                if len(b) > limit or not b:
                    raise ValueError("Unexpected document size")
                if length is not None and int(length) != len(b):
                    raise OSError("Incomplete download, size differs from Content-Length")
                if _observer is not None and body is None and "Authorization" not in headers:
                    _observer(url, b)
                return b
        except (OSError, urllib.error.URLError):
            if n == 2:
                raise
            time.sleep(2**n)


def finish(status, errors):
    status["attempted"] = now()
    status["errors"] = errors
    if not errors:
        status["checked_at"] = status["attempted"]
    save(DATA / "status.json", status)
    if errors:
        print("::warning::Earlier records retained", errors)
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                print("partial=yes", file=f)
