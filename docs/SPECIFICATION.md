# Specification: `information-physics` v1.2

**Information Physics** is a zero-dependency, pure-Python engine for **Evidence
Auditing, Two-Ledger Real-Value Accounting, Capture-Gap Integrity, and
Capital-Commitment Decisions**.

It stands on its own across finance, real assets, infrastructure, ecosystems,
policy, R&D, and industrial operations, and also serves as **Layer 5** of the
open-source Exergy Lab stack (10 curated read-only MCP tools; the full stack
has **60 domain tools + 2 router tools = 62 total**).

---

## 0. Scope, Non-Claims, and Engineering Invariants

1. **Zero runtime dependencies:** Only Python 3.9+ standard library modules may
   be imported under `src/information_physics/`. Every source module stays
   `<= 300` lines.
2. **Deterministic canonical JSON:** Sorted keys, compact separators, finite
   numbers only, and reproducible SHA-256 digests.
3. **Domain-agnostic core:** No energy-specific fields (`sink_c`, `MWh_ex`,
   `MJ/K`) appear inside the four core primitives. Open native units support
   any physical, ecological, human, operational, or financial domain.
   Thermodynamic helpers and Exergy Lab adapters live strictly in
   `exergy_bridge.py` and `_exergy_math.py`.
4. **Non-compensatory limits:** Financial gain or real upside never compensates
   a breached or unverified limit.
5. **Honest boundaries:** This package performs deterministic arithmetic over
   declared inputs. It does not certify source truth, causal validity, safety
   clearance, legal entitlement, or spending authority. An unsigned SHA-256
   passport digest only detects modification against an externally anchored or
   retained digest; self-reproduction proves `result == compute(input)`, not
   that `input` was true.

---

## 1. Unified Core Schema: Four Primitives

All six MCP tools, CLI commands, and Python entrypoints share four primitives
and three helper types. Unrecognized field names are rejected with
`ValidationError`; `facts`, `provenance`, and signal names are free-form.

### Helper Types

- **`LimitStatus`:** `"pass" | "breach" | "unverified"` (input parsers also
  accept JSON `true | false | null` and normalize to canonical strings).
- **`FidelityTier`:** `"F0" | "F1" | "F2" | "F3"` (`F0` = unobserved/unstated,
  `F1` = screening/unverified estimate, `F2` = declared with method/measurement,
  `F3` = independently verified).
- **`Quantity`:** Either a finite scalar `float` or a conservative interval
  `{"low": float, "high": float}` (`low <= high`, both finite). A scalar `x`
  normalizes to `[x, x]` during interval arithmetic.

### Primitive 1: `World`

A plausible physical, operational, legal, or economic state of the world.
Worlds describe state only; action-specific limit compliance lives on actions.

- `id` (required non-empty unique string)
- `label` (optional string)
- `probability` (optional finite `>= 0`). **All-or-nothing rule:** either EVERY
  world supplies `probability` (with positive sum, auto-normalized) or ALL
  worlds omit `probability` (uniform prior). Mixed supplied and omitted
  probabilities are rejected with `ValidationError`.
- `fidelity` (optional `FidelityTier`, default `"F0"`)
- `facts` (optional key-value mapping)
- **Continuous prior shorthand:** Any payload accepting `worlds` may instead
  provide `continuous_prior` (`normal`, `lognormal`, `triangular`, `uniform`,
  `n_quantiles`) which deterministically generates worlds `q1..qN` with numeric
  `facts.x`.

### Primitive 2: `Channel`

An observation, disclosure, report, sensor, inspection, audit, or bounded-
compute verification rung mapping worlds to observable signals.

- `id` (required non-empty unique string)
- `label` (optional string)
- `kind` (`"current" | "candidate" | "compute_rung"`, default `"candidate"`)
- `cost`: `{"amount": float >= 0, "currency": str, "resources": [{"metric": str, "amount": float, "unit": str}]}`
  (defaults to zero cost and empty `resources`; compute energy or material
  resources are declared in `resources` with open native units).
- `budget_units` (optional non-negative `int` for Resource-Bounded
  Identifiability compute ladders).
- `resolves_case_limits` (optional map, default `{}`): strictly opt-in
  declaration of external `case_limits` that this channel directly verifies:
  ```json
  {
    "<limit_name>": {
      "pass_probability": 0.90,
      "pass_signal": "permit_confirmed",
      "breach_signal": "permit_denied"
    }
  }
  ```
  An unrelated channel with empty `resolves_case_limits` can never clear a
  `case_limits` entry. Each named limit must appear in `case_limits` or
  `limit_verifications`, and a channel settles it only while it is
  `"unverified"`; a recorded `"pass"` or `"breach"` stands.
- `observes` (compiles to a validated row-stochastic matrix `M[world][signal]`):
  1. `{"mode": "blind"}` (`F0`: every world emits `"unresolved"` with prob `1.0`).
  2. `{"mode": "partition", "groups": {"<signal_label>": ["w1", "w2"], ...}}`:
     explicit named signal labels forming an exact partition of `worlds` (no
     missing world, no duplicate world, no empty group; reordering never
     changes signal meaning).
  3. `{"mode": "accuracy", "value": p}` (`p in [0, 1]`, symmetric noisy sensor).
  4. `{"mode": "matrix", "matrix": {world_id: {signal_id: prob}}}` (each row
     sums to `1.0` within `1e-9`).

### Primitive 3: `ValueVector`

The atomic Two-Ledger Real-Value record, keeping financial capture, native-unit
real consequences, affected parties, and limits permanently separate.

- `party` (required non-empty string, e.g. `"lender"`, `"operator"`,
  `"local_community"`, `"watershed_ecosystem"`)
- `kind` (`"stock" | "flow" | "change"`, default `"change"`): prevents
  double-counting standing capacity (`stock`), recurring services (`flow`), and
  incremental causal deltas (`change`).
- `baseline` (optional counterfactual description)
- `period` (optional string; when omitted on a `decision_party` `change` vector,
  inherits `case.horizon`)
- `capture` (optional): `{"amount": Quantity, "currency": str, "mechanism": str, "basis": str | null}`
- `real` (optional list): `[{"metric": str, "amount": Quantity, "unit": str, "fidelity": FidelityTier, "direction": "higher_is_better" | "lower_is_better" | "neutral"}]`.
  Never blended across units; never assigned invented shadow prices.
- `limits` (optional map `{limit_name: LimitStatus}`)
- `notes` (optional list of strings)

### Primitive 4: `Case`

The unified problem object consumed by `evaluate_case`, `allocate_portfolio`,
and `seal_passport`.

- `id` (required string), `title` (optional string), `currency` (default `"USD"`),
  `horizon` (default `"project"`), `decision_party` (default `"decision_maker"`;
  **required** when `actions` reference more than one party).
- `case_limits` (optional `{limit_name: LimitStatus}`): case-wide external
  prerequisites gating all non-baseline actions.
- `limit_policies` (optional `{limit_name: {"max_breach_probability": float}}`):
  per-limit breach probability ceiling in `[0.0, 1.0)`. **Default is strictly
  `0.0`** (zero-tolerance veto). Any non-zero tolerance and computed residual
  `posterior_breach_probability` are printed verbatim in `decision_record.display`.
- `assumptions` (optional list of strings): values assumed rather than measured,
  printed under "Assumed, not measured" in `decision_record.display`.
- `worlds` (or `continuous_prior`), `current_channel` (defaults to `"blind"`),
  `candidate_channels` (optional list).
- `observations` (optional list of `{"channel_id": str, "signal": str}`):
  applies exact Bayes updating over the declared channel. Zero-likelihood
  contradictions (`P(signal) == 0`) raise `EvidenceContradictionError`.
- `limit_verifications` (optional list of `{"limit": str, "status": "pass" | "breach", "evidence": str}`):
  explicit recorded verifications updating named `case_limits` on follow-up.
- `actions` (required non-empty list):
  - `id`, `label`, `is_baseline` (default `false`; only a zero-capital,
    zero-change baseline is exempt from intervention blocks), `capital` (`>= 0`),
    `limits` (action-wide limits), `limits_by_world` (optional `{world_id: {limit: LimitStatus}}`),
    `outcomes_by_world` (`{world_id: [ValueVector, ...]}`), OR
    `parametric_outcomes` (for `continuous_prior` worlds: `capture_intercept`,
    `capture_slope`, `real` linear specs, and `limit_rules` on `facts.x`).

### Net Financial Objective & Interval Decision Rules

1. **Objective scope:** Only `ValueVector`s with `party == case.decision_party`,
   `kind == "change"`, and `capture.currency == case.currency` contribute to an
   action's financial objective. Mismatched `period` values on such vectors
   raise `ValidationError`. All `"stock"`/`"flow"` vectors, other parties'
   `capture`, and all `real` entries are preserved in `two_ledger_accounts`.
2. **Admissibility under posterior `P(· | signal)`:** For each limit `L` on
   action `a`:
   - Any `"unverified"` status on `case_limits`, `action.limits`, or `(a, w)`
     with `P(w | signal) > 0` hard-blocks `a`.
   - If any world declares `L` for `a`, a world with `P(w | signal) > 0` that
     omits it counts as `"unverified"`, unless `action.limits` or `case_limits`
     declares `L` as `"pass"`.
   - Otherwise `p_breach(a, L | signal) = sum_{w : L(a, w) == "breach"} P(w | signal)`
     must satisfy `p_breach <= max_breach_probability(L)`.
3. **Interval `capture.amount`:**
   - In `evaluate_case`, intervals propagate exactly as `[net_low, net_high]`.
     A single verdict/recommendation is emitted only when it strictly dominates
     every rival across the entire interval box (`net_low >= rival.net_high`
     with `interval_status: "invariant"`); otherwise `verdict` is
     `"indeterminate_interval"` naming both pessimistic (`low`) and optimistic
     (`high`) winners.
   - In `allocate_portfolio`, `decision_party` `capture.amount` must be a point
     scalar (intervals raise `ValidationError`).

---

## 2. The 10 Curated Read-Only MCP Tools

`information-physics-mcp` exposes exactly **10 read-only tools** (giving the
4-server Exergy Lab stack **60 domain tools + 2 router tools = 62**),
preserving `McpSession`, `TOOLS`, `handle_request`, `SERVER_NAME`, and `main`.

| # | MCP Tool | Role |
| :-: | :--- | :--- |
| 1 | `audit_evidence` | Channel blindness (`completely_hidden_pairs` with `TV == 0` and `insufficiently_separated_pairs` under `limit_policies`/claim thresholds), DPI bits, claim identification, and Resource-Bounded Identifiability (`B*` + `monotone_evsi_verified`). |
| 2 | `evaluate_case` | Unified Bayesian decision gate (including `observations` & `limit_verifications`): Blindness Audit, Two-Ledger per-party accounts, Commitment Verdict (`commit_now` \| `upgrade_channel` \| `do_not_commit` \| `blocked_by_limit` \| `indeterminate_interval`), signal playbook, exact `channel_cost_ceilings`, `minimax_regret`, `value_if_passed` (single and joint), and mandatory `decision_record.display`. |
| 3 | `price_measurement` | Input `{case, channel_id?}`. Returns the `[low, high]` break-even price of one candidate channel: listed cost plus its value after cost, measured against the best action available without any check. A channel whose signals can leave no admissible action, or an undecided one, gets no price. |
| 4 | `rank_measurements` | Input `{case}`. Every candidate channel ordered by the low estimate of value after cost (ties as in `evaluate_case`), each with its break-even price. |
| 5 | `allocate_portfolio` | Exact Branch-and-Bound Multiple-Choice Knapsack (MCKP) capital & measurement allocator supported by Lean 4 machine-checked supporting lemmas (`dominance_pruning_exact`, `relaxation_certificate_exact`, `voc_nonnegative`), with Bienstock `max_projects` cap, `expected` vs `worst_case_peak` capital, multi-period `periods` (discounting financial NPV only; never discounting physical `real` totals), VoC gain vs greedy, and automatic limit quarantine. |
| 6 | `audit_capture_gap` | Conservative interval Capture Gap (`[capture_low - attributed_high, capture_high - attributed_low]`) with explicit `gap_blockers` when unit, period, monetary basis, evidence, or exclusivity do not match (unstated fidelity is `F0`, and both sides need `exclusivity_verified: true`; the consequence and every claim need a period), plus conservative Attribution Closure (`overissued` iff `S_low > W_high`; `within_consequence` iff `S_high <= W_low`; `possible_overissuance` otherwise). |
| 7 | `value_exergy_match` | Input `{match}` -> `{kind: "value_vector", value_vector}`, or `{ledger_record, exergy_price_per_mwh, retrofit_capital, sensor_cost, sink_c?, currency?}` -> `{kind: "case", case}`. A record with no source temperature stays `F0` and blind. |
| 8 | `render_decision_brief` | Input `{payload, format?}` -> `{format, content}`. `payload` is an `evaluate_case`, `allocate_portfolio` or `audit_capture_gap` result, or a passport sealing one; `format` is `markdown` (default) or `html`. |
| 9 | `seal_passport` | Computes or verifies `result == compute(kind, input)` and seals `(kind, input, result, parent_passport_digest)` into a canonical v2 SHA-256 Real-Value Passport. Stores the exact input it computed from, with whole numbers written as integers so a JSON client cannot change the digest. Rejects forged or mismatched results. |
| 10 | `verify_passport` | Checks `digest_valid`, re-executes `input` to verify `reproduced: true/false`, checks `parent_chain_valid` when `parent_passport` is supplied, and returns explicit scope and non-claims (supports v2 and legacy v1 read verification). |

---

## 3. Exergy Lab Companion Bridge (`exergy_bridge.py`)

All thermodynamic helpers remain pure stdlib and live exclusively in
`exergy_bridge.py` and `_exergy_math.py`:
- Canonical `T0 = 20.0 C` (293.15 K), `entropy_from_exergy(mwh_ex, sink_c)`,
  `exergy_cost_from_currency(cost, exergy_price)`, and `breakeven_exergy_price`.
- `from_exergy_match(match)` -> `ValueVector` (unstated fidelity is `F0`). Reads
  `exergy_destruction_avoided_mwh`, Exergy Ledger's `match_symbiosis` field
  `exergy_destroyed_avoided_mwh`, or before/after destruction.
- `from_exergy_ledger_record(record, exergy_price_per_mwh=, retrofit_capital=, sensor_cost=)`
  -> `Case`. Reads energy from `thermal_energy_mwh`, `energy_mwh`, or
  `exergy_destroyed_mwh`. A record with no source temperature stays `F0` and
  `"blind"`.
- `from_imperative_result(result)` -> `Case`. Needs capex, gross savings,
  avoided exergy, and audit cost; a missing `permit_status` stays `"unverified"`.

Adapters list every value they assume in the case's `assumptions`.

---

## 4. Migration Table (`v0.4.1` -> `v1.1.0`)

`v1.1.0` is a clean break with no legacy shims.

| `v0.4.1` MCP Tool / Concept | `v1.1.0` Replacement |
| :--- | :--- |
| `compute_channel_projection` | `audit_evidence` (`compare_distributions`) |
| `evaluate_channel_identification` | `audit_evidence` (`claim`) |
| `evaluate_resource_bounded_identifiability` | `audit_evidence` (`candidate_channels` with `budget_units` + `authorized_budget_units`) |
| `evaluate_decision_policy` | `evaluate_case` |
| `price_measurement` | `evaluate_case` (or `exergy_bridge.exergy_measurement_case(...)` -> `evaluate_case`); `v1.2.0` adds a new `price_measurement` with a `{case, channel_id}` input |
| `build_real_value_account` | `ValueVector` inside `evaluate_case` / Python `parse_value_vector` / CLI `ledger` |
| `allocate_decision_portfolio` | `allocate_portfolio` |
| `rank_measurement_portfolio` | `allocate_portfolio` |
| `export_value_case` | `seal_passport` |
| `verify_value_case` | `verify_passport` |
| *(new in public MIT core)* | `audit_capture_gap` |

---

## 5. Planned Extensions (Not Yet Included)

1. **`shared_channels` in `allocate_portfolio`:** Cross-case shared diligence checks paying cost once across linked cases inside exact MCKP.
2. **Exact connected `prior_flip_bounds`:** Breakpoint enumeration across all piecewise-linear kinks and pairwise intersections of `V_blind(t)` and `EVSI_c(t)` returning the exact connected `[p_min, p_max]` around the current prior plus `disconnected_regimes_exist`.
