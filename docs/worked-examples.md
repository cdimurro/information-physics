# Worked Examples

The four bundled examples use invented round numbers. They are not measurements,
market quotes, or investment advice.

```bash
information-physics examples                     # list them
information-physics examples --run underwriting  # full JSON result
information-physics evaluate examples/underwriting.json
information-physics allocate examples/fund_portfolio.json
information-physics gap examples/capture_gap.json
information-physics evaluate examples/exergy_retrofit.json
```

## `underwriting`: a loan with unverified collateral

A lender can fund a $1,000,000 facility or decline it. With 35% probability the
collateral is impaired, and in that world the debt-service covenant is breached.

- The lender cannot fund on current evidence, because the covenant fails in a
  possible world.
- A $25,000 engineering audit comes first. If it is clear (65%), fund. If it
  raises a red flag (35%), decline.
- Expected net value with the audit is $131,000. The audit would be worth buying
  at any price below $156,000.

## `capture-gap`: watershed restoration claims

- Captured value is $180,000 to $220,000. Attributed value is $410,000 to
  $520,000. The result is `under_captured`, with a gap of -$340,000 to
  -$190,000.
- Two parties claim 11,800 tCO2e in total, against a consequence of 9,500 to
  10,500 tCO2e. The claims are `overissued` by 1,300 to 2,300 tCO2e.

## `fund-portfolio`: four projects, a $100,000 budget, at most two

- Picking by return ratio funds one $60,000 project and nets $69,000.
- The exact allocator funds two $50,000 projects and nets $110,000, which is
  $41,000 more.
- A fourth project has an unverified permit. It is set aside however large its
  return.

## `exergy-retrofit`: kiln exhaust with no recorded temperature

The ledger record has 12,000 MWh of thermal energy and no source temperature. The
bridge screens it at 150, 300, and 600 C with 40% recovery and a 250 C
feasibility cutoff. Those are bridge assumptions, not data from the record, and
the decision record lists them.

- The $180,000 heat recovery unit cannot be installed blind, because it is
  infeasible at 150 C.
- A $10,000 temperature audit comes first. At 150 C, wait. At 300 or 600 C,
  install.
- Expected net value with the audit is about $45,224.

## Keep a record

```bash
information-physics seal --kind evaluate_case examples/underwriting.json --out underwriting.passport.json
information-physics verify underwriting.passport.json
information-physics report underwriting.passport.json --format html --out memo.html
```
