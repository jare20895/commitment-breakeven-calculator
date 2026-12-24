"""Breakeven utilization and savings for reserved-capacity and savings-plan style commitments."""

from .core import CommitmentError, evaluate, parse_options, parse_scenario
from .report import render_json, render_markdown

__all__ = [
    "CommitmentError",
    "evaluate",
    "parse_options",
    "parse_scenario",
    "render_json",
    "render_markdown",
]
__version__ = "0.1.0"
