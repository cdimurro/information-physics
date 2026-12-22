"""Interval financial expectation, strict interval dominance, and Two-Ledger aggregation."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .model import Quantity, ValueVector
from .model_case import Action

_EPS = 1e-12


def action_world_decision_capture(action: Action, world_id: str, decision_party: str) -> Quantity:
    """Sum decision_party change capture intervals in one world."""
    lo = 0.0
    hi = 0.0
    is_iv = False
    for vec in action.outcomes_by_world.get(world_id, ()):
        if vec.party == decision_party and vec.kind == "change" and vec.capture is not None:
            lo += vec.capture.amount.low
            hi += vec.capture.amount.high
            if vec.capture.amount.is_interval and vec.capture.amount.low != vec.capture.amount.high:
                is_iv = True
    return Quantity(low=lo, high=hi, is_interval=is_iv)


def expected_action_financials(
    action: Action,
    posterior: Mapping[str, float],
    decision_party: str,
) -> Dict[str, Any]:
    """Compute exact [low, high] expected gross/net capture and downside/upside."""
    g_lo = 0.0
    g_hi = 0.0
    is_iv = False
    world_lows: List[float] = []
    world_highs: List[float] = []
    for wid, prob in posterior.items():
        if prob <= _EPS:
            continue
        q = action_world_decision_capture(action, wid, decision_party)
        g_lo += prob * q.low
        g_hi += prob * q.high
        if q.is_interval:
            is_iv = True
        world_lows.append(q.low - action.capital)
        world_highs.append(q.high - action.capital)
    n_lo = g_lo - action.capital
    n_hi = g_hi - action.capital
    return {
        "gross_low": round(g_lo, 12),
        "gross_high": round(g_hi, 12),
        "net_low": round(n_lo, 12),
        "net_high": round(n_hi, 12),
        "is_interval": is_iv or (abs(n_hi - n_lo) > _EPS),
        "downside_net_low": round(min(world_lows) if world_lows else -action.capital, 12),
        "upside_net_high": round(max(world_highs) if world_highs else -action.capital, 12),
    }


def select_dominant_item(
    items: Sequence[Mapping[str, Any]],
) -> Tuple[Optional[Mapping[str, Any]], str, Dict[str, Any]]:
    """Select strictly dominant item over interval [net_low, net_high].

    Returns (winner_or_none, status ['scalar'|'invariant'|'indeterminate'], detail).
    """
    if not items:
        return None, "empty", {}
    any_interval = any(bool(it.get("is_interval")) for it in items)
    if not any_interval:
        winner = max(
            items,
            key=lambda it: (
                float(it["net_low"]),
                -float(it.get("capital", 0.0)),
                str(it["id"]),
            ),
        )
        return winner, "scalar", {}

    pessimistic = max(
        items, key=lambda it: (float(it["net_low"]), -float(it.get("capital", 0.0)), str(it["id"]))
    )
    optimistic = max(
        items, key=lambda it: (float(it["net_high"]), -float(it.get("capital", 0.0)), str(it["id"]))
    )

    # Strict dominance: one item's net_low >= every other rival's net_high.
    dominant: Optional[Mapping[str, Any]] = None
    for cand in items:
        beats_all = True
        for other in items:
            if other["id"] == cand["id"]:
                continue
            if float(cand["net_low"]) + _EPS < float(other["net_high"]):
                beats_all = False
                break
        if beats_all:
            dominant = cand
            break

    if dominant is not None:
        return (
            dominant,
            "invariant",
            {
                "pessimistic_winner_id": pessimistic["id"],
                "optimistic_winner_id": optimistic["id"],
            },
        )
    return (
        None,
        "indeterminate",
        {
            "pessimistic_winner_id": pessimistic["id"],
            "pessimistic_winner_net_low": pessimistic["net_low"],
            "optimistic_winner_id": optimistic["id"],
            "optimistic_winner_net_high": optimistic["net_high"],
        },
    )


def aggregate_two_ledger(
    weighted_vectors: Sequence[Tuple[float, ValueVector]],
    *,
    case_limits: Mapping[str, str],
    extra_costs: Sequence[Tuple[str, float, str, str]] = (),
) -> Dict[str, Any]:
    """Aggregate Two-Ledger accounts per party without ever blending units or parties."""
    by_party: Dict[str, Dict[str, Any]] = {}

    def _bucket(party: str) -> Dict[str, Any]:
        if party not in by_party:
            by_party[party] = {
                "party": party,
                "financial_capture": {},
                "real_consequences": {},
                "limits": {},
                "kinds_present": set(),
            }
        return by_party[party]

    for weight, vec in weighted_vectors:
        if weight <= _EPS:
            continue
        b = _bucket(vec.party)
        b["kinds_present"].add(vec.kind)
        if vec.capture is not None:
            ckey = (vec.kind, vec.capture.currency, vec.capture.mechanism or "unspecified")
            entry = b["financial_capture"].setdefault(
                ckey,
                {
                    "kind": vec.kind,
                    "currency": vec.capture.currency,
                    "mechanism": vec.capture.mechanism or "unspecified",
                    "low": 0.0,
                    "high": 0.0,
                },
            )
            entry["low"] += weight * vec.capture.amount.low
            entry["high"] += weight * vec.capture.amount.high
        for r in vec.real:
            rkey = (vec.kind, r.metric, r.unit, r.fidelity, r.direction)
            rent = b["real_consequences"].setdefault(
                rkey,
                {
                    "kind": vec.kind,
                    "metric": r.metric,
                    "unit": r.unit,
                    "fidelity": r.fidelity,
                    "direction": r.direction,
                    "low": 0.0,
                    "high": 0.0,
                },
            )
            rent["low"] += weight * r.amount.low
            rent["high"] += weight * r.amount.high
        for lname, st in vec.limits.items():
            prev = b["limits"].get(lname)
            if prev is None or st == "breach" or (st == "unverified" and prev != "breach"):
                b["limits"][lname] = st

    for party, amt, cur, mech in extra_costs:
        if abs(amt) <= _EPS:
            continue
        b = _bucket(party)
        b["kinds_present"].add("change")
        ckey = ("change", cur, mech)
        entry = b["financial_capture"].setdefault(
            ckey, {"kind": "change", "currency": cur, "mechanism": mech, "low": 0.0, "high": 0.0}
        )
        entry["low"] -= amt
        entry["high"] -= amt

    accounts: List[Dict[str, Any]] = []
    for party in sorted(by_party):
        b = by_party[party]
        caps = [
            {
                "kind": e["kind"],
                "currency": e["currency"],
                "mechanism": e["mechanism"],
                "amount": (
                    round(e["low"], 12)
                    if abs(e["high"] - e["low"]) <= _EPS
                    else {"low": round(e["low"], 12), "high": round(e["high"], 12)}
                ),
            }
            for _k, e in sorted(b["financial_capture"].items())
        ]
        reals = [
            {
                "kind": e["kind"],
                "metric": e["metric"],
                "unit": e["unit"],
                "fidelity": e["fidelity"],
                "direction": e["direction"],
                "amount": (
                    round(e["low"], 12)
                    if abs(e["high"] - e["low"]) <= _EPS
                    else {"low": round(e["low"], 12), "high": round(e["high"], 12)}
                ),
            }
            for _k, e in sorted(b["real_consequences"].items())
        ]
        reasons: List[str] = []
        for lname, st in sorted(case_limits.items()):
            if st != "pass":
                reasons.append(f"case limit {lname!r} is {st}")
        for lname, st in sorted(b["limits"].items()):
            if st != "pass":
                reasons.append(f"party limit {lname!r} is {st}")
        if any(r["fidelity"] == "F0" for r in reals):
            reasons.append("contains F0 unmeasured real consequence")
        accounts.append(
            {
                "party": party,
                "kinds": sorted(b["kinds_present"]),
                "financial_capture": caps,
                "real_consequences": reals,
                "limits": dict(sorted(b["limits"].items())),
                "admissible": not reasons,
                "inadmissibility_reasons": reasons,
                "shadow_prices_invented": False,
            }
        )
    return {"by_party": accounts, "shadow_prices_invented": False}


def summarize_two_ledger(
    vectors: Sequence[ValueVector], *, case_limits: Optional[Mapping[str, str]] = None
) -> Dict[str, Any]:
    """Standalone Two-Ledger summary over a list of ValueVectors (weight = 1.0)."""
    return aggregate_two_ledger([(1.0, v) for v in vectors], case_limits=case_limits or {})
