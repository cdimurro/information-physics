"""Pure-stdlib thermodynamic helpers exclusively for the Exergy Lab companion bridge.

Core v1.1 primitives remain completely domain-agnostic; all canonical reference
temperature (T0 = 20.0 C), Carnot quality, and Gouy-Stodola entropy conversions
live here and in ``exergy_bridge.py``.
"""

from __future__ import annotations

import math
from typing import Optional

CANONICAL_SINK_C = 20.0
SINK_K_OFFSET = 273.15
MJ_PER_MWH = 3600.0


def _finite(value: float, label: str) -> float:
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"{label} must be finite, got {value!r}")
    return val


def carnot_factor(temperature_c: float, sink_c: float = CANONICAL_SINK_C) -> float:
    """Carnot exergy quality factor f_x = 1 - T0/T (clamped to >= 0 when T <= T0)."""
    t_k = _finite(temperature_c, "temperature_c") + SINK_K_OFFSET
    t0_k = _finite(sink_c, "sink_c") + SINK_K_OFFSET
    if t_k <= 0.0 or t0_k <= 0.0:
        raise ValueError("temperatures must be above absolute zero (-273.15 C)")
    if t_k <= t0_k:
        return 0.0
    return 1.0 - (t0_k / t_k)


def entropy_from_exergy(mwh_ex: float, sink_c: float = CANONICAL_SINK_C) -> float:
    """Convert exergy destruction (MWh_ex) to entropy generated (MJ/K) at T0 = sink_c.

    Gouy-Stodola theorem: Ex_destroyed = T0 * S_gen  =>  S_gen [MJ/K] = (MWh_ex * 3600) / T0 [K].
    """
    ex = _finite(mwh_ex, "mwh_ex")
    t0_k = _finite(sink_c, "sink_c") + SINK_K_OFFSET
    if t0_k <= 0.0:
        raise ValueError(f"sink_c must be > -{SINK_K_OFFSET} C, got {sink_c!r}")
    return (ex * MJ_PER_MWH) / t0_k


def exergy_cost_from_currency(cost_currency: float, exergy_price_per_mwh: float) -> float:
    """Convert currency cost into equivalent MWh_ex at a stated exergy price."""
    cost = _finite(cost_currency, "cost_currency")
    price = _finite(exergy_price_per_mwh, "exergy_price_per_mwh")
    if cost < 0.0:
        raise ValueError("cost_currency must be >= 0")
    if price <= 0.0:
        raise ValueError("exergy_price_per_mwh must be > 0")
    return cost / price


def breakeven_exergy_price(cost_currency: float, avoided_mwh_ex: float) -> Optional[float]:
    """Return break-even currency/MWh_ex where avoided exergy pays for cost_currency."""
    cost = _finite(cost_currency, "cost_currency")
    avoided = _finite(avoided_mwh_ex, "avoided_mwh_ex")
    if cost < 0.0:
        raise ValueError("cost_currency must be >= 0")
    if avoided <= 0.0:
        return None
    return cost / avoided
