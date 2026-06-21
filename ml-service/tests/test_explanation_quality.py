from app.explainability.quality import evaluate_explanation_quality, global_top_features


def test_explanation_quality_reports_coverage_and_readability():
    explanations = [
        {
            "top_features": [{"feature": "duration", "impact": 0.2}],
            "analyst_explanation": "This model explanation is careful and provides supporting evidence for review.",
            "limitations": ["Not proof."],
        },
        {
            "top_features": [{"feature": "bytes", "impact": 0.1}],
            "analyst_explanation": "This model explanation is careful and provides supporting evidence for review.",
            "limitations": ["Not proof."],
        },
    ]

    quality = evaluate_explanation_quality(explanations, selected_count=4, method_by_model={"rf": "shap"})

    assert quality["coverage"] == 0.5
    assert quality["readability_pass"] is True
    assert quality["limitation_present"] is True
    assert quality["method_used"] == {"rf": "shap"}
    assert global_top_features(explanations)[0]["feature"] == "duration"
