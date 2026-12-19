"""Standalone, in-memory research interface."""

import asyncio
import json
import multiprocessing
import os
import time
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from app.modules.agents.engineering_agent.graph import create_experiment_draft
from app.modules.agents.engineering_agent.schemas import (
    ExperimentDraft,
    MockScenarioResult,
    ValidationResult,
)
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from server.benchmarks import router
from server.failures import failure
from server.worker import run_worker
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI(title="TwinLab Engineering Explorer")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request, _exc):
    return JSONResponse({"detail": "Invalid Explorer request."}, status_code=422)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    objective: str = Field(min_length=1, max_length=4000)
    planner: Literal["baseline"]


class Proposal(BaseModel):
    draft: ExperimentDraft
    validation: ValidationResult
    scenario: MockScenarioResult | None


@app.post("/explorer/api/v1/proposals")
def propose(request: Request) -> Proposal:
    try:
        state = create_experiment_draft(request.objective, use_llm=False)
        proposal = Proposal.model_validate(state)
        return Proposal.model_validate(redact(proposal.model_dump()))
    except Exception as exc:
        raise HTTPException(500, "Baseline proposal generation failed.") from exc


class Execution(Request):
    planner: Literal["baseline", "llm"]
    model: Literal["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"] | None = None


DEADLINE = 45
active: dict[UUID, asyncio.Event] = {}
context = multiprocessing.get_context("spawn")
route = "/explorer/api/v1/executions/{execution_id}"


def redact(payload):
    """Filter strings before encoding so a placeholder key cannot corrupt JSON syntax."""
    keys = [
        os.environ[name]
        for name in ("GOOGLE_API_KEY", "GEMINI_API_KEY")
        if os.getenv(name)
    ]

    def clean(value, field=None):
        if isinstance(value, str):
            for key in keys:
                value = value.replace(key, "[redacted]")
        elif isinstance(value, dict):
            return {
                clean(name) if field == "parameter_ranges" else name: clean(item, name)
                for name, item in value.items()
            }
        elif isinstance(value, list):
            return [clean(item) for item in value]
        return value

    return clean(payload) if keys else payload


def frame(event):
    public = dict(event)
    for field in ("proposal", "update"):
        if field in public:
            public[field] = redact(public[field])
    return "data: " + json.dumps(public) + "\n\n"


async def events(execution_id, request, cancelled):
    reader, writer = context.Pipe(duplex=False)
    process = context.Process(
        target=run_worker, args=(writer, request.objective, request.model)
    )
    started = time.perf_counter()
    final = failure("execution")
    try:
        async with asyncio.timeout(DEADLINE):
            process.start()
            writer.close()
            while True:
                if cancelled.is_set():
                    final = {"type": "cancelled"}
                    break
                if not reader.poll():
                    await asyncio.sleep(0.02)
                    continue
                event = reader.recv()
                if event["type"] == "error":
                    final = failure(event.get("category"))
                    break
                if event["type"] == "complete":
                    proposal = Proposal.model_validate(event["proposal"])
                    final = {
                        "type": "complete",
                        "proposal": proposal.model_dump(),
                        "execution_id": str(execution_id),
                        "planner": request.planner,
                        "model": request.model or "deterministic",
                        "generated_at": datetime.now(UTC).isoformat(),
                        "elapsed_ms": (time.perf_counter() - started) * 1000,
                    }
                    break
                yield frame(event)
    except TimeoutError:
        final = failure("timeout")
    except (OSError, EOFError, ValueError, RuntimeError):
        pass
    finally:
        active.pop(execution_id, None)
        if process.is_alive():
            process.kill()
        if process.pid:
            process.join()
        process.close()
        reader.close()
        writer.close()
    yield frame(final)


@app.post(route)
async def execute(execution_id: UUID, request: Execution):
    if (request.planner == "llm") != bool(request.model):
        raise HTTPException(422, "Select a model only for Gemini.")
    if request.model and not os.getenv("GOOGLE_API_KEY", "").strip():
        return JSONResponse(failure("missing_credentials"), status_code=503)
    if execution_id in active or len(active) >= 2:
        return JSONResponse(failure("busy"), status_code=429)
    active[execution_id] = cancelled = asyncio.Event()
    return StreamingResponse(
        events(execution_id, request, cancelled),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store"},
    )


@app.delete(route)
async def cancel(execution_id: UUID):
    if execution_id in active:
        active[execution_id].set()
    return {"requested": execution_id in active}
