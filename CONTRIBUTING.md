# Contributing to Information Physics

Contributions that improve physical-asset pricing clarity, Value-of-Information ergonomics, Exergy Lab interoperability, documentation, and tests are welcome.

## Design Invariants

1. **Zero third-party runtime dependencies**: Everything under `src/information_physics/` uses Python 3.9+ standard library only (`test_public_boundary.py` enforces this).
2. **Module headroom**: Keep every source module `<= 300` lines.
3. **Deterministic canonical outputs**: Reject `NaN`/`Inf`, preserve fidelity tiers (`F0`–`F3`), and never fabricate unstated physical states.
4. **Non-compensatory guardrails**: A breached protected requirement is never offset by financial or exergy gains.

## Local Development

```bash
python -m pip install -e ".[dev]"
python -m pytest -v
python -m ruff check src tests examples
python -m ruff format --check src tests examples
python examples/quickstart.py
```
