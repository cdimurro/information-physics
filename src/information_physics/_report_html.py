"""Zero-dependency HTML renderer for Information Physics v1.1 Decision Briefs."""

from __future__ import annotations

from typing import Any, List, Mapping


def _esc(value: Any) -> str:
    text = str(value)
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def _fmt_amount(amt: Any) -> str:
    if isinstance(amt, Mapping) and "low" in amt and "high" in amt:
        return f"[{amt['low']:,.4g}, {amt['high']:,.4g}]"
    if isinstance(amt, (int, float)):
        return f"{amt:,.4g}"
    return str(amt)


def _render_two_ledger_html(two_ledger: Mapping[str, Any]) -> str:
    parts: List[str] = ["<h2>Two-Ledger Real-Value Accounts</h2>"]
    for acct in two_ledger.get("by_party", ()):
        parts.append(f"<h3>Party: {_esc(acct['party'])}</h3>")
        caps = acct.get("financial_capture", ())
        reals = acct.get("real_consequences", ())
        if caps:
            parts.append(
                "<table><tr><th>Kind</th><th>Mechanism</th><th>Amount</th><th>Currency</th></tr>"
            )
            for c in caps:
                parts.append(
                    f"<tr><td>{_esc(c['kind'])}</td><td>{_esc(c['mechanism'])}</td>"
                    f"<td>{_esc(_fmt_amount(c['amount']))}</td><td>{_esc(c['currency'])}</td></tr>"
                )
            parts.append("</table>")
        if reals:
            parts.append(
                "<table><tr><th>Kind</th><th>Metric</th><th>Amount</th><th>Unit</th><th>Fidelity</th></tr>"
            )
            for r in reals:
                parts.append(
                    f"<tr><td>{_esc(r['kind'])}</td><td>{_esc(r['metric'])}</td>"
                    f"<td>{_esc(_fmt_amount(r['amount']))}</td><td>{_esc(r['unit'])}</td>"
                    f"<td>{_esc(r['fidelity'])}</td></tr>"
                )
            parts.append("</table>")
    return "\n".join(parts)


def render_html_brief(
    payload: Mapping[str, Any], *, title: str = "Information Physics Brief"
) -> str:
    """Render a self-contained HTML Decision Brief for any v1.1 tool output or passport."""
    doc = (
        payload.get("result")
        if payload.get("schema") == "information-physics/passport/v2"
        else payload
    )
    if not isinstance(doc, Mapping):
        doc = payload
    heading = str(doc.get("title") or doc.get("case_id") or title)
    sections: List[str] = [
        "<!doctype html>",
        "<html lang='en'><head><meta charset='utf-8'>",
        f"<title>{_esc(heading)}</title>",
        "<style>",
        "body{font-family:system-ui,sans-serif;max-width:920px;margin:2rem auto;padding:0 1rem}",
        "pre{background:#f5f6f8;padding:1rem;border-left:4px solid #1e3a5f;overflow-x:auto}",
        "table{border-collapse:collapse;width:100%;margin:.75rem 0 1.25rem}",
        "th,td{border:1px solid #d0d7de;padding:.4rem .6rem;text-align:left;font-size:.9rem}",
        "th{background:#f0f3f6}",
        ".badge{display:inline-block;padding:.15rem .5rem;"
        "border-radius:4px;background:#1e3a5f;color:#fff}",
        "</style></head><body>",
        f"<h1>{_esc(heading)}</h1>",
    ]

    if "digest" in payload:
        dig = _esc(payload["digest"])
        sections.append(f"<p><span class='badge'>SHA-256</span> <code>{dig}</code></p>")

    rec = doc.get("decision_record")
    if isinstance(rec, Mapping) and rec.get("display"):
        sections.append("<h2>Decision Record (Verbatim)</h2>")
        sections.append(f"<pre>{_esc(rec['display'])}</pre>")

    if "verdict" in doc:
        sections.append("<h2>Commitment Summary</h2><table>")
        sections.append(f"<tr><th>Verdict</th><td>{_esc(doc['verdict'])}</td></tr>")
        sections.append(
            f"<tr><th>Interval Status</th><td>{_esc(doc.get('interval_status'))}</td></tr>"
        )
        if doc.get("recommended_action_id"):
            sections.append(
                f"<tr><th>Recommended Action</th><td>{_esc(doc['recommended_action_id'])}</td></tr>"
            )
        if doc.get("recommended_channel_id"):
            ch_id = _esc(doc["recommended_channel_id"])
            sections.append(f"<tr><th>Recommended Channel</th><td>{ch_id}</td></tr>")
        rblock = doc.get("recommendation", {})
        if isinstance(rblock, Mapping):
            lo, hi = _esc(rblock.get("expected_net_low")), _esc(rblock.get("expected_net_high"))
            ec, pc = _esc(rblock.get("expected_capital")), _esc(rblock.get("peak_capital"))
            cur = _esc(doc.get("currency", ""))
            sections.append(f"<tr><th>Expected Net ({cur})</th><td>[{lo}, {hi}]</td></tr>")
            sections.append(f"<tr><th>Expected / Peak Capital</th><td>{ec} / {pc}</td></tr>")
        sections.append("</table>")

    if "funded_commitments" in doc:
        sections.append("<h2>Funded Portfolio Commitments</h2><table>")
        sections.append(
            "<tr><th>Case</th><th>Mode</th><th>Target</th><th>Cap</th><th>Net</th></tr>"
        )
        for item in doc["funded_commitments"]:
            sections.append(
                f"<tr><td>{_esc(item['case_id'])}</td><td>{_esc(item['mode'])}</td>"
                f"<td>{_esc(item['target_id'])}</td><td>{_esc(item['capital_used_currency'])}</td>"
                f"<td>{_esc(item['expected_net_currency'])}</td></tr>"
            )
        sections.append("</table>")

    if "capture_gap" in doc or "attribution_closure" in doc:
        sections.append("<h2>Capture Gap &amp; Attribution Closure</h2>")
        cg = doc.get("capture_gap")
        if isinstance(cg, Mapping):
            sections.append(
                f"<p><strong>Capture Gap:</strong> {_esc(cg['status'])} | "
                f"Gap: {_esc(_fmt_amount(cg.get('gap_interval')))} {_esc(cg.get('unit') or '')}</p>"
            )
            if cg.get("gap_blockers"):
                sections.append(
                    "<ul>" + "".join(f"<li>{_esc(b)}</li>" for b in cg["gap_blockers"]) + "</ul>"
                )
        ac = doc.get("attribution_closure")
        if isinstance(ac, Mapping):
            clm = _esc(_fmt_amount(ac.get("claims_sum_interval")))
            con = _esc(_fmt_amount(ac.get("consequence_interval")))
            u = _esc(ac.get("unit") or "")
            sections.append(
                f"<p><strong>Attribution Closure:</strong> {_esc(ac['status'])} | "
                f"Claims: {clm} vs Consequence: {con} {u}</p>"
            )

    tl = doc.get("two_ledger_accounts") or doc.get("two_ledger_totals")
    if isinstance(tl, Mapping):
        sections.append(_render_two_ledger_html(tl))

    sections.append(
        "<hr><p><small>Screening arithmetic only. Does not certify source truth, safety clearance, "
        "legal entitlement, or spending authority.</small></p></body></html>"
    )
    return "\n".join(sections)
