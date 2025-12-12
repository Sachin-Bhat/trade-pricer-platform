"""
Quick scenario generation around a base European option input.

Provides simple grid bumps for spot, volatility, and rate so traders can see price
and greeks impact with one call/CLI run.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Iterable

from .options import EuropeanOption, price_and_greeks


def generate_scenarios(
    base: EuropeanOption,
    spot_shocks: Iterable[float] = (-0.01, 0.0, 0.01),
    vol_shocks: Iterable[float] = (-0.01, 0.0, 0.01),
    rate_shocks: Iterable[float] = (-0.0001, 0.0, 0.0001),
) -> list[dict[str, float]]:
    """
    Build a grid of scenarios and compute price/greeks for each.

    Shocks are additive (spot * (1 + shock), vol + shock, rate + shock).
    """
    results: list[dict[str, float]] = []
    for ds in spot_shocks:
        for dv in vol_shocks:
            for dr in rate_shocks:
                shocked = EuropeanOption(
                    option_type=base.option_type,
                    spot=base.spot * (1.0 + ds),
                    strike=base.strike,
                    maturity=base.maturity,
                    rate=base.rate + dr,
                    volatility=base.volatility + dv,
                    dividend_yield=base.dividend_yield,
                    notional=base.notional,
                )
                metrics = price_and_greeks(shocked)
                record = {
                    "spot_shock": ds,
                    "vol_shock": dv,
                    "rate_shock": dr,
                }
                record.update(asdict(metrics))
                results.append(record)
    return results


__all__ = ["generate_scenarios"]
