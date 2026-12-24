"""Breakeven utilization and savings for reserved-capacity and savings-plan style commitments.

Model (per option, per unit of capacity):
  on-demand cost in a month     = on_demand_hourly * 730 * utilization            (pay for hours
  used)
  commitment cost in a month    = commit_hourly * 730                             (pay for every
  hour)
  upfront                       = paid once at the start of the term
  term hours                    = 730 * term_months

  breakeven utilization         = (upfront / term_hours + commit_hourly) / on_demand_hourly
  months to breakeven           = first month where cumulative net saving (after upfront) is at
  least zero
                                  (net saving in a month = on-demand cost - commitment cost)

A scenario is a monthly utilization curve over the term: flat, declining (linear from start to end),
or growing (linear from start to end). Breakeven and monthly figures are per unit of capacity; the
numbers are planning aids, not quotes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

HOURS_PER_MONTH = Decimal(730)
PCT = Decimal("0.1")
MONEY = Decimal("0.01")


class CommitmentError(ValueError):
    """Raised for an invalid option, scenario, or rate. The message names the option or field."""


@dataclass(frozen=True)
class Option:
    name: str
    on_demand_hourly: Decimal
    commit_hourly: Decimal
    upfront: Decimal
    term_months: int
    currency: str


@dataclass(frozen=True)
class Scenario:
    name: str
    start: Decimal
    end: Decimal


@dataclass
class ScenarioResult:
    scenario: str
    on_demand_total: Decimal
    commitment_total: Decimal
    net_saving: Decimal
    saving_pct: Decimal
    months_to_breakeven: int | None


@dataclass
class OptionResult:
    option: Option
    breakeven: Decimal
    breakeven_above_full_use: bool
    scenarios: list[ScenarioResult] = field(default_factory=list)


def _dec(value: str, where: str) -> Decimal:
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise CommitmentError(f"{where}: not a number ({value!r})") from exc
    if not number.is_finite():
        raise CommitmentError(f"{where}: must be a finite number")
    return number


def parse_options(rows: list[dict[str, str]]) -> list[Option]:
    options: list[Option] = []
    seen: set[str] = set()
    for i, rec in enumerate(rows, start=2):
        where = f"options row {i}"
        name = rec.get("option", "")
        if not name:
            raise CommitmentError(f"{where}: option must not be empty")
        if name in seen:
            raise CommitmentError(f'{where}: duplicate option "{name}"')
        seen.add(name)
        od = _dec(rec.get("on_demand_hourly", ""), f"{where} on_demand_hourly")
        commit = _dec(rec.get("commit_hourly", ""), f"{where} commit_hourly")
        upfront = _dec(rec.get("upfront", ""), f"{where} upfront")
        if od <= 0:
            raise CommitmentError(f"{where}: on_demand_hourly must be greater than zero")
        if commit < 0 or upfront < 0:
            raise CommitmentError(f"{where}: commit_hourly and upfront must be zero or more")
        try:
            term = int(rec.get("term_months", ""))
        except ValueError as exc:
            raise CommitmentError(f"{where}: term_months must be a whole number") from exc
        if term < 1:
            raise CommitmentError(f"{where}: term_months must be at least 1")
        currency = rec.get("currency", "")
        if not currency:
            raise CommitmentError(f"{where}: currency must not be empty")
        options.append(Option(name, od, commit, upfront, term, currency))
    if not options:
        raise CommitmentError("the options file has no rows")
    currencies = {o.currency for o in options}
    if len(currencies) > 1:
        raise CommitmentError(
            "mixed currencies in the options file: " + ", ".join(sorted(currencies))
        )
    return options


def parse_scenario(text: str) -> Scenario:
    """'flat:0.6', 'declining:0.9:0.3' or 'growing:0.3:0.9' (utilization as a share of hours, 0 to
    1)."""
    parts = text.split(":")
    kind = parts[0]
    try:
        if kind == "flat" and len(parts) == 2:
            a = Decimal(parts[1])
            return Scenario(f"flat {parts[1]}", a, a) if _share(a) else _bad(text)
        if kind in ("declining", "growing") and len(parts) == 3:
            a, b = Decimal(parts[1]), Decimal(parts[2])
            if not (_share(a) and _share(b)):
                _bad(text)
            if kind == "declining" and b >= a or kind == "growing" and b <= a:
                raise CommitmentError(
                    f'scenario "{text}": {kind} must go from '
                    f"{'high to low' if kind == 'declining' else 'low to high'}"
                )
            return Scenario(f"{kind} {parts[1]} to {parts[2]}", a, b)
    except InvalidOperation as exc:
        raise CommitmentError(f'scenario "{text}": utilization must be a number') from exc
    return _bad(text)


def _share(x: Decimal) -> bool:
    return Decimal(0) <= x <= Decimal(1)


def _bad(text: str):
    raise CommitmentError(
        f'scenario "{text}": use flat:U, declining:START:END or growing:START:END, with U '
        f"between "
        f"0 and 1"
    )


def breakeven(o: Option) -> Decimal:
    term_hours = HOURS_PER_MONTH * o.term_months
    return (o.upfront / term_hours + o.commit_hourly) / o.on_demand_hourly


def curve(s: Scenario, months: int) -> list[Decimal]:
    if months == 1 or s.start == s.end:
        return [s.start] * months
    step = (s.end - s.start) / (months - 1)
    return [s.start + step * i for i in range(months)]


def scenario_result(o: Option, s: Scenario) -> ScenarioResult:
    utilization = curve(s, o.term_months)
    od_total = sum((o.on_demand_hourly * HOURS_PER_MONTH * u for u in utilization), Decimal(0))
    commit_total = o.upfront + o.commit_hourly * HOURS_PER_MONTH * o.term_months
    net = od_total - commit_total
    pct = (net / od_total * 100) if od_total > 0 else Decimal(0)
    cumulative = -o.upfront
    months_to = None
    for m, u in enumerate(utilization, start=1):
        cumulative += o.on_demand_hourly * HOURS_PER_MONTH * u - o.commit_hourly * HOURS_PER_MONTH
        if cumulative >= 0:
            months_to = m
            break
    return ScenarioResult(
        s.name,
        od_total.quantize(MONEY),
        commit_total.quantize(MONEY),
        net.quantize(MONEY),
        pct.quantize(PCT),
        months_to,
    )


def evaluate(options: list[Option], scenarios: list[Scenario]) -> list[OptionResult]:
    out = []
    for o in options:
        be = breakeven(o)
        out.append(
            OptionResult(
                option=o,
                breakeven=(be * 100).quantize(PCT),
                breakeven_above_full_use=be > 1,
                scenarios=[scenario_result(o, s) for s in scenarios],
            )
        )
    return out
