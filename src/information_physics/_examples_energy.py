"""Flagship measurement-economics worked case: data-center cooling telemetry."""

from __future__ import annotations

from typing import Any, Dict

from ._case_builder import build_case, channel
from .accounts import build_real_value_account
from .identification import WorldState
from .measurement import price_measurement, sensor_channel


def data_center_cooling_telemetry_case() -> Dict[str, Any]:
    """Price cooling-loop telemetry to unlock waste-heat recovery without thermal risk."""
    worlds = [
        WorldState(
            "warm_return_52C",
            "52 C direct liquid return: heat reuse saves 480 MWh_ex/yr (+$45,600/yr)",
            45_600.0,
            0.45,
            True,
            exergy_destroyed_mwh=480.0,
        ),
        WorldState(
            "moderate_return_38C",
            "38 C mixed return: heat pump boost saves 210 MWh_ex/yr (+$19,950/yr)",
            19_950.0,
            0.35,
            True,
            exergy_destroyed_mwh=210.0,
        ),
        WorldState(
            "hotspot_throttling",
            "localized rack hotspot breaches ASHRAE thermal limit (-$65,000/yr SLA risk)",
            -65_000.0,
            0.20,
            False,
            exergy_destroyed_mwh=620.0,
        ),
    ]
    blind = channel(
        "chiller_utility_bill",
        0.0,
        "facility kWh bill only (F0 return temperature unstated)",
        {w.id: {"total_kwh_only": 1.0} for w in worlds},
    )
    return_sensors = sensor_channel(
        "return_header_rtd_array",
        worlds,
        accuracy=1.0,
        cost=6_500.0,
        description="$6,500 calibrated RTD + flow sensor array on rack return headers",
    )
    cfd_study = sensor_channel(
        "full_cfd_audit",
        worlds,
        accuracy=1.0,
        cost=48_000.0,
        description="$48,000 third-party thermal CFD modeling study",
    )
    econ = price_measurement(
        case_id="data_center_cooling_telemetry",
        title="Data-center cooling loop telemetry & waste-heat recovery",
        worlds=worlds,
        current_channel=blind,
        candidate_measurements=[return_sensors, cfd_study],
        exergy_price_per_mwh_ex=95.0,
        currency="USD",
        sink_c=20.0,
        affected_party="data_center_operator",
        guardrails={"ashrae_rack_thermal_limit": True},
    )
    accounts = [
        econ.status_quo_account,
        *([econ.recommended_account] if econ.recommended_account is not None else []),
        build_real_value_account(
            id="dc:district_heat_partner",
            label="District heating partner (recovered low-grade heat)",
            account_type="service_flow",
            affected_party="district_heat_network",
            unit="MWh_ex",
            fidelity_tier="F2",
            dimensions={"exergy_capacity_mwh_ex": 240.0},
            guardrails={"minimum_delivery_temp_45C": True},
        ),
    ]
    case = build_case(
        "data_center_cooling_telemetry",
        "Data-center cooling telemetry: pricing F0 return-temperature blindness",
        (
            "Utility bills hide return-water temperature and rack hotspots. A $6,500 "
            "calibrated return-header RTD array isolates thermal-limit breaches, avoids "
            "hundreds of MWh_ex/yr in cooling waste, and beats a $48,000 CFD study on net VoI."
        ),
        worlds,
        [blind, return_sensors, cfd_study],
        "chiller_utility_bill",
        "cooling retrofit clears positive annual net value within ASHRAE thermal limits",
        0.0,
        accounts,
    )
    case["measurement_economics"] = econ.to_dict()
    return case
