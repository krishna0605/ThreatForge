"""Client for the ML service"""
import os
import time
from typing import Any, Dict

import requests

from .scan_checks import CheckFailed

RETRY_PAUSE_SECONDS = 3
WAKING_UP = (502, 503, 504)

# Keeps the connection open between scans, which saves several trips to the service.
_session = requests.Session()


class MLClient:
    """Sends files to the ML service. Raises CheckFailed with a readable reason when it cannot."""

    def __init__(self, base_url: str = None):
        self.base_url = (base_url or os.environ.get('ML_SERVICE_URL', 'http://localhost:7860')).rstrip('/')
        self.api_key = os.environ.get('ML_API_KEY', '')

    def _get_headers(self) -> dict:
        """Return auth headers for ML service requests."""
        return {'X-API-Key': self.api_key} if self.api_key else {}

    def predict_file(self, file_path: str, name: str = None) -> Dict[str, Any]:
        """Rate a program. Returns score, label, reasons and features."""
        return self._send('/predict', file_path, name, timeout=60)

    def analyze_image(self, file_path: str, name: str = None) -> Dict[str, Any]:
        """Look for hidden data in an image."""
        return self._send('/analyze/stego', file_path, name, timeout=60)

    def analyze_capture(self, file_path: str, name: str = None) -> Dict[str, Any]:
        """Look for unusual traffic in a network capture."""
        return self._send('/analyze/network', file_path, name, timeout=120)

    def _send(self, path: str, file_path: str, name: str | None, timeout: int) -> Dict[str, Any]:
        response = None
        for attempt in (1, 2):
            try:
                with open(file_path, 'rb') as f:
                    response = requests.post(
                        f'{self.base_url}{path}',
                        files={'file': (name or os.path.basename(file_path), f)},
                        headers=self._get_headers(),
                        timeout=timeout,
                    )
                if response.status_code not in WAKING_UP:
                    break
            except FileNotFoundError as error:
                raise CheckFailed('The uploaded file is no longer available.', can_retry=False) from error
            except requests.Timeout as error:
                raise CheckFailed('The analysis service took too long to answer.') from error
            except requests.RequestException as error:
                if attempt == 2:
                    raise CheckFailed('The analysis service could not be reached.') from error
            # A free service that was asleep usually answers a moment later.
            if attempt == 1:
                time.sleep(RETRY_PAUSE_SECONDS)
        return self._read(response)

    @staticmethod
    def _read(response) -> Dict[str, Any]:
        status = response.status_code
        if status == 200:
            try:
                answer = response.json()
            except ValueError as error:
                raise CheckFailed('The analysis service sent an answer that could not be read.') from error
            if isinstance(answer, dict) and not answer.get('error'):
                return answer
            raise CheckFailed('The analysis service could not finish this check.')
        if status == 413:
            raise CheckFailed('The file is too large for the analysis service.', can_retry=False)
        if status in (400, 415):
            raise CheckFailed('The analysis service does not accept this file.', can_retry=False)
        if status == 422:
            raise CheckFailed('This file could not be read. It may be empty or damaged.', can_retry=False)
        if status in (401, 403):
            raise CheckFailed('The analysis service refused the request.')
        if status == 429:
            raise CheckFailed('The analysis service is busy.')
        if status in WAKING_UP:
            raise CheckFailed('The analysis service is not ready yet.')
        raise CheckFailed('The analysis service could not finish this check.')

    def health_check(self, timeout: float = 3) -> bool:
        """Check if ML service is healthy."""
        try:
            response = requests.get(
                f'{self.base_url}/health',
                headers=self._get_headers(),
                timeout=timeout,
            )
            return response.status_code == 200
        except requests.RequestException:
            return False
