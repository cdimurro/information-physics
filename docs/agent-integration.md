# AI Agent & MCP Integration Guide

`information-physics-mcp` ships as a **zero-dependency, read-only stdio MCP
server** exposing **10 curated tools** (keeping the complete 4-server Exergy
Lab stack at **60 tools exact**: `14 + 21 + 15 + 10`) with complete nested JSON
Schemas, `readOnlyHint` annotations, protocol version negotiation, and
structured error hints.

## Quick Setup (Recommended)

Install all 4 Exergy Lab libraries and auto-configure all 60 MCP tools + the
bundled Agent Skill across your installed AI clients:

```bash
pip install exergy-lab
exergy-lab
```

### Standalone Client Config (`information-physics` only)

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

## Recommended Agent Decision Loop (Exergy Lab Layers 2–5)

1. **Compute candidate physics & data** (Layers 2–4): Use `quantity-and-quality`,
   `exergy-ledger`, and `exergy-imperative` to evaluate candidate physical
   worlds (e.g., possible steam temperatures, cooling return temperatures, or
   feedstock grades) and each intervention's physical exergy impact (`MWh_ex`).
   When an `exergy-ledger` row is `F0`, never guess the missing state — carry
   the candidate worlds forward explicitly.
2. **Decide what action to take or check first** (`evaluate_decision_policy`):
   Pass the candidate `worlds`, competing real-world `options` (capex,
   state-dependent gross payoffs, `exergy_avoided_by_world`, per-world
   `guardrails`, and optional `externalities_by_world`), and any pre-commitment
   `checks` (sensors, audits, tests). The engine returns a 4-state verdict
   (`act_now`, `check_first` with the exact signal-by-signal contingency
   playbook, `do_not_act`, or `blocked_by_guardrail`).
3. **Allocate a real capital budget across projects**
   (`allocate_decision_portfolio`): Pass multiple project decision specs plus
   `budget_currency` (and optional `max_projects` or
   `capital_basis="expected"|"worst_case_peak"`). The Lean-verified exact MCKP
   solver jointly chooses `act_now` tiers and `check_first` playbooks while
   quarantining guardrail-blocked projects.
4. **Present the engine's screening result first.** Show `decision_record.display`
   verbatim. The first MCP text block is still JSON; the second contains the
   exact display text. Modern clients also get the record in `structuredContent`.
   Preserve each independent requirement on follow-up. Do not turn a missing
   record, a passing noise check, or a favorable inspection into relief clearance.
   `information-physics policy --input case.json` and
   `information-physics allocate --input projects.json` render the same record
   without a model. The record evaluates the supplied inputs; it does not
   verify evidence, discover omitted requirements, or authorize action.
5. **Price pure `F0` measurement or compute bottlenecks when needed**: Use
   `price_measurement`, `rank_measurement_portfolio`, or
   `evaluate_resource_bounded_identifiability` to quantify `F0` blindness cost,
   allocate a telemetry-only budget, or verify minimum compute budget `B*`.
6. **Seal the non-compensatory audit trail** (`export_value_case` /
   `verify_value_case`): Emit per-party `RealValueAccount` records and a
   tamper-evident SHA-256 Value Case passport. Recommendations never grant
   autonomous spending or execution authority.

## All 10 Read-Only MCP Tools

1. `evaluate_decision_policy` *(Primary decision engine)*
2. `allocate_decision_portfolio` *(Primary exact MCKP capital allocator)*
3. `price_measurement`
4. `rank_measurement_portfolio`
5. `evaluate_resource_bounded_identifiability`
6. `evaluate_channel_identification`
7. `compute_channel_projection`
8. `build_real_value_account`
9. `export_value_case`
10. `verify_value_case`

*(Additional helpers such as `value_of_exergy_information`,
`account_portfolio_summary`, `from_exergy_match`, `from_exergy_ledger_record`,
`list_worked_examples`, and `run_worked_example` remain fully available in the
Python API and CLI.)*
