from __future__ import annotations

from app.explainability.schemas import RuleMatch, TopFeature


UNSAFE_CLAIMS = (
    "confirmed attack",
    "guaranteed malware",
    "production-ready",
    "detects all threats",
    "definitive proof",
)


def prediction_label(prediction: int, task: str) -> str:
    if prediction == 0:
        return "benign"
    if task == "steganography_detection":
        return "stego-like"
    if task == "malware_feature_classification":
        return "malware-like"
    return "suspicious"


def recommended_action(task: str, prediction: int) -> str:
    if prediction == 0:
        return "Keep the sample in normal monitoring context and review only if related alerts appear."
    if task == "network_anomaly_detection":
        return "Review the related flow context, source and destination behavior, and nearby alerts before escalation."
    if task == "malware_feature_classification":
        return "Review static metadata, matched rules, and file provenance in a safe analysis environment."
    if task == "steganography_detection":
        return "Inspect the image source, metadata, and statistical signals before treating it as suspicious."
    return "Review the supporting evidence before taking action."


def build_analyst_summary(
    model_name: str,
    task: str,
    prediction: int,
    confidence: float,
    top_features: list[TopFeature],
    rule_matches: list[RuleMatch],
) -> str:
    label = prediction_label(prediction, task)
    evidence = _feature_phrase(top_features)
    rules = _rule_phrase(rule_matches)
    summary = (
        f"The {model_name} model marked this sample as {label} with confidence {confidence:.2f}. "
        f"The strongest evidence came from {evidence}{rules}. "
        "This explanation is decision-support evidence and should be reviewed with surrounding context."
    )
    return sanitize_summary(summary)


def sanitize_summary(summary: str) -> str:
    cleaned = summary
    for claim in UNSAFE_CLAIMS:
        cleaned = cleaned.replace(claim, "supporting evidence")
        cleaned = cleaned.replace(claim.title(), "Supporting evidence")
    return cleaned


def summary_is_safe(summary: str) -> bool:
    lowered = summary.lower()
    return all(claim not in lowered for claim in UNSAFE_CLAIMS)


def default_limitations(method: str) -> list[str]:
    return [
        "This explanation is a feature-attribution aid, not proof of malicious activity.",
        f"The explanation method used was {method}; correlated features and preprocessing can affect attribution.",
    ]


def _feature_phrase(top_features: list[TopFeature]) -> str:
    if not top_features:
        return "available model signals"
    names = [feature.feature for feature in top_features[:3]]
    if len(names) == 1:
        return names[0]
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def _rule_phrase(rule_matches: list[RuleMatch]) -> str:
    if not rule_matches:
        return ""
    names = [match.rule for match in rule_matches[:3]]
    return f", with rule evidence from {', '.join(names)}"
