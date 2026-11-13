from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
import time
import structlog
from app.core.security import get_api_key
from app.core.config import settings
from app.services.inference import InferenceService, ModelUnavailableError
from app.core.limiter import limiter

logger = structlog.get_logger(__name__)
router = APIRouter()
_start_time = time.time()


@router.get("/")
def read_root():
    return {"status": "online", "service": "ThreatForge ML Model", "version": "2.0"}


def readiness_response():
    models = InferenceService.readiness()
    ready = bool(models) and all(info.get("ready") for info in models.values())
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "healthy" if ready else "not_ready",
            "uptime_seconds": round(time.time() - _start_time, 1),
            "models": models,
        },
    )


@router.get("/health/live")
def health_live():
    return {
        "status": "alive",
        "service": "ThreatForge ML Model",
        "uptime_seconds": round(time.time() - _start_time, 1),
    }


@router.get("/health/ready")
def health_ready():
    return readiness_response()


@router.get("/health")
def health_check():
    """Backward-compatible readiness endpoint used by the backend."""
    return readiness_response()


async def process_upload(file: UploadFile, analyze, endings=None):
    """Hand the bytes of an upload to one check. Nothing is written to disk."""
    if endings and not (file.filename or "").lower().endswith(endings):
        raise HTTPException(status_code=400, detail=f"Invalid file type. Supported: {', '.join(endings)}")
    limit = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"File too large. Maximum size: {settings.MAX_FILE_SIZE_MB}MB")
    try:
        # In a thread, so the service keeps answering while it works.
        result = await run_in_threadpool(analyze, data, file.filename)
    except ModelUnavailableError:
        raise HTTPException(
            status_code=503,
            detail={"code": "model_unavailable", "message": "Required model is unavailable"},
        )
    except Exception as exc:
        logger.error("upload_processing_error", error_type=type(exc).__name__)
        raise HTTPException(status_code=500, detail="Analysis failed")
    if "error" in result:
        # The file is damaged, empty or of another kind. Sending it again would not help.
        raise HTTPException(status_code=422, detail="This file could not be read")
    return result


@router.post("/predict")
@limiter.limit(settings.Rate_Limit)
async def predict_file(request: Request, file: UploadFile = File(...), api_key: str = Depends(get_api_key)):
    return await process_upload(file, InferenceService.analyze_program)


@router.post("/analyze/stego")
@limiter.limit(settings.Rate_Limit)
async def analyze_steganography(request: Request, file: UploadFile = File(...), api_key: str = Depends(get_api_key)):
    image_exts = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff', '.webp')
    return await process_upload(file, InferenceService.analyze_steganography, image_exts)


@router.post("/analyze/network")
@limiter.limit(settings.Rate_Limit)
async def analyze_network(request: Request, file: UploadFile = File(...), api_key: str = Depends(get_api_key)):
    pcap_exts = ('.pcap', '.pcapng', '.cap')
    return await process_upload(file, InferenceService.analyze_network, pcap_exts)
