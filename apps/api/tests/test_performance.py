"""NFR-06: attendance sheet for 200 workers loads < 2 s and saves < 2 s.

Measured in-process (TestClient, real Postgres); network adds little on top. The budget is
asserted with headroom so a slow CI box does not flake, and the timings are printed.
"""

import time

from fastapi.testclient import TestClient

from tests.helpers import API, create_project, create_worker, signup

N = 200
DAY = "2026-11-10"


def test_attendance_sheet_200_workers(client: TestClient) -> None:
    oa = signup(client)
    p = create_project(client, oa)
    ids = []
    for i in range(N):
        w = create_worker(client, oa, full_name=f"Worker {i:03d}")
        r = client.post(
            f"{API}/workers/{w['id']}/assignments",
            headers=oa.headers,
            json={"project_id": p["id"], "start_date": "2026-11-02"},
        )
        assert r.status_code == 201
        ids.append(w["id"])
    url = f"{API}/projects/{p['id']}/attendance/{DAY}"

    t0 = time.perf_counter()
    sheet = client.get(url, headers=oa.headers)
    load_empty = time.perf_counter() - t0
    assert sheet.status_code == 200 and len(sheet.json()["rows"]) == N

    body = {
        "records": [
            {"worker_id": wid, "status": "present" if i % 7 else "absent", "overtime_hours": "1"}
            for i, wid in enumerate(ids)
        ]
    }
    t0 = time.perf_counter()
    saved = client.put(url, headers=oa.headers, json=body)
    save = time.perf_counter() - t0
    assert saved.status_code == 200, saved.text

    t0 = time.perf_counter()
    full = client.get(url, headers=oa.headers)
    load_full = time.perf_counter() - t0
    assert full.json()["summary"]["present"] == N - len(range(0, N, 7))

    t0 = time.perf_counter()
    rpt = client.get(
        f"{API}/reports/attendance",
        headers=oa.headers,
        params={"project_id": p["id"], "from": "2026-11-01", "to": "2026-11-30"},
    )
    report = time.perf_counter() - t0
    assert rpt.status_code == 200

    print(
        f"\n200 workers: load empty {load_empty:.3f}s · save {save:.3f}s · "
        f"load saved {load_full:.3f}s · R1 month {report:.3f}s"
    )
    assert load_empty < 2 and save < 2 and load_full < 2 and report < 2
