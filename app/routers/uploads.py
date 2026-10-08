from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from ..deps import require_owner
from ..storage import upload_file

router = APIRouter(prefix="/api/uploads", tags=["uploads"])

ALLOWED = {
    # Images
    "image/jpeg", "image/png", "image/webp", "image/gif",
    # Videos
    "video/mp4", "video/webm", "video/quicktime",
    # Audio
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/ogg", "audio/x-wav",
}

MAX_SIZE = 25 * 1024 * 1024  # 25 MB


@router.post("")
async def upload(file: UploadFile = File(...), _=Depends(require_owner)):
    if file.content_type not in ALLOWED:
        raise HTTPException(400, f"Unsupported type: {file.content_type}")

    contents = await file.read()
    if len(contents) > MAX_SIZE:
        raise HTTPException(413, f"File too large (max {MAX_SIZE // (1024*1024)} MB)")

    try:
        result = upload_file(contents, file.filename or "file", file.content_type)
    except RuntimeError as e:
        raise HTTPException(500, str(e))

    return {
        "url": result["url"],
        "key": result["key"],
        "size": len(contents),
        "storage": result["storage"],
    }