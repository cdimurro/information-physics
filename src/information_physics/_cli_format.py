"""Human-readable terminal formatters for Information Physics v1.1 CLI commands."""

from __future__ import annotations

import json
from typing import Any, List, Mapping


def format_json(payload: Any) -> str:
    """Deterministic pretty JSON output."""
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)


def format_summary(command: str, payload: Mapping[str, Any]) -> str:
    """Format a concise human-readable summary for CLI commands."""
    if command in ("evaluate", "update"):
        doc = (
            payload.get("result")
            if payload.get("schema") == "information-physics/passport/v2"
            else payload
        )
        if not isinstance(doc, Mapping):
            return format_json(payload)
        lines: List[str] = []
        rec = doc.get("decision_record")
        if isinstance(rec, Mapping) and rec.get("display"):
            lines.append(str(rec["display"]))
            lines.append("")
        r = doc.get("recommendation", {})
        lo, hi = r.get("expected_net_low"), r.get("expected_net_high")
        lines.append(
            f"Verdict: {doc.get('verdict')} ({doc.get('interval_status')}) | "
            f"Expected Net ({doc.get('currency')}): [{lo}, {hi}] | "
            f"Capital (exp/peak): {r.get('expected_capital')} / {r.get('peak_capital')}"
        )
        if "digest" in payload:
            lines.append(f"Chained Passport Digest: {payload['digest']}")
            if payload.get("parent_passport_digest"):
                lines.append(f"Parent Passport Digest:  {payload['parent_passport_digest']}")
        return "\n".join(lines)

    if command == "allocate":
        lines = []
        rec = payload.get("decision_record")
        if isinstance(rec, Mapping) and rec.get("display"):
            lines.append(str(rec["display"]))
            lines.append("")
        opt = payload.get("portfolio_optimum", {})
        lines.append(
            f"Allocated: {payload.get('capital_allocated_currency')} {payload.get('currency')} | "
            f"Funded: {len(payload.get('funded_commitments', ()))} | "
            f"Quarantined: {len(payload.get('quarantined_blocked_by_limit', ()))}"
        )
        if opt:
            cert = opt.get("exact_optimum_certified")
            voc = opt.get("voc_gain_over_greedy_currency")
            lines.append(
                f"Optimizer: {opt.get('optimizer')} (certified={cert}, VoC gain vs greedy={voc})"
            )
        return "\n".join(lines)

    if command == "gap":
        lines = [f"Capture Gap Audit: {payload.get('title')}"]
        cg = payload.get("capture_gap")
        if isinstance(cg, Mapping):
            unit = cg.get("unit") or ""
            lines.append(f"  Capture Gap: {cg.get('status')} | gap={cg.get('gap_interval')} {unit}")
            for b in cg.get("gap_blockers", ()):
                lines.append(f"    blocker: {b}")
        ac = payload.get("attribution_closure")
        if isinstance(ac, Mapping):
            csum = ac.get("claims_sum_interval")
            cons = ac.get("consequence_interval")
            lines.append(
                f"  Attribution Closure: {ac.get('status')} | "
                f"claims={csum} vs consequence={cons} {ac.get('unit') or ''}"
            )
        return "\n".join(lines)

    if command == "verify":
        pc = payload.get("parent_chain_valid")
        return (
            f"Passport valid={payload.get('valid')} | digest_valid={payload.get('digest_valid')} | "
            f"reproduced={payload.get('reproduced')} | parent_chain_valid={pc}\n"
            f"Digest: {payload.get('claimed_digest')}"
        )

    return format_json(payload)
