"""JSON Schema fragments for the four v1.1 Information Physics primitives."""

from __future__ import annotations

from typing import Any, Dict

LIMIT_STATUS_SCHEMA: Dict[str, Any] = {
    "oneOf": [
        {"type": "string", "enum": ["pass", "breach", "unverified"]},
        {"type": "boolean"},
        {"type": "null"},
    ]
}

FIDELITY_SCHEMA: Dict[str, Any] = {
    "type": "string",
    "enum": ["F0", "F1", "F2", "F3"],
}

DIRECTION_SCHEMA: Dict[str, Any] = {
    "type": "string",
    "enum": ["higher_is_better", "lower_is_better", "neutral"],
}

QUANTITY_SCHEMA: Dict[str, Any] = {
    "oneOf": [
        {"type": "number"},
        {
            "type": "object",
            "required": ["low", "high"],
            "properties": {"low": {"type": "number"}, "high": {"type": "number"}},
            "additionalProperties": False,
        },
    ]
}

WORLD_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id"],
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "label": {"type": "string"},
        "probability": {"type": "number", "minimum": 0},
        "fidelity": FIDELITY_SCHEMA,
        "facts": {"type": "object"},
    },
    "additionalProperties": False,
}

CONTINUOUS_PRIOR_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["distribution"],
    "properties": {
        "distribution": {
            "type": "string",
            "enum": ["normal", "lognormal", "triangular", "uniform"],
        },
        "n_quantiles": {"type": "integer", "minimum": 2, "maximum": 100},
        "mean": {"type": "number"},
        "std": {"type": "number", "exclusiveMinimum": 0},
        "mu": {"type": "number"},
        "sigma": {"type": "number", "exclusiveMinimum": 0},
        "low": {"type": "number"},
        "mode": {"type": "number"},
        "high": {"type": "number"},
        "fidelity": FIDELITY_SCHEMA,
        "id_prefix": {"type": "string"},
        "unit_label": {"type": "string"},
    },
    "additionalProperties": False,
}

CHANNEL_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "observes"],
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "label": {"type": "string"},
        "kind": {"type": "string", "enum": ["current", "candidate", "compute_rung"]},
        "cost": {
            "type": "object",
            "properties": {
                "amount": {"type": "number", "minimum": 0},
                "currency": {"type": "string"},
                "resources": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["metric", "amount", "unit"],
                        "properties": {
                            "metric": {"type": "string"},
                            "amount": {"type": "number", "minimum": 0},
                            "unit": {"type": "string"},
                        },
                        "additionalProperties": False,
                    },
                },
            },
            "additionalProperties": False,
        },
        "budget_units": {"type": "integer", "minimum": 0},
        "resolves_case_limits": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "required": ["pass_probability"],
                "properties": {
                    "pass_probability": {"type": "number", "minimum": 0, "maximum": 1},
                    "pass_signal": {"type": "string"},
                    "breach_signal": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        "observes": {
            "type": "object",
            "required": ["mode"],
            "properties": {
                "mode": {"type": "string", "enum": ["blind", "partition", "accuracy", "matrix"]},
                "groups": {"type": "object"},
                "value": {"type": "number", "minimum": 0, "maximum": 1},
                "matrix": {"type": "object"},
                "signal": {"type": "string"},
            },
            "additionalProperties": False,
        },
    },
    "additionalProperties": False,
}

VALUE_VECTOR_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["party"],
    "properties": {
        "party": {"type": "string", "minLength": 1},
        "kind": {"type": "string", "enum": ["stock", "flow", "change"]},
        "baseline": {"type": ["string", "null"]},
        "period": {"type": ["string", "null"]},
        "capture": {
            "type": ["object", "null"],
            "required": ["amount"],
            "properties": {
                "amount": QUANTITY_SCHEMA,
                "currency": {"type": "string"},
                "mechanism": {"type": "string"},
                "basis": {"type": ["string", "null"]},
            },
            "additionalProperties": False,
        },
        "real": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["metric", "amount", "unit"],
                "properties": {
                    "metric": {"type": "string"},
                    "amount": QUANTITY_SCHEMA,
                    "unit": {"type": "string"},
                    "fidelity": FIDELITY_SCHEMA,
                    "direction": DIRECTION_SCHEMA,
                },
                "additionalProperties": False,
            },
        },
        "limits": {"type": "object", "additionalProperties": LIMIT_STATUS_SCHEMA},
        "notes": {"type": "array", "items": {"type": "string"}},
    },
    "additionalProperties": False,
}

PARAMETRIC_OUTCOMES_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "party": {"type": "string"},
        "mechanism": {"type": "string"},
        "capture_intercept": {"type": "number"},
        "capture_slope": {"type": "number"},
        "real": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["metric", "unit"],
                "properties": {
                    "metric": {"type": "string"},
                    "unit": {"type": "string"},
                    "intercept": {"type": "number"},
                    "slope": {"type": "number"},
                    "fidelity": FIDELITY_SCHEMA,
                    "direction": DIRECTION_SCHEMA,
                },
                "additionalProperties": False,
            },
        },
        "limit_rules": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["name"],
                "properties": {
                    "name": {"type": "string"},
                    "min_x": {"type": ["number", "null"]},
                    "max_x": {"type": ["number", "null"]},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}

ACTION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id"],
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "label": {"type": "string"},
        "is_baseline": {"type": "boolean"},
        "capital": {"type": "number", "minimum": 0},
        "limits": {"type": "object", "additionalProperties": LIMIT_STATUS_SCHEMA},
        "limits_by_world": {
            "type": "object",
            "additionalProperties": {"type": "object", "additionalProperties": LIMIT_STATUS_SCHEMA},
        },
        "outcomes_by_world": {
            "type": "object",
            "additionalProperties": {"type": "array", "items": VALUE_VECTOR_SCHEMA},
        },
        "parametric_outcomes": PARAMETRIC_OUTCOMES_SCHEMA,
    },
    "additionalProperties": False,
}

CASE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["id", "actions"],
    "properties": {
        "id": {"type": "string", "minLength": 1},
        "title": {"type": "string"},
        "currency": {"type": "string"},
        "horizon": {"type": "string"},
        "decision_party": {"type": "string"},
        "assumptions": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Values assumed rather than measured; printed in the decision record.",
        },
        "case_limits": {"type": "object", "additionalProperties": LIMIT_STATUS_SCHEMA},
        "limit_policies": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "required": ["max_breach_probability"],
                "properties": {
                    "max_breach_probability": {
                        "type": "number",
                        "minimum": 0,
                        "exclusiveMaximum": 1,
                    }
                },
                "additionalProperties": False,
            },
        },
        "worlds": {"type": "array", "items": WORLD_SCHEMA, "minItems": 1},
        "continuous_prior": CONTINUOUS_PRIOR_SCHEMA,
        "current_channel": CHANNEL_SCHEMA,
        "candidate_channels": {"type": "array", "items": CHANNEL_SCHEMA},
        "observations": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["channel_id", "signal"],
                "properties": {"channel_id": {"type": "string"}, "signal": {"type": "string"}},
                "additionalProperties": False,
            },
        },
        "limit_verifications": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["limit", "status"],
                "properties": {
                    "limit": {"type": "string"},
                    "status": {"type": "string", "enum": ["pass", "breach"]},
                    "evidence": {"type": "string"},
                },
                "additionalProperties": False,
            },
        },
        "actions": {"type": "array", "items": ACTION_SCHEMA, "minItems": 1},
    },
    "additionalProperties": False,
}
