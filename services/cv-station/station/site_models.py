"""Hadi's models (ml/site-monitoring), loaded in the background on first use (D-061).

Attendance-only use never imports torch. A page asks for a model with `ensure()`; frames get a
503 "loading" until it is ready. Materials: YOLO + CLIP make it ready (fast mode); OWLv2 then
loads for accurate mode (first run downloads ~1.2 GB from Hugging Face).
"""

import logging
import threading
import time
from collections.abc import Callable
from typing import Any

from station import vendor  # noqa: F401  (puts ml/site-monitoring/src on sys.path)

log = logging.getLogger("station.models")


class ModelSlot:
    def __init__(
        self, name: str, factory: Callable[[], Any], extra: Callable[[Any], None] | None = None
    ):
        self.name = name
        self._factory = factory
        self._extra = extra  # second stage, after the model is usable (OWLv2 for materials)
        self.model: Any = None
        self.state = "idle"  # idle | loading | ready | error
        self.extra_state = "idle" if extra else "none"
        self.error: str | None = None
        self.load_seconds: float | None = None
        self._lock = threading.Lock()

    def ensure(self) -> None:
        with self._lock:
            if self.state in ("loading", "ready"):
                return
            self.state, self.error = "loading", None
        threading.Thread(target=self._load, daemon=True, name=f"load-{self.name}").start()

    def _load(self) -> None:
        t0 = time.monotonic()
        try:
            log.info("loading %s model …", self.name)
            model = self._factory()
        except Exception as exc:  # missing deps, missing weights, download failure
            log.exception("%s model failed to load", self.name)
            self.state, self.error = "error", f"{exc.__class__.__name__}: {exc}"
            return
        self.model, self.state = model, "ready"
        self.load_seconds = round(time.monotonic() - t0, 1)
        log.info("%s model ready in %.1f s", self.name, self.load_seconds)
        if self._extra is not None:
            self.extra_state = "loading"
            try:
                self._extra(model)
                self.extra_state = "ready"
                log.info("%s accurate mode ready", self.name)
            except Exception as exc:
                log.exception("%s accurate mode failed to load", self.name)
                self.extra_state, self.error = "error", f"{exc.__class__.__name__}: {exc}"

    def get(self) -> Any:
        if self.state != "ready":
            self.ensure()
            raise ModelNotReady(self.name, self.state, self.error)
        return self.model

    def status(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "accurate": self.extra_state,
            "error": self.error,
            "load_seconds": self.load_seconds,
        }


class ModelNotReady(RuntimeError):
    def __init__(self, name: str, state: str, error: str | None):
        msg = (
            f"{name} model failed to load: {error}"
            if state == "error"
            else f"{name} model is loading"
        )
        super().__init__(msg)
        self.state = state


# ---- factories ----------------------------------------------------------------------------
def _ppe() -> Any:
    from site_monitoring.ppe import PpeModel

    return PpeModel(vest_conf=0.15)


def _materials() -> Any:
    from site_monitoring.materials import MaterialsModel

    m = MaterialsModel()
    m.clip()  # fast mode needs CLIP (zones + look-alike ids)
    return m


def _materials_accurate(m: Any) -> None:
    m.owl()


class FakePpe:
    """Test/offline double: nobody in the frame."""

    def analyze(self, img: Any) -> dict[str, Any]:
        return {
            "people": [],
            "gear": [],
            "counts": {"people": 0, "compliant": 0, "violations": 0, "too_far": 0},
        }


class FakeMaterials:
    """Test/offline double: nothing in the frame."""

    owl_loaded = True

    def analyze(
        self,
        img: Any,
        state: dict,
        zones: Any = (),
        names: Any = None,
        confirm: int = 3,
        accurate: bool = True,
    ) -> dict[str, Any]:  # type: ignore[type-arg]
        return {
            "items": [],
            "zones": [],
            "counts": {"items_present": 0, "items_used": 0, "by_material": {}},
        }


def build_slots(engine: str) -> tuple[ModelSlot, ModelSlot]:
    if engine == "fake":
        return ModelSlot("safety gear", FakePpe), ModelSlot("materials", FakeMaterials)
    return ModelSlot("safety gear", _ppe), ModelSlot("materials", _materials, _materials_accurate)
