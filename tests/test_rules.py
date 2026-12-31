"""The federal / State Plan rule, and fiscal years."""
import pandas as pd
import pytest

from pipeline.common import fiscal_year
from pipeline.jurisdiction import (FEDERAL, STATE_PLAN, STATE_PLANS_ALL_SECTORS,
                                   STATE_PLANS_PUBLIC_ONLY, plan_status, program)


def test_third_digit_five_is_a_state_plan_office():
    assert program("1054111") == STATE_PLAN and program("0950611") == STATE_PLAN
    assert program("0626700") == FEDERAL and program("0214700") == FEDERAL


def test_a_dropped_leading_zero_is_restored_before_the_rule():
    # '950615' is California office 0950615 with its leading zero dropped.
    assert program("950615") == STATE_PLAN and program("214200") == FEDERAL
    # Without padding, the third digit of '214200' would be read as 4 and of '950615' as 0.
    assert program("0950615") == program("950615")


@pytest.mark.parametrize("bad", [None, "", "12345", "ABCDEFG", "10541111"])
def test_an_unexpected_reporting_id_stops_the_run(bad):
    with pytest.raises(ValueError):
        program(bad)


def test_state_plan_lists_match_oshas_counts():
    assert len(STATE_PLANS_ALL_SECTORS) == 22 and len(STATE_PLANS_PUBLIC_ONLY) == 7
    assert not STATE_PLANS_ALL_SECTORS & STATE_PLANS_PUBLIC_ONLY
    assert plan_status("OR") == "State Plan, all sectors"
    assert plan_status("NY") == "State Plan, government workers only"
    assert plan_status("TX") == "Federal OSHA state"


def test_fiscal_year_runs_october_to_september():
    dates = pd.Series(["2023-09-30", "2023-10-01", "2024-01-15", "2024-09-30T00:00:00"])
    assert list(fiscal_year(dates)) == [2023, 2024, 2024, 2024]


