"""HTTP API and web page. Made for one person on their own computer: it has no sign-in."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .requests import RequestFailed
from .service import RulesIn, TradeOff
from .solver import Impossible


class WhatIfIn(BaseModel):
    rules: RulesIn
    project: int


class TextIn(BaseModel):
    rules: RulesIn
    text: str = Field(min_length=3, max_length=400)


def create_app(service: TradeOff, samples: list[str], *, live: bool, web: Path | None = None) -> FastAPI:
    app = FastAPI(title="Trade-Off")
    for error, code in ((Impossible, 422), (RequestFailed, 502)):
        app.add_exception_handler(error, lambda _r, e, code=code: JSONResponse({"detail": str(e)}, code))

    @app.get("/api/start")
    def start() -> dict[str, Any]:
        names = {str(p.id): p.title for p in service.plan.projects}
        wards = {p.ward: p.ward_name for p in service.plan.projects}
        return {"rules": RulesIn().model_dump(), "samples": samples, "live": live, "projects": names, "wards": wards}

    @app.post("/api/result")
    def result(rules: RulesIn) -> dict[str, Any]:
        return service.result(rules)

    @app.post("/api/what-would-it-take")
    def what_would_it_take(body: WhatIfIn) -> dict[str, Any]:
        if body.project not in service.plan.by_id:
            raise HTTPException(404, "That project isn't in the plan")
        return service.what_would_it_take(body.rules, body.project)

    @app.post("/api/requests")
    def read(body: TextIn) -> dict[str, Any]:
        return service.read(body.text, body.rules)

    if web and web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True))
    return app
