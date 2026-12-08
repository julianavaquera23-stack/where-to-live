"""Download a file under the project rules in CLAUDE.md.

- Saves the bytes exactly as the server sent them to data_raw/<stem>_<YYYY-MM-DD>.<ext>
  (adds _2, _3, ... if a file from the same day already exists; never overwrites).
- Appends one row to data_raw/manifest.csv: file name, URL, pull time, size, SHA-256, row count.

Use from the command line for a plain CSV:
    python scripts/pull.py URL STEM [EXT] [--browser]
or import pull() and add_to_manifest() for other containers (Excel, zip, PDF, HTML),
where the row count has to be computed after reading the file.
"""

import csv
import hashlib
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

PROJECT = Path(__file__).resolve().parent.parent
DATA_RAW = PROJECT / "data_raw"
MANIFEST = DATA_RAW / "manifest.csv"
MANIFEST_COLUMNS = ["file_name", "url", "pulled_at_utc", "size_bytes", "sha256", "row_count"]

# Some publishers (Freddie Mac, BLS, Zillow) refuse requests that do not look like a browser,
# while FRED stalls on them, so the browser header is opt-in.
BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"
}


def pull(url, stem, ext, browser=False, tries=3):
    """Download url to data_raw and return (path, pull time). Does not touch the manifest."""
    DATA_RAW.mkdir(exist_ok=True)
    pulled_at = datetime.now(timezone.utc)
    for attempt in range(1, tries + 1):
        try:
            r = requests.get(url, headers=BROWSER_HEADERS if browser else None, timeout=120)
            r.raise_for_status()
            break
        except requests.RequestException as e:
            if attempt == tries:
                raise
            print(f"attempt {attempt} failed ({e}); retrying", file=sys.stderr)

    # A server can answer 200 with an HTML error or maintenance page; that is not the data.
    content_type = r.headers.get("content-type", "")
    if "text/html" in content_type and ext not in ("html", "htm"):
        title = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
        raise SystemExit(
            f"Refusing to save: asked for .{ext} but the server sent a web page "
            f"(title: {title.group(1).strip() if title else 'none'}). Nothing was saved."
        )

    day = datetime.now().strftime("%Y-%m-%d")
    path = DATA_RAW / f"{stem}_{day}.{ext}"
    n = 2
    while path.exists():
        path = DATA_RAW / f"{stem}_{day}_{n}.{ext}"
        n += 1
    path.write_bytes(r.content)
    return path, pulled_at


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def add_to_manifest(path, url, pulled_at, row_count):
    new = not MANIFEST.exists()
    with MANIFEST.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(MANIFEST_COLUMNS)
        w.writerow([
            path.name,
            url,
            pulled_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            path.stat().st_size,
            sha256(path),
            row_count,
        ])


def plain_type(series):
    """Describe a column read as text in plain words: date, whole number, decimal, or text."""
    s = series.dropna().astype(str).str.strip()
    s = s[s != ""]
    if s.empty:
        return "empty"
    if s.str.fullmatch(r"\d{4}-\d{2}-\d{2}([ T].*)?").all():
        return "date"
    # Codes with leading zeros are identifiers, so they stay text.
    if s.str.fullmatch(r"0\d+").any():
        return "text"
    if s.str.fullmatch(r"-?\d+").all():
        return "whole number"
    if s.str.fullmatch(r"-?\d*\.?\d+([eE][-+]?\d+)?").all():
        return "decimal"
    return "text"


def describe(df):
    """Print rows, columns, and one line per column: name, plain type, example value."""
    print(f"rows: {len(df):,}  columns: {df.shape[1]}")
    print("column | type | example")
    for col in df.columns:
        s = df[col].dropna()
        example = s.iloc[0] if not s.empty else ""
        print(f"{col} | {plain_type(df[col])} | {example}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--browser"]
    url, stem = args[0], args[1]
    ext = args[2] if len(args) > 2 else "csv"
    path, pulled_at = pull(url, stem, ext, browser="--browser" in sys.argv)
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    add_to_manifest(path, url, pulled_at, len(df))
    print(f"saved {path.relative_to(PROJECT)} ({path.stat().st_size:,} bytes)")
    describe(df)
