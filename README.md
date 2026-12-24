# commitment-breakeven

A reserved-capacity or savings-plan commitment pays off only if the capacity is used enough. Below a certain utilization, paying on demand is cheaper; above it, the commitment wins. `commitment-breakeven` compares commitment options side by side. For each option it gives the breakeven utilization, the net saving under utilization scenarios, and the month in which the commitment pays back its upfront cost.

It reads a CSV of rates that you supply. It never calls a pricing API and never buys a commitment.

It uses only the Python standard library.

## Input

```csv
option,on_demand_hourly,commit_hourly,upfront,term_months,currency
3y-all-upfront,1.00,0,16030.80,36,USD
```

- `on_demand_hourly` must be greater than zero. `commit_hourly` and `upfront` are zero or more.
- `term_months` is a whole number, at least 1.
- One currency across all rows. Mixed currencies, duplicate option names, and missing columns are refused with exit 2.

## Model

Rates are per unit of capacity. A month is 730 hours.

- **On-demand cost** in a month = `on_demand_hourly * 730 * utilization`. You pay only for the hours you use.
- **Commitment cost** over the term = `upfront + commit_hourly * 730 * term_months`. You pay for every hour of the term, used or not.
- **Breakeven utilization** = `(upfront / term_hours + commit_hourly) / on_demand_hourly`, where `term_hours = 730 * term_months`. Above 100% the commitment never breaks even, even at full use.
- **Months to breakeven:** the first month in which the cumulative net saving, after the upfront payment, is zero or more. Net saving in a month = on-demand cost minus commitment hourly cost. If it never happens in the term, the report says so.

## Scenarios

A scenario is a monthly utilization curve over the term:

| Spec | Meaning |
| --- | --- |
| `flat:U` | the same utilization every month |
| `declining:START:END` | a straight line from START down to END |
| `growing:START:END` | a straight line from START up to END |

Utilization is a share from 0 to 1. The defaults are `flat:0.6`, `declining:0.9:0.3`, and `growing:0.3:0.9`. Pass `--scenario` again to replace them.

Note that the total saving depends only on the average utilization. A flat 60% and a line from 90% to 30% have the same average, so they have the same total. Their months to breakeven can differ, because timing matters.

## Usage

```bash
commitment-breakeven OPTIONS.csv [--scenario SPEC]... [--format md|json] [--out FILE]
```

Or, from the project folder without installing:

```bash
PYTHONPATH=src python3 -m commitment_breakeven examples/options.csv
```

Exit 0 for a valid comparison. Exit 2 for invalid input. There is no "not worth it" exit code: read the report.

## Examples

`examples/options.csv` has three options with rates chosen so that the three-year all-upfront option breaks even at exactly 61% utilization. The comparison:

| Option | Breakeven | Flat 60%: net saving |
| --- | ---: | ---: |
| 3y-all-upfront | 61.0% | -262.80 (-1.7%) |
| 1y-partial-upfront | 64.8% | -423.20 (-8.1%) |
| 3y-no-upfront | 38.0% | 5781.60 (36.7%) |

At 60% utilization, only the no-upfront three-year option saves money. The other two break even only above 60%. `examples/expected-comparison.md` and `.json` are the full output. `examples/invalid.csv` shows a refused term.

## Safe boundary

Rates are invented. The tool reads files only and makes no connection to any provider.

## Non-goals

- No pricing lookups, quotes, or purchases.
- No tax, currency conversion, or discount beyond the rates you enter.
- No recommendation of a commitment as a financial decision.

## Limits

- The commitment is modelled as a flat hourly rate on every hour of the term, plus an upfront payment. Tiered discounts, reservation exchanges, and partial-month billing are not modelled.
- Utilization is a single number per month, not per hour or per instance.
- Scenarios are straight lines or flat lines only.

## Tests and checks

```bash
PYTHONPATH=src python3 -m pytest -q      # with pytest installed
ruff check src tests                     # with ruff installed
```

## License

MIT. See `LICENSE`.
