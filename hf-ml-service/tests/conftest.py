import os

import pytest
from fastapi.testclient import TestClient

# The service refuses to work without a key, so set one before it is loaded.
os.environ.setdefault('ML_API_KEY', 'test-api-key-for-testing')

from app.core.config import settings  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope='module')
def client():
    with TestClient(app) as client:
        yield client


@pytest.fixture(scope='module')
def authorized_client():
    with TestClient(app, headers={settings.API_KEY_NAME: settings.ML_API_KEY}) as client:
        yield client
