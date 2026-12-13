"""Illustrative worked cases for materials circularity and open science."""

from __future__ import annotations

from typing import Any, Dict

from ._case_builder import build_case, channel, perfect
from .accounts import build_real_value_account
from .exergy_voi import value_of_exergy_information
from .identification import WorldState


def copper_circularity_case() -> Dict[str, Any]:
    """Secondary copper recovery from e-waste and tailings versus virgin mining."""
    worlds = [
        WorldState(
            "ewaste_high_grade",
            "e-waste concentrate, high grade: 220 MWh_ex",
            220.0,
            0.5,
            exergy_destroyed_mwh=18.0,
        ),
        WorldState(
            "ewaste_mixed", "mixed e-waste: 90 MWh_ex", 90.0, 0.3, exergy_destroyed_mwh=45.0
        ),
        WorldState(
            "dilute_tailings",
            "dilute tailings: recovery uneconomic",
            -40.0,
            0.2,
            exergy_destroyed_mwh=90.0,
        ),
    ]
    channels = [
        channel(
            "visual_sort",
            0.0,
            "visual sorting of feedstock",
            {
                "ewaste_high_grade": {"rich": 0.7, "lean": 0.3},
                "ewaste_mixed": {"rich": 0.35, "lean": 0.65},
                "dilute_tailings": {"rich": 0.1, "lean": 0.9},
            },
        ),
        channel(
            "assay_telemetry",
            3.0,
            "inline assay telemetry on copper content",
            {
                "ewaste_high_grade": {"high": 0.95, "mid": 0.05},
                "ewaste_mixed": {"mid": 0.9, "low": 0.1},
                "dilute_tailings": {"low": 1.0},
            },
        ),
        perfect([w.id for w in worlds], 30.0),
    ]
    voi = value_of_exergy_information(worlds, channels[0], channels[1:], sink_c=20.0)
    accounts = [
        build_real_value_account(
            id="copper:secondary",
            label="Recover copper from e-waste and tailings",
            account_type="mechanism_impact",
            affected_party="biosphere_and_society",
            unit="MWh_ex",
            fidelity_tier="F2",
            dimensions={
                "material_circularity_mwh_ex": 220.0,
                "exergy_destruction_avoided_mwh_ex": 140.0,
                "entropy_avoided_mj_per_k": 140.0 * 3600.0 / 293.15,
            },
            protected_threshold_met=True,
        ),
        build_real_value_account(
            id="copper:virgin",
            label="Refine virgin copper ore",
            account_type="mechanism_impact",
            affected_party="biosphere_and_society",
            unit="MWh_ex",
            fidelity_tier="F2",
            dimensions={
                "material_circularity_mwh_ex": 0.0,
                "exergy_destruction_avoided_mwh_ex": 0.0,
            },
            protected_threshold_met=True,
        ),
    ]
    return build_case(
        "copper_circularity",
        "Copper circularity: secondary recovery versus virgin ore",
        "Assay telemetry decides whether secondary feedstock is worth recovering.",
        worlds,
        channels,
        "visual_sort",
        "feedstock grade supports secondary recovery",
        100.0,
        accounts,
        exergy_voi=voi.to_dict(),
    )


def open_science_option_case() -> Dict[str, Any]:
    """Open research where financial capture is small but feasible-state option is large."""
    worlds = [
        WorldState("reproducible_insight", "reproducible result others can build on", 60.0, 0.4),
        WorldState("negative_result", "well-documented negative result", 25.0, 0.35),
        WorldState(
            "unreproducible", "claim does not reproduce; building on it costs", -200.0, 0.25
        ),
    ]
    channels = [
        channel(
            "single_paper",
            0.0,
            "read one paper and its abstract",
            {
                "reproducible_insight": {"promising": 0.7, "flat": 0.3},
                "negative_result": {"promising": 0.2, "flat": 0.8},
                "unreproducible": {"promising": 0.55, "flat": 0.45},
            },
        ),
        channel(
            "replication_study",
            6.0,
            "independent replication with shared artifacts",
            {
                "reproducible_insight": {"replicated": 0.95, "ambiguous": 0.05},
                "negative_result": {"refuted": 0.9, "ambiguous": 0.1},
                "unreproducible": {"refuted": 0.85, "ambiguous": 0.15},
            },
        ),
        perfect([w.id for w in worlds], 15.0),
    ]
    accounts = [
        build_real_value_account(
            id="science:consortium",
            label="Research consortium",
            account_type="service_flow",
            affected_party="research_consortium",
            unit="annual",
            fidelity_tier="F2",
            dimensions={"financial_cash_flow": 12.0, "resilience_optionality": 30.0},
            protected_threshold_met=True,
        ),
        build_real_value_account(
            id="science:society",
            label="Society at large",
            account_type="service_flow",
            affected_party="society",
            unit="annual",
            fidelity_tier="F2",
            dimensions={"resilience_optionality": 180.0, "human_health_safety": 40.0},
            protected_threshold_met=True,
        ),
    ]
    return build_case(
        "open_science_option",
        "Open science: small financial capture, large feasible-state option value",
        "Financial capture is one dimension; resilience optionality belongs to another party.",
        worlds,
        channels,
        "single_paper",
        "the published claim is worth building on",
        20.0,
        accounts,
    )
