"""Information Physics v1.1: Evidence Auditing, Two-Ledger Accounting, Capture Gap & Decisions."""

from __future__ import annotations

from ._decision_intervals import summarize_two_ledger
from ._version import __version__
from .canonical import (
    CanonicalizationError,
    canonical_bytes,
    canonical_json,
    canonical_sha256,
    round_floats,
    sha256_hexdigest,
)
from .capture_gap import audit_capture_gap
from .channels import (
    CompiledChannel,
    apply_observations,
    compile_channel,
    dpi_projection,
    relative_entropy,
    total_variation,
)
from .decision import evaluate_case
from .evidence import audit_evidence
from .examples import EXAMPLES, get_example, list_examples
from .exergy_bridge import (
    CANONICAL_SINK_C,
    BridgeError,
    breakeven_exergy_price,
    carnot_factor,
    entropy_from_exergy,
    exergy_cost_from_currency,
    exergy_measurement_case,
    from_exergy_ledger_record,
    from_exergy_match,
    from_imperative_result,
)
from .handoff import render_decision_brief, value_exergy_match
from .measurement import price_measurement, rank_measurements
from .model import (
    FIDELITY_TIERS,
    LIMIT_STATUSES,
    VECTOR_KINDS,
    CaptureSpec,
    CaseLimitResolution,
    ChannelCost,
    EvidenceContradictionError,
    Quantity,
    RealEntry,
    ResourceCost,
    ValidationError,
    ValueVector,
    World,
)
from .model_case import (
    Action,
    Case,
    Channel,
    LimitPolicy,
    LimitVerification,
    Observation,
    parse_value_vector,
)
from .passport import (
    PASSPORT_SCHEMA_V1,
    PASSPORT_SCHEMA_V2,
    SCOPE_AND_NONCLAIMS,
    SUPPORTED_KINDS,
    PassportError,
    seal_passport,
    verify_passport,
)
from .portfolio import allocate_portfolio
from .report import render_brief, render_html_brief, render_markdown_brief
from .schemas import OUTPUT_SCHEMAS, TEMPLATES, TOOL_SCHEMAS, get_schema, list_schemas

__all__ = [
    "Action",
    "BridgeError",
    "CANONICAL_SINK_C",
    "CanonicalizationError",
    "CaptureSpec",
    "Case",
    "CaseLimitResolution",
    "Channel",
    "ChannelCost",
    "CompiledChannel",
    "EXAMPLES",
    "EvidenceContradictionError",
    "FIDELITY_TIERS",
    "LIMIT_STATUSES",
    "LimitPolicy",
    "LimitVerification",
    "OUTPUT_SCHEMAS",
    "Observation",
    "PASSPORT_SCHEMA_V1",
    "PASSPORT_SCHEMA_V2",
    "PassportError",
    "Quantity",
    "RealEntry",
    "ResourceCost",
    "SCOPE_AND_NONCLAIMS",
    "SUPPORTED_KINDS",
    "TEMPLATES",
    "TOOL_SCHEMAS",
    "VECTOR_KINDS",
    "ValidationError",
    "ValueVector",
    "World",
    "__version__",
    "allocate_portfolio",
    "apply_observations",
    "audit_capture_gap",
    "audit_evidence",
    "breakeven_exergy_price",
    "canonical_bytes",
    "canonical_json",
    "canonical_sha256",
    "carnot_factor",
    "compile_channel",
    "dpi_projection",
    "entropy_from_exergy",
    "evaluate_case",
    "exergy_cost_from_currency",
    "exergy_measurement_case",
    "from_exergy_ledger_record",
    "from_exergy_match",
    "from_imperative_result",
    "get_example",
    "get_schema",
    "list_examples",
    "list_schemas",
    "parse_value_vector",
    "price_measurement",
    "rank_measurements",
    "relative_entropy",
    "render_brief",
    "render_decision_brief",
    "render_html_brief",
    "render_markdown_brief",
    "round_floats",
    "seal_passport",
    "sha256_hexdigest",
    "summarize_two_ledger",
    "total_variation",
    "value_exergy_match",
    "verify_passport",
]
