---
name: information-physics
description: Run closed-loop physical-economic capital decisions (act_now vs check_first contingency playbooks), exact MCKP capital allocation, F0 measurement blindness pricing, Resource-Bounded Identifiability (RBI), and non-compensatory SHA-256 Value Case passports via the information-physics MCP server, CLI, or Python API.
---

# Information Physics Agent Skill

Use this skill whenever a user or engineering workflow needs to commit capital,
choose between competing interventions under physical uncertainty, price a
sensor/audit/study before buying it, or enforce hard safety/permit guardrails.

## Tool Selection (10 Read-Only MCP Tools)

| User Question | Tool to Call |
| :--- | :--- |
| "Should we execute Option A, Option B, do nothing, or run a test/sensor first?" | `evaluate_decision_policy` |
| "How should we split a `$X` capital budget across these N projects (mixing act-now and check-first)?" | `allocate_decision_portfolio` |
| "What is missing `F0` physical data costing us in `MWh_ex`, `MJ/K`, and `$`, and which sensor pays back first?" | `price_measurement` |
| "How should we allocate a `$X` telemetry/sensor budget across multiple blind streams?" | `rank_measurement_portfolio` |
| "Can we trust a solver/model claim within our authorized compute budget `B`?" | `evaluate_resource_bounded_identifiability` |
| "Does our current disclosure identify whether a claim exceeds a threshold?" | `evaluate_channel_identification` |
| "How many bits/nats of physical distinguishability does a coarse report lose (DPI)?" | `compute_channel_projection` |
| "Record a standalone non-compensatory account with named guardrails" | `build_real_value_account` |
| "Seal or verify a tamper-evident SHA-256 Value Case passport" | `export_value_case` / `verify_value_case` |

## Critical Input Rules (Avoid Common Mistakes)

1. **`financial_payoff_by_world` is GROSS payoff** before subtracting
   `upfront_cost_currency` (net = `gross - upfront_cost_currency`). Always
   include a `0`-cost `is_safe_fallback: true` option when doing nothing is allowed.
   Mark a fallback only for a genuine no-change baseline (zero cost, zero
   incremental payoff, no avoided exergy, no affected parties); it never waives
   a guardrail and a paid project labelled as a fallback stays inadmissible.
2. **Never blend dollars and physics**: Pass `exergy_avoided_by_world` in
   `MWh_ex` separately from `financial_payoff_by_world` in currency.
3. **Encode safety, permit, and covenant limits as explicit `guardrails` or
   `guardrails_by_world`** (`true` = verified pass, `false` = breached,
   `null` = unverified). Never fold a safety risk into expected dollars.
   Case, world and option checks are independent vetoes: a passing or empty
   `guardrails_by_world` map never clears a failed world protection, and a check
   distinguishes worlds rather than waiving a requirement. An approved
   mitigation requires revised post-mitigation worlds with passing evidence.
4. **Separate external affected parties**: Put emissions, grid stress, or
   community impacts in `externalities_by_world` so operator profit never
   cancels third-party impacts.
5. **Present the verdict clearly**: Lead with `verdict` (`act_now`,
   `check_first`, `do_not_act`, or `blocked_by_guardrail`), list the exact
   signal-by-signal `recommended_playbook` when `check_first`, name every
   disqualified option and its breached guardrail, and clarify that the output
   is decision support, not spending authority.
