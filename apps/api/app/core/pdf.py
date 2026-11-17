"""HTML → PDF via Jinja2 + WeasyPrint (docs/03-architecture.md §4.8). Generated on demand."""

import base64
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, select_autoescape

TEMPLATES = Path(__file__).resolve().parents[1] / "templates" / "pdf"


def _money(v: Decimal | str | int | float | None) -> str:
    if v is None or v == "":
        return "—"
    d = Decimal(str(v))
    sign = "-" if d < 0 else ""
    d = abs(d)
    whole = f"{int(d):,}"
    frac = d - int(d)
    return f"{sign}Rs {whole}" + (f".{int((frac * 100).quantize(Decimal(1))):02d}" if frac else "")


def _date(v: date | datetime | str | None, tz: str = "Asia/Karachi") -> str:
    if not v:
        return "—"
    if isinstance(v, str):
        v = date.fromisoformat(v[:10])
    if isinstance(v, datetime):
        v = v.astimezone(ZoneInfo(tz)).date()
    return f"{v.day} {v:%b %Y}"


@lru_cache
def _env() -> Environment:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    env.filters["money"] = _money
    env.filters["date"] = _date
    return env


def data_uri(content: bytes, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(content).decode()}"


def render_pdf(template: str, **ctx: Any) -> bytes:
    from weasyprint import HTML  # heavy import; only when a PDF is requested

    html = _env().get_template(template).render(generated_at=datetime.now(), **ctx)
    pdf: bytes = HTML(string=html, base_url=str(TEMPLATES)).write_pdf()
    return pdf
