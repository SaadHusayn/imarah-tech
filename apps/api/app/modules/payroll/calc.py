"""Pure payroll maths (docs/02-requirements.md §6 BR-PAY). No database, no I/O.

Money uses Decimal throughout; totals are rounded half-up to 2 dp at line level (BR-PAY-9).
"""

import calendar
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
CENT = Decimal("0.01")
HOURS_PER_DAY = Decimal("8")


def money(v: Decimal) -> Decimal:
    return v.quantize(CENT, rounding=ROUND_HALF_UP)


# ---- pay periods (BR-PAY-1) ------------------------------------------------------
def period_for(day: date, pay_period: str, week_start: int) -> tuple[date, date]:
    """Period containing ``day``. Weekly periods start on ``week_start`` (0 = Monday)."""
    if pay_period == "monthly":
        last = calendar.monthrange(day.year, day.month)[1]
        return day.replace(day=1), day.replace(day=last)
    start = day - timedelta(days=(day.weekday() - week_start) % 7)
    return start, start + timedelta(days=6)


def days_between(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def working_days_in_month(year: int, month: int, work_days: Iterable[int]) -> int:
    wd = set(work_days)
    last = calendar.monthrange(year, month)[1]
    return sum(1 for d in range(1, last + 1) if date(year, month, d).weekday() in wd)


# ---- per-day inputs ------------------------------------------------------------------
@dataclass(frozen=True)
class Rate:
    wage_type: str  # "daily" | "monthly"
    amount: Decimal


@dataclass(frozen=True)
class DayInput:
    day: date
    status: str | None  # present | absent | half_day | leave | None (not marked)
    overtime_hours: Decimal = ZERO
    rate: Rate | None = None  # wage in force that day (BR-PAY-2); None = no wage set yet


@dataclass(frozen=True)
class Rules:
    work_days: frozenset[int]
    ot_multiplier: Decimal


# Fraction of a day paid, by wage type and status (BR-PAY-3/4, P4: leave unpaid for daily,
# paid for monthly staff). Unmarked working days: unpaid for daily wage (paid per day worked),
# paid for monthly salary (exception-based: salary runs unless marked absent) — D-047.
_DAILY_UNITS = {"present": Decimal(1), "half_day": Decimal("0.5"), "absent": ZERO, "leave": ZERO}
_MONTHLY_UNITS = {
    "present": Decimal(1),
    "half_day": Decimal("0.5"),
    "absent": ZERO,
    "leave": Decimal(1),
}


@dataclass(frozen=True)
class DayResult:
    day: date
    status: str | None
    wage_type: str | None
    day_rate: Decimal  # daily rate, or monthly salary ÷ working days in that month
    units: Decimal
    base: Decimal
    overtime_hours: Decimal
    overtime: Decimal
    note: str | None = None
    day_off: bool = False


def calc_day(d: DayInput, rules: Rules) -> DayResult:
    off = d.day.weekday() not in rules.work_days
    if d.rate is None:
        return DayResult(
            d.day, d.status, None, ZERO, ZERO, ZERO, d.overtime_hours, ZERO, "no wage rate", off
        )
    if d.rate.wage_type == "monthly":
        wd = working_days_in_month(d.day.year, d.day.month, rules.work_days)
        day_rate = d.rate.amount / wd if wd else ZERO
        if d.status is None:
            units = ZERO if off else Decimal(1)
        else:
            units = _MONTHLY_UNITS.get(d.status, ZERO)
        # Leave on a non-working day is not paid twice; work on an off day is paid as an extra day.
        if off and d.status == "leave":
            units = ZERO
    else:
        day_rate = d.rate.amount
        units = _DAILY_UNITS.get(d.status or "", ZERO)
    hourly = day_rate / HOURS_PER_DAY
    ot = (
        d.overtime_hours * hourly * rules.ot_multiplier
        if d.status in ("present", "half_day")
        else ZERO
    )
    return DayResult(
        day=d.day,
        status=d.status,
        wage_type=d.rate.wage_type,
        day_rate=day_rate,
        units=units,
        base=day_rate * units,
        overtime_hours=d.overtime_hours if d.status in ("present", "half_day") else ZERO,
        overtime=ot,
        note="not marked: salary paid" if d.status is None and not off and units > 0 else None,
        day_off=off,
    )


# ---- a worker's line -------------------------------------------------------------------
@dataclass
class LineCalc:
    wage_type: str
    days_present: Decimal = ZERO
    days_half: Decimal = ZERO
    days_absent: Decimal = ZERO
    days_leave: Decimal = ZERO
    days_unmarked: Decimal = ZERO
    overtime_hours: Decimal = ZERO
    base_amount: Decimal = ZERO
    overtime_amount: Decimal = ZERO
    days: list[DayResult] = field(default_factory=list)

    def breakdown(self) -> dict[str, object]:
        return {
            "days": [
                {
                    "date": r.day.isoformat(),
                    "status": r.status,
                    "wage_type": r.wage_type,
                    "day_rate": str(money(r.day_rate)),
                    "units": str(r.units),
                    "base": str(money(r.base)),
                    "overtime_hours": str(r.overtime_hours),
                    "overtime": str(money(r.overtime)),
                    **({"note": r.note} if r.note else {}),
                    **({"day_off": True} if r.day_off else {}),
                }
                for r in self.days
            ]
        }


def calc_line(days: Sequence[DayInput], rules: Rules) -> LineCalc:
    results = [calc_day(d, rules) for d in sorted(days, key=lambda x: x.day)]
    wage_type = next((r.wage_type for r in reversed(results) if r.wage_type), "daily")
    line = LineCalc(wage_type=wage_type, days=results)
    counters = {
        "present": "days_present",
        "half_day": "days_half",
        "absent": "days_absent",
        "leave": "days_leave",
    }
    base = ot = ZERO
    for r in results:
        if r.status is None and r.day.weekday() not in rules.work_days:
            attr = None  # unmarked day off is not a missing day
        else:
            attr = counters.get(r.status or "", "days_unmarked")
        if attr:
            setattr(line, attr, getattr(line, attr) + 1)
        line.overtime_hours += r.overtime_hours
        base += r.base
        ot += r.overtime
    line.base_amount = money(base)
    line.overtime_amount = money(ot)
    return line


# ---- adjustments and advance recovery (BR-PAY-6/7) -------------------------------------
@dataclass(frozen=True)
class Outstanding:
    advance_id: object
    given_on: date
    remaining: Decimal


@dataclass(frozen=True)
class Totals:
    additions: Decimal
    deductions: Decimal
    advance_recovery: Decimal
    net: Decimal
    recoveries: list[tuple[object, Decimal]]  # (advance_id, amount)


class NegativeNet(ValueError):
    pass


def settle(
    base: Decimal,
    overtime: Decimal,
    additions: Decimal,
    deductions: Decimal,
    advances: Sequence[Outstanding],
) -> Totals:
    """Apply manual items, then recover outstanding advances oldest-first while net stays >= 0."""
    gross = money(base + overtime + additions - deductions)
    if gross < 0:
        raise NegativeNet(f"Deductions exceed earnings by {-gross}")
    remaining = gross
    recoveries: list[tuple[object, Decimal]] = []
    for adv in sorted(advances, key=lambda a: a.given_on):
        if remaining <= 0:
            break
        take = min(adv.remaining, remaining)
        if take > 0:
            recoveries.append((adv.advance_id, money(take)))
            remaining -= take
    recovered = money(sum((amt for _, amt in recoveries), ZERO))
    return Totals(
        additions=money(additions),
        deductions=money(deductions),
        advance_recovery=recovered,
        net=money(gross - recovered),
        recoveries=recoveries,
    )
