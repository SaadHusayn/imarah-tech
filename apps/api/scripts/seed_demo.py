# ruff: noqa: E501  - data tables read better one row per line
"""Seed the demo organisation (docs/04-data-model.md §5).

    cd apps/api && .venv/bin/python -m scripts.seed_demo            # uses DATABASE_URL / S3_*
    cd apps/api && .venv/bin/python -m scripts.seed_demo --suffix 2 # a second, separate copy

Everything goes through the real API in-process (FastAPI TestClient), so every business rule,
audit row and file upload is exactly what the app would produce. The two background jobs that
normally run on a timer (CV end-of-day close, notification scans) are run once at the end.

Creates: org "Demo Builders" · 1 org admin, 2 site managers, 2 contractor logins, 1 viewer ·
2 projects · 3 contractors with contracts + payments · 40 workers with wage history ·
14 days of attendance (manual + CV events for the last 6 days on Tower A) · 1 finalized
(partly paid) + 1 draft payroll run · insurance (group cover, one expiring, one expired) ·
10 materials / 3 suppliers / 30 stock transactions · milestones + tasks with progress
history · 5 daily reports · 8 violations (manual + CV with snapshots) · 2 incidents ·
1 CV device · a materials-camera zone + 1 suggested consumption to confirm. All names are
fictional.
"""

import argparse
import io
import json
import logging
import random
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

import app.db_models
from app.core.db import SessionLocal
from app.main import app
from app.modules.integrations_cv.service import close_pending_days
from app.modules.notifications.scans import run_all

API = "/api/v1"
PASSWORD = "ImarahDemo#2026"
TZ = ZoneInfo("Asia/Karachi")
rnd = random.Random(2026)

FIRST = [
    "Ali", "Bilal", "Usman", "Hamza", "Imran", "Kashif", "Naveed", "Zahid", "Asif", "Tariq",
    "Shahid", "Fahad", "Waqas", "Javed", "Rashid", "Sajid", "Nadeem", "Farhan", "Adeel", "Rizwan",
    "Arif", "Khalid", "Saleem", "Majid", "Junaid", "Danish", "Owais", "Qasim", "Yasir", "Zubair",
    "Akram", "Nasir", "Iqbal", "Shakeel", "Sohail", "Wasim", "Amjad", "Ghulam", "Mushtaq", "Pervez",
]  # fmt: skip
LAST = ["Khan", "Ahmed", "Raza", "Hussain", "Iqbal", "Butt", "Malik", "Shah", "Chaudhry", "Abbasi"]


class Seeder:
    def __init__(self, suffix: str) -> None:
        self.c = TestClient(app, raise_server_exceptions=True)
        self.sfx = suffix
        self.today = datetime.now(TZ).date()
        self.tokens: dict[str, str] = {}
        self.cnic_n = int(uuid.uuid4().int % 9_000_000) + 1_000_000

    # ---- http ------------------------------------------------------------------------
    def call(
        self, method: str, path: str, who: str = "oa", expect: tuple[int, ...] = (200, 201, 204),
        **kw: Any,
    ) -> Any:  # fmt: skip
        headers = kw.pop("headers", {})
        if who:
            headers["Authorization"] = f"Bearer {self.tokens[who]}"
        r = self.c.request(method, API + path, headers=headers, **kw)
        if r.status_code not in expect:
            sys.exit(f"✗ {method} {path} → {r.status_code}: {r.text[:400]}")
        return (
            r.json()
            if r.content and r.headers.get("content-type", "").startswith("application/json")
            else None
        )

    def email(self, local: str) -> str:
        return f"{local}{self.sfx}@demo-builders.pk"

    def cnic(self) -> str:
        self.cnic_n += 1
        return f"35202-{self.cnic_n:07d}-{rnd.randint(1, 9)}"

    def d(self, days_ago: int) -> date:
        return self.today - timedelta(days=days_ago)

    # ---- steps -----------------------------------------------------------------------
    def org_and_users(self) -> None:
        r = self.c.post(
            f"{API}/auth/login", json={"email": self.email("admin"), "password": PASSWORD}
        )
        if r.status_code == 200:
            sys.exit(f"Already seeded ({self.email('admin')}). Use --suffix to make another copy.")
        r = self.call(
            "POST", "/auth/signup", who="",
            json={"full_name": "Saima Qureshi", "email": self.email("admin"), "password": PASSWORD,
                  "company_name": f"Demo Builders{(' ' + self.sfx) if self.sfx else ''}"},
        )  # fmt: skip
        self.tokens["oa"] = r["access_token"]
        self.call("PATCH", "/org", json={"settings": {"insurance_expiry_days": 30}})
        self.call("POST", "/org/logo", files={"file": ("logo.png", logo_png(), "image/png")})
        self.users: dict[str, str] = {}
        for key, name, role in (
            ("sm1", "Kamran Siddiqui", "site_manager"),
            ("sm2", "Ayesha Malik", "site_manager"),
            ("vw", "Hina Javed", "viewer"),
        ):
            res = self.call(
                "POST", "/users", json={"email": self.email(key), "full_name": name, "role": role}
            )
            self.users[key] = res["user"]["id"]
            self._activate(key, self.email(key), res["temp_password"])

    def _activate(self, key: str, email: str, temp: str) -> None:
        login = self.call("POST", "/auth/login", who="", json={"email": email, "password": temp})
        self.tokens[key] = login["access_token"]
        changed = self.call(
            "POST", "/auth/change-password", who=key,
            json={"current_password": temp, "new_password": PASSWORD},
        )  # fmt: skip
        self.tokens[key] = changed["access_token"]

    def projects(self) -> None:
        self.pa = self.call("POST", "/projects", json={
            "code": f"TWA{self.sfx}", "name": "Tower A — Gulberg Residency", "client_name": "Gulberg Estates",
            "address": "Main Boulevard, Gulberg III, Lahore", "latitude": "31.5104", "longitude": "74.3434",
            "start_date": str(self.d(110)), "expected_end_date": str(self.d(-170)),
            "budget": "45000000", "status": "active",
        })  # fmt: skip
        self.pb = self.call("POST", "/projects", json={
            "code": f"WHB{self.sfx}", "name": "Warehouse B — Sundar Estate", "client_name": "Sundar Logistics",
            "address": "Sundar Industrial Estate, Raiwind Road, Lahore",
            "start_date": str(self.d(35)), "expected_end_date": str(self.d(-300)),
            "budget": "30000000", "status": "active",
        })  # fmt: skip
        self.call(
            "PUT",
            f"/projects/{self.pa['id']}/members",
            json={"user_ids": [self.users["sm1"], self.users["vw"]]},
        )
        self.call(
            "PUT",
            f"/projects/{self.pb['id']}/members",
            json={"user_ids": [self.users["sm2"], self.users["vw"]]},
        )
        for p in (self.pa, self.pb):
            self.call(
                "PUT",
                f"/projects/{p['id']}/ppe-requirements",
                json={"items": ["helmet", "vest", "boots"]},
            )

    def contractors(self) -> None:
        specs = [
            ("Rana Construction Co.", "Rana Tariq", "masonry", "firm"),
            ("Steel Fix Services", "Imtiaz Ahmed", "steel fixing", "firm"),
            ("Bright Electric Works", "Shoaib Akhtar", "electrical", "individual"),
        ]
        self.ctr = []
        for company, person, trade, typ in specs:
            body = {
                "type": typ,
                "name": person,
                "phone": f"0300-{rnd.randint(1000000, 9999999)}",
                "trade_specialty": trade,
            }
            if typ == "firm":
                body["company_name"] = company
            self.ctr.append(self.call("POST", "/contractors", json=body))
        a, b = self.pa["id"], self.pb["id"]
        self.contracts = [
            self.call("POST", "/contracts", json={"contractor_id": self.ctr[0]["id"], "project_id": a, "title": "Brickwork & plaster, floors 1–6",
                                                  "agreed_amount": "4500000", "start_date": str(self.d(100)), "status": "active"}),
            self.call("POST", "/contracts", json={"contractor_id": self.ctr[1]["id"], "project_id": a, "title": "Rebar fixing, frame",
                                                  "agreed_amount": "3200000", "start_date": str(self.d(90)), "status": "active"}),
            self.call("POST", "/contracts", json={"contractor_id": self.ctr[2]["id"], "project_id": b, "title": "Electrical first fix",
                                                  "agreed_amount": "2100000", "start_date": str(self.d(20)), "status": "active"}),
            self.call("POST", "/contracts", json={"contractor_id": self.ctr[0]["id"], "project_id": b, "title": "Boundary wall",
                                                  "agreed_amount": "1250000", "start_date": str(self.d(25)), "status": "active"}),
        ]  # fmt: skip
        for k, amount, ago, method in (
            (0, "900000", 60, "bank"),
            (0, "650000", 20, "cheque"),
            (1, "800000", 30, "bank"),
            (3, "300000", 10, "cash"),
        ):
            self.call("POST", f"/contracts/{self.contracts[k]['id']}/payments",
                      json={"paid_on": str(self.d(ago)), "amount": amount, "method": method, "reference": f"PAY-{ago}"})  # fmt: skip
        for key, idx in (("ct1", 0), ("ct2", 1)):
            res = self.call(
                "POST", f"/contractors/{self.ctr[idx]['id']}/login", json={"email": self.email(key)}
            )
            self._activate(key, self.email(key), res["temp_password"])

    def workers(self) -> None:
        # (project, contractor index or None, trade, wage_type, rate)
        plan: list[tuple[str, int | None, str, str, int]] = []
        plan += [("a", None, "mason", "daily", 2800)] * 4 + [
            ("a", None, "labourer", "daily", 1800)
        ] * 4
        plan += [
            ("a", None, "electrician", "monthly", 65000),
            ("a", None, "other", "monthly", 90000),
        ]
        plan += [("a", 0, "mason", "daily", 2600)] * 6 + [("a", 0, "helper", "daily", 1700)] * 4
        plan += [("a", 1, "steel_fixer", "daily", 2900)] * 6
        plan += [("b", None, "labourer", "daily", 1800)] * 3 + [
            ("b", None, "carpenter", "daily", 2700)
        ] * 2
        plan += [("b", 2, "electrician", "daily", 3000)] * 4 + [
            ("b", 0, "mason", "daily", 2600)
        ] * 3
        plan += [("b", None, "plumber", "daily", 2800)] * 2
        names = rnd.sample([f"{f} {s}" for f in FIRST for s in LAST], len(plan))
        self.crew: dict[str, list[dict[str, Any]]] = {"a": [], "b": []}
        for (proj, cidx, trade, wtype, rate), name in zip(plan, names, strict=True):
            join = self.d(rnd.randint(150, 400))
            w = self.call("POST", "/workers", json={
                "full_name": name, "father_name": f"{rnd.choice(FIRST)} {name.split()[-1]}", "cnic": self.cnic(),
                "phone": f"03{rnd.randint(0, 4)}{rnd.randint(0, 9)}-{rnd.randint(1000000, 9999999)}",
                "trade": trade, "skill_level": "skilled" if rate >= 2500 else "unskilled",
                "join_date": str(join), "wage_type": wtype, "rate": str(rate - 200 if wtype == "daily" else rate - 5000),
                "contractor_id": self.ctr[cidx]["id"] if cidx is not None else None,
                "biometric_consent": proj == "a",
                "emergency_contact_name": rnd.choice(FIRST), "emergency_contact_phone": f"0321-{rnd.randint(1000000, 9999999)}",
            })  # fmt: skip
            # wage history: everyone got a raise ~2 months ago
            self.call("POST", f"/workers/{w['id']}/wage-rates", json={
                "wage_type": wtype, "rate": str(rate), "effective_from": str(self.d(60)), "note": "Annual revision",
            })  # fmt: skip
            pid = self.pa["id"] if proj == "a" else self.pb["id"]
            start = max(
                join, date.fromisoformat((self.pa if proj == "a" else self.pb)["start_date"])
            )
            self.call(
                "POST",
                f"/workers/{w['id']}/assignments",
                json={"project_id": pid, "start_date": str(start)},
            )
            w["_cidx"] = cidx
            self.crew[proj].append(w)
        # an advance for a direct worker, recovered from the next payroll
        self.call("POST", f"/workers/{self.crew['a'][0]['id']}/advances",
                  json={"project_id": self.pa["id"], "given_on": str(self.d(12)), "amount": "5000", "note": "Family emergency"})  # fmt: skip

    def manual_attendance(self) -> None:
        """Days 14..7 ago on Tower A and all 14 days on Warehouse B: marked by site managers."""
        for proj, sm, days in (("a", "sm1", range(14, 6, -1)), ("b", "sm2", range(14, 0, -1))):
            pid = (self.pa if proj == "a" else self.pb)["id"]
            for ago in days:
                day = self.d(ago)
                if day.weekday() == 6:  # Sunday off
                    continue
                recs = []
                for w in self.crew[proj]:
                    roll = rnd.random()
                    if roll < 0.06:
                        recs.append({"worker_id": w["id"], "status": "absent"})
                    elif roll < 0.09:
                        recs.append(
                            {"worker_id": w["id"], "status": "leave", "notes": "Village visit"}
                        )
                    elif roll < 0.15:
                        recs.append(
                            {
                                "worker_id": w["id"],
                                "status": "half_day",
                                "check_in": "08:00",
                                "check_out": "13:00",
                            }
                        )
                    else:
                        ot = rnd.choice([0, 0, 0, 1, 2])
                        recs.append({"worker_id": w["id"], "status": "present", "check_in": "08:00",
                                     "check_out": f"{17 + ot}:00", "overtime_hours": str(ot)})  # fmt: skip
                self.call(
                    "PUT", f"/projects/{pid}/attendance/{day}", who=sm, json={"records": recs}
                )

    def cv(self) -> None:
        self.call("PATCH", f"/projects/{self.pa['id']}", json={"cv_enabled": True})
        res = self.call(
            "POST",
            "/cv-devices",
            json={"name": "Tower A gate laptop", "project_ids": [self.pa["id"]]},
        )
        self.cv_key = res["api_key"]
        hdr = {"X-API-Key": self.cv_key}
        now = datetime.now(UTC)
        events = []
        for ago in range(6, -1, -1):
            day = self.d(ago)
            if day.weekday() == 6:
                continue
            for i, w in enumerate(self.crew["a"]):
                if rnd.random() < 0.07:
                    continue  # never came → end-of-day marks absent
                tin = datetime.combine(day, datetime.min.time(), TZ) + timedelta(
                    hours=7, minutes=rnd.randint(45, 80)
                )
                exit_h = 17 + rnd.choice([0, 0, 0.5, 1, 2])
                tout = datetime.combine(day, datetime.min.time(), TZ) + timedelta(
                    hours=exit_h, minutes=rnd.randint(0, 25)
                )
                if i % 13 == 5 and ago == 2:
                    tout = tin + timedelta(hours=3)  # left early → short hours
                pairs = [(tin, "entry")]
                if not (i % 11 == 3 and ago in (1, 3)) and ago != 0:
                    pairs.append((tout, "exit"))  # some forgot to exit → missing exit flag
                for ts, direction in pairs:
                    if ts > now - timedelta(minutes=2):
                        continue
                    events.append({
                        "event_id": str(uuid.uuid4()), "project_id": self.pa["id"], "camera_id": "gate-01",
                        "worker_id": w["id"], "id_confidence": round(rnd.uniform(0.62, 0.96), 3),
                        "liveness": "not_checked", "seen_at": ts.isoformat(), "direction": direction,
                    })  # fmt: skip
        for i in range(0, len(events), 100):
            self.call(
                "POST",
                "/integrations/cv/attendance-events",
                who="",
                headers=dict(hdr),
                json={"events": events[i : i + 100]},
            )
        # 4 PPE violations from the (dummy) safety camera
        types = [["no_helmet"], ["no_vest"], ["no_helmet", "no_vest"], ["no_boots"]]
        for k, missing in enumerate(types):
            who = self.crew["a"][10 + k * 3] if k != 1 else None
            ev = {
                "event_id": str(uuid.uuid4()), "project_id": self.pa["id"], "camera_id": "site-01",
                "track_id": f"site-01:{100 + k}", "detected_at": (now - timedelta(days=k, hours=2)).isoformat(),
                "violation_duration_seconds": 12.5 + k, "violations": missing,
                "ppe": {m.removeprefix("no_"): {"present": False, "confidence": 0.9} for m in missing},
                "person_bbox": {"x": 300, "y": 80, "w": 140, "h": 330, "frame_w": 960, "frame_h": 540},
                "worker_id": who["id"] if who else None, "id_confidence": 0.71 if who else None,
                "face_px": 64 if who else None,
            }  # fmt: skip
            self.call("POST", "/integrations/cv/safety-events", who="", headers=dict(hdr),
                      data={"event": json.dumps(ev)}, files={"snapshot": ("s.jpg", snapshot_jpg(missing), "image/jpeg")})  # fmt: skip
        # Materials camera (Phase 8): a cement-store zone and one consumption waiting for the SM
        cam = "station-01-materials"
        self.call("PUT", f"/integrations/cv/projects/{self.pa['id']}/material-zones", who="", headers=dict(hdr),
                  params={"camera_id": cam},
                  json={"zones": [{"zone_key": "Z1", "name": "Cement store", "box": [0.05, 0.3, 0.55, 0.95],
                                   "material_id": self.mats[0]["id"]}]})  # fmt: skip
        obs = {
            "event_id": str(uuid.uuid4()), "project_id": self.pa["id"], "camera_id": cam,
            "observed_at": (now - timedelta(minutes=40)).isoformat(), "mode": "accurate",
            "counts": [{"label": "cement bags", "present": 16, "used": 4}],
            "zones": [{"zone_key": "Z1", "sees": "cement bags", "status": "present", "label": "cement bags"}],
            "used": [{"kind": "items", "label": "cement bags", "count": 4, "zone_key": "Z1", "item_ids": [3, 7, 8, 12]}],
        }  # fmt: skip
        self.call("POST", "/integrations/cv/material-observations", who="", headers=dict(hdr),
                  data={"event": json.dumps(obs)}, files={"snapshot": ("m.jpg", materials_jpg(), "image/jpeg")})  # fmt: skip

    def plan_and_progress(self) -> None:
        a0 = date.fromisoformat(self.pa["start_date"])
        spec = [
            ("Site preparation", 10, [("Survey & layout", 1, 0, 10, 100), ("Excavation", 2, 5, 25, 100)]),
            ("Foundation", 25, [("Piling", 3, 20, 50, 100), ("Raft foundation", 3, 45, 75, 100)]),
            ("Structure", 45, [("Columns floors 1–3", 2, 70, 105, 95), ("Slabs floors 1–3", 2, 80, 115, 70),
                               ("Columns floors 4–6", 2, 105, 140, 20), ("Slabs floors 4–6", 2, 115, 160, 0)]),
            ("Finishing", 20, [("Brickwork", 2, 95, 200, 25), ("Plaster", 1, 140, 230, 0), ("Electrical first fix", 1, 120, 210, 10)]),
        ]  # fmt: skip
        self.tasks: dict[str, dict[str, Any]] = {}
        for order, (mname, weight, tasks) in enumerate(spec):
            ms = self.call(
                "POST",
                f"/projects/{self.pa['id']}/milestones",
                json={"name": mname, "weight_pct": str(weight), "sort_order": order},
            )
            for torder, (tname, tw, s, e, pct) in enumerate(tasks):
                contract = (
                    self.contracts[0]["id"]
                    if tname == "Brickwork"
                    else self.contracts[1]["id"]
                    if "Columns" in tname
                    else None
                )
                t = self.call("POST", f"/projects/{self.pa['id']}/tasks", json={
                    "milestone_id": ms["id"], "name": tname, "weight": str(tw), "sort_order": torder,
                    "planned_start": str(a0 + timedelta(days=s)), "planned_end": str(a0 + timedelta(days=e)),
                    "contract_id": contract,
                })  # fmt: skip
                self.tasks[tname] = t
                if pct:
                    done = a0 + timedelta(days=e)
                    steps = [pct * f // 100 for f in (35, 70, 100)]
                    starts = a0 + timedelta(days=s)
                    for k, val in enumerate(steps):
                        when = min(
                            self.d(1), starts + (min(done, self.d(1)) - starts) * (k + 1) / 3
                        )
                        self.call("POST", f"/tasks/{t['id']}/progress-updates", who="sm1",
                                  json={"new_pct": str(max(val, 1)), "effective_date": str(when), "note": None if k < 2 else "Checked on site"},
                                  expect=(201, 400))  # fmt: skip
        b0 = date.fromisoformat(self.pb["start_date"])
        ms = self.call(
            "POST",
            f"/projects/{self.pb['id']}/milestones",
            json={"name": "Site & foundation", "weight_pct": "40"},
        )
        self.call(
            "POST",
            f"/projects/{self.pb['id']}/milestones",
            json={"name": "Steel structure", "weight_pct": "60"},
        )
        for tname, s, e, pct in (
            ("Levelling", 0, 15, 100),
            ("Boundary wall", 10, 50, 45),
            ("Footings", 20, 60, 20),
        ):
            t = self.call("POST", f"/projects/{self.pb['id']}/tasks", json={"milestone_id": ms["id"], "name": tname,
                          "planned_start": str(b0 + timedelta(days=s)), "planned_end": str(b0 + timedelta(days=e))})  # fmt: skip
            self.call("POST", f"/tasks/{t['id']}/progress-updates", who="sm2",
                      json={"new_pct": str(pct), "effective_date": str(min(self.d(2), b0 + timedelta(days=e)))})  # fmt: skip

    def materials(self) -> None:
        sup = [self.call("POST", "/suppliers", json={"name": n, "phone": p, "contact_person": c}) for n, p, c in (
            ("Lucky Cement Depot", "042-35761234", "Mr. Aslam"),
            ("Amreli Steels Dealer", "042-35112233", "Mr. Faisal"),
            ("Ravi Sand & Crush", "0301-4455667", "Mr. Bashir"),
        )]  # fmt: skip
        cat = [
            ("OPC Cement", "cement", "bag", 1450, 200), ("Rebar 12 mm", "steel", "kg", 285, 1500),
            ("Rebar 16 mm", "steel", "kg", 280, 1500), ("Ravi sand", "sand", "cft", 85, 800),
            ("Crush 3/4\"", "aggregate", "cft", 140, 600), ("Bricks (A class)", "bricks", "nos", 18, 10000),
            ("Shuttering ply", "wood", "nos", 4200, 20), ("PVC conduit 3/4\"", "electrical", "nos", 260, 100),
            ("Binding wire", "steel", "kg", 390, 50), ("Waterproofing", "other", "litre", 950, 40),
        ]  # fmt: skip
        mats = []
        cv_labels = {
            "OPC Cement": "cement bags",
            "Bricks (A class)": "bricks",
            "Rebar 12 mm": "steel rebar",
        }
        for name, category, unit, price, reorder in cat:
            mats.append(self.call("POST", "/materials", json={"name": name, "category": category, "unit": unit,
                                  "default_unit_price": str(price), "reorder_level": str(reorder),
                                  "cv_label": cv_labels.get(name)}, expect=(201,)))  # fmt: skip
        self.mats = mats
        a, b = self.pa["id"], self.pb["id"]
        T = self.tasks
        txns: list[tuple[str, dict[str, Any]]] = []
        receipts = [(0, 1200, 0, 40), (0, 800, 0, 12), (1, 9000, 1, 35), (2, 7000, 1, 30), (3, 4000, 2, 38), (4, 3000, 2, 38),
                    (5, 60000, 2, 25), (6, 60, 0, 45), (7, 400, 0, 20), (8, 300, 1, 20), (9, 120, 0, 9)]  # fmt: skip
        for mi, qty, si, ago in receipts:
            txns.append((a, {"type": "received", "material_id": mats[mi]["id"], "quantity": str(qty), "unit_price": cat[mi][3],
                             "supplier_id": sup[si]["id"], "challan_no": f"CH-{rnd.randint(1000, 9999)}", "txn_date": str(self.d(ago))}))  # fmt: skip
        uses = [(0, 900, "Raft foundation", 30), (0, 780, "Slabs floors 1–3", 8), (1, 7000, "Columns floors 1–3", 25),
                (2, 5200, "Slabs floors 1–3", 10), (3, 3000, "Raft foundation", 28), (4, 2200, "Slabs floors 1–3", 9),
                (5, 41000, "Brickwork", 6), (7, 330, "Electrical first fix", 5), (8, 200, "Columns floors 1–3", 7),
                (6, 20, "Slabs floors 1–3", 4), (9, 100, "Raft foundation", 3)]  # fmt: skip
        for mi, qty, task, ago in uses:
            txns.append((a, {"type": "consumed", "material_id": mats[mi]["id"], "quantity": str(qty), "task_id": T[task]["id"], "txn_date": str(self.d(ago))}))  # fmt: skip
        txns.append((a, {"type": "transfer", "material_id": mats[5]["id"], "quantity": "6000", "to_project_id": b, "txn_date": str(self.d(4)), "note": "For boundary wall"}))  # fmt: skip
        txns.append((a, {"type": "returned", "material_id": mats[7]["id"], "quantity": "20", "supplier_id": sup[0]["id"], "reason": "Wrong size", "txn_date": str(self.d(4))}))  # fmt: skip
        txns.append((a, {"type": "adjusted", "material_id": mats[0]["id"], "quantity": "6", "direction": "decrease", "reason": "Bags damaged by rain", "txn_date": str(self.d(3))}))  # fmt: skip
        for mi, qty, ago in ((0, 300, 20), (3, 1500, 18), (4, 900, 18)):
            txns.append((b, {"type": "received", "material_id": mats[mi]["id"], "quantity": str(qty), "unit_price": cat[mi][3], "supplier_id": sup[0 if mi == 0 else 2]["id"], "txn_date": str(self.d(ago))}))  # fmt: skip
        txns.append(
            (
                b,
                {
                    "type": "consumed",
                    "material_id": mats[0]["id"],
                    "quantity": "190",
                    "txn_date": str(self.d(5)),
                },
            )
        )
        for pid, body in txns:
            self.call("POST", f"/projects/{pid}/material-transactions", json=body, expect=(201,))
        self.n_txns = len(txns)

    def insurance(self) -> None:
        a, b = self.pa, self.pb
        for p, num in ((a, "CAR-7781"), (b, "CAR-7802")):
            self.call("POST", "/insurance-policies", json={"scope": "project", "project_id": p["id"], "policy_type": "car",
                      "provider": "Adamjee Insurance", "policy_number": f"{num}{self.sfx}", "coverage_amount": p["budget"],
                      "premium_amount": "180000", "start_date": p["start_date"], "end_date": p["expected_end_date"]})  # fmt: skip
        grp = self.call("POST", "/insurance-policies", json={"scope": "project", "project_id": a["id"], "policy_type": "accident",
                        "provider": "EFU General", "policy_number": f"GPA-2201{self.sfx}", "coverage_amount": "500000",
                        "start_date": str(self.d(100)), "end_date": str(self.d(-265))})  # fmt: skip
        if grp:
            covered = [w["id"] for w in self.crew["a"][:-3]]  # 3 workers left uncovered on purpose
            self.call(
                "PUT", f"/insurance-policies/{grp['id']}/workers", json={"worker_ids": covered}
            )
        w1, w2 = self.crew["a"][-1], self.crew["b"][1]  # w1 is one of the 3 outside group cover
        self.call("POST", "/insurance-policies", json={"scope": "worker", "worker_id": w1["id"], "policy_type": "accident",
                  "provider": "State Life", "policy_number": f"SL-55120{self.sfx}", "coverage_amount": "300000",
                  "start_date": str(self.d(355)), "end_date": str(self.d(-10))})  # fmt: skip
        self.call("POST", "/insurance-policies", json={"scope": "worker", "worker_id": w2["id"], "policy_type": "health",
                  "provider": "Jubilee Health", "policy_number": f"JH-88013{self.sfx}", "start_date": str(self.d(370)),
                  "end_date": str(self.d(5))})  # fmt: skip

    def daily_reports(self) -> None:
        weather = ["clear", "hot", "cloudy", "clear", "dust_storm"]
        for k, ago in enumerate((7, 6, 5, 4, 3)):
            day = self.d(ago)
            if day.weekday() == 6:
                continue
            issues = []
            if k == 2:
                issues = [
                    {
                        "category": "material_shortage",
                        "description": "Crush delivery delayed by one day",
                    }
                ]
            if k == 4:
                issues = [
                    {
                        "category": "weather",
                        "description": "Dust storm after 3 pm, work stopped 1 hour",
                    }
                ]
            dpr = self.call("PUT", f"/projects/{self.pa['id']}/daily-reports/{day}", who="sm1", json={
                "summary": f"Work continued on slabs and columns. {'Concrete pour for slab 3 completed.' if k == 1 else ''}".strip(),
                "weather": weather[k], "issues": issues,
            })  # fmt: skip
            self.call("POST", f"/daily-reports/{dpr['id']}/submit", who="sm1")

    def safety(self) -> None:
        a, b = self.pa["id"], self.pb["id"]
        made = []
        for pid, wk, types, ago, desc in (
            (a, self.crew["a"][2]["id"], ["no_helmet"], 9, "On slab 3 without helmet"),
            (a, None, ["no_vest", "no_boots"], 6, "Unidentified helper near the hoist"),
            (b, self.crew["b"][4]["id"], ["no_gloves"], 4, "Handling rebar bare-handed"),
            (b, None, ["no_helmet"], 2, "Visitor area, could not identify"),
        ):  # fmt: skip
            when = datetime.combine(self.d(ago), datetime.min.time(), TZ) + timedelta(hours=11)
            made.append(self.call("POST", f"/projects/{pid}/violations", who="sm1" if pid == a else "sm2",
                                  json={"violation_types": types, "detected_at": when.isoformat(), "worker_id": wk, "description": desc}))  # fmt: skip
        self.call("PATCH", f"/violations/{made[0]['id']}", json={"status": "acknowledged"})
        self.call(
            "PATCH",
            f"/violations/{made[0]['id']}",
            json={"status": "resolved", "resolution_note": "Warned; helmet issued"},
        )
        self.call(
            "PATCH",
            f"/violations/{made[3]['id']}",
            json={"status": "dismissed", "resolution_note": "Visitor with escort"},
        )
        self.call("POST", f"/projects/{a}/incidents", who="sm1", json={
            "type": "near_miss", "severity": "medium", "occurred_at": (datetime.combine(self.d(15), datetime.min.time(), TZ) + timedelta(hours=10)).isoformat(),
            "location": "Hoist, floor 3", "description": "Shuttering plank fell from floor 3; nobody below.",
            "immediate_action": "Area cordoned, toe boards added",
        })  # fmt: skip
        inj = self.call("POST", f"/projects/{a}/incidents", who="sm1", json={
            "type": "injury", "severity": "low", "occurred_at": (datetime.combine(self.d(5), datetime.min.time(), TZ) + timedelta(hours=15)).isoformat(),
            "location": "Rebar yard", "description": "Cut on left hand while cutting rebar.",
            "immediate_action": "First aid given on site", "violation_id": None,
            "workers": [{"worker_id": self.crew["a"][17]["id"], "injury_description": "Minor cut, left palm"}],
        })  # fmt: skip
        self.call("PATCH", f"/incidents/{inj['id']}", who="sm1", json={"status": "investigating"})

    def payroll(self) -> None:
        last_week = self.d(self.today.weekday() + 7)  # Monday of last week
        run = self.call(
            "POST",
            f"/projects/{self.pa['id']}/payroll-runs",
            who="sm1",
            json={"period_date": str(last_week)},
        )
        self.call("POST", f"/payroll-runs/{run['id']}/submit-review", who="sm1")
        fin = self.call("POST", f"/payroll-runs/{run['id']}/finalize")
        lines = fin["lines"]
        for ln in lines[: max(1, len(lines) * 2 // 3)]:
            self.call("POST", f"/payroll-lines/{ln['id']}/mark-paid", json={"paid_on": str(self.d(self.today.weekday())), "method": rnd.choice(["cash", "bank", "jazzcash"])})  # fmt: skip
        self.call(
            "POST",
            f"/projects/{self.pb['id']}/payroll-runs",
            who="sm2",
            json={"period_date": str(last_week)},
        )  # draft
        self.final_run = run["id"]

    def jobs(self) -> tuple[int, int]:
        with SessionLocal() as db:
            closed = close_pending_days(db)
        with SessionLocal() as db:
            made = sum(run_all(db).model_dump().values())
        return closed, made

    def run(self) -> None:
        steps = [
            ("organisation & users", self.org_and_users), ("projects", self.projects),
            ("contractors & contracts", self.contractors), ("workers", self.workers),
            ("manual attendance", self.manual_attendance), ("plan & progress", self.plan_and_progress),
            ("materials", self.materials), ("insurance", self.insurance), ("CV events", self.cv),
            ("daily reports", self.daily_reports), ("safety", self.safety),
        ]  # fmt: skip
        for label, fn in steps:
            fn()
            print(f"✓ {label}")
        closed, made = self.jobs()  # close CV days before payroll locks them
        print(f"✓ CV end-of-day close ({closed} project-days)")
        self.payroll()
        print("✓ payroll (1 finalized + partly paid, 1 draft)")
        made += self.jobs()[1]
        print(f"✓ notifications ({made})")
        print("\nDemo logins (password for all: " + PASSWORD + ")")
        for key, role in (("admin", "Org admin"), ("sm1", "Site manager, Tower A"), ("sm2", "Site manager, Warehouse B"),
                          ("ct1", "Contractor (Rana Construction)"), ("ct2", "Contractor (Steel Fix)"), ("vw", "Viewer")):  # fmt: skip
            print(f"  {role:32} {self.email(key)}")
        print(
            f"\nCV station key for Tower A (shown once; put in services/cv-station/.env):\n  {self.cv_key}"
        )


# ---- generated images (no real photos) -------------------------------------------------
def logo_png() -> bytes:
    img = Image.new("RGBA", (240, 240), (0, 0, 0, 0))
    g = ImageDraw.Draw(img)
    g.rounded_rectangle((8, 8, 232, 232), radius=40, fill=(30, 64, 175, 255))
    g.polygon([(60, 170), (120, 70), (180, 170)], fill=(250, 204, 21, 255))
    g.rectangle((60, 170, 180, 186), fill=(255, 255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def snapshot_jpg(missing: list[str]) -> bytes:
    img = Image.new("RGB", (960, 540), (120, 128, 136))
    g = ImageDraw.Draw(img)
    g.rectangle((0, 400, 960, 540), fill=(150, 130, 100))
    g.rectangle((300, 80, 440, 410), outline=(220, 38, 38), width=4)
    g.ellipse((340, 95, 400, 155), fill=(200, 170, 140))
    g.rectangle((330, 160, 410, 300), fill=(70, 90, 120))
    g.text(
        (310, 60), "DEMO · " + ", ".join(m.replace("_", " ") for m in missing), fill=(255, 255, 255)
    )
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def materials_jpg() -> bytes:
    img = Image.new("RGB", (960, 540), (128, 124, 116))
    g = ImageDraw.Draw(img)
    g.rectangle((48, 162, 528, 513), outline=(40, 180, 230), width=3)
    g.text((56, 168), "Z1 Cement store", fill=(40, 180, 230))
    for k in range(16):
        x, y = 70 + (k % 6) * 74, 220 + (k // 6) * 90
        g.rounded_rectangle(
            (x, y, x + 64, y + 40), radius=8, fill=(214, 206, 188), outline=(60, 180, 60), width=3
        )
    for k in range(4):
        x = 640 + k * 70
        g.rounded_rectangle(
            (x, 420, x + 60, 456), radius=8, fill=(214, 206, 188), outline=(220, 38, 38), width=3
        )
    g.text((20, 20), "DEMO · materials camera", fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


def main() -> None:
    logging.getLogger().setLevel(logging.WARNING)  # keep the output to the ✓ lines
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--suffix", default="", help="make a separate copy (emails/codes get this suffix)"
    )
    Seeder(ap.parse_args().suffix).run()


if __name__ == "__main__":
    main()
