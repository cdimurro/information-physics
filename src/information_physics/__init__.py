"""Information Physics: The Physics of Measurement Economics & Non-Compensatory Accounting.

Quantifies what data blindness (F0) costs in energy (MWh_ex), entropy (MJ/K),
hidden information (nats/bits), and real money ($), ranks which sensor, meter,
assay, or audit pays for itself first, and records results in non-compensatory
vector accounts with SHA-256 Value Case passports. Pure Python, zero dependencies.
"""

from __future__ import annotations

from ._complexity_io import evaluate_resource_bounded_identifiability_from_dict
from ._decision_io import (
    allocate_decision_portfolio_from_dict,
    evaluate_decision_policy_from_dict,
)
from ._decision_portfolio import allocate_decision_portfolio
from ._phased_portfolio import allocate_phased_decision_portfolio
from ._portfolio import price_measurement_from_dict, rank_measurement_portfolio
from ._priors import discretize_continuous_prior, worlds_from_continuous_prior_spec
from ._sensitivity import compute_decision_break_even, compute_measurement_break_even
from ._version import __version__
from .accounts import (
    ACCOUNT_TYPES,
    FIDELITY_TIERS,
    VALUE_DIMENSIONS,
    AccountError,
    RealValueAccount,
    account_portfolio_summary,
    build_real_value_account,
)
from .canonical import (
    CanonicalizationError,
    canonical_bytes,
    canonical_json,
    canonical_sha256,
    round_floats,
    sha256_hexdigest,
)
from .channels import (
    ChannelError,
    ChannelProjection,
    ObservationChannel,
    binary_sensor_channel,
    blind_channel,
    channel_projection,
    perfect_channel,
    relative_entropy,
    relative_entropy_bits,
    shannon_entropy,
)
from .complexity import (
    ComplexityError,
    ComputeBudgetStep,
    ResourceBoundedIdentifiability,
    evaluate_resource_bounded_identifiability,
)
from .decision_policy import (
    DecisionError,
    DecisionOption,
    DecisionPolicyResult,
    evaluate_decision_policy,
)
from .examples import list_worked_examples, run_worked_example
from .exergy_bridge import (
    BridgeError,
    LedgerInterop,
    from_exergy_ledger_record,
    from_exergy_match,
)
from .exergy_voi import (
    ExergyValueOfInformation,
    ExergyVoIError,
    entropy_from_exergy,
    exergy_cost_from_currency,
    value_of_exergy_information,
)
from .identification import (
    CLAIM_RELATIONS,
    ChannelSpec,
    IdentificationResult,
    SignalLikelihood,
    WorldState,
    evaluate_channel_identification,
)
from .measurement import (
    MeasurementEconomics,
    MeasurementError,
    price_measurement,
    sensor_channel,
)
from .passport import (
    PASSPORT_SCHEMA,
    SCOPE_AND_NONCLAIMS,
    PassportError,
    export_value_case,
    verify_value_case,
)
from .report import REPORT_FORMATS, render_value_case_report
from .schemas import SCHEMA_NAMES, get_schema, starter_template

__all__ = [
    "__version__",
    "ACCOUNT_TYPES",
    "CLAIM_RELATIONS",
    "FIDELITY_TIERS",
    "REPORT_FORMATS",
    "SCHEMA_NAMES",
    "VALUE_DIMENSIONS",
    "AccountError",
    "RealValueAccount",
    "account_portfolio_summary",
    "build_real_value_account",
    "CanonicalizationError",
    "canonical_bytes",
    "canonical_json",
    "canonical_sha256",
    "round_floats",
    "sha256_hexdigest",
    "ChannelError",
    "ChannelProjection",
    "ObservationChannel",
    "binary_sensor_channel",
    "blind_channel",
    "channel_projection",
    "perfect_channel",
    "relative_entropy",
    "relative_entropy_bits",
    "shannon_entropy",
    "DecisionError",
    "DecisionOption",
    "DecisionPolicyResult",
    "allocate_decision_portfolio",
    "allocate_decision_portfolio_from_dict",
    "allocate_phased_decision_portfolio",
    "compute_decision_break_even",
    "compute_measurement_break_even",
    "discretize_continuous_prior",
    "worlds_from_continuous_prior_spec",
    "evaluate_decision_policy",
    "evaluate_decision_policy_from_dict",
    "ComplexityError",
    "ComputeBudgetStep",
    "ResourceBoundedIdentifiability",
    "evaluate_resource_bounded_identifiability",
    "evaluate_resource_bounded_identifiability_from_dict",
    "list_worked_examples",
    "run_worked_example",
    "BridgeError",
    "ExergyValueOfInformation",
    "ExergyVoIError",
    "LedgerInterop",
    "entropy_from_exergy",
    "exergy_cost_from_currency",
    "from_exergy_ledger_record",
    "from_exergy_match",
    "value_of_exergy_information",
    "ChannelSpec",
    "IdentificationResult",
    "SignalLikelihood",
    "WorldState",
    "evaluate_channel_identification",
    "MeasurementEconomics",
    "MeasurementError",
    "price_measurement",
    "price_measurement_from_dict",
    "rank_measurement_portfolio",
    "sensor_channel",
    "PASSPORT_SCHEMA",
    "SCOPE_AND_NONCLAIMS",
    "PassportError",
    "export_value_case",
    "verify_value_case",
    "render_value_case_report",
    "get_schema",
    "starter_template",
]
