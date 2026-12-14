"""Six open, clearly labelled illustrative worked cases.

These are teaching examples with round, invented numbers. They are not empirical
measurements, live market quotes, or investment advice.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List

from ._case_builder import build_case, channel, perfect
from ._examples_assets import commodity_grade_pricing_case, facility_acquisition_diligence_case
from ._examples_energy import data_center_cooling_telemetry_case
from ._examples_materials import copper_circularity_case, open_science_option_case
from .accounts import build_real_value_account
from .exergy_bridge import from_exergy_ledger_record, from_exergy_match
from .exergy_voi import value_of_exergy_information
from .identification import WorldState


def wetland_preservation_case() -> Dict[str, Any]:
    """Protected-guardrail demonstration: watershed minimum flow vs. development."""
    worlds = [
        WorldState("intact", "hydrology intact", 130.0, 0.55, True),
        WorldState("degraded", "degraded but minimum flow kept", 45.0, 0.30, True),
        WorldState("drained", "drained, minimum flow breached", 8.0, 0.15, False),
    ]
    channels = [
        channel(
            "desk_screen",
            0.0,
            "satellite thumbnail only",
            {
                "intact": {"wet": 0.85, "dry": 0.15},
                "degraded": {"wet": 0.3, "dry": 0.7},
                "drained": {"wet": 0.05, "dry": 0.95},
            },
        ),
        channel(
            "hydrological_survey",
            4.0,
            "field survey of flow and water table",
            {
                "intact": {"wet": 0.97, "mid": 0.03},
                "degraded": {"mid": 0.9, "dry": 0.1},
                "drained": {"dry": 1.0},
            },
        ),
        perfect(["intact", "degraded", "drained"], 20.0),
    ]
    accounts = [
        build_real_value_account(
            id="wetland:preserve",
            label="Preserve the wetland",
            account_type="intervention_change",
            affected_party="downstream_watershed_communities",
            unit="index_points",
            fidelity_tier="F2",
            dimensions={"ecological_integrity": 95.0, "resilience_optionality": 70.0},
            protected_threshold_met=True,
        ),
        build_real_value_account(
            id="wetland:drain",
            label="Drain for development",
            account_type="intervention_change",
            affected_party="downstream_watershed_communities",
            unit="index_points",
            fidelity_tier="F2",
            dimensions={"ecological_integrity": 15.0, "financial_cash_flow": 120.0},
            protected_threshold_met=False,
        ),
    ]
    return build_case(
        "wetland_preservation",
        "Wetland preservation with a protected watershed guardrail",
        "Financial gain from drainage cannot compensate a breached minimum-flow requirement.",
        worlds,
        channels,
        "desk_screen",
        "minimum environmental flow is maintained",
        50.0,
        accounts,
        projection_pair=(
            {"intact": 0.55, "degraded": 0.3, "drained": 0.15},
            {"intact": 0.0, "degraded": 0.1, "drained": 0.9},
        ),
    )


def industrial_heat_pump_matching_case() -> Dict[str, Any]:
    """Resolve an F0 missing temperature to replace a gas boiler with a heat pump."""
    ledger = from_exergy_ledger_record(
        {
            "record_id": "SRC-EXAMPLE-STEAM",
            "temperature_basis": "not_stated",
            "exergy_destroyed_mwh": 120.0,
            "accessible_exergy_mwh": 0.0,
            "unit": "MWh",
        },
        sink_c=20.0,
        demand_fx=0.35,
    )
    match = from_exergy_match(
        {
            "id": "boiler_to_heatpump",
            "label": "Exergy-matched heat pump replacing a gas boiler",
            "exergy_destroyed_before_mwh": 120.0,
            "exergy_destroyed_after_mwh": 40.0,
            "sink_c": 20.0,
            "source_fx": 0.45,
            "demand_fx": 0.35,
            "fidelity_tier": "F2",
        }
    )
    worlds = [
        WorldState(
            "steam_180C",
            "saturated steam near 180 C: heat pump saves 30 MWh_ex",
            30.0,
            1 / 3,
            exergy_destroyed_mwh=120.0,
        ),
        WorldState(
            "steam_260C",
            "superheated steam near 260 C: heat pump saves 60 MWh_ex",
            60.0,
            1 / 3,
            exergy_destroyed_mwh=80.0,
        ),
        WorldState(
            "steam_340C",
            "superheated steam near 340 C: direct use beats a heat pump",
            -30.0,
            1 / 3,
            exergy_destroyed_mwh=55.0,
        ),
    ]
    channels = [
        channel(
            "nameplate_only",
            0.0,
            "nameplate rating, no temperature measurement",
            {w.id: {"unresolved": 1.0} for w in worlds},
        ),
        channel(
            "thermocouple",
            1.0,
            "calibrated thermocouple on the steam header",
            {
                "steam_180C": {"steam_180C": 0.95, "unresolved": 0.05},
                "steam_260C": {"steam_180C": 0.05, "steam_260C": 0.95},
                "steam_340C": {"steam_260C": 0.05, "steam_340C": 0.95},
            },
        ),
        perfect([w.id for w in worlds], 9.0),
    ]
    voi = value_of_exergy_information(worlds, channels[0], channels[1:], sink_c=20.0)
    return build_case(
        "industrial_heat_pump_matching",
        "From an F0 steam record to an exergy-matched heat pump",
        "An unstated temperature is an unidentified channel, not a cold stream.",
        worlds,
        channels,
        "nameplate_only",
        "steam quality is identified well enough for exergy matching",
        40.0,
        [ledger.account, match],
        exergy_voi=voi.to_dict(),
    )


WORKED_EXAMPLES: Dict[str, Callable[[], Dict[str, Any]]] = {
    "industrial_heat_pump_matching": industrial_heat_pump_matching_case,
    "data_center_cooling_telemetry": data_center_cooling_telemetry_case,
    "copper_circularity": copper_circularity_case,
    "commodity_grade_pricing": commodity_grade_pricing_case,
    "facility_acquisition_diligence": facility_acquisition_diligence_case,
    "wetland_preservation": wetland_preservation_case,
    "open_science_option": open_science_option_case,
}

_EXAMPLE_DOMAINS: Dict[str, str] = {
    "industrial_heat_pump_matching": "industrial_energy_telemetry",
    "data_center_cooling_telemetry": "data_center_cooling_telemetry",
    "copper_circularity": "material_feedstock_assay",
    "commodity_grade_pricing": "physical_commodity_assay",
    "facility_acquisition_diligence": "real_asset_diligence",
    "wetland_preservation": "non_compensatory_guardrail",
    "open_science_option": "research_measurement_option",
}


def list_worked_examples() -> List[Dict[str, str]]:
    """Stable catalogue of the worked examples."""
    return [
        {
            "id": key,
            "title": factory()["title"],
            "domain": _EXAMPLE_DOMAINS[key],
        }
        for key, factory in WORKED_EXAMPLES.items()
    ]


def run_worked_example(name: str) -> Dict[str, Any]:
    """Run one worked example by id."""
    if name not in WORKED_EXAMPLES:
        raise KeyError(f"unknown worked example {name!r}; choose from {sorted(WORKED_EXAMPLES)}")
    return WORKED_EXAMPLES[name]()
