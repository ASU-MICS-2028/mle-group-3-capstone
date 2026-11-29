"""Tests for interpreting OpenAFRICA catalog months."""

import argparse

import pytest

from scripts.download_data import month_key, resource_month


def test_resource_month_parses_catalog_title():
    resource = {"name": "January 2024 Sensor Data Archive"}
    assert month_key("2024-01") == resource_month(resource)


def test_month_key_rejects_invalid_months():
    with pytest.raises(argparse.ArgumentTypeError):
        month_key("2024-13")


def test_non_month_catalog_entries_are_ignored():
    assert resource_month({"name": "Metadata PDF"}) is None


def test_empty_source_month_raises_a_skippable_error(tmp_path):
    from scripts.download_data import EmptySourceError, download_resource

    class EmptyResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            return iter([b""])

    class Session:
        def get(self, url, stream, timeout):
            return EmptyResponse()

    destination = tmp_path / "2025-06_sensor_data_archive.csv"
    with pytest.raises(EmptySourceError):
        download_resource(Session(), {"name": "June 2025", "url": "x"}, destination)
    assert not destination.exists()
    assert not destination.with_suffix(".csv.part").exists()


def test_network_errors_are_retried_then_succeed(tmp_path):
    import requests

    from scripts.download_data import download_resource

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            return iter([b"sensor_id;value\n1;2\n"])

    class FlakySession:
        calls = 0

        def get(self, url, stream, timeout):
            FlakySession.calls += 1
            if FlakySession.calls < 3:
                raise requests.ConnectionError("dropped")
            return Response()

    destination = tmp_path / "2024-12_sensor_data_archive.csv"
    status = download_resource(
        FlakySession(), {"name": "December 2024", "url": "x"}, destination, backoff_seconds=0
    )
    assert status == "downloaded"
    assert FlakySession.calls == 3
    assert destination.read_bytes().startswith(b"sensor_id")
