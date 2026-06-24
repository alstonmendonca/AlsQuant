from __future__ import annotations
import math
from dataclasses import dataclass
from scipy.stats import norm


@dataclass
class Greeks:
    delta: float
    gamma: float
    vega: float
    theta: float
    iv: float


def _norm_cdf(x: float) -> float:
    return norm.cdf(x)


def _norm_pdf(x: float) -> float:
    return norm.pdf(x)


def black_scholes(
    spot: float,
    strike: float,
    time_to_expiry: float,
    volatility: float,
    risk_free_rate: float = 0.065,
    option_type: str = "CE",
) -> Greeks:
    if time_to_expiry <= 0 or volatility <= 0 or spot <= 0 or strike <= 0:
        return Greeks(delta=0.0, gamma=0.0, vega=0.0, theta=0.0, iv=volatility)

    sqrt_t = math.sqrt(time_to_expiry)
    d1 = (math.log(spot / strike) + (risk_free_rate + 0.5 * volatility ** 2) * time_to_expiry) / (volatility * sqrt_t)
    d2 = d1 - volatility * sqrt_t

    if option_type == "CE":
        delta = _norm_cdf(d1)
        theta = (-(spot * _norm_pdf(d1) * volatility) / (2 * sqrt_t)
                 - risk_free_rate * strike * math.exp(-risk_free_rate * time_to_expiry) * _norm_cdf(d2)) / 365
    else:
        delta = _norm_cdf(d1) - 1
        theta = (-(spot * _norm_pdf(d1) * volatility) / (2 * sqrt_t)
                 + risk_free_rate * strike * math.exp(-risk_free_rate * time_to_expiry) * _norm_cdf(-d2)) / 365

    gamma = _norm_pdf(d1) / (spot * volatility * sqrt_t)
    vega = spot * _norm_pdf(d1) * sqrt_t / 100

    return Greeks(delta=delta, gamma=gamma, vega=vega, theta=theta, iv=volatility)


def implied_volatility(
    market_price: float,
    spot: float,
    strike: float,
    time_to_expiry: float,
    risk_free_rate: float = 0.065,
    option_type: str = "CE",
    tol: float = 1e-6,
    max_iter: int = 100,
) -> float:
    if market_price <= 0 or time_to_expiry <= 0 or spot <= 0 or strike <= 0:
        return 0.0

    intrinsic = max(spot - strike, 0) if option_type == "CE" else max(strike - spot, 0)
    if market_price <= intrinsic + 0.01:
        return 0.01

    iv = 0.3
    for _ in range(max_iter):
        price = _bs_price(spot, strike, time_to_expiry, iv, risk_free_rate, option_type)
        diff = price - market_price

        sqrt_t = math.sqrt(time_to_expiry)
        d1 = (math.log(spot / strike) + (risk_free_rate + 0.5 * iv ** 2) * time_to_expiry) / (iv * sqrt_t)
        vega = spot * _norm_pdf(d1) * sqrt_t

        if abs(vega) < 1e-12:
            break

        iv -= diff / vega
        iv = max(0.01, min(iv, 5.0))

        if abs(diff) < tol:
            break

    return iv


def _bs_price(
    spot: float,
    strike: float,
    time_to_expiry: float,
    volatility: float,
    risk_free_rate: float,
    option_type: str,
) -> float:
    if time_to_expiry <= 0:
        return max(spot - strike, 0) if option_type == "CE" else max(strike - spot, 0)

    sqrt_t = math.sqrt(time_to_expiry)
    d1 = (math.log(spot / strike) + (risk_free_rate + 0.5 * volatility ** 2) * time_to_expiry) / (volatility * sqrt_t)
    d2 = d1 - volatility * sqrt_t

    if option_type == "CE":
        return spot * _norm_cdf(d1) - strike * math.exp(-risk_free_rate * time_to_expiry) * _norm_cdf(d2)
    else:
        return strike * math.exp(-risk_free_rate * time_to_expiry) * _norm_cdf(-d2) - spot * _norm_cdf(-d1)
