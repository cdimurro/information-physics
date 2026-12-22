# Operator, Engineer, and Investor Guide

Use this when you have to commit money before you know everything: a retrofit, a
loan, an acquisition, or a sensor budget.

## The problem

Bills, nameplate ratings, and summary reports often leave out the fact that
decides the outcome, such as a temperature, a roof condition, or a permit. You
can guess, or you can pay to find out. This tool tells you which is worth it.

## Before you buy a survey, sensor, or study

Describe the decision as a case: the possible situations, what you could do, what
each choice pays in each situation, the limits that must hold, and the checks you
could run first. Then:

```bash
information-physics schema evaluate_case   # input schema and a starter template
information-physics evaluate case.json
```

You get:

1. **A verdict:** commit now, check first, or hold.
2. **A plan for each result** of the recommended check.
3. **The most each check is worth paying for** (`channel_cost_ceilings` in the
   JSON output, with `--json`).
4. **What clearing an open limit would be worth** (`value_if_passed`).

Safety, permit, and covenant limits are never traded against money. An action
that breaches one, or whose status is unverified, is excluded however much it
would earn.

## Splitting a budget

```bash
information-physics allocate portfolio.json
```

Give it your cases, a `budget_currency`, and optionally `max_projects`. It picks
the combination with the highest expected net value, including check-first plans,
and sets aside every case a limit blocks. With multiple `periods`, it fills one
period at a time, so the result is not guaranteed to be the best across periods.

## Checking claims

`information-physics gap claims.json` compares the value attributed to a project
with the value actually captured, and adds up the claims made on one physical
result to show whether they exceed it. It blocks the comparison when units,
periods, price basis, or exclusivity do not line up.

## Sharing the result

```bash
information-physics seal --kind evaluate_case case.json --out case.passport.json
information-physics report case.passport.json --format html --out memo.html
```

A colleague can run `information-physics verify case.passport.json` to confirm
that the result follows from the inputs.

## What this tool does not do

- It does not check that your probabilities or prices are true.
- It does not replace certified engineering, safety systems, or legal review.
- It does not put a price on ecological or health effects you have not priced.
- It does not authorize spending.
- It judges each check on its own. If you need two checks together, describe them
  as one.
