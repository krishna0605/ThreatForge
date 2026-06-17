from app.explainability.analyst_summary import build_analyst_summary, recommended_action, summary_is_safe
from app.explainability.schemas import TopFeature


def test_analyst_summary_is_readable_and_avoids_overclaiming():
    summary = build_analyst_summary(
        model_name="xgboost_classifier",
        task="network_anomaly_detection",
        prediction=1,
        confidence=0.91,
        top_features=[
            TopFeature(
                feature="flow_duration",
                value=12,
                impact=0.3,
                direction="increases_risk",
                method="shap",
            )
        ],
        rule_matches=[],
    )

    assert "xgboost_classifier" in summary
    assert "flow_duration" in summary
    assert summary_is_safe(summary)
    assert "Review the related flow context" in recommended_action("network_anomaly_detection", 1)
