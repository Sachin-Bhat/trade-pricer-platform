"""
Black-Scholes pricer for plain-vanilla European calls and puts.

All inputs are in annualized terms. Rates are continuously compounded.
Prices and greeks are returned per unit notional (scaled if a notional is provided).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

OptionType = Literal["call", "put"]


@dataclass(frozen=True)
class EuropeanOption:
    """
    Plain-vanilla European option parameters.

    Attributes:
        option_type: "call" or "put".
        spot: Current underlying price (in EUR terms).
        strike: Strike price.
        maturity: Time to expiry in years.
        rate: Continuously compounded risk-free rate.
        volatility: Annualized implied volatility.
        dividend_yield: Continuous dividend/foreign yield. Defaults to 0.0.
        notional: Optional notional to scale price/greeks. Defaults to 1.0.
    """

    option_type: OptionType
    spot: float
    strike: float
    maturity: float
    rate: float
    volatility: float
    dividend_yield: float = 0.0
    notional: float = 1.0


@dataclass(frozen=True)
class OptionMetrics:
    """Container for price and greeks."""

    price: float
    delta: float
    gamma: float
    vega: float
    theta: float
    rho: float


def _normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _normal_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _validate_params(params: EuropeanOption) -> None:
    if params.option_type not in ("call", "put"):
        raise ValueError("option_type must be 'call' or 'put'")
    if params.spot <= 0.0:
        raise ValueError("spot must be positive")
    if params.strike <= 0.0:
        raise ValueError("strike must be positive")
    if params.maturity <= 0.0:
        raise ValueError("maturity must be positive (in years)")
    if params.volatility <= 0.0:
        raise ValueError("volatility must be positive")
    if params.notional <= 0.0:
        raise ValueError("notional must be positive")


def price_and_greeks(params: EuropeanOption) -> OptionMetrics:
    """
    Compute Black-Scholes price and greeks for a European call/put.

    Returns values per `params.notional`. Vega/theta are annualized (theta < 0 for decay).
    """
    _validate_params(params)

    s = params.spot
    k = params.strike
    t = params.maturity
    r = params.rate
    sigma = params.volatility
    q = params.dividend_yield
    n = params.notional

    sqrt_t = math.sqrt(t)
    d1 = (math.log(s / k) + (r - q + 0.5 * sigma * sigma) * t) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t

    nd1 = _normal_cdf(d1)
    nd2 = _normal_cdf(d2)
    pdf_d1 = _normal_pdf(d1)

    discounted_spot = s * math.exp(-q * t)
    discounted_strike = k * math.exp(-r * t)

    if params.option_type == "call":
        price = discounted_spot * nd1 - discounted_strike * nd2
        delta = discounted_spot / s * nd1
        theta = (
            -(discounted_spot * pdf_d1 * sigma) / (2.0 * sqrt_t)
            - r * discounted_strike * nd2
            + q * discounted_spot * nd1
        )
        rho = k * t * math.exp(-r * t) * nd2
    else:  # put
        price = discounted_strike * _normal_cdf(-d2) - discounted_spot * _normal_cdf(
            -d1
        )
        delta = discounted_spot / s * (nd1 - 1.0)
        theta = (
            -(discounted_spot * pdf_d1 * sigma) / (2.0 * sqrt_t)
            + r * discounted_strike * _normal_cdf(-d2)
            - q * discounted_spot * _normal_cdf(-d1)
        )
        rho = -k * t * math.exp(-r * t) * _normal_cdf(-d2)

    gamma = math.exp(-q * t) * pdf_d1 / (s * sigma * sqrt_t)
    vega = discounted_spot * pdf_d1 * sqrt_t

    return OptionMetrics(
        price=price * n,
        delta=delta * n,
        gamma=gamma * n,
        vega=vega * n,
        theta=theta * n,
        rho=rho * n,
    )


__all__ = [
    "EuropeanOption",
    "OptionMetrics",
    "price_and_greeks",
]
