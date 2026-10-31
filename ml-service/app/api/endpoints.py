from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Request, Form, Query
from fastapi.responses import JSONResponse
import shutil
import tempfile
import os
import time
import structlog
from app.core.security import get_api_key
from app.core.config import settings
from app.core.metrics import EXPLANATION_LATENCY, EXPLANATION_TOTAL
from app.services.inference import InferenceService
from app.services.model_registry import ModelRegistry
from app.services.runtime_explanation import build_runtime_malware_explanation
from app.core.limiter import limiter

logger = structlog.get_logger(__name__)
router = APIRouter()
_start_time = time.time()


@router.get("/")
def read_root():
    return {"status": "online", "service": "ThreatForge ML Model", "version": "2.0"}


@router.get("/health")
def health_check():
    models = ModelRegistry.get_active_models()
    return {
        "status": "healthy",
        "uptime_seconds": round(time.time() - _start_time, 1),
        "models": {
            name: {
                "version": info.get("version"),
                "algorithm": info.get("algorithm"),
            }
            for name, info in models.items()
        }
    }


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
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("upload_processing_error", filename=file.filename, error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if temp_filename and os.path.exists(temp_filename):
            try:
                os.remove(temp_filename)
            except:
                pass


def _form_or_query_bool(query_value: bool, form_value: str | None) -> bool:
    if form_value is None:
        return query_value
    return str(form_value).strip().lower() in {"1", "true", "yes", "on"}


@router.post("/predict")
@limiter.limit(settings.Rate_Limit)
async def predict_file(
    request: Request,
    file: UploadFile = File(...),
    research_mode: bool = Query(False),
    research_mode_form: str | None = Form(None, alias="research_mode"),
    api_key: str = Depends(get_api_key),
):
    result = await process_upload(file, InferenceService.analyze_malware)
    if not _form_or_query_bool(research_mode, research_mode_form):
        return result

    start = time.time()
    status = "ok"
    enriched = dict(result)
    enriched["research_mode"] = True
    try:
        enriched["explanation"] = build_runtime_malware_explanation(result)
    except Exception as exc:
        status = "failed"
        logger.warning("runtime_explanation_failed", filename=result.get("filename"), error=str(exc))
        enriched["explanation"] = None
        enriched["explanation_error"] = {
            "code": "runtime_explanation_failed",
            "message": "Prediction succeeded, but explanation generation failed.",
        }
    finally:
        EXPLANATION_LATENCY.labels(mode="runtime_predict", model="malware_rf_v1", status=status).observe(time.time() - start)
        EXPLANATION_TOTAL.labels(mode="runtime_predict", model="malware_rf_v1", status=status).inc()
    return enriched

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
