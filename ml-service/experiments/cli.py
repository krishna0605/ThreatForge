from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiments.config import load_experiment_config
from experiments.analysis.schemas import AnalysisOptions
from experiments.analysis.service import analyze_run
from experiments.runner import run_experiment
from experiments.reporting.tables import build_model_table
from app.explainability.service import explain_run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ThreatForge research experiment runner")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--config", required=True)

    summarize_parser = subparsers.add_parser("summarize")
    summarize_parser.add_argument("--run-dir", required=True)

    compare_parser = subparsers.add_parser("compare")
    compare_parser.add_argument("--metrics-dir", required=True)

    explain_parser = subparsers.add_parser("explain")
    explain_parser.add_argument("--run-dir", required=True)
    explain_parser.add_argument("--model", required=True)
    explain_parser.add_argument("--sample-count", type=int, default=20)
    explain_parser.add_argument("--top-k", type=int, default=5)

    analyze_parser = subparsers.add_parser("analyze")
    analyze_parser.add_argument("--run-dir", required=True)
    analyze_parser.add_argument("--model", required=True)
    analyze_parser.add_argument("--top-k-errors", type=int, default=25)
    analyze_parser.add_argument("--threshold-step", type=float, default=0.05)
    analyze_parser.add_argument("--high-confidence-threshold", type=float, default=0.90)
    analyze_parser.add_argument("--top-k-case-studies", type=int, default=10)

    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            config = load_experiment_config(args.config)
            run_dir = run_experiment(config)
            print(f"Experiment run written to {run_dir}")
            return 0
        if args.command == "summarize":
            return _cmd_summarize(Path(args.run_dir))
        if args.command == "compare":
            return _cmd_compare(Path(args.metrics_dir))
        if args.command == "explain":
            explanations_dir = explain_run(Path(args.run_dir), args.model, args.sample_count, args.top_k)
            print(f"Explanations written to {explanations_dir}")
            return 0
        if args.command == "analyze":
            analysis_dir = analyze_run(
                Path(args.run_dir),
                args.model,
                AnalysisOptions(
                    top_k_errors=args.top_k_errors,
                    threshold_step=args.threshold_step,
                    high_confidence_threshold=args.high_confidence_threshold,
                    top_k_case_studies=args.top_k_case_studies,
                ),
            )
            print(f"Analysis written to {analysis_dir}")
            return 0
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1
    return 1


def _cmd_summarize(run_dir: Path) -> int:
    metrics_path = run_dir / "metrics.json"
    if not metrics_path.exists():
        raise FileNotFoundError(f"metrics.json not found in {run_dir}")
    payload = json.loads(metrics_path.read_text(encoding="utf-8"))
    print(build_model_table(payload).to_string(index=False))
    return 0


def _cmd_compare(metrics_dir: Path) -> int:
    metrics_files = sorted(metrics_dir.rglob("metrics.json"))
    if not metrics_files:
        raise FileNotFoundError(f"No metrics.json files found under {metrics_dir}")
    for metrics_path in metrics_files:
        payload = json.loads(metrics_path.read_text(encoding="utf-8"))
        print(f"\n{metrics_path}")
        print(build_model_table(payload).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
