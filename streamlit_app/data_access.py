"""Keeps the hosted app's price database present and current. No Streamlit imports.

The database is too large for git, so a new container downloads it from the
`data-seed` release that the daily GitHub Actions refresh keeps updated. A
container can stay up for days, so a copy the app downloaded is also replaced
when a newer one has been published. A database built on this machine by the
ingestion scripts has no marker file and is never overwritten.
"""
import json
import os
import sqlite3
import urllib.request

REPO = "Ajaiah-D/Portfolio-Risk-Analysis"
DB_PATH = "data/portfolio_data.db"
MARKER = "data/.downloaded"
SEED_URL = f"https://github.com/{REPO}/releases/download/data-seed/portfolio_data.db"
STATUS_URL = f"https://raw.githubusercontent.com/{REPO}/main/data/last_updated.json"


class DataUnavailable(Exception):
    """There is no usable price database and none could be downloaded."""


def latest_date(db_path):
    """Newest price date in a database file, or None if it isn't usable."""
    if not os.path.exists(db_path) or os.path.getsize(db_path) == 0:
        return None
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("SELECT MAX(date) FROM daily_prices").fetchone()[0]
    except sqlite3.DatabaseError:
        return None
    finally:
        conn.close()


def published_date(url=STATUS_URL):
    """Newest price date in the published database, or None if unreachable."""
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            return json.load(resp)["latest_date"]
    except (OSError, ValueError, KeyError):
        return None


def _download(url, db_path, marker):
    """Fetch beside the live file and swap it in only once it opens correctly."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    part = db_path + ".part"
    try:
        urllib.request.urlretrieve(url, part)
    except OSError as e:
        raise DataUnavailable(str(e)) from e
    if latest_date(part) is None:
        os.remove(part)
        raise DataUnavailable("the downloaded file is not a price database")
    os.replace(part, db_path)
    with open(marker, "w", encoding="utf-8") as f:
        f.write(url)


def sync(db_path=DB_PATH, marker=MARKER, seed_url=SEED_URL, status_url=STATUS_URL):
    """Return "downloaded", "current" or "kept". Raise DataUnavailable only when
    there is nothing usable to fall back on."""
    have = latest_date(db_path)
    if have is None:
        _download(seed_url, db_path, marker)
        return "downloaded"
    if not os.path.exists(marker):
        return "kept"
    newest = published_date(status_url)
    if newest is None or newest <= have:
        return "current"
    try:
        _download(seed_url, db_path, marker)
    except (DataUnavailable, OSError):
        return "kept"
    return "downloaded"
