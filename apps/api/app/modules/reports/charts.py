"""Tiny inline-SVG charts for the PDF reports (WeasyPrint renders SVG; no JS there)."""

from markupsafe import Markup, escape

from app.modules.reports.schemas import DayCounts, ProgressPoint

W, H, PAD_L, PAD_B, PAD_T, PAD_R = 620, 150, 30, 18, 8, 22
MUTED, GRID, ACCENT, PLAN = "#64748b", "#e2e8f0", "#2563eb", "#94a3b8"


def _frame(max_y: float, unit: str = "") -> list[str]:
    parts = []
    for i in range(5):
        v = max_y * i / 4
        y = H - PAD_B - (H - PAD_B - PAD_T) * i / 4
        parts.append(
            f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}"/>'
            f'<text x="{PAD_L - 4}" y="{y + 3:.1f}" font-size="7" fill="{MUTED}" '
            f'text-anchor="end">{v:.0f}{unit}</text>'
        )
    return parts


def _x(i: int, n: int) -> float:
    return PAD_L + (W - PAD_L - PAD_R) * (i / (n - 1) if n > 1 else 0.5)


def _y(v: float, max_y: float) -> float:
    return H - PAD_B - (H - PAD_B - PAD_T) * (v / max_y if max_y else 0)


def progress_svg(series: list[ProgressPoint]) -> Markup:
    if len(series) < 2:
        return Markup("")
    n = len(series)
    actual = " ".join(
        f"{_x(i, n):.1f},{_y(float(p.progress_pct), 100):.1f}" for i, p in enumerate(series)
    )
    plan = " ".join(
        f"{_x(i, n):.1f},{_y(float(p.planned_pct), 100):.1f}" for i, p in enumerate(series)
    )
    labels = [
        f'<text x="{_x(i, n):.1f}" y="{H - 5}" font-size="7" fill="{MUTED}" text-anchor="middle">'
        f"{escape(p.day.strftime('%d %b'))}</text>"
        for i, p in enumerate(series)
        if i in (0, n - 1) or (n > 6 and i == n // 2)
    ]
    return Markup(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {W} {H}">'
        + "".join(_frame(100, "%"))
        + f'<polyline points="{plan}" fill="none" stroke="{PLAN}" stroke-width="1.5" '
        'stroke-dasharray="4 3"/>'
        + f'<polyline points="{actual}" fill="none" stroke="{ACCENT}" stroke-width="2"/>'
        + "".join(labels)
        + "</svg>"
    )


def attendance_svg(days: list[DayCounts]) -> Markup:
    if not days:
        return Markup("")
    n = len(days)
    top = max(max(d.present + d.half_day for d in days), 1)
    max_y = float(top + (4 - top % 4) % 4) or 4.0
    slot = (W - PAD_L - PAD_R) / n
    bw = max(2.0, slot * 0.6)
    bars = []
    for i, d in enumerate(days):
        x = PAD_L + slot * i + (slot - bw) / 2
        yp = _y(d.present, max_y)
        yh = _y(d.present + d.half_day, max_y)
        bars.append(
            f'<rect x="{x:.1f}" y="{yp:.1f}" width="{bw:.1f}" height="{H - PAD_B - yp:.1f}" '
            f'fill="{ACCENT}"/>'
            f'<rect x="{x:.1f}" y="{yh:.1f}" width="{bw:.1f}" height="{yp - yh:.1f}" '
            f'fill="{PLAN}"/>'
        )
        if i in (0, n - 1) or (n > 6 and i == n // 2):
            bars.append(
                f'<text x="{x + bw / 2:.1f}" y="{H - 5}" font-size="7" fill="{MUTED}" '
                f'text-anchor="middle">{escape(d.day.strftime("%d %b"))}</text>'
            )
    return Markup(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="100%" viewBox="0 0 {W} {H}">'
        + "".join(_frame(max_y))
        + "".join(bars)
        + "</svg>"
    )
