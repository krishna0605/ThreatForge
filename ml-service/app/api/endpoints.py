"""Shows that the service runs. Files are scanned by hf-ml-service, not here."""
import time

from fastapi import APIRouter

router = APIRouter()
_start_time = time.time()


@router.get("/")
def read_root():
    return {"status": "online", "service": "ThreatForge research", "version": "2.0"}


@router.get("/health")
def health_check():
    return {"status": "healthy", "uptime_seconds": round(time.time() - _start_time, 1)}
