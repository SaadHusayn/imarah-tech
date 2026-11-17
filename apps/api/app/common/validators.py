"""Reusable field normalisers/validators and DB-conflict mapping."""

import re
from collections.abc import Mapping

from sqlalchemy.exc import IntegrityError

from app.core.errors import Conflict

_CNIC_DIGITS = re.compile(r"^\d{13}$")


def normalise_cnic(v: str | None) -> str | None:
    """Accept '4210112345671' or '42101-1234567-1' → '42101-1234567-1'."""
    if v is None:
        return None
    digits = re.sub(r"[\s-]", "", v.strip())
    if not digits:
        return None
    if not _CNIC_DIGITS.match(digits):
        raise ValueError("CNIC must have 13 digits (#####-#######-#)")
    return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"


def blank_to_none(v: str | None) -> str | None:
    if v is None:
        return None
    v = v.strip()
    return v or None


def raise_conflict_from(exc: IntegrityError, constraints: Mapping[str, tuple[str, str]]) -> None:
    """Translate a known unique/exclusion violation into a 409; re-raise anything else.

    constraints: constraint name → (error code, message)
    """
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    name = getattr(diag, "constraint_name", None) or ""
    if name in constraints:
        code, message = constraints[name]
        raise Conflict(message, code=code) from exc
    raise exc
