import os
import unittest
from datetime import date
from unittest.mock import Mock, patch

import pandas as pd

from trade_pricer_platform.market_data import (
    MarketDataError,
    fetch_fred_series_latest,
    fetch_yahoo_history,
    fetch_yahoo_spot,
)


class MarketDataTests(unittest.TestCase):
    def tearDown(self) -> None:
        fetch_yahoo_spot.cache_clear()
        fetch_yahoo_history.cache_clear()
        fetch_fred_series_latest.cache_clear()

    @patch("trade_pricer_platform.market_data.yf")
    def test_fetch_yahoo_spot_returns_last_close(self, yf_mock: Mock) -> None:
        ticker = Mock()
        dates = pd.date_range(end=date.today(), periods=3, freq="D")
        ticker.history.return_value = pd.DataFrame(
            {"Close": [1.1, 1.2, 1.3]}, index=dates
        )
        yf_mock.Ticker.return_value = ticker

        price = fetch_yahoo_spot("EURUSD=X")

        self.assertEqual(price, 1.3)
        ticker.history.assert_called_once()

    @patch("trade_pricer_platform.market_data.yf")
    def test_fetch_yahoo_spot_raises_when_empty(self, yf_mock: Mock) -> None:
        ticker = Mock()
        ticker.history.return_value = pd.DataFrame({"Close": []})
        yf_mock.Ticker.return_value = ticker

        with self.assertRaises(MarketDataError):
            fetch_yahoo_spot("EURUSD=X")

    @patch("trade_pricer_platform.market_data.yf")
    def test_fetch_yahoo_history_returns_tuples(self, yf_mock: Mock) -> None:
        ticker = Mock()
        dates = pd.date_range("2024-01-01", periods=2, freq="D")
        ticker.history.return_value = pd.DataFrame({"Close": [1.1, 1.2]}, index=dates)
        yf_mock.Ticker.return_value = ticker

        history = fetch_yahoo_history("EURUSD=X", period="5d")

        self.assertEqual(history, [("2024-01-01", 1.1), ("2024-01-02", 1.2)])
        ticker.history.assert_called_once_with(period="5d")

    @patch("trade_pricer_platform.market_data.httpx.get")
    def test_fetch_fred_series_latest_returns_number(self, http_get: Mock) -> None:
        http_get.return_value = Mock(
            status_code=200,
            json=Mock(
                return_value={
                    "observations": [
                        {"value": "NaN"},
                        {"value": "4.12"},
                    ]
                }
            ),
            raise_for_status=Mock(),
        )

        with patch.dict(os.environ, {"FRED_API_KEY": "dummy"}):
            value = fetch_fred_series_latest("DGS1")

        self.assertEqual(value, 4.12)
        http_get.assert_called_once()

    def test_fetch_fred_series_latest_requires_key(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(MarketDataError):
                fetch_fred_series_latest("DGS1")

    @patch("trade_pricer_platform.market_data.httpx.get")
    def test_fetch_fred_series_latest_no_numeric_raises(self, http_get: Mock) -> None:
        http_get.return_value = Mock(
            status_code=200,
            json=Mock(return_value={"observations": [{"value": "N/A"}]}),
            raise_for_status=Mock(),
        )

        with patch.dict(os.environ, {"FRED_API_KEY": "dummy"}):
            with self.assertRaises(MarketDataError):
                fetch_fred_series_latest("DGS1")


if __name__ == "__main__":
    unittest.main()
