"""Self-contained HTML renderer for Value Case decision memos."""

from __future__ import annotations

from typing import Any, List, Mapping, Sequence

_CSS = (
    "body{font-family:system-ui,-apple-system,sans-serif;max-width:920px;margin:2rem auto;"
    "padding:0 1.2rem;color:#111827;line-height:1.5}"
    "h1{margin-bottom:.25rem}h2{margin-top:1.8rem;border-bottom:1px solid #e5e7eb;"
    "padding-bottom:.3rem}"
    ".meta{color:#4b5563;font-size:.9rem}"
    "blockquote{border-left:4px solid #2563eb;margin:1rem 0;padding:.5rem 1rem;background:#f8fafc}"
    ".badge{display:inline-block;padding:.2rem .6rem;border-radius:4px;font-size:.85rem;"
    "font-weight:600;margin-right:.4rem}"
    ".badge.ok{background:#dcfce7;color:#166534}.badge.warn{background:#fef3c7;color:#92400e}"
    "table{width:100%;border-collapse:collapse;margin:.8rem 0;font-size:.92rem}"
    "th,td{border:1px solid #e5e7eb;padding:.45rem .6rem;text-align:left}th{background:#f3f4f6}"
    ".nonclaims{background:#f9fafb;padding:.8rem 1rem;border:1px solid #e5e7eb;border-radius:6px}"
)


def _esc(value: Any) -> str:
    text = str(value)
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def _fmt(value: Any) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        num = float(value)
        return f"{num:,.4g}" if abs(num) < 1000 else f"{num:,.2f}"
    return str(value)


def _nonzero_dims(account: Mapping[str, Any]) -> str:
    dims = account.get("dimensions") or {}
    parts = [f"{k}={_fmt(v)}" for k, v in dims.items() if float(v) != 0.0]
    return ", ".join(parts) if parts else "all zero"


def render_html_report(payload: Mapping[str, Any]) -> str:
    """Render a Value Case passport or worked-example dict to standalone HTML."""
    passport = payload["value_case"] if isinstance(payload.get("value_case"), Mapping) else payload
    title = str(passport.get("title") or payload.get("title") or "Information Physics Value Case")
    case_id = str(passport.get("case_id") or payload.get("id") or "unspecified")
    digest = str(passport.get("digest") or "")
    narrative = payload.get("narrative")
    ident = passport.get("identification") or payload.get("identification")
    voi = passport.get("exergy_value_of_information") or payload.get("exergy_value_of_information")
    accounts: Sequence[Mapping[str, Any]] = (
        passport.get("accounts") or payload.get("accounts") or ()
    )
    nonclaims: Sequence[str] = passport.get("scope_and_nonclaims") or ()

    digest_html = (
        f" &middot; <strong>SHA-256:</strong> <code>{_esc(digest[:16])}...</code>" if digest else ""
    )
    sections: List[str] = [
        f"<h1>{_esc(title)}</h1>",
        f"<p class='meta'><strong>Case ID:</strong> <code>{_esc(case_id)}</code>{digest_html}</p>",
    ]
    if narrative:
        sections.append(f"<blockquote>{_esc(narrative)}</blockquote>")

    if isinstance(ident, Mapping):
        interval = ident.get("identified_value_interval", [])
        ranked = ident.get("ranked_measurements") or []
        top = ranked[0] if ranked else None
        badge = "ok" if ident.get("go_permitted") else "warn"
        rel = ident.get("relation", "at_least")
        thr = _fmt(ident.get("threshold", 0))
        go_txt = _fmt(ident.get("go_permitted"))
        iv_txt = f"[{_fmt(interval[0])}, {_fmt(interval[1])}]" if len(interval) == 2 else "n/a"
        rec_li = ""
        if top:
            nvoi = _esc(_fmt(top["net_value_of_information"]))
            gain = _esc(_fmt(top["net_gain_over_current_channel"]))
            rec_li = (
                f"<li><strong>Recommended next measurement:</strong> "
                f"<code>{_esc(top['channel_id'])}</code> "
                f"(net VoI {nvoi}, gain +{gain})</li>"
            )
        sections.append(
            "<section><h2>Identification &amp; Decision Verdict</h2>"
            f"<p><span class='badge {badge}'>Status: {_esc(ident.get('claim_status'))}</span> "
            f"<span class='badge {badge}'>Go permitted: {_esc(go_txt)}</span></p>"
            f"<ul><li><strong>Claim:</strong> {_esc(ident.get('claim'))} "
            f"(<code>{_esc(rel)}</code> {_esc(thr)})</li>"
            f"<li><strong>Identified value interval:</strong> {_esc(iv_txt)}</li>"
            f"<li><strong>EVPI:</strong> {_esc(_fmt(ident.get('evpi', 0)))} &middot; "
            f"<strong>Current EVSI:</strong> {_esc(_fmt(ident.get('evsi', 0)))}</li>"
            f"{rec_li}</ul>"
        )
        if ranked:
            rows = "".join(
                f"<tr><td>{i}</td><td><code>{_esc(r['channel_id'])}</code></td>"
                f"<td>{_esc(_fmt(r['evsi']))}</td><td>{_esc(_fmt(r['cost']))}</td>"
                f"<td>{_esc(_fmt(r['net_value_of_information']))}</td>"
                f"<td>{_esc(_fmt(r['net_gain_over_current_channel']))}</td></tr>"
                for i, r in enumerate(ranked, start=1)
            )
            sections.append(
                "<table><thead><tr><th>#</th><th>Channel</th><th>EVSI</th><th>Cost</th>"
                "<th>Net VoI</th><th>Gain vs. Current</th></tr></thead>"
                f"<tbody>{rows}</tbody></table>"
            )
        sections.append("</section>")

    if isinstance(voi, Mapping):
        base_x = _esc(_fmt(voi.get("expected_exergy_destruction_mwh_ex", 0)))
        evpi_x = _esc(_fmt(voi.get("evpi_mwh_ex", 0)))
        rows = "".join(
            f"<tr><td>{i}</td><td><code>{_esc(r['channel_id'])}</code></td>"
            f"<td>{_esc(_fmt(r['evsi_mwh_ex']))}</td><td>{_esc(_fmt(r['cost_mwh_ex']))}</td>"
            f"<td>{_esc(_fmt(r['net_value_of_information_mwh_ex']))}</td>"
            f"<td>{_esc(_fmt(r['evsi_mj_per_k_avoided']))}</td></tr>"
            for i, r in enumerate(voi.get("ranked_channels") or [], start=1)
        )
        sections.append(
            "<section><h2>Thermodynamic Value of Information</h2>"
            f"<p>Baseline expected destruction: <strong>{base_x} MWh_ex</strong> "
            f"(T0 = {_esc(voi.get('sink_c', 20.0))} C) &middot; "
            f"EVPI: <strong>{evpi_x} MWh_ex</strong></p>"
            "<table><thead><tr><th>#</th><th>Sensor</th><th>EVSI (MWh_ex)</th>"
            "<th>Cost (MWh_ex)</th><th>Net VoI (MWh_ex)</th>"
            f"<th>Entropy Avoided (MJ/K)</th></tr></thead><tbody>{rows}</tbody></table></section>"
        )

    if accounts:
        rows = "".join(
            f"<tr><td>{_esc(a.get('label', a.get('id', '')))}</td>"
            f"<td><code>{_esc(a.get('affected_party', ''))}</code></td>"
            f"<td><code>{_esc(a.get('fidelity_tier', ''))}</code></td>"
            f"<td>{_esc(_fmt(a.get('admissible')))}</td>"
            f"<td>{_esc(_nonzero_dims(a))}</td></tr>"
            for a in accounts
        )
        sections.append(
            "<section><h2>Vector Real-Value Accounts</h2>"
            "<table><thead><tr><th>Account</th><th>Party</th><th>Fidelity</th>"
            "<th>Admissible</th><th>Dimensions</th></tr></thead>"
            f"<tbody>{rows}</tbody></table></section>"
        )

    if nonclaims:
        items = "".join(f"<li>{_esc(item)}</li>" for item in nonclaims)
        sections.append(
            f"<section class='nonclaims'><h2>Scope &amp; Non-Claims</h2><ul>{items}</ul></section>"
        )

    body = "\n".join(sections)
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{_esc(title)}</title><style>{_CSS}</style>"
        f"</head><body>{body}</body></html>\n"
    )
