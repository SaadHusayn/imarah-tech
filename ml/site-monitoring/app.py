"""Model API + demo page (Hadi's test app). The model code lives in src/site_monitoring.
Run:   .venv/bin/uvicorn app:app --port 8000      then open http://localhost:8000  (API docs at /docs)
"""
import json
import sys
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "src"))

from site_monitoring.logic import DEBOUNCE  # noqa: E402
from site_monitoring.materials import DEFAULT_MATERIALS, MaterialsModel  # noqa: E402
from site_monitoring.ppe import PpeModel  # noqa: E402
from site_monitoring.state import new_state  # noqa: E402

ppe_model = PpeModel()
mat_model = MaterialsModel()
# shortcut: zone and item history lives in memory and is lost on restart (the Imarah CV station keeps it on disk)
SESSIONS = {}

app = FastAPI(title="Site monitoring models")


def read_image(upload):
    try:
        return Image.open(upload.file).convert("RGB")
    except Exception:
        raise HTTPException(422, "image could not be read")


@app.post("/api/ppe")
def ppe(image: UploadFile = File(...)):
    """Who is in the frame and which gear each person is missing. Boxes are pixels of the uploaded image."""
    return ppe_model.analyze(read_image(image))


@app.post("/api/materials")
def materials(image: UploadFile = File(...), zones: str = Form("[]"), session: str = Form("default"), materials: str = Form(""),
              confirm: int = Form(DEBOUNCE), accurate: bool = Form(True)):
    """Finds each separate material item and gives it a lasting id, and checks each drawn zone.
    zones: JSON list of {"id": "z1", "box": [x1, y1, x2, y2]} with the box as 0-1 fractions of the frame; may be [].
    Send the same `session` for every frame of one camera so "present -> used" is remembered.
    materials: optional comma-separated names to look for instead of the defaults.
    confirm: frames in a row needed before anything changes state (default 3 for live video; send 1 for single photos).
    accurate: false skips OWLv2 (much faster on CPU, misses close-up cement bags and rebar).
    """
    img = read_image(image)
    try:
        zone_list = [(str(z["id"]), [min(1.0, max(0.0, float(v))) for v in z["box"]]) for z in json.loads(zones)]
        assert all(len(b) == 4 and b[2] > b[0] and b[3] > b[1] for _, b in zone_list)
    except Exception:
        raise HTTPException(422, 'zones must be JSON like [{"id": "z1", "box": [0.1, 0.1, 0.5, 0.5]}] with x2 > x1 and y2 > y1')
    names = [m.strip().lower() for m in materials.split(",") if m.strip()] or DEFAULT_MATERIALS
    state = SESSIONS.setdefault(session, new_state())
    return mat_model.analyze(img, state, zone_list, names, confirm, accurate)


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")
