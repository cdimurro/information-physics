# The Physics of Information Capital

`information-physics` is a zero-dependency, pure-Python protocol and deterministic
kernel for reasoning about what an observer can actually know about a physical
system, what that knowledge is worth, and which measurement to buy next.

Information is capital only when it changes a decision. This package makes that
statement computable:

- **Finite observation channels** (`channels.py`) - a row-stochastic matrix
  `M[world][signal] = P(signal | world)` with strict normalization and finite
  validation, relative entropy in nats and bits, and `channel_projection`, which
  audits the Data Processing Inequality `D(Mp || Mq) <= D(p || q)` and reports
  exactly how much physical distinguishability a coarse observation destroys.
- **Identification and Value of Information** (`identification.py`) - exact
  signal supports, identified value intervals, claim status
  (`supported` / `not_supported` / `inconclusive` / `unidentified`),
  non-compensatory protected-requirement admissibility, EVPI, EVSI, net VoI and
  ranked candidate measurements.
- **Vector Real-Value Accounts** (`accounts.py`) - asset state, service flow,
  intervention change and mechanism impact, each carrying exergy capacity,
  avoided exergy destruction, avoided entropy generation, material circularity,
  ecological integrity, human health and safety, resilience optionality and
  financial cash flow as *separate* dimensions with a fidelity tier (`F0`-`F3`).
  A protected ecological or safety breach is never blended into a dollar sum.
- **Exergy Lab interop** (`exergy_bridge.py`) - converts Exergy Match results and
  `exergy-ledger` rows into accounts and channels, maps `F0` (physical state not
  stated) to an *unidentified* channel with a targeted measurement
  recommendation, and prices sensors in avoided `MWh_ex` and `MJ/K`.
- **Value Case passports** (`passport.py`) - portable SHA-256 artifacts with a
  canonical digest and an explicit `scope_and_nonclaims` section: a verified
  hash proves the payload is unchanged, never that the source was true, and
  never authorizes spending.

## The Exergy Lab stack

This repository is the information layer (layer 5) of a five-repository MIT
open-source stack built around one physical currency, accessible exergy
(`MWh_ex`), and one principle, Exergy Matching: match the thermodynamic quality
of the source to the quality the task requires in order to minimize exergy
destruction `X_dest = T0 * S_gen`.

| Layer | Repository | Role |
|---|---|---|
| 5 | `information-physics` | Observation channels, identifiability, Value of Information, Real-Value Accounts |
| 4 | `the-exergy-imperative` | Engineering consequences, Exergy-Matching optimizer, biosphere impact |
| 3 | `exergy-ledger` | Unified physical-state database and verifiable RL gym |
| 2 | `quantity-and-quality` | Deterministic thermodynamic physics kernel |
| 1 | `exergy-factor` | Public notation standard and Exergy Match Meter |

The canonical reference environment is `T0 = 20.0 C` (293.15 K), with `25.0 C`
(298.15 K) declared explicitly for standard chemical-exergy lookup tables.
`1 MWh = 3600 MJ`, so `S_gen [MJ/K] = X_dest [MWh] * 3600 / (sink_c + 273.15)`.

## Install

```bash
python -m pip install -e ".[dev]"
```

Python 3.9+ is supported. There are **no required third-party runtime
dependencies**.

## Command line

```bash
information-physics examples
information-physics examples wetland_preservation --json
information-physics identify --input case.json --json
information-physics account --input account.json
information-physics exergy-voi --input voi.json --json
information-physics bridge ledger --input record.json
information-physics verify-case --input passport.json
```

## MCP server

`information-physics-mcp` speaks line-delimited JSON-RPC 2.0 over stdio using only
the standard library. It exposes `evaluate_channel_identification`,
`compute_channel_projection`, `build_real_value_account`,
`value_of_exergy_information`, `verify_value_case` and `list_worked_examples`.

## Worked examples

Four clearly labelled illustrative cases (round, invented numbers - not empirical
measurements): `wetland_preservation`, `industrial_heat_pump_matching`,
`copper_circularity`, `open_science_option`.

## What this package does not do

It does not certify source truth, it does not authorize spending, it does not
fabricate a temperature, ore grade or ecological measurement that a source does
not publish (unknown physical state stays `F0` and unidentified), and it never
blends vector dimensions across affected parties into a single scalar.

## License

MIT - see `LICENSE`.

<!-- mcp-name: io.github.cdimurro/information-physics -->
