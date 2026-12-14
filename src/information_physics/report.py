"""Zero-dependency executive report renderer (Markdown and self-contained HTML).

Turns a Value Case passport or worked-example output into an investment-memo
decision record while keeping vector dimensions, guardrails, and explicit
non-claims visible.
"""

from __future__ import annotations

from typing import Any, List, Mapping, Sequence

from ._report_html import _fmt, _nonzero_dims, render_html_report

REPORT_FORMATS = ("markdown", "html")


def _extract_passport(payload: Mapping[str, Any]) -> Mapping[str, Any]:
    if isinstance(payload.get("value_case"), Mapping):
        return payload["value_case"]
    return payload


def _markdown_report(payload: Mapping[str, Any]) -> str:
    passport = _extract_passport(payload)
    title = str(passport.get("title") or payload.get("title") or "Information Physics Value Case")
    case_id = str(passport.get("case_id") or payload.get("id") or "unspecified")
    narrative = payload.get("narrative")
    ident = passport.get("identification") or payload.get("identification")
    voi = passport.get("exergy_value_of_information") or payload.get("exergy_value_of_information")
    meas = payload.get("measurement_economics") or (
        payload if "blindness_cost" in payload else None
    )
    accounts: Sequence[Mapping[str, Any]] = (
        passport.get("accounts") or payload.get("accounts") or ()
    )
    nonclaims: Sequence[str] = passport.get("scope_and_nonclaims") or ()

    lines: List[str] = [f"# {title}", "", f"**Case ID:** `{case_id}`"]
    if passport.get("digest"):
        lines.append(f"**Passport SHA-256:** `{passport['digest']}`")
    if narrative:
        lines.extend(["", f"> {narrative}"])

    if isinstance(ident, Mapping):
        interval = ident.get("identified_value_interval", [])
        ranked = ident.get("ranked_measurements") or []
        top = ranked[0] if ranked else None
        rel = ident.get("relation", "at_least")
        thr = _fmt(ident.get("threshold", 0))
        iv_txt = f"`[{_fmt(interval[0])}, {_fmt(interval[1])}]`" if len(interval) == 2 else "n/a"
        evpi_s = _fmt(ident.get("evpi", 0))
        evsi_s = _fmt(ident.get("evsi", 0))
        lines.extend(
            [
                "",
                "## Identification & Decision Verdict",
                "",
                f"- **Claim:** {ident.get('claim', '')} (`{rel}` {thr})",
                f"- **Current channel:** `{ident.get('channel_id', '')}`",
                f"- **Claim status:** `{ident.get('claim_status', '')}`",
                f"- **Identified value interval:** {iv_txt}",
                f"- **Protected guardrail met:** {_fmt(ident.get('protected_requirement_met'))}",
                f"- **Go permitted:** {_fmt(ident.get('go_permitted'))}",
                f"- **Prior expected value:** {_fmt(ident.get('prior_expected_value', 0))}",
                f"- **EVPI:** {evpi_s} | **Current EVSI:** {evsi_s}",
            ]
        )
        if top:
            lines.append(
                f"- **Recommended next measurement:** `{top['channel_id']}` "
                f"(net VoI = {_fmt(top['net_value_of_information'])}, "
                f"gain over current = +{_fmt(top['net_gain_over_current_channel'])})"
            )
        if ranked:
            lines.extend(
                [
                    "",
                    "### Ranked Candidate Measurements",
                    "",
                    "| Rank | Channel | EVSI | Cost | Net VoI | Gain vs. Current |",
                    "| :---: | :--- | ---: | ---: | ---: | ---: |",
                ]
            )
            for idx, item in enumerate(ranked, start=1):
                lines.append(
                    f"| {idx} | `{item['channel_id']}` | {_fmt(item['evsi'])} | "
                    f"{_fmt(item['cost'])} | {_fmt(item['net_value_of_information'])} | "
                    f"{_fmt(item['net_gain_over_current_channel'])} |"
                )

    if isinstance(voi, Mapping):
        base_x = _fmt(voi.get("expected_exergy_destruction_mwh_ex", 0))
        evpi_x = _fmt(voi.get("evpi_mwh_ex", 0))
        evsi_x = _fmt(voi.get("evsi_mwh_ex", 0))
        ent_x = _fmt(voi.get("evsi_mj_per_k_avoided", 0))
        sink = voi.get("sink_c", 20.0)
        lines.extend(
            [
                "",
                "## Thermodynamic Value of Information",
                "",
                f"- **Baseline exergy destruction:** {base_x} MWh_ex (at T0 = {sink} C)",
                f"- **EVPI:** {evpi_x} MWh_ex | **Current EVSI:** {evsi_x} MWh_ex ({ent_x} MJ/K)",
            ]
        )
        ranked_ch = voi.get("ranked_channels") or []
        if ranked_ch:
            lines.extend(
                [
                    "",
                    "| Rank | Sensor | EVSI (MWh_ex) | Cost | Net VoI | Entropy (MJ/K) |",
                    "| :---: | :--- | ---: | ---: | ---: | ---: |",
                ]
            )
            for idx, item in enumerate(ranked_ch, start=1):
                evsi_c = _fmt(item["evsi_mwh_ex"])
                cost_c = _fmt(item["cost_mwh_ex"])
                net_c = _fmt(item["net_value_of_information_mwh_ex"])
                ent_c = _fmt(item["evsi_mj_per_k_avoided"])
                lines.append(
                    f"| {idx} | `{item['channel_id']}` | {evsi_c} | {cost_c} | {net_c} | {ent_c} |"
                )

    if isinstance(meas, Mapping):
        bc = meas.get("blindness_cost") or {}
        cur = meas.get("currency", "USD")
        lines.extend(
            [
                "",
                "## Measurement Economics (Cost of Blindness & Sensor ROI)",
                "",
                f"- **Blindness cost:** {_fmt(bc.get('mwh_ex', 0))} MWh_ex | "
                f"{_fmt(bc.get('mj_per_k', 0))} MJ/K | "
                f"{float(bc.get('amount', 0.0)):,.2f} {cur} "
                f"(hidden info = {_fmt(bc.get('hidden_information_bits', 0))} bits)",
                "",
                (
                    f"| Rank | Measurement | Action | Cost ({cur}) | Net VoI ({cur}) "
                    "| Avoided MWh_ex | ROI | Payback |"
                ),
                "| :---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for idx, item in enumerate(meas.get("ranked_measurements") or (), start=1):
            roi_s = (
                f"{item['roi_multiple']:.2f}x" if item.get("roi_multiple") is not None else "n/a"
            )
            pay_s = (
                f"{item['payback_periods']:.2f}"
                if item.get("payback_periods") is not None
                else "n/a"
            )
            lines.append(
                f"| {idx} | `{item['channel_id']}` | `{item['recommended_action']}` | "
                f"{float(item['measurement_cost_currency']):,.2f} | "
                f"{float(item['net_voi_currency']):+,.2f} | "
                f"{_fmt(item['incremental_evsi_mwh_ex'])} | {roi_s} | {pay_s} |"
            )

    if accounts:
        lines.extend(
            [
                "",
                "## Vector Real-Value Accounts",
                "",
                "| Account | Party | Tier | Admissible | Non-Zero Dimensions | Notes / Blocks |",
                "| :--- | :--- | :---: | :---: | :--- | :--- |",
            ]
        )
        for acc in accounts:
            reasons = list(acc.get("inadmissibility_reasons") or []) + list(acc.get("notes") or [])
            lines.append(
                f"| {acc.get('label', acc.get('id', ''))} | `{acc.get('affected_party', '')}` | "
                f"`{acc.get('fidelity_tier', '')}` | {_fmt(acc.get('admissible'))} | "
                f"{_nonzero_dims(acc)} | {'; '.join(reasons) if reasons else '-'} |"
            )

    if nonclaims:
        lines.extend(["", "## Scope and Non-Claims", ""])
        for item in nonclaims:
            lines.append(f"- {item}")

    return "\n".join(lines) + "\n"


def render_value_case_report(payload: Mapping[str, Any], fmt: str = "markdown") -> str:
    """Render a Value Case passport or worked-example dict to Markdown or HTML."""
    if fmt not in REPORT_FORMATS:
        raise ValueError(f"format must be one of {REPORT_FORMATS}, got {fmt!r}")
    return _markdown_report(payload) if fmt == "markdown" else render_html_report(payload)
