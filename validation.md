# Validation

Run from the project folder on Linux with Python 3.12.3 in a fresh virtualenv. Standard library only; pytest and ruff for checks. Rates are invented.

## Commands Run

```bash
PYTHONPATH=src <venv>/bin/python -m pytest -q
<venv>/bin/ruff check src tests
PYTHONPATH=src <venv>/bin/python -m commitment_breakeven examples/options.csv
PYTHONPATH=src <venv>/bin/python -m commitment_breakeven examples/options.csv --format json
PYTHONPATH=src <venv>/bin/python -m commitment_breakeven examples/invalid.csv
python3 -m venv <venv2> && <venv2>/bin/pip install .
<venv2>/bin/commitment-breakeven examples/options.csv                  # diffed with the golden
<venv2>/bin/commitment-breakeven examples/options.csv --format json    # diffed with the golden
```

## Output Produced

Tests: `25 passed`. Lint: `All checks passed!`.

Comparison (`examples/expected-comparison.md`), exit status 0:

| Option | Breakeven | Flat 60%: net saving | Months to breakeven (flat 60%) |
| --- | ---: | ---: | --- |
| 3y-all-upfront | 61.0% | -262.80 (-1.7%) | not within term |
| 1y-partial-upfront | 64.8% | -423.20 (-8.1%) | not within term |
| 3y-no-upfront | 38.0% | 5781.60 (36.7%) | 1 |

Invalid (`examples/invalid.csv`), exit status 2: `error: options row 2: term_months must be at least 1`.

Installed package: `pip install .` succeeded. Markdown and JSON output each matched their golden (diffs 0).

## Why the output is correct

- Breakeven for 3y-all-upfront: 16030.80 / (730 * 36) = 16030.80 / 26280 = 0.61 exactly.
- Flat 60% on that option: on-demand = 1.00 * 730 * 36 * 0.6 = 15768.00; commitment = 16030.80; net = -262.80, which is -1.7% of on-demand. Matches.
- 1y-partial-upfront: on-demand = 730 * 12 * 0.6 = 5256.00; commitment = 2000.00 + 0.42 * 730 * 12 = 5679.20; net = -423.20 (-8.1%). Matches.
- 3y-no-upfront: on-demand = 15768.00; commitment = 0.38 * 730 * 36 = 9986.40; net = 5781.60 (36.7%). Matches.
- Months to breakeven for 3y-no-upfront at flat 60% is 1: the monthly saving is (0.60 - 0.38) * 730 = 160.60, so the cumulative total is positive after one month (no upfront).
- The declining and flat curves share an average of 0.6, so their totals match, as the README notes.
- Tests check the exact breakeven, a late breakeven under a growing curve, and a never-breaks-even case.

## Environment

- Python 3.12.3.

## Not Verified

- Real provider rates or commitment terms.
- Python versions other than 3.12.3.
- The demo recording.
