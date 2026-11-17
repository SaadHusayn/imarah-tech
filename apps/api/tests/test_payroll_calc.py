"""Unit tests for the pure payroll maths (BR-PAY-1…9). No database."""

from datetime import date
from decimal import Decimal as D

import pytest

from app.modules.payroll.calc import (
    DayInput,
    NegativeNet,
    Outstanding,
    Rate,
    Rules,
    calc_line,
    days_between,
    period_for,
    settle,
    working_days_in_month,
)

MON_SAT = frozenset({0, 1, 2, 3, 4, 5})
RULES = Rules(work_days=MON_SAT, ot_multiplier=D("1.5"))
DAILY = Rate("daily", D("2400"))


def week(
    statuses: list[str | None],
    start: date = date(2026, 11, 16),
    rate: Rate = DAILY,
    ot: list[str] | None = None,
):
    days = days_between(start, start.replace(day=start.day + len(statuses) - 1))
    return [
        DayInput(d, s, D(ot[i]) if ot else D(0), rate)
        for i, (d, s) in enumerate(zip(days, statuses, strict=True))
    ]


# ---- periods ---------------------------------------------------------------
def test_weekly_period_respects_week_start() -> None:
    wed = date(2026, 11, 18)
    assert period_for(wed, "weekly", 0) == (date(2026, 11, 16), date(2026, 11, 22))  # Mon–Sun
    assert period_for(wed, "weekly", 5) == (date(2026, 11, 14), date(2026, 11, 20))  # Sat–Fri
    assert period_for(date(2026, 11, 16), "weekly", 0)[0] == date(2026, 11, 16)


def test_monthly_period() -> None:
    assert period_for(date(2026, 2, 10), "monthly", 0) == (date(2026, 2, 1), date(2026, 2, 28))
    assert period_for(date(2028, 2, 10), "monthly", 0) == (date(2028, 2, 1), date(2028, 2, 29))


def test_working_days() -> None:
    assert working_days_in_month(2026, 2, MON_SAT) == 24  # Feb 2026: 4 Sundays
    assert working_days_in_month(2026, 3, MON_SAT) == 26  # 31 days, 5 Sundays


# ---- daily wage -------------------------------------------------------------
def test_daily_wage_statuses() -> None:
    line = calc_line(
        week(["present", "present", "half_day", "absent", "leave", None, "present"]), RULES
    )
    assert line.days_present == 3 and line.days_half == 1 and line.days_absent == 1
    assert line.days_leave == 1 and line.days_unmarked == 1
    # 3 × 2400 + 0.5 × 2400; leave + absent + unmarked unpaid for daily wage (P4)
    assert line.base_amount == D("8400.00")
    assert line.wage_type == "daily"


def test_overtime_daily() -> None:
    line = calc_line(week(["present", "present"], ot=["2", "0.5"]), RULES)
    # hourly = 2400/8 = 300; OT = 2.5 h × 300 × 1.5
    assert line.overtime_hours == D("2.5")
    assert line.overtime_amount == D("1125.00")


def test_overtime_ignored_when_absent() -> None:
    line = calc_line(week(["absent"], ot=["3"]), RULES)
    assert line.overtime_amount == 0 and line.overtime_hours == 0


def test_mid_period_rate_change() -> None:
    days = [
        DayInput(date(2026, 11, 16), "present", rate=Rate("daily", D("2000"))),
        DayInput(date(2026, 11, 17), "present", rate=Rate("daily", D("2000"))),
        DayInput(date(2026, 11, 18), "present", rate=Rate("daily", D("2500"))),
    ]
    assert calc_line(days, RULES).base_amount == D("6500.00")


def test_unmarked_working_day_counted_but_day_off_not() -> None:
    sat, sun = date(2026, 11, 21), date(2026, 11, 22)
    line = calc_line([DayInput(sat, None, rate=DAILY), DayInput(sun, None, rate=DAILY)], RULES)
    assert line.days_unmarked == 1 and line.base_amount == 0


def test_monthly_unmarked_working_day_is_paid() -> None:
    salary = Rate("monthly", D("72000"))  # Feb 2026: 3000/day
    sun = date(2026, 2, 1)
    line = calc_line(
        [DayInput(date(2026, 2, 2), None, rate=salary), DayInput(sun, None, rate=salary)], RULES
    )
    assert line.base_amount == D("3000.00")  # working day paid, Sunday not
    assert line.days_unmarked == 1
    assert line.breakdown()["days"][1]["note"] == "not marked: salary paid"  # type: ignore[index]


def test_no_wage_rate_pays_zero_with_note() -> None:
    line = calc_line([DayInput(date(2026, 11, 16), "present", rate=None)], RULES)
    assert line.base_amount == 0
    assert line.breakdown()["days"][0]["note"] == "no wage rate"  # type: ignore[index]


# ---- monthly salary ------------------------------------------------------------
def test_monthly_full_month_equals_salary() -> None:
    salary = Rate("monthly", D("78000"))
    days = [
        DayInput(d, "present" if d.weekday() in MON_SAT else None, rate=salary)
        for d in days_between(date(2026, 3, 1), date(2026, 3, 31))
    ]
    assert calc_line(days, RULES).base_amount == D("78000.00")


def test_monthly_leave_paid_absent_deducted() -> None:
    salary = Rate("monthly", D("72000"))  # Feb 2026: 24 working days → 3000/day
    days = [
        DayInput(date(2026, 2, 2), "leave", rate=salary),
        DayInput(date(2026, 2, 3), "absent", rate=salary),
    ]
    days += [DayInput(date(2026, 2, 4), "half_day", rate=salary)]
    line = calc_line(days, RULES)
    assert line.base_amount == D("4500.00")  # leave 3000 + half 1500 + absent 0
    assert line.wage_type == "monthly"


def test_monthly_work_on_off_day_paid_extra() -> None:
    salary = Rate("monthly", D("72000"))
    sunday = date(2026, 2, 1)
    assert sunday.weekday() == 6
    assert calc_line([DayInput(sunday, "present", rate=salary)], RULES).base_amount == D("3000.00")
    assert calc_line([DayInput(sunday, "leave", rate=salary)], RULES).base_amount == 0


def test_monthly_overtime_hourly_from_daily_equivalent() -> None:
    salary = Rate("monthly", D("72000"))  # 3000/day → 375/h
    line = calc_line([DayInput(date(2026, 2, 2), "present", D("2"), salary)], RULES)
    assert line.overtime_amount == D("1125.00")  # 2 × 375 × 1.5


def test_rounding_half_up() -> None:
    salary = Rate("monthly", D("50000"))  # March 2026: 26 working days → 1923.0769…
    line = calc_line([DayInput(date(2026, 3, 2), "present", rate=salary)], RULES)
    assert line.base_amount == D("1923.08")


# ---- adjustments & advances ----------------------------------------------------
def test_settle_adjustments() -> None:
    t = settle(D("10000"), D("500"), D("1000"), D("1500"), [])
    assert t.net == D("10000.00") and t.advance_recovery == 0


def test_advance_recovered_oldest_first_and_capped() -> None:
    advances = [
        Outstanding("b", date(2026, 11, 10), D("4000")),
        Outstanding("a", date(2026, 11, 1), D("5000")),
    ]
    t = settle(D("7000"), D("0"), D("0"), D("0"), advances)
    assert t.recoveries == [("a", D("5000.00")), ("b", D("2000.00"))]
    assert t.net == 0  # never negative; remaining 2000 of "b" carries forward


def test_negative_net_rejected() -> None:
    with pytest.raises(NegativeNet):
        settle(D("1000"), D("0"), D("0"), D("1500"), [])
