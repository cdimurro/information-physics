"""Stable fields of successful MCP result objects; extra diagnostic fields are additive."""

from typing import Any, Dict


def _object(properties: Dict[str, Any]) -> Dict[str, Any]:
    return {"type": "object", "required": list(properties), "properties": properties}


_STRING = {"type": "string"}
_NUMBER = {"type": "number"}
_BOOL = {"type": "boolean"}
_RECORD = {"type": "object"}
_RECORDS = {"type": "array", "items": _RECORD}
_NULLABLE_STRING = {"type": ["string", "null"]}
_DECISION_CASE = _object(
    {
        "case_id": _STRING,
        "case_guardrails": {
            "type": "array",
            "items": _object(
                {"name": _STRING, "status": {"enum": ["passed", "breached", "unverified"]}}
            ),
        },
        "excluded_options_now": {
            "type": "array",
            "items": _object(
                {"option_id": _STRING, "reasons": {"type": "array", "items": _STRING}}
            ),
        },
    }
)
_DECISION_RECORD = {
    "authorizes_action": {"const": False},
    "cases": {"type": "array", "items": _DECISION_CASE},
    "display": _STRING,
}
_VERDICT = {"enum": ["act_now", "check_first", "do_not_act", "blocked_by_guardrail"]}

OUTPUT_SCHEMAS = {
    "evaluate_decision_policy": _object(
        {
            "decision_record": _object(
                {
                    **_DECISION_RECORD,
                    "verdict": _VERDICT,
                    "recommended_option_id": _NULLABLE_STRING,
                    "recommended_check_id": _NULLABLE_STRING,
                }
            ),
            "case_id": _STRING,
            "verdict": _VERDICT,
            "recommended_option_id": _NULLABLE_STRING,
            "recommended_check_id": _NULLABLE_STRING,
            "recommended_playbook": _RECORDS,
            "expected_net_currency": _NUMBER,
            "disqualified_options": _RECORDS,
        }
    ),
    "allocate_decision_portfolio": _object(
        {
            "decision_record": _object(
                {
                    **_DECISION_RECORD,
                    "selections": {
                        "type": "array",
                        "items": _object(
                            {
                                "case_id": _STRING,
                                "mode": {"enum": ["act_now", "check_first"]},
                                "option_id": _NULLABLE_STRING,
                                "check_id": _NULLABLE_STRING,
                            }
                        ),
                    },
                }
            ),
            "capital_basis": {"enum": ["expected", "worst_case_peak"]},
            "capital_allocated_currency": _NUMBER,
            "funded_decisions": _RECORDS,
            "quarantined_guardrail_blocked": _RECORDS,
            "portfolio_optimum": _RECORD,
            "totals": _object({"expected_net_currency": _NUMBER}),
        }
    ),
    "price_measurement": _object(
        {"case_id": _STRING, "blindness_cost": _RECORD, "ranked_measurements": _RECORDS}
    ),
    "rank_measurement_portfolio": _object(
        {
            "capital_allocated_currency": _NUMBER,
            "selected_measurements": _RECORDS,
            "portfolio_optimum": _RECORD,
        }
    ),
    "evaluate_resource_bounded_identifiability": _object(
        {"case_id": _STRING, "decision_ready": _BOOL, "unconditional_go_permitted": _BOOL}
    ),
    "evaluate_channel_identification": _object(
        {"claim_status": _STRING, "go_permitted": _BOOL, "signal_identifications": _RECORDS}
    ),
    "compute_channel_projection": _object(
        {"channel_id": _STRING, "visible_kl_nats": _NUMBER, "hidden_residual_nats": _NUMBER}
    ),
    "build_real_value_account": _object(
        {"id": _STRING, "dimensions": _RECORD, "admissible": _BOOL}
    ),
    "export_value_case": _object(
        {"schema": _STRING, "digest": _STRING, "accounts": _RECORDS, "generator_version": _STRING}
    ),
    "verify_value_case": _object(
        {"valid": _BOOL, "recomputed_digest": _STRING, "authorizes_spending": _BOOL}
    ),
}
