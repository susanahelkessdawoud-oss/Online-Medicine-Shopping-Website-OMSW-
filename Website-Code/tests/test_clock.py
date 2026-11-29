"""clock.today() must work where the IANA time-zone database is missing (Windows without the tzdata package)."""
from datetime import datetime
from zoneinfo import ZoneInfoNotFoundError

from omsw import clock


def _no_zoneinfo(key):
    raise ZoneInfoNotFoundError(f"No time zone found with key {key}")


def test_today_falls_back_to_the_computer_clock_when_the_time_zone_is_missing(app, monkeypatch):
    monkeypatch.setattr(clock, "ZoneInfo", _no_zoneinfo)
    with app.test_request_context():
        assert clock.today() == datetime.now().date()


def test_store_pages_still_work_without_the_time_zone_database(app, client, monkeypatch):
    monkeypatch.setattr(clock, "ZoneInfo", _no_zoneinfo)
    assert client.get("/").status_code == 200
    assert client.get("/search?q=a").status_code == 200


def test_requirements_include_tzdata_for_windows():
    with open("requirements.txt") as fh:
        assert any(line.lower().startswith("tzdata") for line in fh)
