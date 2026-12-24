import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

from streamlit_app import data_access


def make_db(path, date):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE daily_prices (ticker TEXT, date TEXT, close REAL)")
    conn.execute("INSERT INTO daily_prices VALUES ('SPY', ?, 1.0)", (date,))
    conn.commit()
    conn.close()


@pytest.fixture
def site(tmp_path):
    """A fake published release, served from file:// URLs."""
    make_db(tmp_path / "seed.db", "2026-12-22")
    (tmp_path / "status.json").write_text(json.dumps({"latest_date": "2026-12-22"}))
    return {
        "db_path": str(tmp_path / "data" / "live.db"),
        "marker": str(tmp_path / "data" / ".downloaded"),
        "seed_url": (tmp_path / "seed.db").as_uri(),
        "status_url": (tmp_path / "status.json").as_uri(),
    }


def existing(site, date, marked):
    os.makedirs(os.path.dirname(site["db_path"]))
    make_db(site["db_path"], date)
    if marked:
        open(site["marker"], "w").close()


def test_missing_database_is_downloaded(site):
    assert data_access.sync(**site) == "downloaded"
    assert data_access.latest_date(site["db_path"]) == "2026-12-22"
    assert os.path.exists(site["marker"])


def test_old_download_is_replaced(site):
    existing(site, "2026-12-01", marked=True)
    assert data_access.sync(**site) == "downloaded"
    assert data_access.latest_date(site["db_path"]) == "2026-12-22"


def test_current_download_is_left_alone(site):
    existing(site, "2026-12-22", marked=True)
    assert data_access.sync(**site) == "current"


def test_locally_built_database_is_never_overwritten(site):
    existing(site, "2026-10-13", marked=False)
    assert data_access.sync(**site) == "kept"
    assert data_access.latest_date(site["db_path"]) == "2026-10-13"


def test_failed_refresh_keeps_the_old_copy(site, tmp_path):
    existing(site, "2026-12-01", marked=True)
    (tmp_path / "seed.db").write_text("not a database")
    assert data_access.sync(**site) == "kept"
    assert data_access.latest_date(site["db_path"]) == "2026-12-01"


def test_unreachable_status_keeps_the_old_copy(site):
    existing(site, "2026-12-01", marked=True)
    site["status_url"] = "file:///does/not/exist.json"
    assert data_access.sync(**site) == "current"


def test_nothing_to_fall_back_on_raises(site):
    site["seed_url"] = "file:///does/not/exist.db"
    with pytest.raises(data_access.DataUnavailable):
        data_access.sync(**site)
