from app.core.config import settings


def _headers():
    return {settings.API_KEY_NAME: settings.ML_API_KEY}


def test_predict_default_response_does_not_include_research_fields(authorized_client, sample_text):
    with open(sample_text, "rb") as handle:
        response = authorized_client.post(
            "/predict",
            files={"file": ("sample.txt", handle, "text/plain")},
        )
    assert response.status_code == 200
    payload = response.json()
    assert "score" in payload
    assert "research_mode" not in payload
    assert "explanation" not in payload


def test_predict_research_mode_query_adds_explanation(authorized_client, sample_text):
    with open(sample_text, "rb") as handle:
        response = authorized_client.post(
            "/predict?research_mode=true",
            files={"file": ("sample.txt", handle, "text/plain")},
        )
    assert response.status_code == 200
    payload = response.json()
    assert payload["research_mode"] is True
    explanation = payload["explanation"]
    assert explanation["task"] == "malware_feature_classification"
    assert explanation["model"] == "malware_rf_v1"
    assert explanation["top_features"]
    assert "proof of malicious activity" in explanation["limitations"][0]


def test_predict_research_mode_form_adds_explanation(client, sample_text):
    with open(sample_text, "rb") as handle:
        response = client.post(
            "/predict",
            headers=_headers(),
            data={"research_mode": "true"},
            files={"file": ("sample.txt", handle, "text/plain")},
        )
    assert response.status_code == 200
    assert response.json()["research_mode"] is True


def test_predict_research_mode_failure_does_not_break_prediction(authorized_client, sample_text, monkeypatch):
    def broken(_result):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.api.endpoints.build_runtime_malware_explanation", broken)
    with open(sample_text, "rb") as handle:
        response = authorized_client.post(
            "/predict?research_mode=true",
            files={"file": ("sample.txt", handle, "text/plain")},
        )
    assert response.status_code == 200
    payload = response.json()
    assert "score" in payload
    assert payload["explanation"] is None
    assert payload["explanation_error"]["code"] == "runtime_explanation_failed"
