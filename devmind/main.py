"""FastAPI app: JSON API under /api, and the built React UI at /."""

from __future__ import annotations

import logging
import secrets
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .agent import run_agent
from .config import Settings, get_settings
from .llm.demo_brain import DemoBrain
from .runs import Run, RunStore
from .samples import load_samples
from .workspace import Workspace, WorkspaceError

log = logging.getLogger("devmind")


class RunRequest(BaseModel):
    sample_id: str
    mode: Literal["demo", "claude"] = "demo"
    task: str | None = Field(default=None, max_length=4000)
    access_code: str | None = None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="DevMind AI", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
    store = RunStore()
    pool = ThreadPoolExecutor(max_workers=max(1, settings.max_concurrent_runs), thread_name_prefix="agent")
    app.state.settings = settings
    app.state.store = store

    def _check_live(access_code: str | None) -> None:
        if not settings.live_enabled:
            raise HTTPException(
                400, "Live mode is not configured on this server (no ANTHROPIC_API_KEY). Use demo mode."
            )
        if settings.live_access_code and not secrets.compare_digest(
            (access_code or "").encode(), settings.live_access_code.encode()
        ):
            raise HTTPException(403, "Live mode on this server needs an access code.")

    def _start(run: Run, ws: Workspace, brain) -> None:
        if store.active_count() >= settings.max_concurrent_runs:
            ws.cleanup()
            raise HTTPException(429, "The agent is busy with other runs. Try again in a minute.")
        store.add(run)

        def job() -> None:
            try:
                run_agent(
                    run,
                    ws,
                    brain,
                    max_steps=settings.max_steps,
                    test_timeout_s=settings.test_timeout_s,
                    test_memory_mb=settings.test_memory_mb,
                )
            except Exception:  # pragma: no cover - logged, run already marked as error
                log.exception("run %s crashed", run.id)
            finally:
                ws.cleanup()

        pool.submit(job)

    def _live_brain():
        from .llm.anthropic_brain import AnthropicBrain

        return AnthropicBrain(settings.model, settings.effort)

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    @app.get("/api/config")
    def config() -> dict:
        return {
            "live_enabled": settings.live_enabled,
            "live_requires_code": bool(settings.live_access_code),
            "uploads_enabled": settings.allow_uploads and settings.live_enabled,
            "model": settings.model,
            "max_steps": settings.max_steps,
        }

    @app.get("/api/samples")
    def samples() -> list[dict]:
        return [s.public() for s in load_samples().values()]

    @app.get("/api/samples/{sample_id}/files/{path:path}")
    def sample_file(sample_id: str, path: str) -> dict:
        sample = load_samples().get(sample_id)
        if not sample:
            raise HTTPException(404, "unknown sample")
        target = (sample.repo_dir / path).resolve()
        if not target.is_relative_to(sample.repo_dir) or not target.is_file():
            raise HTTPException(404, "file not found")
        return {"path": path, "content": target.read_text(encoding="utf-8")}

    @app.post("/api/runs", status_code=201)
    def create_run(req: RunRequest) -> dict:
        sample = load_samples().get(req.sample_id)
        if not sample:
            raise HTTPException(404, "unknown sample")
        if req.mode == "claude":
            _check_live(req.access_code)
            task = (req.task or sample.task).strip() or sample.task
            brain = _live_brain()
        else:
            # Demo mode follows the sample's script, so it always uses the sample's own task.
            task = sample.task
            brain = DemoBrain(sample.demo, delay_s=settings.demo_step_delay)
        run = Run(task=task, mode=req.mode, source=sample.id)
        _start(run, Workspace.from_directory(sample.repo_dir), brain)
        return run.to_dict()

    @app.post("/api/runs/upload", status_code=201)
    async def create_upload_run(
        file: UploadFile = File(...),
        task: str = Form(..., max_length=4000),
        access_code: str | None = Form(None),
    ) -> dict:
        if not settings.allow_uploads:
            raise HTTPException(403, "Uploads are disabled on this server (set ALLOW_UPLOADS=true to enable).")
        _check_live(access_code)
        data = await file.read(settings.max_upload_bytes + 1)
        try:
            ws = Workspace.from_zip(data, settings.max_upload_bytes, settings.max_upload_files)
        except WorkspaceError as exc:
            raise HTTPException(400, str(exc)) from exc
        run = Run(task=task.strip(), mode="claude", source="upload")
        _start(run, ws, _live_brain())
        return run.to_dict()

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str, since: int = 0) -> dict:
        run = store.get(run_id)
        if not run:
            raise HTTPException(404, "run not found (runs are kept in memory and reset on restart)")
        return run.to_dict(since=max(0, since))

    # ----- React UI -----
    static = settings.static_dir
    if (static / "index.html").is_file():
        if (static / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=static / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str, request: Request):
            if full_path.startswith("api/"):
                raise HTTPException(404)
            candidate = (static / full_path).resolve()
            if full_path and candidate.is_relative_to(static.resolve()) and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(static / "index.html")
    else:

        @app.get("/", include_in_schema=False)
        def root() -> dict:
            return {"message": "DevMind AI API. The UI is not built; see /api/docs or build frontend/."}

    return app


app = create_app()
