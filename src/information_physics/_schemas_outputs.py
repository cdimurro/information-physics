"""JSON Schema output definitions for the 10 curated MCP tools (2025-06-18 / 2025-11-25)."""

from __future__ import annotations

from typing import Any, Dict

OUTPUT_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "audit_evidence": {
        "type": "object",
        "required": [
            "identifiability_status",
            "current_channel_id",
            "world_count",
            "prior",
            "completely_hidden_pairs",
            "insufficiently_separated_pairs",
            "dpi_audit",
        ],
    },
    "evaluate_case": {
        "type": "object",
        "required": [
            "case_id",
            "verdict",
            "interval_status",
            "posterior_worlds",
            "effective_case_limits",
            "blindness_audit",
            "recommendation",
            "two_ledger_accounts",
            "robustness",
            "decision_record",
        ],
    },
    "price_measurement": {
        "type": "object",
        "required": [
            "case_id",
            "channel_id",
            "listed_cost",
            "priceable",
            "max_price_low",
            "max_price_high",
            "worth_listed_cost",
            "verdict",
            "display",
        ],
    },
    "rank_measurements": {
        "type": "object",
        "required": ["case_id", "verdict", "recommended_channel_id", "ranking", "display"],
    },
    "value_exergy_match": {"type": "object", "required": ["kind", "next_step"]},
    "render_decision_brief": {"type": "object", "required": ["format", "content"]},
    "allocate_portfolio": {
        "type": "object",
        "required": [
            "currency",
            "capital_basis",
            "capital_allocated_currency",
            "funded_commitments",
            "quarantined_blocked_by_limit",
            "totals",
            "two_ledger_totals",
            "decision_record",
        ],
    },
    "audit_capture_gap": {
        "type": "object",
        "required": [
            "id",
            "capture_gap",
            "attribution_closure",
            "shadow_prices_invented",
            "certifies_legal_entitlement",
        ],
    },
    "seal_passport": {
        "type": "object",
        "required": [
            "schema",
            "generator",
            "generator_version",
            "kind",
            "input",
            "result",
            "digest",
            "scope_and_nonclaims",
        ],
    },
    "verify_passport": {
        "type": "object",
        "required": [
            "valid",
            "schema",
            "digest_valid",
            "reproduced",
            "parent_chain_valid",
            "claimed_digest",
            "recomputed_digest",
            "certifies_source_truth",
            "authorizes_spending",
            "scope_and_nonclaims",
        ],
    },
}
