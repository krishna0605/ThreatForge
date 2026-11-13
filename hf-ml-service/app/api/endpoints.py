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


async def process_upload(file: UploadFile, analysis_func, valid_exts=None):
    temp_filename = None
    try:
        filename = file.filename.lower() if file.filename else ""
        if valid_exts and not filename.endswith(valid_exts):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type. Supported: {', '.join(valid_exts)}"
            )

        # Enforce file size limit
        max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        contents = await file.read()
        if len(contents) > max_bytes:
            logger.warning("file_too_large",
                           filename=file.filename,
                           size_mb=round(len(contents) / (1024 * 1024), 2),
                           max_mb=settings.MAX_FILE_SIZE_MB)
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size: {settings.MAX_FILE_SIZE_MB}MB"
            )
        await file.seek(0)  # Reset for shutil.copyfileobj

        suffix = os.path.splitext(file.filename)[1] if file.filename else ""
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_filename = tmp.name

        result = analysis_func(temp_filename, file.filename)

        if "error" in result:
            # The file is damaged or empty. Sending it again would not help.
            raise HTTPException(status_code=422, detail="This file could not be read")

        return result

    except ModelUnavailableError:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "model_unavailable",
                "message": "Required model is unavailable",
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "upload_processing_error",
            filename=file.filename,
            error_type=type(exc).__name__,
        )
        raise HTTPException(status_code=500, detail="Analysis failed")
    finally:
        if temp_filename and os.path.exists(temp_filename):
            try:
                os.remove(temp_filename)
            except OSError:
                pass


@router.post("/predict")
@limiter.limit(settings.Rate_Limit)
async def predict_file(request: Request, file: UploadFile = File(...), api_key: str = Depends(get_api_key)):
    return await process_upload(file, InferenceService.analyze_malware)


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
