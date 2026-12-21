# Information Physics

[![CI](https://github.com/cdimurro/information-physics/actions/workflows/ci.yml/badge.svg)](https://github.com/cdimurro/information-physics/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/information-physics.svg)](https://pypi.org/project/information-physics/)
[![Python](https://img.shields.io/pypi/pyversions/information-physics.svg)](https://pypi.org/project/information-physics/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MCP Registry](https://img.shields.io/badge/MCP_Registry-io.github.cdimurro%2Finformation--physics-blue)](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.cdimurro%2Finformation-physics)
[![M8ven Score](https://m8ven.ai/badge/mcp/cdimurro/information-physics)](https://m8ven.ai/mcp/cdimurro/information-physics?s=readme)
[![Glama MCP](https://glama.ai/mcp/servers/cdimurro/information-physics/badge)](https://glama.ai/mcp/servers/cdimurro/information-physics)

**Value physical-economic outcomes under partial information, price missing data (`F0`), and keep safety, environmental, and health limits separate from dollars.**

*Layer 5 of the open-source [Exergy Lab](https://github.com/cdimurro/exergy-lab) stack. Built for scientists, engineers, and coding agents working with incomplete observations: quantify what missing data costs in `MWh_ex`, `MJ/K`, bits, and currency; compare options and pre-commitment checks before spending capital; and seal non-compensatory multi-party accounts into SHA-256 Value Case passports.*

[Quickstart](#quickstart-in-60-seconds) ·
[Capital Allocation](#2-allocate-a-real-capital-budget-across-projects-exact-mckp) ·
[Measurement Economics & RBI](#measurement-economics--resource-bounded-identifiability) ·
[Non-Compensatory Accounting](#non-compensatory-physical-economic-accounting) ·
[MCP Setup for AI Agents](#use-with-ai-agents-mcp) ·
[Exergy Lab Stack](#one-product-stack)

---

## Why Information Physics?

Physics engines (`quantity-and-quality`, `exergy-ledger`, `exergy-imperative`) tell an engineer or AI agent how much exergy a facility wastes once its operating state is known. Financial spreadsheets compute NPV once you assume the forecast is right. **Real-world decisions happen before you know which physical state you are in.**

An operator, investor, or autonomous agent facing real capital choices always has to answer four coupled questions:

1. **What action should we take right now, or what single check should we run before committing capital?** (`evaluate_decision_policy` / `information-physics policy`)
   Compare competing real-world actions (retrofits, equipment sizes, operating modes, acquisitions, or doing nothing), each with its own capital outlay, state-dependent cash flows, thermodynamic impact (`MWh_ex`, `MJ/K`), affected-party externalities, and non-compensatory guardrails. Decide cleanly between **`act_now`**, **`check_first`** (returning the exact contingency action for every possible test signal), **`do_not_act`**, or **`blocked_by_guardrail`**.
2. **How should we allocate a fixed capital budget across multiple projects?** (`allocate_decision_portfolio` / `information-physics allocate`)
   Jointly optimize across every project's admissible `act_now` tiers **and** `check_first` contingency playbooks using an exact **Multiple-Choice Knapsack Problem (MCKP)** solver (with optional `--max-projects` cap and `expected` vs. `worst_case_peak` capital basis), certifying optimality and quantifying the exact dollar & exergy gain over greedy ranking.
3. **What is missing physical data (`F0`) costing us, and which sensor or compute budget pays for itself?** (`price_measurement`, `rank_measurement_portfolio`, `evaluate_resource_bounded_identifiability`)
   Quantify hidden information (`bits` via the Data Processing Inequality), avoidable exergy destruction (`MWh_ex`), entropy generation (`MJ/K` at canonical $T_0 = 20^\circ\text{C}$), sensor ROI/payback, and minimum verification compute budget `B*`.
4. **How do we prevent cash ROI from overriding safety, permits, or unmeasured physics?** (`RealValueAccount`, `export_value_case`)
   Record every decision in a **Non-Compensatory Physical-Economic Account** with named `guardrails`, per-party separation, explicit `F0`–`F3` fidelity tiers, and tamper-evident SHA-256 **Value Case passports**. No financial upside can ever compensate a breached or unverified guardrail.

```text
Exergy Lab Physics & Data (quantity-and-quality + exergy-ledger + exergy-imperative)
  -> Uncertain Physical Worlds + Competing Capital Actions + Candidate Checks/Sensors + Hard Guardrails
  -> Decision Policy Engine: act_now | check_first (+ signal-by-signal playbook) | do_not_act | blocked
  -> Exact MCKP Capital Allocator: joint act_now + check_first portfolio under $ budget & project cap
  -> Non-Compensatory Physical-Economic Accounts (per party) + SHA-256 Value Case Passport & Memo
```

## Install

```bash
# Standalone library, CLI, and MCP server (pure Python 3.9+, zero runtime dependencies)
pip install information-physics

# Or install the complete 5-layer Exergy Lab stack in one command
pip install exergy-lab

# Or launch the MCP server directly with zero install via uvx
uvx --from information-physics information-physics-mcp
```

Verify your setup:

```bash
information-physics doctor
```

## Quickstart in 60 Seconds

### 1. Decide what real-world action to take before spending capital (`policy`)

```bash
information-physics policy --input examples/heat_pump_decision_policy.json
```

Actual output:

```text
Industrial boiler heat-pump vs. economizer retrofit (steam-retrofit-decision)
VERDICT: CHECK FIRST: run 'header_thermocouple_audit' (cost 2,200.00 USD) before committing capital; expected net value +114,550.00 USD (+60,800.00 USD over acting now, 216.2 MWh_ex avoided).
Expected net = +114,550.00 USD | expected capital = 105,450.00 USD (peak 152,200.00 USD) | avoided = 216.2 MWh_ex (2656 MJ/K)
Contingency playbook after running 'header_thermocouple_audit':
  - If signal == 'steam_180C' (45.0%): execute 'install_heat_pump' (net=+170,000.00 USD, avoided=310 MWh_ex)
  - If signal == 'steam_260C' (35.0%): execute 'install_economizer' (net=+75,000.00 USD, avoided=145 MWh_ex)
  - If signal == 'steam_340C' (20.0%): execute 'install_economizer' (net=+70,000.00 USD, avoided=130 MWh_ex)
Acting blind now: install_economizer (net=+53,750.00 USD, downside=+30,000.00 USD) | EVPI = 63,000.00 USD
Disqualified right now (guardrail cannot be traded off for cash):
  [BLOCKED] install_heat_pump: world 'steam_340C' guardrail breached: 'compressor_discharge_limit'
```

Installing the `$150,000` heat pump blind is **disqualified** because if the unmeasured steam header is actually `340 C`, it breaches `compressor_discharge_limit`. Running the `$2,200` thermocouple audit first unlocks **`+$60,800` in additional expected net value** (`+$114,550` vs. `+$53,750`) and gives the operator an exact, safe signal-by-signal playbook before committing capital.

### 2. Allocate a real capital budget across projects (exact MCKP)

```bash
information-physics allocate --input examples/facility_capital_allocation.json
```

Actual output:

```text
Decision Portfolio Capital Allocation (budget = 250,000.00 USD, basis = expected)
Allocated: 240,450.00 USD -> expected net = +280,800.00 USD, avoided = 556.8 MWh_ex (6837 MJ/K)
Funded decisions:
  1. boiler-retrofit [check_first] -> check:header_thermocouple_audit: capital=105,450.00 USD, net=+114,550.00 USD, avoided=216.2 MWh_ex
  2. cooling-loop-upgrade [act_now] -> smart_bypass_valves: capital=75,000.00 USD, net=+92,000.00 USD, avoided=192 MWh_ex
  3. scrap-preheater [act_now] -> waste_heat_preheater: capital=60,000.00 USD, net=+74,250.00 USD, avoided=148.5 MWh_ex
Optimizer (exact_mckp, certified optimal, nodes=2): gain vs top-1 greedy = +92,000.00 USD (+192 MWh_ex)
Quarantined (guardrail blocked):
  [BLOCKED] unpermitted-flare-turbine: Unpermitted high-pressure flare expander
```

Across 4 competing industrial projects and a `$250,000` capital cap, `allocate_decision_portfolio` jointly considers both `act_now` tiers and `check_first` contingency playbooks inside the exact MCKP solver, unlocking **`+$92,000` (`+192 MWh_ex`) over top-1 greedy** while quarantining `unpermitted-flare-turbine` automatically. Pass `--capital-basis worst_case_peak` to budget against peak conditional capex instead of expected capital, or `--max-projects K` to enforce an execution-bandwidth cap.

### 3. Run the closed-loop decision engine in Python

```python
from information_physics import (
    DecisionOption,
    WorldState,
    evaluate_decision_policy,
    sensor_channel,
)

worlds = [
    WorldState("steam_180C", "saturated 180 C header", 0.0, 0.45),
    WorldState("steam_260C", "superheated 260 C header", 0.0, 0.35),
    WorldState("steam_340C", "superheated 340 C header", 0.0, 0.20),
]

options = [
    DecisionOption(
        id="install_heat_pump",
        label="Install industrial high-temp heat pump",
        upfront_cost_currency=150_000.0,
        financial_payoff_by_world={
            "steam_180C": 320_000.0,
            "steam_260C": 185_000.0,
            "steam_340C": 90_000.0,
        },
        exergy_avoided_by_world={"steam_180C": 310.0, "steam_260C": 160.0, "steam_340C": 40.0},
        guardrails_by_world={
            "steam_180C": {"compressor_discharge_limit": True},
            "steam_260C": {"compressor_discharge_limit": True},
            "steam_340C": {"compressor_discharge_limit": False},
        },
    ),
    DecisionOption(
        id="install_economizer",
        label="Install condensing flue economizer",
        upfront_cost_currency=65_000.0,
        financial_payoff_by_world={
            "steam_180C": 95_000.0,
            "steam_260C": 140_000.0,
            "steam_340C": 135_000.0,
        },
        exergy_avoided_by_world={"steam_180C": 80.0, "steam_260C": 145.0, "steam_340C": 130.0},
        guardrails={"compressor_discharge_limit": True},
    ),
    DecisionOption(
        id="do_nothing",
        label="Keep current boiler operation",
        upfront_cost_currency=0.0,
        financial_payoff_by_world={"steam_180C": 0.0, "steam_260C": 0.0, "steam_340C": 0.0},
        is_safe_fallback=True,
    ),
]

policy = evaluate_decision_policy(
    case_id="steam-retrofit-decision",
    title="Boiler heat-pump vs. economizer retrofit",
    worlds=worlds,
    options=options,
    checks=[sensor_channel("header_thermocouple_audit", worlds, accuracy=1.0, cost=2_200.0)],
    currency="USD",
)

print(policy.verdict)  # "check_first"
print(policy.summary)  # plain-English verdict + net value + avoided MWh_ex
print(policy.recommended_playbook)  # exact signal -> action mapping
```

Run `python examples/quickstart.py` for the full 4-step walkthrough (single decision policy, multi-project capital allocation, `F0` measurement pricing, and SHA-256 passport verification).

Decision guardrails are independent vetoes. A failed or unknown world protection
blocks interventions in every signal branch that can still contain the world,
even if an option supplies an empty or passing check map. A check can distinguish
worlds, not waive a requirement. An approved mitigation needs a revised,
reviewed model of the post-mitigation worlds and explicit passing evidence for
the applicable protections; the current input has no mitigation override.
Use the safe-fallback flag only for a no-change baseline, not a project.

---

## Measurement Economics & Resource-Bounded Identifiability

When you specifically want to price `F0` data blindness, allocate a dedicated telemetry/sensor budget, or audit whether a claim is identifiable within a finite compute budget, the standalone measurement and complexity primitives remain first-class:

### Price `F0` blindness and sensor ROI (`measure`)

```bash
information-physics measure --input examples/steam_sensor_economics.json
```

```text
Industrial boiler steam header telemetry (steam-header-telemetry)
Blindness cost (F0 nameplate_only): 71.25 MWh_ex | 875 MJ/K | 7,837.50 USD (hidden info = 1.32 bits)
Ranked measurements:
  1. header_thermocouple [deploy]: net_VoI=+5,645.62 USD, cost=1,800.00 USD, avoided=67.69 MWh_ex, ROI=4.14x, payback=0.24 annual, break-even=26.59 USD/MWh_ex
  2. ultrasonic_flow_audit [skip_negative_net_voi]: net_VoI=-4,662.50 USD, cost=12,500.00 USD, avoided=71.25 MWh_ex, ROI=0.63x, payback=1.59 annual, break-even=175.44 USD/MWh_ex
```

### Allocate a dedicated measurement budget (`budget`)

```bash
information-physics budget --input examples/plant_measurement_budget.json --budget 10000
```

Solves the exact MCKP (with optional Bienstock `--max-deployments` cap) and reports the exact **Value of Computation (`VoC`)** unlocked over top-1 density greedy (`+$2,005.00 USD`, `+45.4 MWh_ex` on the worked plant example) while quarantining guardrail-blocked streams.

### Gate computationally bounded claims (`rbi`)

```bash
information-physics rbi --input examples/resource_bounded_verification.json
```

Evaluates anytime verification channel ladders `C0(B)` across integer compute budgets, reports minimum identifying budget `B*`, computational gap (`EVPI - EVSI`), real measured compute energy (`MWh_ex`, `MJ/K`), and net `VoC`, and forces `admissible = False` whenever `authorized_budget_units < B*`.

See [`research/README.md`](research/README.md) for the **Lean 4** formal proofs (7 theorems, 0 errors, 0 `sorry`) and **Wolfram Engine 15.0** symbolic & exact-ILP benchmark receipts separating the verified Product Lane from the Research Lane.

---

## Non-Compensatory Physical-Economic Accounting

Standard ESG scores, blended ROI metrics, and single-number NPVs collapse money, physical thermodynamics, and safety into one scalar. Once collapsed, extra dollars can silently mask a breached physical limit or unmeasured `F0` risk.

`information-physics` enforces strict vector separation across every decision and measurement account:

| Accounting Column | Native Units | Rule Enforced by `RealValueAccount` |
| :--- | :--- | :--- |
| **Priced Financial Capture** | Explicit `currency` (`USD`, `EUR`, ...) | Kept strictly separate from physical units; never summed with `MWh_ex` or `MJ/K`. |
| **Quantified Unpriced Physics** | `MWh_ex`, `MJ/K`, `material_circularity_mwh_ex` | Reported in real thermodynamic units without inventing fake shadow prices. |
| **Named Non-Compensatory Guardrails** | `guardrails={name: True \| False \| None}` | Any `False` (breached) or `None` (unverified) limit sets `admissible = False` regardless of dollar ROI. |
| **Fidelity Tier (`F0`–`F3`)** | `F0` (unstated) to `F3` (verified) | `F0` is explicitly flagged as unobserved (`admissible = False`), never treated as zero. |
| **Affected Party** | Per-party vectors (`account_portfolio_summary`) | Gains to an operator never cancel harms, emissions, or covenant breaches on a lender, grid, or community. |

Every case can be sealed into a canonical, tamper-evident **SHA-256 Value Case Passport** (`export_value_case` / `verify_value_case`) with explicit scope and non-claims (hashes verify arithmetic integrity, not source truth or spending authority), or rendered to a standalone HTML/Markdown executive memo via `information-physics report`.

---

## Worked Examples

Flagship decision-engine JSON inputs in `examples/`:
- `examples/heat_pump_decision_policy.json` — multi-action steam retrofit policy (`act_now` vs. `check_first` contingency playbook + compressor discharge guardrail veto)
- `examples/facility_capital_allocation.json` — 4-project `$250k` capital allocation combining `check_first` + `act_now` tiers + guardrail quarantine
- `examples/steam_sensor_economics.json`, `examples/plant_measurement_budget.json`, `examples/resource_bounded_verification.json`

Plus seven built-in illustrative cases (`information-physics examples <case_id>`): `industrial_heat_pump_matching`, `data_center_cooling_telemetry`, `copper_circularity`, `commodity_grade_pricing`, `facility_acquisition_diligence`, `wetland_preservation`, and `open_science_option`. See [`docs/worked-examples.md`](docs/worked-examples.md).

---

## Use With AI Agents (MCP)

`information-physics-mcp` exposes **10 curated, read-only, zero-dependency tools** over stdio JSON-RPC (keeping the full 4-server Exergy Lab stack at **60 tools exact**: `14 + 21 + 15 + 10`) with complete nested JSON Schemas, `readOnlyHint` annotations, and `initialize` workflow instructions.

### Quick Setup (All 4 Exergy Lab Servers + 60 Tools + Agent Skill)

```bash
pip install exergy-lab
exergy-lab
```

Or configure `information-physics` standalone in Claude Desktop / Cursor / Windsurf:

```json
{
  "mcpServers": {
    "information-physics": {
      "command": "uvx",
      "args": ["--from", "information-physics", "information-physics-mcp"]
    }
  }
}
```

### MCP Tool Reference (10 Curated Read-Only Tools)

| Tool | Role |
| :--- | :--- |
| **`evaluate_decision_policy`** | **Primary**: Decide `act_now`, `check_first` (+ exact signal-by-signal playbook), `do_not_act`, or `blocked_by_guardrail` across competing actions |
| **`allocate_decision_portfolio`** | **Primary**: Jointly allocate a real capital budget across projects' `act_now` tiers and `check_first` playbooks via exact MCKP |
| `price_measurement` | Quantify `F0` blindness cost (`MWh_ex`, `MJ/K`, `bits`, `$`), sensor ROI/payback/break-even, and accounts |
| `rank_measurement_portfolio` | Exact MCKP measurement-budget allocator with `max_deployments`, Value of Computation (`VoC`), and guardrail quarantine |
| `evaluate_resource_bounded_identifiability` | Audit claim & guardrail identifiability across integer compute budgets (`B*`), real compute `MWh_ex`, and net `VoC` |
| `evaluate_channel_identification` | General claim identifiability, `go_permitted` gate, `EVPI`/`EVSI`, and ranked next measurements |
| `compute_channel_projection` | Data Processing Inequality audit (`visible_kl` vs. `hidden_residual` in nats and bits) |
| `build_real_value_account` | Build a per-party non-compensatory Physical-Economic Account with named `guardrails` |
| `export_value_case` | Mint a canonical SHA-256 Value Case passport with explicit non-claims |
| `verify_value_case` | Re-derive a passport SHA-256 digest and verify tamper-evidence |

See [`docs/agent-integration.md`](docs/agent-integration.md) for VS Code, Claude Code, and full 4-server Exergy Lab agent workflows.

---

## CLI Reference

```bash
information-physics policy --input examples/heat_pump_decision_policy.json [--json]
information-physics allocate --input examples/facility_capital_allocation.json [--budget N] [--max-projects K] [--capital-basis expected|worst_case_peak] [--json]
information-physics measure --input examples/steam_sensor_economics.json [--json]
information-physics budget --input examples/plant_measurement_budget.json --budget 10000 [--max-deployments K] [--json]
information-physics rbi --input examples/resource_bounded_verification.json [--json]
information-physics examples [case_id] [--json]
information-physics identify --input examples/facility_acquisition.json [--json]
information-physics project --input <payload.json> [--json]
information-physics account --input <payload.json> [--json]
information-physics exergy-voi --input examples/steam_sensor_voi.json [--json]
information-physics bridge <match|ledger> --input <payload.json> [--json]
information-physics report --input <case.json> --format <markdown|html> [--output memo.html]
information-physics verify-case --input <passport.json> [--json]
information-physics schema [policy|allocate|measure|budget|rbi|identify|project|account|exergy-voi|bridge-match|bridge-ledger|passport] [--template]
information-physics doctor [--json]
information-physics mcp
```

---

## One Product Stack

`information-physics` is **Layer 5** of the open-source **Exergy Lab** stack. Together, the libraries give AI agents and engineers a complete pipeline from thermodynamic physics to real-world capital decisions:

| Layer | Repository | Distribution | Role |
| :---: | :--- | :--- | :--- |
| 1 | [`cdimurro/exergy-factor`](https://github.com/cdimurro/exergy-factor) | [exergyfactor.com](https://exergyfactor.com) | Public notation standard, web calculator, and Exergy Match Meter |
| 2 | [`cdimurro/quantity-and-quality`](https://github.com/cdimurro/quantity-and-quality) | [`quantity-and-quality`](https://pypi.org/project/quantity-and-quality/) | Pure thermodynamic physics kernel (Carnot, matching, separation work) |
| 3 | [`cdimurro/exergy-ledger`](https://github.com/cdimurro/exergy-ledger) | [`exergy-ledger`](https://pypi.org/project/exergy-ledger/) | Unified 3-domain physical-state SQLite database (20,113 rows, explicit `F0` tiers) |
| 4 | [`cdimurro/the-exergy-imperative`](https://github.com/cdimurro/the-exergy-imperative) | [`exergy-imperative`](https://pypi.org/project/exergy-imperative/) | Exergy-Matching optimizer, circularity, biosphere screening, emissions & economics |
| **5** | **[`cdimurro/information-physics`](https://github.com/cdimurro/information-physics)** | **[`information-physics`](https://pypi.org/project/information-physics/)** | **Physical-economic decision engine (`act_now` vs `check_first`, exact MCKP capital allocation, VoI, RBI & non-compensatory accounting)** |

Install the full stack together via `pip install exergy-lab`.

## Documentation & Governance

- [Operator, Engineer & Investor Guide](docs/investor-and-business-guide.md)
- [AI Agent & MCP Integration Guide](docs/agent-integration.md)
- [Worked Examples Walkthrough](docs/worked-examples.md)
- [Technical Specification](docs/SPECIFICATION.md)
- [Research Lane: Lean 4 Proofs & Wolfram Engine Receipts](research/README.md)
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Citation](CITATION.cff)

## License

MIT License. Copyright (c) 2026 Exergy Lab. See [`LICENSE`](LICENSE).

<!-- mcp-name: io.github.cdimurro/information-physics -->
