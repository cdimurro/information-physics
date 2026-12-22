"""Zero-dependency continuous-prior discretization and parametric outcome expansion."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Sequence, Tuple

from ._strict import check_continuous_prior, check_parametric_outcomes
from .model import (
    CaptureSpec,
    Quantity,
    RealEntry,
    ValidationError,
    ValueVector,
    World,
    finite_float,
)


def _inv_norm_cdf(p: float) -> float:
    """Acklam rational approximation to standard normal inverse CDF (error < 1.15e-9)."""
    if not (0.0 < p < 1.0):
        raise ValidationError(f"quantile p must be in (0, 1), got {p!r}")
    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )
    p_low = 0.02425
    if p < p_low:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if p <= 1.0 - p_low:
        q = p - 0.5
        r = q * q
        return ((((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q) / (
            ((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0
        )
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
        (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
    )


def _quantile_value(dist: str, params: Mapping[str, Any], p: float) -> float:
    kind = dist.strip().lower()
    if kind == "uniform":
        low = finite_float(params["low"], "uniform.low")
        high = finite_float(params["high"], "uniform.high")
        if high <= low:
            raise ValidationError("uniform prior requires high > low")
        return low + p * (high - low)
    if kind == "triangular":
        low = finite_float(params["low"], "triangular.low")
        mode = finite_float(params["mode"], "triangular.mode")
        high = finite_float(params["high"], "triangular.high")
        if not (low <= mode <= high) or high <= low:
            raise ValidationError("triangular prior requires low <= mode <= high and high > low")
        fc = (mode - low) / (high - low)
        if p < fc:
            return low + math.sqrt(p * (high - low) * (mode - low))
        return high - math.sqrt((1.0 - p) * (high - low) * (high - mode))
    if kind == "normal":
        mean = finite_float(params["mean"], "normal.mean")
        std = finite_float(params["std"], "normal.std")
        if std <= 0.0:
            raise ValidationError("normal prior requires std > 0")
        return mean + std * _inv_norm_cdf(p)
    if kind == "lognormal":
        if "mu" in params and "sigma" in params:
            mu = finite_float(params["mu"], "lognormal.mu")
            sigma = finite_float(params["sigma"], "lognormal.sigma")
        else:
            mean = finite_float(params["mean"], "lognormal.mean")
            std = finite_float(params["std"], "lognormal.std")
            if mean <= 0.0 or std <= 0.0:
                raise ValidationError("lognormal prior requires mean > 0 and std > 0")
            var_ratio = (std / mean) ** 2
            sigma = math.sqrt(math.log(1.0 + var_ratio))
            mu = math.log(mean) - 0.5 * sigma * sigma
        if sigma <= 0.0:
            raise ValidationError("lognormal prior requires sigma > 0")
        return math.exp(mu + sigma * _inv_norm_cdf(p))
    raise ValidationError(
        f"unsupported continuous prior {dist!r}; use normal, lognormal, triangular, or uniform"
    )


def worlds_from_continuous_prior(spec: Mapping[str, Any]) -> Tuple[World, ...]:
    """Discretize a continuous prior spec into equal-probability midpoint quantile worlds."""
    if not isinstance(spec, Mapping) or "distribution" not in spec:
        raise ValidationError("continuous_prior requires 'distribution'")
    check_continuous_prior(spec)
    n = int(spec.get("n_quantiles", 5))
    if n < 2 or n > 50:
        raise ValidationError(f"n_quantiles must be in [2, 50], got {n!r}")
    prefix = str(spec.get("id_prefix", "q"))
    unit_label = str(spec.get("unit_label", "")).strip()
    fidelity = str(spec.get("fidelity", "F0"))
    dist = str(spec["distribution"])
    prob = 1.0 / n
    worlds: List[World] = []
    for idx in range(n):
        q = (idx + 0.5) / n
        x_val = round(_quantile_value(dist, spec, q), 6)
        suffix = f" {unit_label}" if unit_label else ""
        worlds.append(
            World(
                id=f"{prefix}{idx + 1}",
                label=f"{dist} quantile {idx + 1}/{n} (x={x_val:g}{suffix})",
                probability=prob,
                fidelity=fidelity,
                facts={"x": x_val, "quantile": round(q, 6)},
            )
        )
    return tuple(worlds)


def expand_parametric_outcomes(
    spec: Mapping[str, Any],
    worlds: Sequence[World],
    *,
    default_party: str,
    currency: str,
    horizon: str,
) -> Tuple[Dict[str, Tuple[ValueVector, ...]], Dict[str, Dict[str, str]]]:
    """Evaluate parametric action outcomes across quantile worlds carrying facts['x']."""
    check_parametric_outcomes(spec)
    party = str(spec.get("party", default_party))
    mechanism = str(spec.get("mechanism", ""))
    cap_icpt = finite_float(spec.get("capture_intercept", 0.0), "capture_intercept")
    cap_slope = finite_float(spec.get("capture_slope", 0.0), "capture_slope")
    real_specs = list(spec.get("real") or ())
    limit_rules = list(spec.get("limit_rules") or ())

    outcomes: Dict[str, Tuple[ValueVector, ...]] = {}
    limits_by_world: Dict[str, Dict[str, str]] = {}
    for w in worlds:
        if "x" not in w.facts:
            raise ValidationError(
                f"parametric_outcomes requires numeric facts['x'] on world {w.id!r}"
            )
        x = finite_float(w.facts["x"], f"world {w.id!r} facts.x")
        cap_amt = cap_icpt + cap_slope * x
        real_entries = tuple(
            RealEntry(
                metric=str(rs["metric"]),
                amount=Quantity.from_raw(
                    finite_float(rs.get("intercept", 0.0), "real.intercept")
                    + finite_float(rs.get("slope", 0.0), "real.slope") * x,
                    f"real.{rs['metric']}",
                ),
                unit=str(rs["unit"]),
                fidelity=str(rs.get("fidelity", "F1")),
                direction=str(rs.get("direction", "neutral")),
            )
            for rs in real_specs
        )
        w_limits: Dict[str, str] = {}
        for lr in limit_rules:
            lname = str(lr["name"]).strip()
            ok = True
            if lr.get("min_x") is not None and x < finite_float(lr["min_x"], "min_x"):
                ok = False
            if lr.get("max_x") is not None and x > finite_float(lr["max_x"], "max_x"):
                ok = False
            w_limits[lname] = "pass" if ok else "breach"
        limits_by_world[w.id] = w_limits
        outcomes[w.id] = (
            ValueVector(
                party=party,
                kind="change",
                period=horizon,
                capture=CaptureSpec(
                    amount=Quantity.from_raw(cap_amt, "capture.amount"),
                    currency=currency,
                    mechanism=mechanism,
                ),
                real=real_entries,
                limits=w_limits,
            ),
        )
    return outcomes, limits_by_world
