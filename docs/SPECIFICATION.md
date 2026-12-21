# Specification: information-physics v0.4.1

**Information Physics.** A zero-dependency, pure-Python engine for **The Physics
of Measurement Economics** and **Non-Compensatory Physical-Economic Accounting**
(Layer 5 of the Exergy Lab stack): Data Processing Inequality channel audits,
identifiability, Value of Information in `MWh_ex`, `MJ/K`, and real currency,
portfolio measurement budgeting with guardrail quarantine, vector Real-Value
Accounts, executive reports, and Exergy Lab interop.

## 0. Scope and non-claims

This specification covers deterministic arithmetic over declared inputs. It does
not specify a measurement device, does not certify that any source is true, does
not invent shadow prices for unpriced physical or ecological effects, and does
not authorize spending. Every number carries a fidelity tier (`F0`–`F3`).

## 1. Conventions

- Canonical reference environment: `T0 = 20.0 C` (293.15 K). `25.0 C` (298.15 K)
  is used only when a chemical-exergy lookup table declares that basis.
- `1 MWh = 3600 MJ`; Gouy-Stodola `S_gen [MJ/K] = X_dest [MWh] * 3600 / (sink_c + 273.15)`.
- Fidelity tiers: `F0` (physical state not stated by source — never zero), `F1`
  (declared, unverified), `F2` (declared with method), `F3` (independently verified).
- All probabilities are finite and non-negative; all channel rows sum to one within `1e-9`.
- All serialized artifacts are canonical JSON: sorted keys, compact separators, finite floats.

## 2. Observation channels (`channels.py`)

An `ObservationChannel` is a row-stochastic matrix `M[world][signal] = P(signal | world)`
with optional `cost`. Convenience constructors: `blind_channel`, `perfect_channel`,
`binary_sensor_channel`, and `sensor_channel(id, worlds, accuracy=..., cost=...)`.

- `relative_entropy(p, q)` computes `D(p || q)` in nats (`relative_entropy_bits` divides by `ln 2`).
- `channel_projection(p, q, channel)` audits the Data Processing Inequality
  `D(Mp || Mq) <= D(p || q)` and returns `visible_kl_nats`, `hidden_residual_nats`,
  and `information_retention_ratio`.

## 3. Measurement Economics & Portfolio Budgeting (`measurement.py`, `_portfolio.py`)

- `price_measurement(...)` accepts candidate physical states (`WorldState` with
  `exergy_destroyed_mwh` and `protected_requirement_met`), current channel, candidate
  measurements with upfront `cost` directly in `currency`, and an explicit
  `exergy_price_per_mwh_ex`.
- Outputs:
  - **Cost of Blindness**: `blindness_cost_mwh_ex = max(0, EVPI - current_EVSI)`,
    `blindness_cost_mj_per_k`, `blindness_cost_currency`, and finite hidden information
    `D(delta_worst || prior)` in nats and bits via `channel_projection`.
  - **Ranked Measurements**: incremental avoided `MWh_ex` and `MJ/K`, gross savings in
    `currency`, upfront cost, net dollar VoI, `roi_multiple`, `payback_periods`,
    `breakeven_exergy_price`, `guardrail_cleared`, and `recommended_action`
    (`deploy` | `skip_negative_net_voi` | `blocked_by_guardrail` | `baseline_current_channel`).
  - **Non-Compensatory Measurement Accounts**: paired `status_quo_account` and
    `recommended_account` keeping financial cash flow, physical exergy/entropy, and
    named guardrails strictly separate.
- `rank_measurement_portfolio(cases, budget_currency=...)` ranks admissible
  `deploy` investments by capital efficiency (`net_voi_currency / cost`), allocates
  within `budget_currency`, defers over-budget cases, and quarantines guardrail-blocked
  cases so financial ROI never overrides safety, covenant, or compliance limits.

## 4. Non-Compensatory Vector Real-Value Accounts (`accounts.py`)

`build_real_value_account` builds a per-party account of type `asset_state`,
`service_flow`, `intervention_change`, or `mechanism_impact`, with optional
`currency` and named `guardrails: Mapping[str, Optional[bool]]`.

Dimensions stay permanently separated:
- **Priced financial capture**: `financial_cash_flow`
- **Quantified unpriced physics**: `exergy_capacity_mwh_ex`, `exergy_destruction_avoided_mwh_ex`,
  `entropy_avoided_mj_per_k`, `material_circularity_mwh_ex`
- **Protected non-compensatory dimensions**: `ecological_integrity`, `human_health_safety`
- **Option & resilience**: `resilience_optionality`

**Non-compensatory rule.** `admissible` is `True` only when `fidelity_tier != "F0"`,
every named guardrail is explicitly `True`, `protected_threshold_met` is `True`, and
no protected dimension is negative. `RealValueAccount.disclosure_summary()` separates
priced, quantified-unpriced, protected, and `F0`-unresolved fields (`shadow_prices_invented=False`).
`account_portfolio_summary` aggregates per party and reports `fidelity_counts` and
`blocked_accounts` without blending dimensions into one scalar.

## 5. General Identification, Exergy Lab Interop, Passports, Reports, CLI & MCP

- `evaluate_channel_identification` supports `relation="at_least"` (default) and
  `"at_most"`, emitting `claim_status`, `identified_value_interval`, `go_permitted`,
  `evpi`, `evsi`, and `ranked_measurements`.
- `from_exergy_match` and `from_exergy_ledger_record` bridge Layers 2–4 of Exergy Lab
  while keeping `F0` / `temperature_basis="not_stated"` rows explicitly unidentified.
- `export_value_case` / `verify_value_case` mint and verify canonical SHA-256 passports.
- `render_value_case_report(payload, fmt="markdown"|"html")` renders zero-dependency memos.
- CLI (`information-physics`): `policy`, `allocate`, `measure`, `budget`, `rbi`,
  `examples`, `identify`, `project`, `account`, `exergy-voi`, `bridge`, `report`,
  `verify-case`, `schema`, `doctor`.
- MCP (`information-physics-mcp`): 10 curated read-only tools (`evaluate_decision_policy`,
  `allocate_decision_portfolio`, `price_measurement`, `rank_measurement_portfolio`,
  `evaluate_resource_bounded_identifiability`, `evaluate_channel_identification`,
  `compute_channel_projection`, `build_real_value_account`, `export_value_case`,
  `verify_value_case`) with full JSON Schemas, structured results (MCP 2025-06-18+),
  and `readOnlyHint` annotations over stdio JSON-RPC.
