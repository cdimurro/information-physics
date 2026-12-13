# Specification: information-physics v0.1.0

**The Physics of Information Capital.** A zero-dependency, pure-Python protocol
and deterministic kernel for finite observation channels, identifiability,
Value of Information, vector Real-Value Accounts, and interop with the Exergy
Lab stack.

## 0. Scope and non-claims

This document specifies arithmetic over declared inputs. It does not specify a
measurement device, does not certify that any source is true, and does not
authorize spending. Every number carries a fidelity tier.

## 1. Conventions

- Canonical reference environment: `T0 = 20.0 C` (293.15 K). `25.0 C` (298.15 K)
  is used only when a chemical-exergy lookup table declares that basis.
- `1 MWh = 3600 MJ`; `S_gen [MJ/K] = X_dest [MWh] * 3600 / (sink_c + 273.15)`.
- Fidelity tiers: `F0` (source does not state the physical state), `F1`
  (declared, unverified), `F2` (declared with method), `F3` (independently
  verified).
- All probabilities are finite and non-negative; all channel rows sum to one
  within `1e-9`.
- All serialized artifacts are canonical JSON: sorted keys, compact separators,
  no non-finite floats.

## 2. Canonical serialization (`canonical.py`)

`canonical_json(value)` validates that every value is a finite float, string,
int, bool, None, or a list/dict of those, with string keys only, then serializes
with `sort_keys=True` and `separators=(",", ":")`.
`canonical_sha256(value)` hashes the UTF-8 bytes. `round_floats(value, digits)`
removes last-bit drift so digests stay stable across platforms.

## 3. Observation channels (`channels.py`)

An `ObservationChannel` is a row-stochastic matrix `M[world][signal] =
P(signal | world)` with an optional `cost`.

- `relative_entropy(p, q)` is `D(p || q)` in nats; it is `inf` when `p` assigns
  mass where `q` assigns none, and `relative_entropy_bits` divides by `ln 2`.
- `push_forward(distribution)` yields the signal law `M p`.
- `signal_support(worlds)` lists signals reachable with positive probability.
- `possible_worlds(signals)` lists worlds that could have produced them.
- `channel_projection(p, q, channel)` returns `ChannelProjection` with
  `full_kl_nats = D(p || q)`, `visible_kl_nats = D(Mp || Mq)`,
  `hidden_residual_nats = full - visible`,
  `information_retention_ratio = visible / full` (0 when `full` is 0), and
  `data_processing_inequality_holds = visible <= full + tolerance`.

**Data Processing Inequality.** For any channel `M`, `D(Mp || Mq) <= D(p || q)`.
An infinite divergence is reported as `impossible_kl_nats` (default `1e6`) so
results remain serializable; consumers compare against that sentinel.

## 4. Identification and Value of Information (`identification.py`)

Inputs: `WorldState(id, description, value, probability,
protected_requirement_met, exergy_destroyed_mwh)`, `ChannelSpec`,
`SignalLikelihood`, and a set of `ObservationChannel`s with one designated
current channel.

For each signal of the current channel the possible worlds form the identified
set; their values give the identified interval, and the claim status is
`supported` when the interval minimum clears the threshold, `not_supported` when
the maximum is below it, `inconclusive` when the interval straddles it, and
`unidentified` when the channel rules nothing out. The overall status is
`supported` / `not_supported` / `unidentified` only when every signal agrees, and
`inconclusive` otherwise.

`go_permitted` requires both a `supported` claim and a protected requirement that
holds in every possible world. A failed protected requirement can never be
outweighed by value.

Value of information uses the decision payoff `max(0, E[value])` when the
guardrail holds for the whole posterior, and `0` otherwise (no action is
permitted, so the payoff is the do-nothing baseline):

- `prior_expected_value` = payoff under the prior.
- `evpi` = expected payoff with a perfect channel minus the prior payoff.
- `evsi` = expected payoff under the current channel minus the prior payoff.
- `net_value_of_information` = `evsi - cost`.
- `ranked_measurements` lists every channel by descending net value, each with
  `net_gain_over_current_channel`.

## 5. Vector Real-Value Accounts (`accounts.py`)

`build_real_value_account` creates an account of type `asset_state`,
`service_flow`, `intervention_change` or `mechanism_impact` for one
`affected_party`, with dimensions `exergy_capacity_mwh_ex`,
`exergy_destruction_avoided_mwh_ex`, `entropy_avoided_mj_per_k`,
`material_circularity_mwh_ex`, `ecological_integrity`, `human_health_safety`,
`resilience_optionality`, `financial_cash_flow`.

**Non-compensatory rule.** `admissible` is true only when the protected
requirement is verified to hold (`True`), no protected dimension is negative,
and the fidelity is not `F0`. `False` and `None` are both inadmissible: an
unverified guardrail is not a passing guardrail, and no financial or exergy gain
can compensate a breach. `account_portfolio_summary` aggregates per party and
never blends dimensions into one scalar.

## 6. Exergy Lab interop (`exergy_bridge.py`, `exergy_voi.py`)

- `from_exergy_match(match)` builds an `intervention_change` account carrying
  `exergy_destruction_avoided_mwh_ex` (clamped at zero) and the equivalent
  `entropy_avoided_mj_per_k` at the declared sink.
- `from_exergy_ledger_record(record)` ingests an energy, material or biosphere
  row. A record with `temperature_basis = "not_stated"` or `fidelity_tier = "F0"`
  is mapped to an **unidentified** channel (a single `unresolved` signal) with a
  targeted `measurement_recommendation`; no temperature is invented.
- `value_of_exergy_information(worlds, current, candidates, sink_c=20.0)` prices
  channels in `MWh_ex`: the decision addresses one destruction mechanism per
  signal, so residual destruction is
  `E[sum_w p(w) x_w] - max_w p(w) x_w`. It reports the expected destruction,
  EVPI, EVSI, net VoI, the avoided entropy generation `MJ/K`, and channels
  ranked by net value.

## 7. Value Case passports (`passport.py`)

`export_value_case(...)` emits `information-physics/value-case/v1` with schema,
generator version, case id, title, accounts, identification, exergy value of
information, provenance, an explicit `scope_and_nonclaims` list, and a SHA-256
`digest` over the canonical rounded payload without the digest.
`verify_value_case(document)` recomputes the digest and reports `valid`,
`certifies_source_truth = False`, and `authorizes_spending = False`. A valid
passport proves the payload is unchanged, nothing more.

## 8. Interfaces

CLI (`information-physics`): `examples [name]`, `identify`, `account`,
`exergy-voi`, `bridge {match,ledger}`, `verify-case`, each accepting `--input`
(path or `-` for stdin) and `--json`.

MCP server (`information-physics-mcp`): line-delimited JSON-RPC 2.0 over stdio
implementing `initialize`, `notifications/initialized`, `ping`, `tools/list`,
`tools/call`, `resources/list` and `prompts/list`, exposing
`evaluate_channel_identification`, `compute_channel_projection`,
`build_real_value_account`, `value_of_exergy_information`, `verify_value_case`
and `list_worked_examples`.

## 9. Worked examples (`examples.py`)

Four illustrative cases with round, invented numbers: `wetland_preservation`,
`industrial_heat_pump_matching`, `copper_circularity`, `open_science_option`.
Each returns its channels, accounts, identification result, optional channel
projection, optional exergy VoI, and a verified Value Case passport.
