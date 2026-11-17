# CV fixtures + mock backend

For developing the CV service before the real Module 2 endpoints exist. Contract: [`../cv-spec-for-ayaan.md`](../cv-spec-for-ayaan.md) §6.

## Run the mock backend

```bash
cd apps/api
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"   # once
.venv/bin/python -m scripts.mock_cv_backend                    # http://localhost:8100
```

CV service settings:

```
IMARAH_BACKEND_URL=http://localhost:8100/api/v1/integrations/cv
IMARAH_CV_API_KEY=cvk_mock_devkey123
```

The mock validates every request with the **same Pydantic models** the real API will use
(`apps/api/app/modules/integrations_cv/schemas.py`), so a request the mock accepts will be
accepted by the real backend.

## Fixtures

- `workers.json` — device, one project (`Gulshan Tower`), four workers covering the enrol rules:
  enrolled ×2, no consent ×1, inactive/unassigned ×1.
- `photos/<worker_id>.jpg` — **add your own test face photos here** (not committed: personal data).
  Workers without a photo are returned with `photo_url: null`.
- `requests/*.json` — example bodies for heartbeat, attendance events, safety event.

## Try it

```bash
KEY=cvk_mock_devkey123; B=http://localhost:8100/api/v1/integrations/cv
curl -s -H "X-API-Key: $KEY" $B/config
curl -s -H "X-API-Key: $KEY" "$B/projects/8b0e1c1e-2d6f-4d3a-9a51-5f6f7a0b1c2d/workers"
curl -s -H "X-API-Key: $KEY" -H 'content-type: application/json' \
     -d @requests/attendance-events.json $B/attendance-events
curl -s -H "X-API-Key: $KEY" -F "event=<requests/safety-event.json;type=application/json" \
     -F "snapshot=@some.jpg;type=image/jpeg" $B/safety-events
curl -s http://localhost:8100/mock/events      # what the mock received
```
