# AI Agent and MCP Integration Guide

`information-physics-mcp` is a read-only stdio MCP server with no runtime
dependencies. It has 6 tools, each with an input schema, `readOnlyHint`
annotations, protocol version negotiation, and structured error hints.

## Setup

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

The `exergy-lab` bundle currently pins `information-physics` 0.4.1, which has a
different tool set. Until the bundle moves, use the config above for the tools
described here.

The agent instructions are in
[`.agents/skills/information-physics/SKILL.md`](../.agents/skills/information-physics/SKILL.md).

## The 6 tools

| Tool | Use it to |
| :--- | :--- |
| `audit_evidence` | Find what current evidence cannot tell apart, test whether a claim is identified, and find the smallest compute budget that identifies it. |
| `evaluate_case` | Decide whether to commit now, check first, or hold. |
| `allocate_portfolio` | Split a budget across several cases and set aside those a limit blocks. |
| `audit_capture_gap` | Compare attributed value with captured value, and claims with the consequence they share. |
| `seal_passport` | Seal an input and its result into a SHA-256 passport. |
| `verify_passport` | Check a passport's digest and re-run its input. |

## Recommended loop

1. **List the candidate worlds.** The other Exergy Lab layers can supply the
   physics. When a value was never recorded, such as a steam temperature, carry
   the candidate values as separate worlds instead of guessing one.
2. **Call `evaluate_case`** with the worlds, the actions and what each one pays
   in each world, every limit, and the checks you could run first.
3. **Show `decision_record.display` verbatim** before any explanation. The first
   MCP text block is the JSON result and the second is that display text. Clients
   on newer protocol versions also get `structuredContent`.
4. **Follow up** by sending the same case with `observations` (world signals) and
   `limit_verifications` (limit results).
5. **Across several projects,** call `allocate_portfolio`.
6. **Keep a record** with `seal_passport`, and check it later with
   `verify_passport`.

A result is screening over the inputs you supplied. It does not verify evidence,
find requirements you left out, or authorize action.

## Python helpers

`information_physics.exergy_bridge` turns Exergy Lab outputs into cases and
value vectors: `from_exergy_match`, `from_exergy_ledger_record`,
`from_imperative_result`, and `exergy_measurement_case`.

The adapters do not invent economics. `from_exergy_ledger_record` needs the
record's energy and your price, retrofit capital, and sensor cost.
`from_imperative_result` needs capex, savings, exergy, and audit cost figures,
and leaves a missing permit `"unverified"`. Anything an adapter assumes, such
as screening temperatures, is listed under "Assumed, not measured" in the
decision record.
