# Research Lane: Computational Complexity in Information Physics

This directory separates **Product-Lane** capabilities (deterministic, formally proved, zero-dependency, empirically validated) from **Research-Lane** hypotheses (asymptotic, conjectural, or physically non-material at industrial scale).

Nothing in `research/` is imported by `src/information_physics/`. Every source module in `src/information_physics/` remains pure Python stdlib with zero third-party runtime dependencies.

---

## 1. Product Lane vs. Research Lane Triage

Following independent evaluation across three isolated research tracks with Devil's Advocacy, **Lean 4.36.0** machine-checked proofs, and **Wolfram Engine 15.0** symbolic and exact-ILP oracle benchmarks, only mechanisms that passed both formal soundness and pre-registered quantitative falsification entered `src/information_physics/`:

| Mechanism | Lane | Decision Basis |
| :--- | :--- | :--- |
| **Exact Multiple-Choice Knapsack (MCKP) + Bienstock Cardinality Cap (`max_deployments`) + Value of Computation (`VoC`)** (`_portfolio_opt.py`, `_portfolio_voc.py`, `_portfolio.py`) | **Product Lane** | Passed pre-registered `> 20%` VoC falsification bar across all 3 exact-ILP regimes in Wolfram Engine 15.0 (**+26.9% to +59.7% median net VoI gain** over per-asset top-1 density greedy). Dominance pruning and B&B optimality certificates proved in Lean 4. |
| **Resource-Bounded Identifiability (`RBI`)** (`complexity.py`, `_complexity_io.py`, CLI `rbi`, MCP `evaluate_resource_bounded_identifiability`) | **Product Lane** | A fixed deterministic anytime verifier at integer node budget `B` is a genuine observation channel `C0(B)`. Monotone EVSI and guardrail refinement proved in Lean 4; unidentified within authorized compute enforces non-compensatory `admissible = False`. Compute energy accounted in real measured `MWh_ex` and `MJ/K`. |
| **Market Efficiency as `P vs NP` / Intrinsic Computational KL / Lemon Premiums** (Maymin 2011/2026; Arora et al. 2010/2011; Zuckerman 2011) | **Research Lane** | Relies on unproved worst-case/average-case cryptographic assumptions (Planted Dense Subgraph, `P != NP`) and uncomputable intrinsic circuit bounds. Retained as theoretical motivation, never claimed as a computed market metric. |
| **HILL Pseudoentropy & Algorithmic Complexity / Logical Depth** (Brandouy–Delahaye–Ma 2015; Braverman–Pasricha 2014) | **Research Lane** | Computationally indistinguishable distributions depend on adversary circuit class; Kolmogorov complexity is uncomputable. Do not ship heuristic compression ratios as thermodynamic entropy. |
| **Landauer Bit-Erasure Energy Savings (`k_B T_0 ln 2`)** | **Research Lane** | Verified symbolically in Wolfram Engine 15.0: at `T_0 = 293.15 K`, `k_B T_0 ln(2) = 2.80542e-21 J/bit` (`1.28323e30` Landauer bits per `MWh`), which is **`2.50e8x` smaller** than real CMOS switching (`~0.7 pJ/op`) and `> 10^15x` below industrial `MWh_ex` flows. Real measured compute energy (`MWh_ex` / `MJ/K`), not Landauer bits, is the material engineering quantity. |

---

## 2. Lean 4 Formal Proofs (`research/lean/InformationPhysicsProofs.lean`)

Verified with **Lean 4.36.0** (`lean research/lean/InformationPhysicsProofs.lean`, exit `0`, **0 errors, 0 `sorry`**):

1. `dominance_pruning_exact`: Replacing any dominated option `(c_b, v_b)` within an asset class by a dominating option `(c_a, v_a)` (`c_a <= c_b`, `v_a >= v_b`) preserves budget feasibility and cannot decrease portfolio value.
2. `relaxation_certificate_exact`: Any feasible incumbent whose value equals a valid relaxation upper bound is globally optimal over all feasible portfolios.
3. `monotone_refinement_payoff_nondecreasing`: If anytime verifier `C0(B_2)` refines `C0(B_1)` (`B_1 <= B_2`), expected decision value satisfies `EVSI(B_1) <= EVSI(B_2) <= EVPI`.
4. `monotone_refinement_guardrail_nondecreasing`: Monotone refinement never degrades protected-world separation.
5. `f0_never_admissible` & `breached_or_unverified_guardrail_veto`: Non-compensatory accounting axioms (`F0` or any breached/unverified guardrail enforces `admissible = false` regardless of positive cash flow).
6. `voc_nonnegative`: Exact optimization over a superset containing the baseline heuristic yields `VoC >= 0`.

---

## 3. Wolfram Engine 15.0 Symbolic & Exact-ILP Receipts (`research/wolfram/verify_complexity_and_voi.wls`)

Verified with **Wolfram Engine 15.0.0** (`wolframscript -file research/wolfram/verify_complexity_and_voi.wls`, exit `0`, ~4.0 s):

- **W1 (Thermodynamic vs. Compute Scale)**:
  - `k_B * T_0 * ln(2)` at `T_0 = 293.15 K`: `2.80542e-21 J/bit`
  - Landauer bits per `MWh`: `1.28323e30 bits/MWh`
  - Ratio (`0.7 pJ` CMOS op / Landauer): `2.49517e8`
- **W2 (Random Garbling Audit)**:
  - 500 random 3-world Markov garblings: **0 Data Processing Inequality violations**, **0 Blackwell VoI violations**.
- **W3 (Exact ILP Oracle VoC Falsification Benchmark — 8 assets x 3 sensors, 20 trials per regime)**:

| Regime | Mean `V0` (Top-1 Greedy) | Mean `V1` (Exact Top-1) | Mean `V3` (Exact MCKP) | Median Relative VoC | Mean Ordering Gain (`V1-V0`) | Mean Multi-Choice Gain (`V3-V1`) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `weakly_correlated` | `$29,540` | `$31,058` | `$38,326` | **+30.7%** | `$1,518` | `$7,268` |
| `strongly_correlated` | `$26,445` | `$29,169` | `$34,188` | **+26.9%** | `$2,724` | `$5,018` |
| `multi_tier_industrial` | `$18,870` | `$19,184` | `$30,497` | **+59.7%** | `$314` | `$11,314` |

The largest real-world driver of Value of Computation is the **multi-choice option gain (`V3 - V1`)**: choosing an 85%-accurate `$1,500` IoT tier across four blind streams instead of burning the entire budget on one 100%-accurate flagship audit.

---

## 4. Literature Grounding

- **Maymin (2010/2011; 2026)** — Markets and computational complexity (`P vs NP` framing; kept in Research Lane).
- **Bossaerts, Murawski & Yadav (2017–2024)** — Combinatorial hardness and human/algorithmic instance-complexity effects in knapsack/portfolio decisions (motivates exact MCKP + VoC audit).
- **Hasanhodzic, Lo & Viola (2009)** — Computational view of market efficiency and bounded observers.
- **Bienstock (1996); Gondauri (2026)** — Cardinality-constrained portfolio optimization (`max_deployments` in `rank_measurement_portfolio`).
- **Pisinger (1995/1997); Sinha & Zoltners (1979)** — Exact MCKP intra-class dominance pruning and LP-concave upper bounds.
- **Arora, Barak, Brunnermeier & Ge (2010/2011); Zuckerman (2011)** — Computational complexity and information asymmetry in derivatives/structured assets (motivates Resource-Bounded Identifiability gate; cryptographic lemon premiums kept in Research Lane).
- **Braverman & Pasricha (2014); Brandouy, Delahaye & Ma (2015)** — Algorithmic complexity and bounded-resource information (Research Lane).
