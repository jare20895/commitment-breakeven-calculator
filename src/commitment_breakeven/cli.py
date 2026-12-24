"""Command-line entry point.

  commitment-breakeven OPTIONS.csv [--scenario SPEC]... [--format md|json] [--out FILE]

Scenario specs: flat:U, declining:START:END, growing:START:END (utilization 0 to 1).
Default scenarios: flat:0.6, declining:0.9:0.3, growing:0.3:0.9.
Exit 0 for a valid comparison, 2 for invalid input.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

from .core import CommitmentError, evaluate, parse_options, parse_scenario
from .report import render_json, render_markdown

DEFAULT_SCENARIOS = ["flat:0.6", "declining:0.9:0.3", "growing:0.3:0.9"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="commitment-breakeven",
        description=(
            "Compare reserved-capacity and savings-plan style commitments: breakeven "
            "utilization, savings by scenario, and months to breakeven. Reads files only."
        ),
    )
    parser.add_argument(
        "options",
        type=Path,
        help="CSV: option, on_demand_hourly, commit_hourly, upfront, term_months, currency",
    )
    parser.add_argument(
        "--scenario",
        action="append",
        help=(
            "utilization scenario (repeatable); default flat:0.6, declining:0.9:0.3, "
            "growing:0.3:0.9"
        ),
    )
    parser.add_argument("--format", choices=["md", "json"], default="md")
    parser.add_argument("--out", type=Path, help="write the report here instead of stdout")
    args = parser.parse_args(argv)
    try:
        rows = list(csv.DictReader(io.StringIO(args.options.read_text(encoding="utf-8"))))
        missing = {
            "option",
            "on_demand_hourly",
            "commit_hourly",
            "upfront",
            "term_months",
            "currency",
        } - set(rows[0].keys() if rows else [])
        if not rows:
            raise CommitmentError("the options file has no rows")
        if missing:
            raise CommitmentError(
                "the options file is missing the columns: " + ", ".join(sorted(missing))
            )
        options = parse_options(
            [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in rows]
        )
        scenarios = [parse_scenario(s) for s in (args.scenario or DEFAULT_SCENARIOS)]
        results = evaluate(options, scenarios)
    except OSError as exc:
        print(f"error: cannot read the options file: {exc.strerror}", file=sys.stderr)
        return 2
    except CommitmentError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    names = [s.name for s in scenarios]
    output = (
        render_json(results, names) if args.format == "json" else render_markdown(results, names)
    )
    if args.out:
        args.out.write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
