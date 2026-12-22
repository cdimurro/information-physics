"""Runnable quickstart demonstrating all 4 flagship Information Physics v1.1 workflows."""

from __future__ import annotations

from information_physics import (
    allocate_portfolio,
    audit_capture_gap,
    evaluate_case,
    get_example,
    render_markdown_brief,
    seal_passport,
    verify_passport,
)


def main() -> None:
    print("=== 1. Underwriting under F0 Collateral Blindness (evaluate_case) ===")
    uw_input = get_example("underwriting")["payload"]
    uw_parent = seal_passport({"kind": "evaluate_case", "input": uw_input})
    print(uw_parent["result"]["decision_record"]["display"])

    print("\n=== 1b. Follow-up Observation -> Chained Child Passport ===")
    uw_followup = {
        **uw_input,
        "observations": [{"channel_id": "independent_engineering_audit", "signal": "audit_clear"}],
    }
    uw_child = seal_passport(
        {
            "kind": "evaluate_case",
            "input": uw_followup,
            "parent_passport_digest": uw_parent["digest"],
        }
    )
    check = verify_passport({"passport": uw_child, "parent_passport": uw_parent})
    print(
        f"Follow-up verdict: {uw_child['result']['verdict']} | "
        f"reproduced={check['reproduced']} | parent_chain_valid={check['parent_chain_valid']}"
    )

    print("\n=== 2. Watershed Capture Gap & Attribution Closure (audit_capture_gap) ===")
    gap_res = audit_capture_gap(get_example("capture-gap")["payload"])
    print(
        f"Capture Gap: {gap_res['capture_gap']['status']} {gap_res['capture_gap']['gap_interval']} "
        f"{gap_res['capture_gap']['unit']}"
    )
    print(
        f"Attribution Closure: {gap_res['attribution_closure']['status']} "
        f"(claims={gap_res['attribution_closure']['claims_sum_interval']} vs "
        f"consequence={gap_res['attribution_closure']['consequence_interval']} "
        f"{gap_res['attribution_closure']['unit']})"
    )

    print("\n=== 3. Exact MCKP Fund Allocation (allocate_portfolio) ===")
    port_res = allocate_portfolio(get_example("fund-portfolio")["payload"])
    print(port_res["decision_record"]["display"])
    opt = port_res["portfolio_optimum"]
    print(
        f"Exact optimal net={opt['optimal_incremental_net_currency']} | "
        f"Greedy={opt['greedy_baseline_currency']} | "
        f"VoC gain=+{opt['voc_gain_over_greedy_currency']} "
        f"(certified={opt['exact_optimum_certified']})"
    )

    print("\n=== 4. Exergy Lab Companion Bridge (exergy_bridge -> evaluate_case) ===")
    ex_res = evaluate_case(get_example("exergy-retrofit")["payload"])
    print(
        f"Verdict: {ex_res['verdict']} | channel={ex_res['recommended_channel_id']} | "
        f"expected_net=[{ex_res['recommendation']['expected_net_low']}, "
        f"{ex_res['recommendation']['expected_net_high']}]"
    )
    brief = render_markdown_brief(uw_child)
    print(f"\nGenerated Markdown Decision Brief ({len(brief)} chars).")


if __name__ == "__main__":
    main()
