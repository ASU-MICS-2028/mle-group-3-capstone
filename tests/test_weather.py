"""Tests for mapping the Open-Meteo daily response into the project schema."""

from src.weather import fetch_daily_weather


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {
            "daily": {
                "time": ["2024-01-01", "2024-01-02"],
                "temperature_2m_mean": [28.0, 29.0],
                "relative_humidity_2m_mean": [70, 71],
                "precipitation_sum": [0, 2.5],
                "wind_speed_10m_mean": [12.0, 11.0],
                "wind_direction_10m_dominant": [180, 190],
            }
        }


class FakeSession:
    def get(self, url, *, params, timeout):
        assert params["timezone"] == "Africa/Accra"
        assert params["start_date"] == "2024-01-01"
        assert params["end_date"] == "2024-01-02"
        assert timeout == (10, 60)
        return FakeResponse()


def test_fetch_daily_weather_returns_one_row_per_date():
    weather = fetch_daily_weather("2024-01-01", "2024-01-02", session=FakeSession())

    assert weather.columns.tolist() == [
        "date",
        "temperature_mean_c",
        "relative_humidity_mean_pct",
        "precipitation_mm",
        "wind_speed_mean_kmh",
        "wind_direction_dominant_deg",
    ]
    assert len(weather) == 2
    assert weather.loc[1, "precipitation_mm"] == 2.5
