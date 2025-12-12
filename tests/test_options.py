import unittest

from trade_pricer_platform.options import EuropeanOption, price_and_greeks


class BlackScholesTests(unittest.TestCase):
    def test_call_price_and_greeks_match_reference(self) -> None:
        params = EuropeanOption(
            option_type="call",
            spot=100.0,
            strike=100.0,
            maturity=1.0,
            rate=0.01,
            volatility=0.2,
        )
        metrics = price_and_greeks(params)

        self.assertAlmostEqual(metrics.price, 8.43331869, places=6)
        self.assertAlmostEqual(metrics.delta, 0.55961769, places=6)
        self.assertAlmostEqual(metrics.gamma, 0.01972397, places=6)
        self.assertAlmostEqual(metrics.vega, 39.44793309, places=6)
        self.assertAlmostEqual(metrics.theta, -4.42007781, places=6)
        self.assertAlmostEqual(metrics.rho, 47.52845054, places=6)

    def test_put_price_and_greeks_match_reference(self) -> None:
        params = EuropeanOption(
            option_type="put",
            spot=100.0,
            strike=100.0,
            maturity=1.0,
            rate=0.01,
            volatility=0.2,
        )
        metrics = price_and_greeks(params)

        self.assertAlmostEqual(metrics.price, 7.43830207, places=6)
        self.assertAlmostEqual(metrics.delta, -0.44038231, places=6)
        self.assertAlmostEqual(metrics.gamma, 0.01972397, places=6)
        self.assertAlmostEqual(metrics.vega, 39.44793309, places=6)
        self.assertAlmostEqual(metrics.theta, -3.43002798, places=6)
        self.assertAlmostEqual(metrics.rho, -51.47653283, places=6)

    def test_notional_scales_outputs(self) -> None:
        params = EuropeanOption(
            option_type="call",
            spot=100.0,
            strike=100.0,
            maturity=1.0,
            rate=0.01,
            volatility=0.2,
            notional=1_000_000.0,
        )
        base = price_and_greeks(params)
        self.assertAlmostEqual(base.price, 8.43331869 * 1_000_000.0, places=2)
        self.assertAlmostEqual(base.delta, 0.55961769 * 1_000_000.0, places=2)

    def test_invalid_inputs_raise(self) -> None:
        bad_params = EuropeanOption(
            option_type="call",
            spot=-1.0,
            strike=100.0,
            maturity=1.0,
            rate=0.01,
            volatility=0.2,
        )
        with self.assertRaises(ValueError):
            price_and_greeks(bad_params)


if __name__ == "__main__":
    unittest.main()
