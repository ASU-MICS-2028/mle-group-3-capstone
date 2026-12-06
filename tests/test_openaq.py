"""Tests for reading OpenAQ's public archive (no network)."""

import gzip

from src import openaq

PAGE_1 = (
    "<ListBucketResult><Contents><Key>records/csv.gz/locationid=7/year=2025/month=01/"
    "location-7-20250101.csv.gz</Key></Contents>"
    "<NextContinuationToken>abc</NextContinuationToken></ListBucketResult>"
)
PAGE_2 = (
    "<ListBucketResult><Contents><Key>records/csv.gz/locationid=7/year=2025/month=01/"
    "location-7-20250102.csv.gz</Key></Contents></ListBucketResult>"
)


class FakeResponse:
    def __init__(self, text="", content=b""):
        self.text, self.content = text, content

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append(params)
        if params is None:
            return FakeResponse(content=b"bytes")
        return FakeResponse(PAGE_2 if params.get("continuation-token") == "abc" else PAGE_1)


def test_list_keys_follows_page_tokens():
    session = FakeSession()
    keys = openaq.list_keys(7, session, url="https://x/")
    assert [k.rsplit("/", 1)[-1] for k in keys] ==["location-7-20250101.csv.gz", "location-7-20250102.csv.gz"]
    assert session.calls[0]["prefix"] == "records/csv.gz/locationid=7/"


def test_download_saves_once_and_skips_existing(tmp_path):
    key = "records/csv.gz/locationid=7/year=2025/month=01/location-7-20250101.csv.gz"
    session = FakeSession()
    assert openaq.download(key, tmp_path, session, url="https://x/") is True
    assert (tmp_path / "7" / "location-7-20250101.csv.gz").read_bytes() == b"bytes"
    assert openaq.download(key, tmp_path, session, url="https://x/") is False
    assert not list(tmp_path.rglob("*.part"))


def test_to_raw_columns_keeps_pm25_as_p2(tmp_path):
    path = tmp_path / "f.csv.gz"
    path.write_bytes(gzip.compress(
        b"location_id,sensors_id,location,datetime,lat,lon,parameter,units,value\n"
        b"7,70,Makola,2025-01-01T10:00:00+00:00,5.5,-0.2,pm25,ug/m3,40.5\n"
        b"7,71,Makola,2025-01-01T10:00:00+00:00,5.5,-0.2,pm10,ug/m3,90.0\n"
    ))
    rows = openaq.to_raw_columns([path])
    assert len(rows) == 1
    row = rows.iloc[0]
    assert row["sensor_id"] == "openaq-7" and row["value_type"] == "P2" and row["value"] == 40.5
    assert set(rows.columns) >= {"sensor_id", "location", "lat", "lon", "timestamp", "value_type", "value"}
