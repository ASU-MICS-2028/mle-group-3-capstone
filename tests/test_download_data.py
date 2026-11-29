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
