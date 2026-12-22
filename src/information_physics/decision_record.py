"""Deterministic verbatim decision_record.display for single cases and portfolios."""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

_BOUNDARY = (
    "Screening only. This result does not grant safety clearance or authorize "
    "spending or execution."
)
_INSPECTION = "Inspection signals do not clear independent case limits unless explicitly declared."
_HEADINGS = {
    "commit_now": "CANDIDATE COMMITMENT UNDER SUPPLIED ASSUMPTIONS",
    "upgrade_channel": "UPGRADE CHANNEL FIRST: No commitment now",
    "do_not_commit": "WAIT / BASELINE: No paid commitment recommended",
    "blocked_by_limit": "BLOCKED BY LIMIT: No commitment admissible",
    "indeterminate_interval": "INDETERMINATE INTERVAL: Verdict changes across supplied bounds",
}


def _q(val: Any) -> str:
    return json.dumps(str(val), ensure_ascii=True)


def _policy_lines(
    limit_policies: Mapping[str, Mapping[str, float]],
    breach_report: Mapping[str, Mapping[str, float]],
) -> List[str]:
    lines: List[str] = []
    nonzero = {
        k: v["max_breach_probability"]
        for k, v in sorted(limit_policies.items())
        if float(v.get("max_breach_probability", 0.0)) > 0.0
    }
    for lname, tol in nonzero.items():
        actual = breach_report.get(lname, {}).get("posterior_breach_probability")
        if actual is not None:
            lines.append(
                f"  Declared breach tolerance {_q(lname)}: max={tol:.6g}, "
                f"computed posterior_breach_prob={actual:.6g}"
            )
        else:
            lines.append(f"  Declared breach tolerance {_q(lname)}: max={tol:.6g}")
    return lines


def _case_summary(
    case_id: str,
    case_limits: Mapping[str, str],
    disqualified: Iterable[Mapping[str, Any]],
    limit_policies: Mapping[str, Mapping[str, float]],
    breach_report: Mapping[str, Mapping[str, float]],
    assumptions: Sequence[str],
) -> Tuple[Dict[str, Any], List[str]]:
    row: Dict[str, Any] = {
        "case_id": case_id,
        "case_limits": [{"name": k, "status": v} for k, v in sorted(case_limits.items())],
        "nonzero_limit_policies": {
            k: {
                "max_breach_probability": v["max_breach_probability"],
                "posterior_breach_probability": breach_report.get(k, {}).get(
                    "posterior_breach_probability"
                ),
            }
            for k, v in sorted(limit_policies.items())
            if float(v.get("max_breach_probability", 0.0)) > 0.0
        },
        "excluded_actions_now": [
            {"action_id": d["action_id"], "reasons": list(d["reasons"])} for d in disqualified
        ],
    }
    lines = [f"Case {_q(case_id)}:"]
    if not row["case_limits"]:
        lines.append("  No case-level limits were supplied.")
    for item in row["case_limits"]:
        st = "pass (supplied)" if item["status"] == "pass" else item["status"]
        lines.append(f"  Case limit {_q(item['name'])}: {st}")
    lines.extend(_policy_lines(limit_policies, breach_report))
    for ex in row["excluded_actions_now"]:
        lines.append(f"  Excluded action {_q(ex['action_id'])} now:")
        for reason in ex["reasons"]:
            lines.append(f"    - {ascii(reason)[1:-1]}")
    if assumptions:
        row["assumptions"] = list(assumptions)
        lines.append("  Assumed, not measured:")
        lines.extend(f"    - {ascii(str(a))[1:-1]}" for a in assumptions)
    return row, lines


def build_case_decision_record(
    *,
    case_id: str,
    verdict: str,
    recommended_action_id: Optional[str],
    recommended_channel_id: Optional[str],
    case_limits: Mapping[str, str],
    disqualified: Iterable[Mapping[str, Any]],
    limit_policies: Mapping[str, Mapping[str, float]],
    breach_report: Mapping[str, Mapping[str, float]],
    assumptions: Sequence[str] = (),
) -> Dict[str, Any]:
    lines = [_HEADINGS.get(verdict, verdict.upper())]
    if verdict == "commit_now":
        lines.append(f"  Screened action: {_q(recommended_action_id)}")
    elif verdict == "upgrade_channel":
        lines.append(f"  Screened channel upgrade: {_q(recommended_channel_id)}")
    else:
        lines.append("  No paid commitment is cleared by this result.")
    row, c_lines = _case_summary(
        case_id, case_limits, disqualified, limit_policies, breach_report, assumptions
    )
    lines.extend(c_lines)
    lines.extend([_INSPECTION, _BOUNDARY])
    return {
        "verdict": verdict,
        "recommended_action_id": recommended_action_id,
        "recommended_channel_id": recommended_channel_id,
        "cases": [row],
        "authorizes_action": False,
        "display": "\n".join(lines),
    }


def build_portfolio_decision_record(
    *,
    funded: Sequence[Mapping[str, Any]],
    quarantined: Sequence[Mapping[str, Any]],
    case_records: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    lines = ["PORTFOLIO ALLOCATION SCREENING"]
    if not funded:
        lines.append("  No commitments funded under supplied constraints.")
    for item in funded:
        tag = f" [{item['period_id']}]" if item.get("period_id") else ""
        lines.append(
            f"  Funded {_q(item['case_id'])}{tag}: {item['mode']} -> {_q(item['target_id'])}"
        )
    for q in quarantined:
        lines.append(f"  Quarantined (blocked by limit): {_q(q['case_id'])}")
    for rec in case_records:
        for item in rec.get("nonzero_limit_policies", {}).items():
            lname, vals = item
            lines.append(
                f"  Case {_q(rec['case_id'])} breach tolerance {_q(lname)}: "
                f"max={vals['max_breach_probability']:.6g}, "
                f"posterior={vals.get('posterior_breach_probability')}"
            )
        for assumption in rec.get("assumptions", ()):
            lines.append(f"  Case {_q(rec['case_id'])} assumes: {ascii(str(assumption))[1:-1]}")
    lines.extend([_INSPECTION, _BOUNDARY])
    return {
        "funded_count": len(funded),
        "quarantined_count": len(quarantined),
        "cases": list(case_records),
        "authorizes_action": False,
        "display": "\n".join(lines),
    }
