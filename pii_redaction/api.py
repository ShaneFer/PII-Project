"""FastAPI text and document redaction endpoints."""
from contextlib import asynccontextmanager
from dataclasses import asdict
import os
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictStr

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


def create_app(predictor=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.predictor = predictor if predictor is not None else Redactor(
            os.getenv("PII_MODEL_DIR", "models/pii-distilbert-v2"))
        yield
        del app.state.predictor

    app = FastAPI(title="CSC413 PII Redaction", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        # Default validation responses may echo submitted private text.
        detail = (
            "Expected only a text string of at most 20000 characters"
            if request.url.path == "/redact"
            else "Invalid upload. Supply a file using the multipart 'file' field."
        )
        return JSONResponse(status_code=422, content={"detail": detail})

    @app.get("/health")
    def health():
        return {"status": "ready"}

    @app.post("/redact", response_model=RedactResponse)
    def redact_text(body: RedactRequest):
        spans = app.state.predictor.predict(body.text)
        return {"redacted_text": redact(body.text, spans),
                "entities": [asdict(span) for span in spans]}

    app.include_router(document_router)
    return app


app = create_app()
