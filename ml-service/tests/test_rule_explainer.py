import pandas as pd

from app.explainability.rule_explainer import explain_rules


def test_rule_explainer_turns_safe_metadata_into_rule_matches():
    row = pd.Series(
        {
            "entropy": 7.5,
            "suspicious_imports": 3,
            "rule_match_score": 0.8,
        }
    )

    matches, features = explain_rules(row)

    assert any(match.rule == "Rule match score" for match in matches)
    assert any(match.rule == "Suspicious imports" for match in matches)
    assert any(feature.feature == "rule_match_score" for feature in features)
