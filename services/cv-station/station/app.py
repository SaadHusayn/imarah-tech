"""Station HTTP API. The web app's station pages (laptop webcam, D-061) post frames here:
/station/attendance → /frames, /station/safety → /safety/*, /station/materials → /materials/*.

Runs on the site laptop; faces and embeddings never leave it. Only worker ids, timestamps,
scores, violation snapshots and material counts go to the backend.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import Body, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from station.backend import Backend
from station.config import Settings, get_settings
from station.engines import build_engine
from station.runtime import Station
from station.site_models import ModelNotReady

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("station")
MAX_FRAME_BYTES = 2 * 1024 * 1024


def create_app(settings: Settings | None = None, station: Station | None = None) -> FastAPI:
    s = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        st = station
        if st is None:
            if not s.imarah_cv_api_key:
                log.error("IMARAH_CV_API_KEY is not set — create a CV device in the web app first")
            log.info("loading face engine %s …", s.engine)
            st = Station(
                s,
                build_engine(s),
                Backend(s.imarah_backend_url, s.imarah_cv_api_key, s.request_timeout_seconds),
            )
        app.state.station = st
        if s.run_background:
            st.start()
        yield
        st.stop()

    app = FastAPI(title="Imarah CV station", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in s.allowed_origins.split(",") if o.strip()],
        allow_methods=["GET", "POST", "PUT"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def private_network(request: Request, call_next):  # type: ignore[no-untyped-def]
        # Chrome Private Network Access: a hosted (https) page may call this localhost service.
        response: Response = await call_next(request)
        if request.headers.get("access-control-request-private-network") == "true":
            response.headers["Access-Control-Allow-Private-Network"] = "true"
        return response

    def st(request: Request) -> Station:
        return request.app.state.station  # type: ignore[no-any-return]

    @app.get("/status")
    def status(request: Request) -> dict:  # type: ignore[type-arg]
        return st(request).status()

    @app.post("/frames")
    def frames(
        request: Request,
        image: Annotated[UploadFile, File()],
        mode: Annotated[Literal["entry", "exit"], Form()],
    ) -> dict:  # type: ignore[type-arg]
        data = _read(image)
        try:
            return st(request).process(data, mode)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(503, str(exc)) from exc

    def _read(image: UploadFile) -> bytes:
        data = image.file.read(MAX_FRAME_BYTES + 1)
        if len(data) > MAX_FRAME_BYTES:
            raise HTTPException(413, "Frame too large")
        return data

    def _run(fn: Any) -> dict:  # type: ignore[type-arg]
        try:
            return fn()  # type: ignore[no-any-return]
        except ModelNotReady as exc:
            raise HTTPException(
                503, {"message": str(exc), "loading": exc.state == "loading"}
            ) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(503, {"message": str(exc), "loading": False}) from exc

    # ---- safety gear (Hadi's PPE model) -------------------------------------------------
    @app.post("/safety/start")
    def safety_start(request: Request) -> dict:  # type: ignore[type-arg]
        station_ = st(request)
        station_.ppe_slot.ensure()
        return station_.status()

    @app.post("/safety/frames")
    def safety_frames(request: Request, image: Annotated[UploadFile, File()]) -> dict:  # type: ignore[type-arg]
        data = _read(image)
        return _run(lambda: st(request).safety.process(data, datetime.now(UTC)))

    # ---- materials (Hadi's materials model) ---------------------------------------------
    @app.post("/materials/start")
    def materials_start(request: Request) -> dict:  # type: ignore[type-arg]
        station_ = st(request)
        station_.materials_slot.ensure()
        return station_.status()

    @app.post("/materials/frames")
    def materials_frames(
        request: Request,
        image: Annotated[UploadFile, File()],
        mode: Annotated[Literal["accurate", "fast"], Form()] = "accurate",
    ) -> dict:  # type: ignore[type-arg]
        data = _read(image)
        return _run(
            lambda: st(request).materials.process(data, mode == "accurate", datetime.now(UTC))
        )

    @app.get("/materials/zones")
    def materials_zones(request: Request) -> list[dict]:  # type: ignore[type-arg]
        return _run(lambda: st(request).materials.load_zones(force=True))  # type: ignore[arg-type,return-value]

    @app.put("/materials/zones")
    def put_materials_zones(
        request: Request,
        zones: Annotated[list[dict], Body(embed=True)],  # type: ignore[type-arg]
    ) -> list[dict]:  # type: ignore[type-arg]
        return _run(lambda: st(request).materials.save_zones(zones))  # type: ignore[arg-type,return-value]

    @app.post("/materials/reset")
    def materials_reset(request: Request) -> dict:  # type: ignore[type-arg]
        """Forget item ids and zone history for this camera (start a fresh count)."""
        st(request).materials.reset()
        return {"ok": True}

    @app.post("/sync")
    def sync(request: Request) -> dict:  # type: ignore[type-arg]
        station_ = st(request)
        station_.sync_and_report()
        return station_.status()

    return app


app = create_app()
