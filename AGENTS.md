# Agent Guide — `information-physics` v1.2

`information-physics` is a standalone, zero-dependency engine for **Evidence
Auditing, Two-Ledger Real-Value Accounting, Capture-Gap Integrity, and
Capital-Commitment Decisions**, and serves as **Layer 5** of the open-source
Exergy Lab stack.

## Core Scientific & Accounting Invariants

1. **Zero runtime dependencies**: Only Python 3.9+ standard library modules may
   be imported under `src/information_physics/`. Keep every source module
   `<= 300` lines (enforced by `tests/test_public_boundary.py`).
2. **Domain-agnostic core**: Keep zero energy-specific fields (`sink_c`,
   `MWh_ex`, `MJ/K`) in the four core primitives (`World`, `Channel`,
   `ValueVector`, `Case`). All thermodynamic helpers live strictly in
   `exergy_bridge.py` and `_exergy_math.py`.
3. **Non-compensatory limits**: Any limit marked `"breach"` (`False`) or
   `"unverified"` (`None`) blocks admissibility by default
   (`max_breach_probability = 0.0`). Any explicit non-zero breach tolerance and
   computed posterior breach probability are printed verbatim in
   `decision_record.display`.
4. **Two-Ledger separation**: Keep `decision_party` financial capture, native-unit
   `real` consequences, affected parties, `stock`/`flow`/`change` kinds, and
   `F0`–`F3` fidelity tiers separate. Never invent shadow prices.
5. **Curated 10-tool MCP surface**: `information-physics-mcp` exposes exactly
   **10 curated read-only tools** (`audit_evidence`, `evaluate_case`,
   `price_measurement`, `rank_measurements`, `allocate_portfolio`,
   `audit_capture_gap`, `value_exergy_match`, `render_decision_brief`,
   `seal_passport`, `verify_passport`), giving the 4-server Exergy Lab stack
   exactly **60 domain tools + 2 router tools = 62 total**. Adding or removing
   a tool changes that count, so update `exergy-lab` in the same release.
6. **Accurate formal-proof wording**: Describe `research/lean/InformationPhysicsProofs.lean`
   as machine-checked supporting lemmas (`dominance_pruning_exact`,
   `relaxation_certificate_exact`, `voc_nonnegative`), not a verified knapsack
   algorithm.

## Recommended Agent Workflow

1. Use `audit_evidence` to audit channel blindness (`completely_hidden_pairs`,
   `insufficiently_separated_pairs`), DPI bits, claim identification, and
   Resource-Bounded Identifiability (`B*`).
2. Use `evaluate_case` for any single commitment decision (including follow-up
   `observations` and `limit_verifications`). Show `decision_record.display`
   verbatim before any explanation.
3. Use `allocate_portfolio` for exact Branch-and-Bound MCKP capital allocation
   across multiple Cases (with optional `max_projects`, `expected` vs
   `worst_case_peak` capital, and multi-period `periods` that discount
   financial NPV only, never physical `real` totals).
4. Use `audit_capture_gap` for conservative interval Capture Gap with
   comparability blockers and Attribution Closure (overissuance checks).
5. Use `seal_passport` and `verify_passport` to seal and independently
   re-execute canonical v2 SHA-256 passports.

## Development Checks

```bash
pytest -q
ruff check src tests examples
python examples/quickstart.py
python -m information_physics.cli doctor
```
