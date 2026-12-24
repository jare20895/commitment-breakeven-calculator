"""Render the comparison as Markdown or JSON. Deterministic: fixed decimal places, sorted JSON
keys."""

from __future__ import annotations

import json

from .core import OptionResult


def _money(v) -> str:
    return f"{v:.2f}"


def _months(v: int | None) -> str:
    return "not within term" if v is None else f"{v}"


def _be(r: OptionResult) -> str:
    return "above 100% (never at full use)" if r.breakeven_above_full_use else f"{r.breakeven}%"


def render_markdown(results: list[OptionResult], scenario_names: list[str]) -> str:
    lines = [
        "# Commitment breakeven comparison",
        "",
        (
            "Breakeven is the utilization at which the commitment costs the same as on-demand for "
            "the "
            "whole term."
        ),
        "Monthly hours: 730. Currency: " + results[0].option.currency + ".",
        "",
        "## Options",
        "",
        (
            "| Option | On-demand hourly | Commit hourly | Upfront | Term (months) | Breakeven "
            "utilization |"
        ),
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    lines += [
        (
            f"| {r.option.name} | {r.option.on_demand_hourly} | {r.option.commit_hourly} | "
            f"{_money(r.option.upfront)} | {r.option.term_months} | {_be(r)} |"
        )
        for r in results
    ]
    lines += ["", "## Savings by scenario", ""]
    header = "| Option | " + " | ".join(f"{n}: net saving (%)" for n in scenario_names) + " |"
    lines += [header, "| --- |" + " ---: |" * len(scenario_names)]
    for r in results:
        cells = [f"{_money(s.net_saving)} ({s.saving_pct}%)" for s in r.scenarios]
        lines.append(f"| {r.option.name} | " + " | ".join(cells) + " |")
    lines += ["", "## Months to breakeven", ""]
    header = "| Option | " + " | ".join(scenario_names) + " |"
    lines += [header, "| --- |" + " ---: |" * len(scenario_names)]
    for r in results:
        lines.append(
            f"| {r.option.name} | "
            + " | ".join(_months(s.months_to_breakeven) for s in r.scenarios)
            + " |"
        )
    lines += [
        "",
        (
            "Planning aid. Rates and scenarios are supplied by you. Not a quote, and no commitment "
            "is "
            "bought."
        ),
        "",
    ]
    return "\n".join(lines)


def render_json(results: list[OptionResult], scenario_names: list[str]) -> str:
    payload = {
        "currency": results[0].option.currency,
        "scenarios": scenario_names,
        "options": [
            {
                "option": r.option.name,
                "on_demand_hourly": str(r.option.on_demand_hourly),
                "commit_hourly": str(r.option.commit_hourly),
                "upfront": _money(r.option.upfront),
                "term_months": r.option.term_months,
                "breakeven_percent": None if r.breakeven_above_full_use else str(r.breakeven),
                "scenarios": [
                    {
                        "scenario": s.scenario,
                        "on_demand_total": _money(s.on_demand_total),
                        "commitment_total": _money(s.commitment_total),
                        "net_saving": _money(s.net_saving),
                        "saving_percent": str(s.saving_pct),
                        "months_to_breakeven": s.months_to_breakeven,
                    }
                    for s in r.scenarios
                ],
            }
            for r in results
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"
