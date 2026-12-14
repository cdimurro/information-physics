"""Illustrative physical-asset and commodity pricing worked cases.

These are clearly labelled teaching cases with round, invented numbers. They
demonstrate asset underwriting and physical-commodity pricing under partial
observation, not empirical market quotes or investment advice.
"""

from __future__ import annotations

from typing import Any, Dict

from ._case_builder import build_case, channel, perfect
from .accounts import build_real_value_account
from .identification import WorldState


def facility_acquisition_diligence_case() -> Dict[str, Any]:
    """Price an industrial facility acquisition with a lender DSCR guardrail."""
    worlds = [
        WorldState(
            "roof_sound_base_ins",
            "roof has 15+ yr life, standard insurance: DSCR 1.41x, +$2.4M net equity",
            2_400_000.0,
            0.35,
            True,
        ),
        WorldState(
            "roof_sound_flood_ins",
            "roof sound, revised flood premium: DSCR 1.31x, +$1.6M net equity",
            1_600_000.0,
            0.25,
            True,
        ),
        WorldState(
            "roof_failed_base_ins",
            "hidden roof failure ($1.9M capex): DSCR 1.14x (covenant breach)",
            -900_000.0,
            0.25,
            False,
        ),
        WorldState(
            "roof_failed_flood_ins",
            "hidden roof failure + flood surcharge: DSCR 1.06x (covenant breach)",
            -1_500_000.0,
            0.15,
            False,
        ),
    ]
    channels = [
        channel(
            "seller_pro_forma",
            0.0,
            "seller rent roll and summary memo only (no physical inspection)",
            {w.id: {"pro_forma_1_41x": 1.0} for w in worlds},
        ),
        channel(
            "binding_insurance_quote",
            0.0,
            "free flood insurance re-quote (resolves insurance, blind to roof)",
            {
                "roof_sound_base_ins": {"base_premium": 1.0},
                "roof_sound_flood_ins": {"flood_premium": 1.0},
                "roof_failed_base_ins": {"base_premium": 1.0},
                "roof_failed_flood_ins": {"flood_premium": 1.0},
            },
        ),
        channel(
            "roof_core_survey",
            8_500.0,
            "$8,500 engineering roof core survey (identifies covenant-decisive state)",
            {
                "roof_sound_base_ins": {"roof_sound": 1.0},
                "roof_sound_flood_ins": {"roof_sound": 1.0},
                "roof_failed_base_ins": {"roof_failed": 1.0},
                "roof_failed_flood_ins": {"roof_failed": 1.0},
            },
        ),
        perfect([w.id for w in worlds], 65_000.0),
    ]
    accounts = [
        build_real_value_account(
            id="facility:buyer_equity",
            label="Acquirer equity case (post roof survey)",
            account_type="asset_state",
            affected_party="equity_investor",
            unit="USD",
            currency="USD",
            fidelity_tier="F2",
            dimensions={"financial_cash_flow": 2_066_667.0, "resilience_optionality": 40.0},
            protected_threshold_met=True,
            notes=("conditional on roof_sound signal; lender DSCR >= 1.25x verified",),
        ),
        build_real_value_account(
            id="facility:lender_covenant",
            label="Senior lender covenant exposure (uninspected closing)",
            account_type="asset_state",
            affected_party="senior_lender",
            unit="USD",
            currency="USD",
            fidelity_tier="F0",
            dimensions={"financial_cash_flow": -900_000.0},
            protected_threshold_met=False,
            notes=("uninspected roof leaves DSCR covenant breach possible",),
        ),
    ]
    return build_case(
        "facility_acquisition_diligence",
        "Industrial facility acquisition: pricing a roof survey before closing",
        (
            "The free insurance quote cannot settle the lender DSCR covenant; "
            "the $8,500 roof core survey resolves the decisive physical state and "
            "delivers the highest net Value of Information."
        ),
        worlds,
        channels,
        "seller_pro_forma",
        "acquisition clears positive net equity value under the 1.25x DSCR covenant",
        0.0,
        accounts,
    )


def commodity_grade_pricing_case() -> Dict[str, Any]:
    """Price a physical commodity feedstock lot before committing to an offtake."""
    worlds = [
        WorldState(
            "high_grade_concentrate",
            "2.8% contained metal, low moisture: +$420k lot margin",
            420_000.0,
            0.40,
            True,
        ),
        WorldState(
            "standard_grade",
            "1.6% contained metal, on-spec: +$110k lot margin",
            110_000.0,
            0.35,
            True,
        ),
        WorldState(
            "off_spec_penalty",
            "0.7% grade with smelter impurity penalty: -$520k loss, spec breach",
            -520_000.0,
            0.25,
            False,
        ),
    ]
    channels = [
        channel(
            "tonnage_manifest_only",
            0.0,
            "bill of lading tonnage only (F0 physical grade unstated)",
            {w.id: {"manifest_only": 1.0} for w in worlds},
        ),
        channel(
            "inline_xrf_assay",
            4_500.0,
            "$4,500 inline XRF + moisture assay prior to pricing",
            {
                "high_grade_concentrate": {"high": 0.95, "mid": 0.05},
                "standard_grade": {"high": 0.05, "mid": 0.95},
                "off_spec_penalty": {"reject": 1.0},
            },
        ),
        channel(
            "full_fire_assay",
            28_000.0,
            "$28,000 third-party referee lab assay across full lot",
            {w.id: {w.id: 1.0} for w in worlds},
        ),
    ]
    accounts = [
        build_real_value_account(
            id="commodity:buyer_margin",
            label="Offtaker realized lot margin (assayed intake)",
            account_type="intervention_change",
            affected_party="commodity_offtaker",
            unit="USD",
            currency="USD",
            fidelity_tier="F2",
            dimensions={
                "financial_cash_flow": 206_500.0,
                "material_circularity_mwh_ex": 185.0,
            },
            protected_threshold_met=True,
            notes=("off-spec lots rejected before smelter intake",),
        ),
        build_real_value_account(
            id="commodity:smelter_safety",
            label="Unassayed off-spec impurity intake risk",
            account_type="intervention_change",
            affected_party="refinery_operations",
            unit="USD",
            currency="USD",
            fidelity_tier="F0",
            dimensions={"human_health_safety": -10.0, "financial_cash_flow": -520_000.0},
            protected_threshold_met=False,
            notes=("impurity ceiling breached without pre-shipment assay",),
        ),
    ]
    return build_case(
        "commodity_grade_pricing",
        "Physical commodity pricing: assaying feedstock grade before offtake",
        (
            "Pricing on aggregate tonnage pools profitable lots with off-spec penalty "
            "material. A $4,500 inline XRF assay screens out off-spec lots and captures "
            "almost all available Value of Information at a fraction of referee-lab cost."
        ),
        worlds,
        channels,
        "tonnage_manifest_only",
        "feedstock lot meets smelter grade spec with positive margin",
        0.0,
        accounts,
        projection_pair=(
            {"high_grade_concentrate": 0.40, "standard_grade": 0.35, "off_spec_penalty": 0.25},
            {"high_grade_concentrate": 0.0, "standard_grade": 0.1, "off_spec_penalty": 0.9},
        ),
    )
