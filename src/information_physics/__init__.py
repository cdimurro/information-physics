"""The Physics of Information Capital.

Finite observation channels, identifiability, Value of Information, vector
Real-Value Accounts and an Exergy Lab interop bridge. Every public name here is
pure Python with no third-party runtime dependency.
"""

from __future__ import annotations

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
    channel_projection,
    relative_entropy,
    relative_entropy_bits,
    shannon_entropy,
)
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
    value_of_exergy_information,
)
from .identification import (
    ChannelSpec,
    IdentificationResult,
    SignalLikelihood,
    WorldState,
    evaluate_channel_identification,
)
from .passport import (
    PASSPORT_SCHEMA,
    SCOPE_AND_NONCLAIMS,
    PassportError,
    export_value_case,
    verify_value_case,
)

__all__ = [
    "__version__",
    "ACCOUNT_TYPES",
    "FIDELITY_TIERS",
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
    "channel_projection",
    "relative_entropy",
    "relative_entropy_bits",
    "shannon_entropy",
    "BridgeError",
    "ExergyValueOfInformation",
    "ExergyVoIError",
    "LedgerInterop",
    "entropy_from_exergy",
    "from_exergy_ledger_record",
    "from_exergy_match",
    "value_of_exergy_information",
    "ChannelSpec",
    "IdentificationResult",
    "SignalLikelihood",
    "WorldState",
    "evaluate_channel_identification",
    "PASSPORT_SCHEMA",
    "SCOPE_AND_NONCLAIMS",
    "PassportError",
    "export_value_case",
    "verify_value_case",
]
