# Changelog

All notable changes to `information-physics` are documented in this file.

## [1.2.1]

- `value_exergy_match` accepts Exergy Ledger `match_symbiosis` results, which name the avoided destruction `exergy_destroyed_avoided_mwh`.

## [1.2.0]

- Add four read-only MCP tools, for 10 in total: `price_measurement`, `rank_measurements`, `value_exergy_match` and `render_decision_brief`. The same functions are available from Python.
- `price_measurement` returns in a new `{case, channel_id}` shape; it is not the 0.4.1 tool of the same name.
- The Exergy Lab stack now has 60 domain tools plus 2 router tools.

## [1.1.1]

- Restore the README `mcp-name` marker so the package can be listed in the MCP Registry.

## [1.1.0]

Clean v1.1 schema overhaul aligning Information Physics around its standalone thesis (**Evidence Auditing, Two-Ledger Real-Value Accounting, Capture-Gap Integrity, and Capital-Commitment Decisions**) while serving as Layer 5 of the Exergy Lab stack.

### Breaking Changes (Clean Break, No Legacy Shims)
- Unified four domain-agnostic core primitives (`World`, `Channel`, `ValueVector`, `Case`) with open native units; removed energy-specific fields from core primitives and isolated all thermodynamic helpers in `exergy_bridge.py` / `_exergy_math.py`.
- Curated MCP surface reduced from 10 tools to **6 read-only tools** (`audit_evidence`, `evaluate_case`, `allocate_portfolio`, `audit_capture_gap`, `seal_passport`, `verify_passport`), keeping the 4-server Exergy Lab stack at **58 total tools <= 60**. See `docs/SPECIFICATION.md` for the full `v0.4.1 -> v1.1.0` migration table.
- World prior probabilities follow an explicit all-or-nothing rule (mixed supplied and omitted probabilities raise `ValidationError`).
- Partition channels require explicit named signal labels (`{"mode": "partition", "groups": {...}}`); list-of-lists partitions are removed.
- Unrecognized field names raise `ValidationError` instead of being dropped, so an old name such as `guardrails` cannot silently remove a limit.
- A field with the wrong JSON type, such as a list where an object is expected, raises `ValidationError` instead of crashing or being ignored.
- A possible world that omits a per-world limit counts as `unverified`, not `pass`, unless the action or case declares that limit `pass`.
- `audit_capture_gap` treats unstated fidelity as `F0`, requires `exclusivity_verified: true` on both gap sides, rejects non-boolean `exclusivity_verified`, and requires a period on the consequence and every claim.
- Passport callers can add `scope_and_nonclaims` entries but can no longer remove or replace the standard ones.
- `audit_evidence` and its budget ladder no longer subtract a currency cost from an EVSI in claim units. `net_gain_over_current` is replaced by `evsi_gain_over_current`, and `net_voc` / `active_net_voc` are removed.
- Every starter template from `schema <tool> --template` now runs unchanged.
- Bridge adapters no longer invent figures. `from_exergy_ledger_record` requires energy, price, capital, and sensor cost, and now reads `energy_mwh` from ledger records. `from_imperative_result` requires its economics and exergy figures and leaves a missing permit `unverified`. `from_exergy_match` treats unstated fidelity as `F0`.

### Added
- **Unified Bayesian Commitment Gate (`evaluate_case`)**: Supports `observations` (with `EvidenceContradictionError` on zero-likelihood observations), `limit_verifications`, per-limit `max_breach_probability` (default `0.0`, non-zero tolerances and computed posteriors printed verbatim in `decision_record.display`), opt-in `resolves_case_limits` (settles only a declared, `"unverified"` limit), exact interval dominance (`indeterminate_interval` when bounds overlap), exact `channel_cost_ceilings`, `minimax_regret`, and both single-limit and joint `value_if_passed`.
- **Evidence Auditing (`audit_evidence`)**: Reports both `completely_hidden_pairs` (`TV == 0`) and `insufficiently_separated_pairs`, DPI visible/hidden bits, claim identification, and Resource-Bounded Identifiability (`B*` + `monotone_evsi_verified`).
- **Capture Gap & Attribution Closure (`audit_capture_gap`)**: Clean-room MIT implementation of conservative interval Capture Gap with explicit comparability `gap_blockers` and conservative Attribution Closure (`within_consequence`, `possible_overissuance`, `overissued`).
- **Self-Reproducing v2 Passports (`seal_passport`, `verify_passport`)**: Stores `(kind, input, result, parent_passport_digest)`, rejects forged results on seal, verifies `digest_valid`, `reproduced`, and `parent_chain_valid`, survives JSON round trips through clients such as JavaScript, and retains legacy v1 read verification.
- **Exact MCKP Portfolio Allocator (`allocate_portfolio`)**: Enforces scalar `decision_party` captures, quarantines limit-blocked cases, supports `max_projects`, `expected` vs `worst_case_peak` capital, and multi-period `periods` discounting financial NPV only (never discounting physical `real` totals).
- An optional `assumptions` list on cases, printed in `decision_record.display`.
- **CLI `update --passport`** workflow for chained Bayesian updates and 4 flagship examples (`underwriting`, `capture-gap`, `fund-portfolio`, `exergy-retrofit`).

## [0.4.1]

- Synchronized release with the Exergy Lab `0.4.1` stabilization train.
- Fixed stale tool count and version metadata in `docs/SPECIFICATION.md` (10 curated
  read-only MCP tools, exact CLI command inventory) and backfilled `0.3.0` release notes.
- Clarified README and skill guidance in plain engineering and scientific language
  across thermodynamics, materials, economics, environmental impacts, and human health
  while keeping all 10 MCP tool contracts and schemas 100% backward-compatible.

## [0.3.0]

- Added zero-dependency continuous-prior auto-discretization (`normal`, `lognormal`,
  `triangular`, `uniform`) into finite `WorldState` lists (`_priors.py`).
- Added multi-period phased capital allocation over exact MCKP (`_phased_portfolio.py`)
  with discount factors and optional budget rollover while preserving guardrail quarantine.
- Added closed-form break-even sensitivity analysis (`_sensitivity.py`) for decision
  policies and measurement economics.

## [0.2.2]

- Enforce case, world and option protections independently in immediate, contingent
  and portfolio decisions. Positive-probability hazard worlds remain in safety
  support, and the fallback exemption is limited to the no-change baseline.
- Publish typed fields and structured results on MCP 2025-06-18 and newer supported
  versions. Keep text results for older clients.

## [0.2.0] - 2026-12-13

### Added
- **Closed-Loop Real-World Decision & Capital Allocation Engine (`decision_policy.py`, `_decision_core.py`, `_decision_portfolio.py`, `_decision_io.py`, `_decision_format.py`, `_schemas_decision.py`)**:
  - `DecisionOption`: structured representation of a real-world capital intervention with `upfront_cost_currency`, state-dependent `financial_payoff_by_world`, `exergy_avoided_by_world`, named per-option and per-world `guardrails`, and separate affected-party `externalities_by_world`.
  - `evaluate_decision_policy(...)`: compares competing actions under physical uncertainty and pre-commitment `checks`, returning a 4-state verdict (`act_now`, `check_first` with an exact signal-by-signal contingency playbook, `do_not_act`, or `blocked_by_guardrail`), `EVPI`, blind-action downside, disqualified options with named guardrail breaches, and non-compensatory per-party accounts.
  - `allocate_decision_portfolio(...)`: jointly allocates a constrained capital budget (`budget_currency`, optional `max_projects`, `capital_basis="expected"|"worst_case_peak"`) across multiple projects by feeding each project's admissible `act_now` tiers and `check_first` contingency playbooks into the exact MCKP solver, with certified optimality, Value of Computation gain vs. top-1 greedy, and automatic guardrail quarantine.
- **The Physics of Measurement Economics (`measurement.py`, `_portfolio.py`)**:
  - `sensor_channel(id, worlds, accuracy=..., cost=...)`: ergonomic sensor constructor without hand-writing stochastic matrices.
  - `price_measurement(...)`: one-call evaluation quantifying the **Cost of Blindness (`F0`)** in `MWh_ex`, `MJ/K`, hidden `bits` (Data Processing Inequality), and real money (`$`), alongside per-sensor `EVSI`, net dollar VoI, ROI multiple, payback period, break-even `$/MWh_ex`, and automatic non-compensatory status-quo vs. measured accounts.
  - `rank_measurement_portfolio(cases, budget_currency=..., max_deployments=..., work_budget_units=..., optimizer="exact_mckp")`: exact Multiple-Choice Knapsack (MCKP) allocator (`_portfolio_opt.py`, `_portfolio_voc.py`) with intra-class dominance pruning, LP + cardinality upper-bound certificates, optional Bienstock cardinality cap (`max_deployments`), Value of Computation (`VoC`) decomposition (`V1-V0`, `V3-V1`, `V3-V2`), and automatic guardrail quarantine.
- **Resource-Bounded Identifiability (`complexity.py`, `_complexity_io.py`)**:
  - `ComputeBudgetStep` and `evaluate_resource_bounded_identifiability(...)` evaluating deterministic anytime verification channel ladders `C0(B)` over integer compute budgets, minimum identifying budget `B*`, computational gap (`EVPI - EVSI`), real measured compute energy (`MWh_ex`, `MJ/K`), net Value of Computation, and non-compensatory `admissible = False` gating when unidentified within `authorized_budget_units`.
- **Research Lane Receipts (`research/`)**:
  - Formal Lean 4 proofs (`research/lean/InformationPhysicsProofs.lean`, 7 theorems, 0 errors, 0 `sorry`) and Wolfram Engine 15.0 symbolic & exact-ILP benchmark receipts (`research/wolfram/verify_complexity_and_voi.wls`).
- **Tailored Non-Compensatory Physical-Economic Accounting (`accounts.py`)**:
  - Named `guardrails: Mapping[str, Optional[bool]]` on `RealValueAccount` and `build_real_value_account` (any breached or unverified guardrail blocks admissibility by name).
  - `RealValueAccount.disclosure_summary()` separating priced financial capture, quantified unpriced physics, protected constraints, and `F0` unresolved status (`shadow_prices_invented=False`).
  - `fidelity_counts` and `blocked_accounts` disclosures on `account_portfolio_summary`.
  - Optional `currency` field on `RealValueAccount`.
- **Additional Core Ergonomics**:
  - Public channel helpers `blind_channel`, `perfect_channel`, and `binary_sensor_channel`.
  - `relation="at_most"` support in `evaluate_channel_identification`.
  - `exergy_cost_from_currency` and optional non-blended `exergy_price_per_mwh_ex` on `value_of_exergy_information`.
  - `export_value_case` now accepts `RealValueAccount` instances directly as well as dicts.
  - Zero-dependency executive report renderer `render_value_case_report(payload, fmt="markdown"|"html")`.
  - Three new worked cases (`data_center_cooling_telemetry`, `facility_acquisition_diligence`, `commodity_grade_pricing`), bringing total worked examples to 7 with domain tags.
- **MCP Server (curated 10 read-only tools — keeping the 4-server Exergy Lab stack at 60 tools exact)**:
  - Added hero decision tools `evaluate_decision_policy` and `allocate_decision_portfolio`, plus `price_measurement`, `rank_measurement_portfolio`, `evaluate_resource_bounded_identifiability`, and `export_value_case`, alongside `evaluate_channel_identification`, `compute_channel_projection`, `build_real_value_account`, and `verify_value_case`.
  - Full nested JSON Schemas (`schemas.py`, `_schemas_decision.py`), `readOnlyHint` annotations, `initialize` instructions, protocol version negotiation, and structured error hints.
- **CLI (`information-physics`)**:
  - Added `policy`, `allocate` (with `--budget`, `--max-projects`, `--capital-basis`), `measure`, `budget` (with `--max-deployments` and `--optimizer`), `rbi`, `project`, `report`, `schema [name] [--template]`, and `doctor` subcommands.
  - Upgraded `examples`, `identify`, and `exergy-voi` human output with ranked recommendations.
  - Fixed `verify-case` to return exit code `1` on tampered or invalid passports.
- **Documentation, Examples & CI**:
  - Added runnable `examples/quickstart.py`, `examples/heat_pump_decision_policy.json`, `examples/facility_capital_allocation.json`, `examples/steam_sensor_economics.json`, `examples/plant_measurement_budget.json`, `examples/resource_bounded_verification.json`, `examples/facility_acquisition.json`, `examples/commodity_pricing.json`, and `examples/steam_sensor_voi.json`.
  - Added `docs/investor-and-business-guide.md`, `docs/agent-integration.md`, `docs/worked-examples.md`, `CITATION.cff`, `SECURITY.md`, and `CONTRIBUTING.md`.
  - Expanded GitHub Actions CI to Ubuntu, Windows, and macOS.

## [0.1.0] - 2026-10-20

- Initial public MIT release of Layer 5 of the Exergy Lab stack on PyPI and the official MCP Registry.
