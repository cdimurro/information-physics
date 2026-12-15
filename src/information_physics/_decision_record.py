"""Deterministic human and machine views of computed screening outcomes."""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

_BOUNDARY = (
    "Screening only. This result does not grant safety clearance or authorize "
    "spending or execution."
)
_INSPECTION = "Inspection signals do not clear independent requirements."
_HEADINGS = {
    "act_now": "CANDIDATE ACTION UNDER THE SUPPLIED ASSUMPTIONS",
    "check_first": "CHECK FIRST: No action now",
    "do_not_act": "WAIT: No action recommended",
    "blocked_by_guardrail": "BLOCKED: No action recommended",
}


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def _case(
    case_id: str,
    guardrails: Optional[Mapping[str, Optional[bool]]],
    disqualified: Iterable[Mapping[str, Any]],
) -> Dict[str, Any]:
    return {
        "case_id": case_id,
        "case_guardrails": [
            {
                "name": name,
                "status": "passed"
                if value is True
                else "breached"
                if value is False
                else "unverified",
            }
            for name, value in sorted(dict(guardrails or {}).items())
        ],
        "excluded_options_now": [
            {"option_id": option["option_id"], "reasons": list(option["reasons"])}
            for option in disqualified
        ],
    }


def _case_lines(row: Mapping[str, Any]) -> List[str]:
    lines = [f"Case {_quote(row['case_id'])}:"]
    if not row["case_guardrails"]:
        lines.append("  No case requirements were supplied.")
    for item in row["case_guardrails"]:
        status = "passed (supplied)" if item["status"] == "passed" else item["status"]
        lines.append(f"  Requirement {_quote(item['name'])}: {status}")
    for option in row["excluded_options_now"]:
        lines.append(f"  No action recommended for {_quote(option['option_id'])} now:")
        # Reasons are engine-generated strings; escape embedded control characters in the view.
        lines.extend(f"    - {ascii(reason)[1:-1]}" for reason in option["reasons"])
    return lines


def _finish(record: Dict[str, Any], lines: List[str]) -> Dict[str, Any]:
    return {
        **record,
        "authorizes_action": False,
        "display": "\n".join([*lines, _INSPECTION, _BOUNDARY]),
    }


def policy_record(
    result: Mapping[str, Any], guardrails: Optional[Mapping[str, Optional[bool]]]
) -> Dict[str, Any]:
    case = _case(result["case_id"], guardrails, result["disqualified_options"])
    verdict = result["verdict"]
    option_id = result["recommended_option_id"]
    check_id = result["recommended_check_id"]
    lines = [_HEADINGS[verdict]]
    if verdict == "act_now":
        lines.append(f"  Screened option: {_quote(option_id)}")
    elif verdict == "check_first":
        lines.append(f"  Screened check: {_quote(check_id)}")
    else:
        lines.append("No option is cleared by this result.")
    lines.extend(_case_lines(case))
    return _finish(
        {
            "verdict": verdict,
            "recommended_option_id": option_id,
            "recommended_check_id": check_id,
            "cases": [case],
        },
        lines,
    )


def portfolio_record(
    result: Mapping[str, Any],
    cases: Iterable[
        Tuple[str, Optional[Mapping[str, Optional[bool]]], Iterable[Mapping[str, Any]]]
    ],
) -> Dict[str, Any]:
    project_rows = [_case(*item) for item in cases]
    selections = [
        {key: item[key] for key in ("case_id", "mode", "option_id", "check_id")}
        for item in result["funded_decisions"]
    ]
    lines = [
        "PORTFOLIO SCREENING: Candidate selections"
        if selections
        else "WAIT: No funding recommended"
    ]
    if not selections:
        lines.append("No option is cleared by this result.")
    for item in selections:
        project = _quote(item["case_id"])
        if item["mode"] == "act_now":
            lines.append(f"  Case {project}: screened option {_quote(item['option_id'])}")
        else:
            lines.append(f"  Case {project}: check first {_quote(item['check_id'])}; no action now")
    for row in project_rows:
        lines.extend(_case_lines(row))
    return _finish({"selections": selections, "cases": project_rows}, lines)
