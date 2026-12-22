---
name: information-physics
description: Decide whether to commit capital, check something first, or hold, with the information-physics MCP tools, CLI, or Python API. Use for go/no-go calls under uncertainty with safety, permit, or covenant limits; pricing an audit, sensor, or study before buying it; splitting a budget across projects; testing credit or value claims against what is actually captured; and sealing or verifying a decision record.
---

# Information Physics

## Pick the tool

| Question | MCP tool | CLI command |
| :--- | :--- | :--- |
| Commit now, check first, or hold? | `evaluate_case` | `evaluate` |
| What is one check worth paying for? Which of several checks comes first? | `price_measurement`, `rank_measurements` | MCP or Python |
| What does current evidence hide? Is a claim identified? Is this compute budget enough? | `audit_evidence` | `audit` |
| What does this exergy match or ledger record mean for a decision? | `value_exergy_match` | MCP or Python |
| Write the result up as a Markdown or HTML brief | `render_decision_brief` | `report` |
| How should a budget split across several cases? | `allocate_portfolio` | `allocate` |
| Does attributed value exceed what is captured? Are claims overissued? | `audit_capture_gap` | `gap` |
| Seal or check a decision record | `seal_passport`, `verify_passport` | `seal`, `verify` |

`information-physics schema <tool>` prints a tool's input schema and a starter template.

## Build the input

- **Money:** `capture.amount` is the gross payoff in that world and `capital` is the upfront cost. The engine subtracts capital itself. When doing nothing is allowed, include one `is_baseline: true` action with zero capital and no outcomes.
- **Parties:** name the `decision_party`. Only its `change` capture counts toward the money objective. Put effects on others in their own value vectors, and physical effects in `real` with native units.
- **Limits:** record every safety, permit, and covenant requirement as `"pass"`, `"breach"`, or `"unverified"` in `case_limits`, action `limits` or `limits_by_world`, or a value vector's `limits`. `"unverified"` always blocks. A limit is never a term in expected money.
- **Per-world limits:** give every world a status for each limit. A world that omits one counts as `"unverified"`, unless the action or case declares that limit `"pass"`.
- **Capture gap:** state `fidelity` and `period` on every figure and claim; unstated fidelity is `F0`, which blocks the comparison. Set `exclusivity_verified: true` on both gap sides only once you have checked it.
- **Probabilities:** give one for every world, or none for equal weights. Ask the user for any probability, price, or clearance you do not have.
- **Checks:** `candidate_channels` are what could be observed before committing. A check settles a case limit only when its `resolves_case_limits` names a limit that is `"unverified"`.
- **Two checks:** each channel is judged alone. When a decision needs two together, such as a survey and a permit ruling, model them as one channel.
- **Field names:** unrecognized fields are rejected, and the error lists the allowed names.

## Follow up

- A world signal goes in `observations`: `{"channel_id": ..., "signal": ...}`.
- A limit result goes in `limit_verifications`: `{"limit": ..., "status": "pass" | "breach", "evidence": ...}`.
- A playbook label that joins both, such as `audit_clear+permit_pass`, splits the same way: the world signal into `observations`, the limit result into `limit_verifications`.

## Present the result

1. Show `decision_record.display` verbatim, before any explanation.
2. State the verdict:
   - `commit_now`: take `recommended_action_id`.
   - `upgrade_channel`: run `recommended_channel_id` first, then follow `recommendation.signal_playbook`.
   - `do_not_commit`: stay with the baseline.
   - `blocked_by_limit`: no action passes the limits.
   - `indeterminate_interval`: the input ranges overlap; name what would narrow them.
3. Name each excluded action and the limit that excluded it.
4. Say this is screening from the declared inputs, not clearance or spending authority.
