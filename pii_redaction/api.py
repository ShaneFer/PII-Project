"""FastAPI text and document redaction endpoints."""
from contextlib import asynccontextmanager
from dataclasses import asdict
import os
from pathlib import Path
from fastapi import APIRouter, FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictStr

from .checkpoint import CHECKPOINT
from .document_routes import router as document_router
from .inference import Redactor, redact


class RedactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: StrictStr = Field(max_length=20000)


class Entity(BaseModel):
    start: int
    end: int
    label: str
    score: float


class RedactResponse(BaseModel):
    redacted_text: str
    entities: list[Entity]


def create_app(predictor=None, *, web_dir: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.predictor = predictor if predictor is not None else Redactor(
            os.getenv("PII_MODEL_DIR", str(CHECKPOINT)))
        yield
        del app.state.predictor

    app = FastAPI(title="PII Redaction API", lifespan=lifespan)
    # The compiled UI uses /api, while the development proxy strips that prefix.
    api = APIRouter(prefix="/api" if web_dir is not None else "")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Default validation responses may echo submitted private text.
        detail = (
            "Expected only a text string of at most 20000 characters"
            if request.url.path == f"{api.prefix}/redact"
            else "Invalid upload. Supply a file using the multipart 'file' field."
        )
        return JSONResponse(status_code=422, content={"detail": detail})

    @api.get("/health")
    def health():
        return {"status": "ready"}

    @api.post("/redact", response_model=RedactResponse)
    def redact_text(body: RedactRequest):
        spans = app.state.predictor.predict(body.text)
        return {"redacted_text": redact(body.text, spans),
                "entities": [asdict(span) for span in spans]}

    api.include_router(document_router)
    app.include_router(api)
    if web_dir is not None:
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="frontend")
    return app


app = create_app()
