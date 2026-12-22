"""Markdown and HTML Decision Brief renderers for Information Physics v1.1 outputs."""

from __future__ import annotations

from typing import Any, List, Mapping

from ._report_html import render_html_brief


def _fmt_amt(amt: Any) -> str:
    if isinstance(amt, Mapping) and "low" in amt and "high" in amt:
        return f"[{amt['low']}, {amt['high']}]"
    return str(amt)


def render_markdown_brief(
    payload: Mapping[str, Any], *, title: str = "Information Physics Brief"
) -> str:
    """Render a concise Markdown Decision Brief for any v1.1 tool output or passport."""
    doc = (
        payload.get("result")
        if payload.get("schema") == "information-physics/passport/v2"
        else payload
    )
    if not isinstance(doc, Mapping):
        doc = payload
    heading = str(doc.get("title") or doc.get("case_id") or title)
    lines: List[str] = [f"# {heading}", ""]

    if "digest" in payload:
        lines.append(f"- **Passport Digest (SHA-256):** `{payload['digest']}`")
        lines.append("")

    rec = doc.get("decision_record")
    if isinstance(rec, Mapping) and rec.get("display"):
        lines.extend(
            ["## Decision Record (Verbatim)", "", "```text", str(rec["display"]), "```", ""]
        )

    if "verdict" in doc:
        rblock = doc.get("recommendation", {})
        lines.extend(
            [
                "## Commitment Summary",
                f"- **Verdict:** `{doc['verdict']}` (`{doc.get('interval_status')}`)",
                f"- **Action:** `{doc.get('recommended_action_id')}`",
                f"- **Channel Upgrade:** `{doc.get('recommended_channel_id')}`",
                f"- **Expected Net ({doc.get('currency', '')}):** "
                f"`[{rblock.get('expected_net_low')}, {rblock.get('expected_net_high')}]`",
                f"- **Capital (Expected / Peak):** "
                f"`{rblock.get('expected_capital')}` / `{rblock.get('peak_capital')}`",
                "",
            ]
        )
        playbook = rblock.get("signal_playbook", ())
        if playbook:
            lines.append("### Signal Playbook")
            for step in playbook:
                lines.append(
                    f"- Signal `{step['signal']}` (p={step['probability']}): "
                    f"action `{step.get('action_id', step.get('status'))}`"
                )
            lines.append("")

    if "funded_commitments" in doc:
        lines.append("## Funded Portfolio Commitments")
        for item in doc["funded_commitments"]:
            lines.append(
                f"- `{item['case_id']}`: `{item['mode']}` -> `{item['target_id']}` "
                f"(capital={item['capital_used_currency']}, net={item['expected_net_currency']})"
            )
        if doc.get("quarantined_blocked_by_limit"):
            lines.append("")
            lines.append("### Quarantined (Blocked by Limit)")
            for q in doc["quarantined_blocked_by_limit"]:
                lines.append(f"- `{q['case_id']}`")
        lines.append("")

    if "capture_gap" in doc or "attribution_closure" in doc:
        lines.append("## Capture Gap & Attribution Closure")
        cg = doc.get("capture_gap")
        if isinstance(cg, Mapping):
            lines.append(
                f"- **Capture Gap:** `{cg['status']}` "
                f"(gap={_fmt_amt(cg.get('gap_interval'))} {cg.get('unit') or ''})"
            )
            for b in cg.get("gap_blockers", ()):
                lines.append(f"  - Blocker: {b}")
        ac = doc.get("attribution_closure")
        if isinstance(ac, Mapping):
            lines.append(
                f"- **Attribution Closure:** `{ac['status']}` "
                f"(claims={_fmt_amt(ac.get('claims_sum_interval'))}, "
                f"consequence={_fmt_amt(ac.get('consequence_interval'))} {ac.get('unit') or ''})"
            )
        lines.append("")

    tl = doc.get("two_ledger_accounts") or doc.get("two_ledger_totals")
    if isinstance(tl, Mapping) and tl.get("by_party"):
        lines.append("## Two-Ledger Real-Value Accounts")
        for acct in tl["by_party"]:
            lines.append(f"### Party: `{acct['party']}`")
            for c in acct.get("financial_capture", ()):
                lines.append(
                    f"- Financial ({c['kind']}, {c['mechanism']}): "
                    f"{_fmt_amt(c['amount'])} {c['currency']}"
                )
            for r in acct.get("real_consequences", ()):
                lines.append(
                    f"- Real ({r['kind']}, {r['metric']}, {r['fidelity']}): "
                    f"{_fmt_amt(r['amount'])} {r['unit']}"
                )
        lines.append("")

    lines.append(
        "_Screening arithmetic only. Does not certify source truth, safety clearance, "
        "legal entitlement, or spending authority._"
    )
    return "\n".join(lines)


def render_brief(
    payload: Mapping[str, Any], *, fmt: str = "markdown", title: str = "Information Physics Brief"
) -> str:
    """Render a Decision Brief in 'markdown' or 'html'."""
    if fmt == "html":
        return render_html_brief(payload, title=title)
    if fmt in ("markdown", "md"):
        return render_markdown_brief(payload, title=title)
    raise ValueError(f"unsupported report format {fmt!r}; expected 'markdown' or 'html'")
