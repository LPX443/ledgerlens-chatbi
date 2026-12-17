import os
import time

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .analytics import analyze
from .data import ROOT, prepare
from .plan import Plan, metadata, model_config, parse
from .workbook import make


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=200)
    previous: Plan | None = None
    use_model: bool = False


def create_app():
    prepare()
    app = FastAPI(title="LedgerLens", version="2.0.0", docs_url=None, redoc_url=None)
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost", "testserver", "[::1]"],
    )

    @app.middleware("http")
    async def local(req: Request, call_next):
        origin = req.headers.get("origin")
        if origin and origin != str(req.base_url).rstrip("/"):
            return JSONResponse({"detail": "请从工作台发起请求。"}, 403)
        if req.method == "POST" and not req.headers.get("content-type", "").startswith(
            "application/json"
        ):
            return JSONResponse({"detail": "仅支持 JSON。"}, 415)
        response = await call_next(req)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'"
        )
        return response

    @app.exception_handler(ValueError)
    def bad_input(req, exc):
        return JSONResponse({"detail": str(exc)}, 400)

    @app.get("/")
    def home():
        return FileResponse(ROOT / "static/index.html")

    @app.get("/api/meta")
    def meta():
        config = model_config()
        return {
            **metadata(),
            "model": config[1] if config else None,
            "remote": bool(config and config[0].startswith("https:")),
            "db": "MySQL" if os.getenv("BI_MYSQL_HOST") else "SQLite",
        }

    @app.post("/api/query")
    def question(q: Question):
        started = time.perf_counter()
        plan, trace = parse(q.question, q.previous, q.use_model)
        result = analyze(plan)
        return {
            **result,
            "trace": trace,
            "total_ms": round((time.perf_counter() - started) * 1000),
        }

    @app.post("/api/plan")
    def plan(p: Plan):
        return analyze(p)

    @app.post("/api/export")
    def workbook(p: Plan):
        return Response(
            make(analyze(p)),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f'attachment; filename="ledger-2026-{p.month:02}.xlsx"'
            },
        )

    app.mount("/static", StaticFiles(directory=ROOT / "static"))
    return app
