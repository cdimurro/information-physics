# Operator, Engineer & Investor Guide to Measurement Economics

This guide explains how industrial operators, energy engineers, data-center teams,
and capital allocators use `information-physics` to price data blindness (`F0`),
rank sensors and audits under a real dollar budget, and report results in a
credible non-compensatory accounting system.

## 1. The Core Problem: `F0` Blindness Costs Real Energy and Real Money

Most industrial plants, buildings, data centers, and commodity supply chains
operate on coarse aggregates (`F0` disclosures): monthly electricity/gas bills,
equipment nameplate ratings, or bulk tonnage manifests. When physical state
(steam header temperature, cooling-loop return temperature, feedstock grade) is
unobserved:

- Thermodynamic optimizers (including Exergy Lab Layers 1–4) cannot identify the
  right retrofit without guessing.
- Operators either stay blind and pay for ongoing exergy destruction (`MWh_ex`)
  every year, or overspend on expensive audits that cost more than the waste
  they prevent.

`price_measurement` solves this in one deterministic call.

## 2. Step-by-Step Workflow

### Step A: Quantify the Cost of Blindness & Rank Sensors (`measure`)

Generate a starter JSON payload and inspect it:

```bash
information-physics schema measure --template > steam.json
information-physics measure --input steam.json
```

You get four concrete numbers CFOs and plant engineers actually act on:
1. **Cost of Blindness (`F0`)**: avoidable `MWh_ex`, entropy `MJ/K`, hidden `bits`, and real `$` lost by staying blind.
2. **Net Dollar Value of Information (`$`)**: `gross_savings_currency - measurement_cost_currency`.
3. **ROI Multiple & Payback Period**: e.g., `4.14x` ROI, `0.24` annual (~3 months).
4. **Break-Even Exergy Price (`$/MWh_ex`)**: the minimum energy/exergy price above which the sensor still pays for itself.

### Step B: Allocate a Fixed Instrumentation Budget (`budget`)

When you have multiple blind streams across a plant or portfolio and a fixed
dollar budget (say `$12,000`):

```bash
information-physics budget --input examples/plant_measurement_budget.json --budget 12000
```

`rank_measurement_portfolio` ranks admissible measurements by capital efficiency
(`net_voi_currency / cost`), selects the optimal bundle inside your budget,
defers lower-efficiency items, and **quarantines any asset with a breached or
unverified safety/compliance guardrail** so financial ROI can never buy past a
physical limit.

### Step C: Report in Non-Compensatory Physical-Economic Accounts

Every `price_measurement` run emits paired `RealValueAccount` records:
- **Status Quo (`F0`)**: explicitly marked `INADMISSIBLE` because physical state
  is unobserved (never treated as zero risk or zero waste).
- **Measured (`F2`)**: keeps `financial_cash_flow` (`USD`),
  `exergy_destruction_avoided_mwh_ex` (`MWh_ex`), `entropy_avoided_mj_per_k`
  (`MJ/K`), and named `guardrails` strictly separated. No shadow prices are
  invented for unpriced physical effects, and no dollar gain can offset a
  breached guardrail.

### Step D: Share an Auditable Decision Memo (`report` + `verify-case`)

```bash
information-physics examples data_center_cooling_telemetry --json > case.json
information-physics report --input case.json --format html --output memo.html
```

## 3. What This Tool Does Not Do

- It does not certify that your prior probabilities or energy prices are true.
- It does not replace certified engineering, safety interlocks, or legal review.
- It does not invent dollar prices for unpriced ecological or health effects.
- It does not authorize capital expenditure.
