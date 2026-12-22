# Information Physics

<!-- mcp-name: io.github.cdimurro/information-physics -->

[![CI](https://github.com/cdimurro/information-physics/actions/workflows/ci.yml/badge.svg)](https://github.com/cdimurro/information-physics/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/information-physics.svg)](https://pypi.org/project/information-physics/)
[![Python](https://img.shields.io/pypi/pyversions/information-physics.svg)](https://pypi.org/project/information-physics/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MCP Registry](https://img.shields.io/badge/MCP_Registry-io.github.cdimurro%2Finformation--physics-blue)](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.cdimurro%2Finformation-physics)

**Evidence Auditing, Two-Ledger Real-Value Accounting, Capture-Gap Integrity, and Capital-Commitment Decisions under Partial Information.**

*Pure Python 3.9+, zero runtime dependencies, MIT licensed. Built to stand on its own across finance, real assets, infrastructure, ecosystems, policy, R&D, and industrial operations, and to serve as **Layer 5** of the open-source [Exergy Lab](https://github.com/cdimurro/exergy-lab) stack.*

---

## Four Core Primitives, Ten Curated MCP Tools

Information Physics unifies every workflow around four domain-agnostic primitives (`World`, `Channel`, `ValueVector`, `Case`) and exposes **10 curated read-only MCP tools** (the 4-server Exergy Lab stack has **60 domain tools + 2 router tools = 62 total**):

| # | Tool | What it does |
| :-: | :--- | :--- |
| 1 | `audit_evidence` | Audits channel blindness (`completely_hidden_pairs` with `TV == 0` and `insufficiently_separated_pairs`), DPI visible/hidden bits, claim identification, and Resource-Bounded Identifiability (`B*` + `monotone_evsi_verified`). |
| 2 | `evaluate_case` | Unified Bayesian commitment gate (`commit_now`, `upgrade_channel`, `do_not_commit`, `blocked_by_limit`, `indeterminate_interval`) with non-compensatory limits, follow-up `observations` & `limit_verifications`, Two-Ledger per-party accounts, signal playbook, exact `channel_cost_ceilings`, `minimax_regret`, `value_if_passed`, and verbatim `decision_record.display`. |
| 3 | `price_measurement` | The most one candidate check is worth paying for, compared with acting now, as a `[low, high]` price, and whether its listed cost is worth it. |
| 4 | `rank_measurements` | Every candidate check ordered by value after cost, using the same numbers as `evaluate_case`. |
| 5 | `allocate_portfolio` | Exact Branch-and-Bound Multiple-Choice Knapsack (MCKP) capital & channel allocator (supported by Lean 4 supporting lemmas `dominance_pruning_exact`, `relaxation_certificate_exact`, `voc_nonnegative`), with optional `max_projects`, `expected` vs `worst_case_peak` capital, multi-period `periods` (discounting financial NPV only; never discounting physical `real` units), VoC gain vs greedy, and automatic limit quarantine. |
| 6 | `audit_capture_gap` | Conservative interval Capture Gap (`[capture_low - attributed_high, capture_high - attributed_low]`) with explicit comparability blockers (unit, period, monetary basis, `F0`, unverified exclusivity) plus conservative Attribution Closure (`within_consequence`, `possible_overissuance`, `overissued`). |
| 7 | `value_exergy_match` | Turns an exergy match into a `ValueVector`, or an exergy ledger record plus price, capital and sensor cost into a ready `evaluate_case` input. |
| 8 | `render_decision_brief` | Renders an `evaluate_case`, `allocate_portfolio` or `audit_capture_gap` result, or a passport that seals one, as a Markdown or HTML brief. |
| 9 | `seal_passport` | Computes or verifies `result == compute(kind, input)` and seals `(kind, input, result, parent_passport_digest)` into a canonical v2 SHA-256 passport. Rejects forged results. |
| 10 | `verify_passport` | Verifies SHA-256 digest integrity, re-executes `input` to verify `reproduced: true/false`, validates any supplied `parent_passport` chain, and reports explicit scope and non-claims (supports v2 and legacy v1 read verification). |

---

## Install & Verify

```bash
pip install information-physics
information-physics doctor
```

Run the stdio MCP server directly:

```bash
information-physics mcp
# or
information-physics-mcp
```

---

## Quickstart

Run all 4 flagship domain-diverse examples (`underwriting`, `capture-gap`, `fund-portfolio`, `exergy-retrofit`):

```bash
python examples/quickstart.py
```

Or drive them via the CLI:

```bash
# 1. Underwriting decision under F0 collateral blindness
information-physics evaluate examples/underwriting.json

# 2. Seal a self-reproducing v2 passport, then record an audit observation & chain a child passport
information-physics seal --kind evaluate_case examples/underwriting.json --out parent.passport.json
information-physics update --passport parent.passport.json \
  --observe independent_engineering_audit:audit_clear \
  --seal-out child.passport.json
information-physics verify child.passport.json --parent parent.passport.json

# 3. Allocate a constrained capital budget via exact MCKP (beating greedy + quarantining blocked cases)
information-physics allocate examples/fund_portfolio.json

# 4. Audit Capture Gap & Attribution Closure (overissuance check)
information-physics gap examples/capture_gap.json

# 5. Render an HTML or Markdown Decision Brief
information-physics report child.passport.json --format html --out brief.html
```

---

## Exergy Lab Companion Bridge (`exergy_bridge.py`)

Core v1.1 primitives contain zero energy-specific fields (`sink_c`, `MWh_ex`, `MJ/K`). All thermodynamic conversions (`T0 = 20.0 C`, Gouy-Stodola `entropy_from_exergy`, `exergy_cost_from_currency`, `breakeven_exergy_price`) and upstream adapters (`from_exergy_match`, `from_exergy_ledger_record`, `from_imperative_result`, `exergy_measurement_case`) live cleanly in `information_physics.exergy_bridge`. The adapters require your economics, leave a missing permit unverified, and list what they assume in the decision record.

---

## Migration from `v0.4.1` to `v1.1.0`

`v1.1.0` is a clean break with no legacy shims, and it rejects unrecognized field names. `v1.2.0` adds four tools, including `price_measurement` again with a new `{case, channel_id}` input. Full contract details live in [`docs/SPECIFICATION.md`](docs/SPECIFICATION.md).

| `v0.4.1` Tool / Concept | `v1.1.0` Replacement |
| :--- | :--- |
| `compute_channel_projection` | `audit_evidence` (`compare_distributions`) |
| `evaluate_channel_identification` | `audit_evidence` (`claim`) |
| `evaluate_resource_bounded_identifiability` | `audit_evidence` (`candidate_channels` with `budget_units` + `authorized_budget_units`) |
| `evaluate_decision_policy` | `evaluate_case` |
| `price_measurement` | `evaluate_case` (or `exergy_bridge.exergy_measurement_case(...)`) |
| `build_real_value_account` | `ValueVector` inside `evaluate_case` / `summarize_two_ledger` / CLI `ledger` |
| `allocate_decision_portfolio` | `allocate_portfolio` |
| `rank_measurement_portfolio` | `allocate_portfolio` |
| `export_value_case` | `seal_passport` |
| `verify_value_case` | `verify_passport` |
| *(new in public MIT core)* | `audit_capture_gap` |

---

## Honest Scope & Non-Claims

- Deterministic arithmetic over declared inputs only; does not certify source truth, causal validity, safety clearance, legal entitlement, or spending authority.
- An unsigned SHA-256 passport digest detects edits only against an anchored or retained digest; self-reproduction proves `result == compute(input)`, not that `input` was true.
- Lean 4 proofs in `research/lean/InformationPhysicsProofs.lean` establish supporting lemmas (`dominance_pruning_exact`, `relaxation_certificate_exact`, `voc_nonnegative`), not a formally verified Python knapsack runtime.
