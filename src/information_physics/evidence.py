"""Tool 1 (audit_evidence): Channel blindness, DPI bits, claim identification, and RBI."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from ._case_parse import resolve_worlds
from ._evidence_rbi import audit_rbi_ladder, eval_claim_channel
from ._schemas_tools import AUDIT_EVIDENCE_SCHEMA
from ._strict import check_fields
from .channels import CompiledChannel, compile_channel, dpi_projection, total_variation
from .model import ValidationError, World, finite_float
from .model_case import normalize_world_prior, parse_channel

CLAIM_RELATIONS: Tuple[str, ...] = ("at_least", "at_most")
_EPS = 1e-12


def _world_passes_claim(val: float, threshold: float, relation: str) -> bool:
    return (val >= threshold) if relation == "at_least" else (val <= threshold)


def analyze_blind_pairs(
    compiled: CompiledChannel,
    prior: Mapping[str, float],
    *,
    claim_values: Optional[Mapping[str, float]] = None,
    threshold: Optional[float] = None,
    relation: str = "at_least",
    breach_flags: Optional[Mapping[str, bool]] = None,
    max_breach_prob: float = 0.0,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Return (completely_hidden_pairs [TV==0], insufficiently_separated_pairs)."""
    wids = sorted(prior)
    flags = breach_flags or {}
    completely_hidden: List[Dict[str, Any]] = []
    insufficiently_separated: List[Dict[str, Any]] = []
    sig_rows = compiled.signal_law_and_posteriors(prior)

    for i, wa in enumerate(wids):
        for wb in wids[i + 1 :]:
            tv = total_variation(compiled.matrix[wa], compiled.matrix[wb])
            reasons: List[str] = []
            if bool(flags.get(wa, False)) != bool(flags.get(wb, False)):
                reasons.append("differs_on_limit_breach")
            if claim_values is not None and threshold is not None:
                pa = _world_passes_claim(claim_values[wa], threshold, relation)
                pb = _world_passes_claim(claim_values[wb], threshold, relation)
                if pa != pb:
                    reasons.append("differs_on_claim_threshold")
            decision_relevant = bool(reasons)

            if tv <= _EPS:
                completely_hidden.append(
                    {
                        "world_a": wa,
                        "world_b": wb,
                        "total_variation": 0.0,
                        "decision_relevant": decision_relevant,
                        "reasons": reasons,
                    }
                )
            elif decision_relevant:
                # Check if any signal reachable from the safe/passing world still leaves
                # posterior mass on the breaching/failing world above tolerance.
                worst_leak = 0.0
                leaking_sig: Optional[str] = None
                for sig, _p_sig, post in sig_rows:
                    if compiled.matrix[wa].get(sig, 0.0) > _EPS and post.get(wb, 0.0) > _EPS:
                        if flags.get(wb, False) and post[wb] > max_breach_prob + _EPS:
                            if post[wb] > worst_leak:
                                worst_leak, leaking_sig = post[wb], sig
                    if compiled.matrix[wb].get(sig, 0.0) > _EPS and post.get(wa, 0.0) > _EPS:
                        if flags.get(wa, False) and post[wa] > max_breach_prob + _EPS:
                            if post[wa] > worst_leak:
                                worst_leak, leaking_sig = post[wa], sig
                if leaking_sig is not None:
                    insufficiently_separated.append(
                        {
                            "world_a": wa,
                            "world_b": wb,
                            "total_variation": round(tv, 12),
                            "leaking_signal": leaking_sig,
                            "posterior_breach_probability": round(worst_leak, 12),
                            "max_breach_probability": max_breach_prob,
                            "reasons": reasons,
                        }
                    )
    return completely_hidden, insufficiently_separated


def _check_evidence_fields(payload: Mapping[str, Any]) -> None:
    fields = AUDIT_EVIDENCE_SCHEMA["properties"]
    check_fields(payload, fields, "audit_evidence")
    for key in ("claim", "compare_distributions"):
        if payload.get(key) is not None:
            check_fields(payload[key], fields[key]["properties"], key)


def _check_world_keys(raw: Mapping[str, Any], worlds: Tuple[World, ...], where: str) -> None:
    unknown = sorted(str(k) for k in set(raw) - {w.id for w in worlds})
    if unknown:
        raise ValidationError(f"{where} references unknown worlds {unknown}")


def audit_evidence(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Audit what current evidence hides: blind pairs, DPI bits, claim ID, and RBI B*."""
    _check_evidence_fields(payload)
    worlds = resolve_worlds(payload)
    prior = normalize_world_prior(worlds)
    currency = str(payload.get("currency", "USD"))

    cur_raw = payload.get("current_channel")
    if cur_raw is None:
        raise ValidationError("audit_evidence requires 'current_channel'")
    current = compile_channel(parse_channel(cur_raw, currency), worlds)
    candidates = [
        compile_channel(parse_channel(c, currency), worlds)
        for c in (payload.get("candidate_channels") or ())
    ]

    max_bp = finite_float(payload.get("max_breach_probability", 0.0), "max_breach_probability")
    if not (0.0 <= max_bp < 1.0):
        raise ValidationError("max_breach_probability must be in [0.0, 1.0)")

    breach_raw = payload.get("world_breach_flags") or {}
    _check_world_keys(breach_raw, worlds, "world_breach_flags")
    breach_flags = {w.id: bool(breach_raw.get(w.id, False)) for w in worlds}

    claim_raw = payload.get("claim")
    claim_values: Optional[Dict[str, float]] = None
    threshold: Optional[float] = None
    relation = "at_least"
    claim_audit: Optional[Dict[str, Any]] = None

    if claim_raw is not None:
        relation = str(claim_raw.get("relation", "at_least"))
        if relation not in CLAIM_RELATIONS:
            raise ValidationError(f"claim.relation must be one of {CLAIM_RELATIONS}")
        threshold = finite_float(claim_raw["threshold"], "claim.threshold")
        raw_vals = claim_raw.get("value_by_world") or {}
        _check_world_keys(raw_vals, worlds, "claim.value_by_world")
        missing = [w.id for w in worlds if w.id not in raw_vals]
        if missing:
            raise ValidationError(f"claim.value_by_world omits worlds {missing}")
        claim_values = {
            w.id: finite_float(raw_vals[w.id], f"claim.value_by_world[{w.id!r}]") for w in worlds
        }
        claim_audit = eval_claim_channel(
            current, prior, claim_values, threshold, relation, breach_flags, max_bp
        )
        claim_audit["statement"] = str(claim_raw.get("statement", ""))
        claim_audit["threshold"] = threshold
        claim_audit["relation"] = relation

    hidden_pairs, insuff_pairs = analyze_blind_pairs(
        current,
        prior,
        claim_values=claim_values,
        threshold=threshold,
        relation=relation,
        breach_flags=breach_flags,
        max_breach_prob=max_bp,
    )

    cmp_raw = payload.get("compare_distributions")
    if cmp_raw is not None:
        dpi_audit = dpi_projection(cmp_raw["p"], cmp_raw["q"], current)
    else:
        # Default DPI audit: distinguish highest-risk/extreme world against prior.
        focus = next((w.id for w in worlds if breach_flags.get(w.id)), worlds[0].id)
        if claim_values is not None:
            focus = (
                min(claim_values, key=lambda k: claim_values[k])
                if relation == "at_least"
                else max(claim_values, key=lambda k: claim_values[k])
            )
        dpi_audit = dpi_projection({focus: 1.0}, prior, current)

    rbi_audit: Optional[Dict[str, Any]] = None
    budget_rungs = [c for c in candidates if c.channel.budget_units is not None]
    if budget_rungs:
        if claim_values is None or threshold is None:
            raise ValidationError("compute budget ladder requires 'claim'")
        if payload.get("authorized_budget_units") is None:
            raise ValidationError("compute budget ladder requires 'authorized_budget_units'")
        rbi_audit = audit_rbi_ladder(
            budget_rungs,
            prior,
            claim_values,
            threshold,
            relation,
            breach_flags,
            max_bp,
            int(payload["authorized_budget_units"]),
        )

    upgrades: List[Dict[str, Any]] = []
    cur_evsi = claim_audit["evsi"] if claim_audit is not None else 0.0
    for comp in candidates:
        h_c, ins_c = analyze_blind_pairs(
            comp,
            prior,
            claim_values=claim_values,
            threshold=threshold,
            relation=relation,
            breach_flags=breach_flags,
            max_breach_prob=max_bp,
        )
        row: Dict[str, Any] = {
            "channel_id": comp.channel.id,
            "cost_amount": comp.channel.cost.amount,
            "cost_currency": comp.channel.cost.currency,
            "remaining_completely_hidden_pairs": len(h_c),
            "remaining_insufficiently_separated_pairs": len(ins_c),
        }
        if claim_values is not None and threshold is not None:
            c_res = eval_claim_channel(
                comp, prior, claim_values, threshold, relation, breach_flags, max_bp
            )
            row["evsi"] = c_res["evsi"]
            # EVSI is in claim units and cost is in currency, so the two are never netted.
            row["evsi_gain_over_current"] = round(c_res["evsi"] - cur_evsi, 12)
        upgrades.append(row)
    upgrades.sort(
        key=lambda r: (
            r["remaining_completely_hidden_pairs"] + r["remaining_insufficiently_separated_pairs"],
            -float(r.get("evsi_gain_over_current", 0.0)),
            r["cost_amount"],
            r["channel_id"],
        )
    )

    if len(current.signals) == 1 and len(worlds) > 1:
        ident_status = "blind_f0"
    elif rbi_audit is not None and not rbi_audit["admissible_under_budget"]:
        ident_status = "unidentified_under_budget"
    elif any(p["decision_relevant"] for p in hidden_pairs) or insuff_pairs:
        ident_status = "partially_identified"
    elif claim_audit is not None and claim_audit["status"] in ("unidentified", "inconclusive"):
        ident_status = "partially_identified"
    else:
        ident_status = "identified"

    return {
        "identifiability_status": ident_status,
        "current_channel_id": current.channel.id,
        "world_count": len(worlds),
        "prior": {k: round(v, 12) for k, v in sorted(prior.items())},
        "completely_hidden_pairs": hidden_pairs,
        "insufficiently_separated_pairs": insuff_pairs,
        "dpi_audit": dpi_audit,
        "claim_audit": claim_audit,
        "rbi_audit": rbi_audit,
        "ranked_channel_upgrades": upgrades,
    }
