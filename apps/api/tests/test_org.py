import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.common.enums import Role
from app.core.storage import MemoryStorage
from app.modules.orgs.schemas import OrgSettings
from tests.helpers import API, make_user, signup


def _png(size: tuple[int, int] = (64, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, (200, 30, 30, 128)).save(buf, format="PNG")
    return buf.getvalue()


def test_get_org_defaults(client: TestClient) -> None:
    owner = signup(client, company="Gulshan Builders")
    r = client.get(f"{API}/org", headers=owner.headers)
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Gulshan Builders"
    assert body["currency"] == "PKR"
    assert body["settings"]["pay_period"] == "weekly"
    assert body["settings"]["work_days"] == [0, 1, 2, 3, 4, 5]
    assert body["settings"]["cv"]["match_threshold"] == "0.45"


def test_patch_settings_deep_merge(client: TestClient) -> None:
    owner = signup(client)
    r = client.patch(
        f"{API}/org",
        headers=owner.headers,
        json={"name": "Renamed", "settings": {"pay_period": "monthly", "cv": {"min_face_px": 60}}},
    )
    assert r.status_code == 200, r.text
    s = r.json()["settings"]
    assert r.json()["name"] == "Renamed"
    assert s["pay_period"] == "monthly"
    assert s["cv"]["min_face_px"] == 60
    assert s["cv"]["confirm_seconds"] == 5  # untouched nested value kept


@pytest.mark.parametrize(
    "patch",
    [
        {"settings": {"shift_start": "18:00", "shift_end": "08:00"}},
        {"settings": {"half_day_hours": 8}},
        {"settings": {"work_days": []}},
        {"settings": {"unknown_key": 1}},
        {"timezone": "Mars/Olympus"},
    ],
)
def test_invalid_settings_rejected(client: TestClient, patch: dict) -> None:  # type: ignore[type-arg]
    owner = signup(client)
    r = client.patch(f"{API}/org", headers=owner.headers, json=patch)
    assert r.status_code == 422, r.text


def test_only_admin_updates_org(client: TestClient, db: Session) -> None:
    owner = signup(client)
    sm = make_user(db, owner.org_id, Role.SITE_MANAGER)
    assert client.get(f"{API}/org", headers=sm.headers).status_code == 200
    assert client.patch(f"{API}/org", headers=sm.headers, json={"name": "X"}).status_code == 403


def test_logo_upload(client: TestClient, storage: MemoryStorage) -> None:
    owner = signup(client)
    r = client.post(
        f"{API}/org/logo",
        headers=owner.headers,
        files={"file": ("logo.png", _png((2400, 1200)), "image/png")},
    )
    assert r.status_code == 200, r.text
    assert r.json()["logo_url"].startswith("memory://")
    # stored resized (≤1600) + thumbnail, PNG kept for transparency
    keys = list(storage.objects)
    assert len(keys) == 2
    main_key = next(k for k in keys if "_thumb" not in k)
    with Image.open(io.BytesIO(storage.objects[main_key][0])) as img:
        assert max(img.size) == 1600
        assert img.format == "PNG"


def test_logo_rejects_non_image(client: TestClient) -> None:
    owner = signup(client)
    r = client.post(
        f"{API}/org/logo",
        headers=owner.headers,
        files={"file": ("x.png", b"not an image at all", "image/png")},
    )
    assert r.status_code == 415
    assert r.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_org_settings_model_defaults_roundtrip() -> None:
    s = OrgSettings()
    assert OrgSettings.from_db(s.to_db()) == s
    assert OrgSettings.from_db({}) == s
