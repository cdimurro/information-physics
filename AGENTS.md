# Agent Guide — `information-physics`

`information-physics` is **Layer 5** of the open-source Exergy Lab stack: the
zero-dependency **Physical-Economic Decision Engine** for real-world capital
allocation, measurement economics, resource-bounded identifiability, and
non-compensatory accounting.

## Core Scientific & Accounting Invariants

1. **Zero runtime dependencies**: Only Python standard library modules may be
   imported under `src/information_physics/`. Keep every source module
   `<= 300` lines (enforced by `tests/test_public_boundary.py`).
2. **Non-compensatory guardrails**: Any named guardrail marked `False`
   (breached) or `None` (unverified) in any possible world disqualifies that
   option or sets `admissible = False`. Cash ROI or avoided `MWh_ex` must never
   compensate a breached safety, permit, or covenant limit.
3. **Strict vector separation**: Keep currency (`USD`, `EUR`, ...), avoided
   exergy (`MWh_ex`), avoided entropy (`MJ/K` at canonical `T0 = 20.0 C`),
   fidelity tier (`F0`–`F3`), and affected parties separate. Never invent
   shadow prices for unpriced physical flows.
4. **Never guess `F0` states**: When a physical state (e.g., steam temperature,
   return-loop temperature, ore grade) is unobserved (`F0`), represent the
   candidate states explicitly as `worlds` and evaluate whether to `check_first`
   or `act_now`.
5. **Exact MCP tool cap**: `information-physics-mcp` exposes **10 curated
   read-only tools** so the full 4-server Exergy Lab stack stays at **60 tools
   exact** (`14 + 18 + 18 + 10 = 60`). Keep helper bridges and worked-example
   runners in the Python API and CLI rather than inflating the MCP tool list.

## Recommended Agent Workflow

1. Use `evaluate_decision_policy` for any single project with uncertain worlds,
   competing real-world actions, guardrails, and optional pre-commitment checks.
   Note that `financial_payoff_by_world` is **gross** financial payoff before
   subtracting `upfront_cost_currency`.
2. Use `allocate_decision_portfolio` when allocating a constrained capital
   budget across multiple projects (choose `capital_basis="expected"` or
   `"worst_case_peak"` and optional `max_projects`).
3. Use `price_measurement` / `rank_measurement_portfolio` when pricing pure `F0`
   data blindness and sensor/audit budgets.
4. Use `evaluate_resource_bounded_identifiability` when a claim depends on a
   finite verification compute budget (`B*`).
5. Seal audit-ready outputs with `export_value_case` (and `verify_value_case`).

## Development Checks

```bash
pytest -q
ruff check src tests examples
ruff format --check src tests examples
python examples/quickstart.py
uv build
```
