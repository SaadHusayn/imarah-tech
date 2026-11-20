"""Hadi's site monitoring models: safety gear (PPE) and construction materials.

- ``logic``     decision rules (no model code, cheap to test)
- ``ppe``       safety-gear model: who is in the frame and which gear each person is missing
- ``materials`` material items (lasting ids, present -> used) and drawn zones (empty -> present -> used)
- ``state``     JSON (de)serialisation of a materials session, so a caller can keep it on disk

Used by this folder's test app (``app.py``) and by the Imarah CV station (services/cv-station).
Heavy imports (torch, ultralytics, transformers) happen only in ``ppe`` and ``materials``.
"""

from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
