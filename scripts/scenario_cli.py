#!/usr/bin/env python
"""
Run a quick grid of spot/vol/rate scenarios for a EUR European option.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from trade_pricer_platform import EuropeanOption, generate_scenarios


def parse_list(value: str) -> list[float]:
    return [float(x) for x in value.split(",")]


def format_row(row: dict[str, float]) -> str:
    return (
        f"spot_shock={row['spot_shock']:+.2%} "
        f"vol_shock={row['vol_shock']:+.2%} "
        f"rate_shock={row['rate_shock']:+.2%} | "
        f"price={row['price']:.4f} "
        f"delta={row['delta']:.4f} "
        f"gamma={row['gamma']:.6f} "
        f"vega={row['vega']:.4f} "
        f"theta={row['theta']:.4f} "
        f"rho={row['rho']:.4f}"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scenario grid pricer (spot/vol/rate)."
    )
    parser.add_argument("--option-type", choices=["call", "put"], default="call")
    parser.add_argument("--spot", type=float, required=True, help="Current spot")
    parser.add_argument("--strike", type=float, required=True, help="Strike")
    parser.add_argument("--maturity", type=float, required=True, help="Years to expiry")
    parser.add_argument("--rate", type=float, default=0.0, help="Continuous rate")
    parser.add_argument("--vol", type=float, required=True, help="Implied volatility")
    parser.add_argument(
        "--div-yield", type=float, default=0.0, help="Continuous dividend/foreign yield"
    )
    parser.add_argument("--notional", type=float, default=1.0, help="Notional")
    parser.add_argument(
        "--spot-shocks",
        type=parse_list,
        default="-0.01,0,0.01",
        help="Comma list, e.g. -0.01,0,0.01",
    )
    parser.add_argument(
        "--vol-shocks",
        type=parse_list,
        default="-0.01,0,0.01",
        help="Comma list (absolute vol add).",
    )
    parser.add_argument(
        "--rate-shocks",
        type=parse_list,
        default="-0.0001,0,0.0001",
        help="Comma list (absolute add).",
    )
    args = parser.parse_args(argv)

    base = EuropeanOption(
        option_type=args.option_type,
        spot=args.spot,
        strike=args.strike,
        maturity=args.maturity,
        rate=args.rate,
        volatility=args.vol,
        dividend_yield=args.div_yield,
        notional=args.notional,
    )

    scenarios = generate_scenarios(
        base=base,
        spot_shocks=args.spot_shocks,
        vol_shocks=args.vol_shocks,
        rate_shocks=args.rate_shocks,
    )

    for row in scenarios:
        print(format_row(row))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
