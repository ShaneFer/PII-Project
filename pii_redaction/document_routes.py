"""FastAPI file upload route, kept separate from the existing text endpoint."""
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import Response

from .documents import DocumentError, MAX_UPLOAD_BYTES, redact_document

router = APIRouter()


@router.post("/redact/file", tags=["redaction"])
def redact_uploaded_file(request: Request, file: UploadFile = File(...)):
    """Do not persist documents in the app (multipart parser may spool temporary files)."""
    try:
        content = file.file.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File exceeds the 10 MiB upload limit.")
        result = redact_document(content, file.filename or "", request.app.state.predictor)
    except DocumentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        file.file.close()
    return Response(
        content=result.content,
        media_type=result.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{result.download_name}"',
            "X-PII-Entity-Count": str(result.entity_count),
            "X-PII-Page-Count": str(result.page_count),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
