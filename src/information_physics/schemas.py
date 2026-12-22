"""Public schema registry for the 10 curated Information Physics MCP tools."""

from __future__ import annotations

from typing import Any, Dict, List

from ._schemas_outputs import OUTPUT_SCHEMAS
from ._schemas_primitives import (
    ACTION_SCHEMA,
    CASE_SCHEMA,
    CHANNEL_SCHEMA,
    CONTINUOUS_PRIOR_SCHEMA,
    FIDELITY_SCHEMA,
    LIMIT_STATUS_SCHEMA,
    QUANTITY_SCHEMA,
    VALUE_VECTOR_SCHEMA,
    WORLD_SCHEMA,
)
from ._schemas_tools import TOOL_SCHEMAS
from ._templates import TEMPLATES
from .passport import seal_passport

__all__ = [
    "ACTION_SCHEMA",
    "CASE_SCHEMA",
    "CHANNEL_SCHEMA",
    "CONTINUOUS_PRIOR_SCHEMA",
    "FIDELITY_SCHEMA",
    "LIMIT_STATUS_SCHEMA",
    "OUTPUT_SCHEMAS",
    "QUANTITY_SCHEMA",
    "TEMPLATES",
    "TOOL_SCHEMAS",
    "VALUE_VECTOR_SCHEMA",
    "WORLD_SCHEMA",
    "get_schema",
    "list_schemas",
]

# A verify template needs a matching digest, so seal the starter input instead of hard-coding one.
TEMPLATES["verify_passport"] = {"passport": seal_passport(TEMPLATES["seal_passport"])}
TEMPLATES["render_decision_brief"] = {
    "payload": TEMPLATES["verify_passport"]["passport"],
    "format": "markdown",
}


def list_schemas() -> List[str]:
    """Return sorted tool schema names."""
    return sorted(TOOL_SCHEMAS)


def get_schema(name: str) -> Dict[str, Any]:
    """Return inputSchema, outputSchema, and starter template for one v1.1 tool."""
    if name not in TOOL_SCHEMAS:
        raise KeyError(f"unknown schema {name!r}; expected one of {list_schemas()}")
    return {
        "name": name,
        "inputSchema": TOOL_SCHEMAS[name],
        "outputSchema": OUTPUT_SCHEMAS[name],
        "template": TEMPLATES[name],
    }
