import contextlib
import csv
import io
from decimal import Decimal
from pathlib import Path

import pytest

from commitment_breakeven import (
    CommitmentError,
    evaluate,
    parse_options,
    parse_scenario,
)
from commitment_breakeven.cli import main
from commitment_breakeven.core import Option, breakeven, curve, scenario_result

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"


def option(od="1.00", commit="0", upfront="0", term=36):
    return Option("x", Decimal(od), Decimal(commit), Decimal(upfront), term, "USD")


def test_all_upfront_breaks_even_at_sixty_one_percent():
    o = option(
        upfront="16030.80", term=36
    )  # 36 * 730 = 26280 hours; 16030.80 / 26280 = 0.61 exactly
    assert breakeven(o) == Decimal("0.61")


def test_a_commitment_rate_at_or_above_on_demand_never_breaks_even():
    assert breakeven(option(od="1.00", commit="1.00")) >= 1
    assert breakeven(option(od="1.00", commit="1.20")) > 1


def test_flat_scenario_net_saving_matches_hand_arithmetic():
    o = option(od="1.00", commit="0", upfront="16030.80", term=36)
    result = scenario_result(o, parse_scenario("flat:0.6"))
    # on-demand: 1.00 * 730 * 36 * 0.6 = 15768.00; commitment: 16030.80
    assert result.on_demand_total == Decimal("15768.00")
    assert result.commitment_total == Decimal("16030.80")
    assert result.net_saving == Decimal("-262.80")


def test_months_to_breakeven_counts_the_upfront_payment():
    o = option(od="1.00", commit="0.38", upfront="0", term=36)
    assert scenario_result(o, parse_scenario("flat:0.6")).months_to_breakeven == 1


def test_a_late_breakeven_is_found_in_the_right_month():
    o = option(od="1.00", commit="0.38", upfront="0", term=36)
    # growing 0.3 to 0.9: early months lose money, the later ones recover it
    assert scenario_result(o, parse_scenario("growing:0.3:0.9")).months_to_breakeven == 11


def test_an_option_that_never_recovers_reports_no_breakeven_in_term():
    o = option(od="1.00", commit="0.5", upfront="5000", term=12)
    assert scenario_result(o, parse_scenario("flat:0.3")).months_to_breakeven is None


def test_curves_are_linear_and_flat_when_start_equals_end():
    assert curve(parse_scenario("flat:0.5"), 3) == [Decimal("0.5")] * 3
    line = curve(parse_scenario("declining:0.9:0.3"), 3)
    assert line == [Decimal("0.9"), Decimal("0.6"), Decimal("0.3")]


@pytest.mark.parametrize(
    "text",
    [
        "flat:1.5",
        "declining:0.3:0.9",
        "growing:0.9:0.3",
        "wobble:0.5",
        "flat:x",
        "flat",
    ],
)
def test_bad_scenarios_are_refused(text):
    with pytest.raises(CommitmentError):
        parse_scenario(text)


def rows(*lines):
    header = "option,on_demand_hourly,commit_hourly,upfront,term_months,currency"
    return list(csv.DictReader(io.StringIO("\n".join([header, *lines]) + "\n")))


@pytest.mark.parametrize(
    "line, message",
    [
        ("a,0,0,0,12,USD", "on_demand_hourly must be greater than zero"),
        ("a,1,-1,0,12,USD", "must be zero or more"),
        ("a,1,0,0,x,USD", "term_months must be a whole number"),
        ("a,1,0,0,0,USD", "term_months must be at least 1"),
        ("a,1,0,0,12,", "currency must not be empty"),
        (",1,0,0,12,USD", "option must not be empty"),
    ],
)
def test_invalid_rows_name_the_row(line, message):
    with pytest.raises(CommitmentError, match=f"options row 2: .*{message}"):
        parse_options(rows(line))


def test_duplicate_options_and_mixed_currencies_are_refused():
    with pytest.raises(CommitmentError, match="duplicate option"):
        parse_options(rows("a,1,0,0,12,USD", "a,1,0,0,12,USD"))
    with pytest.raises(CommitmentError, match="mixed currencies"):
        parse_options(rows("a,1,0,0,12,USD", "b,1,0,0,12,EUR"))


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


def test_comparison_golden():
    code, out, _ = run_cli(EX / "options.csv")
    assert code == 0
    assert out == (EX / "expected-comparison.md").read_text(encoding="utf-8")


def test_comparison_json_golden():
    code, out, _ = run_cli(EX / "options.csv", "--format", "json")
    assert code == 0
    assert out == (EX / "expected-comparison.json").read_text(encoding="utf-8")


def test_an_invalid_options_file_exits_two():
    code, _, err = run_cli(EX / "invalid.csv")
    assert code == 2
    assert "options row 2: term_months must be at least 1" in err


def test_a_missing_column_exits_two(tmp_path):
    f = tmp_path / "o.csv"
    f.write_text("option,on_demand_hourly\na,1\n", encoding="utf-8")
    code, _, err = run_cli(f)
    assert code == 2
    assert "missing the columns" in err


def test_evaluate_returns_one_row_per_option_and_scenario():
    options = parse_options(rows("a,1,0,0,12,USD", "b,1,0.5,0,12,USD"))
    results = evaluate(options, [parse_scenario("flat:0.6")])
    assert [r.option.name for r in results] == ["a", "b"]
    assert all(len(r.scenarios) == 1 for r in results)
