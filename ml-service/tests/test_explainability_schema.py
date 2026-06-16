from app.explainability.schemas import Explanation, TopFeature, validate_explanation


def test_explanation_schema_accepts_required_fields():
    payload = Explanation(
        sample_id="test-000001",
        task="network_anomaly_detection",
        dataset="cicids2017",
        model="random_forest",
        prediction=1,
        prediction_label="suspicious",
        confidence=0.8,
        risk_score=0.8,
        top_features=[
            TopFeature(
                feature="flow_duration",
                value=10,
                impact=0.25,
                direction="increases_risk",
                method="shap",
            )
        ],
        limitations=["Feature attribution is not proof of malicious activity."],
    ).to_dict()

    assert validate_explanation(payload) == []


def test_explanation_schema_rejects_missing_top_feature_fields():
    errors = validate_explanation(
        {
            "sample_id": "test-000001",
            "task": "network_anomaly_detection",
            "dataset": "cicids2017",
            "model": "random_forest",
            "prediction": 1,
            "confidence": 0.8,
            "risk_score": 0.8,
            "top_features": [{"feature": "flow_duration"}],
            "rule_matches": [],
            "analyst_explanation": "A careful explanation.",
            "recommended_action": "Review context.",
            "limitations": ["Not proof."],
        }
    )

    assert "top_features[0] missing required field: value" in errors
    assert "top_features[0] missing required field: impact" in errors
    assert "top_features[0] missing required field: direction" in errors
