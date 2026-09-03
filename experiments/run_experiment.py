from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REQUIRED_SPLITS = ["train.parquet", "val.parquet", "test.parquet", "metadata.json"]
PACKAGE_NAMES = ["pandas", "numpy", "sklearn", "pyarrow", "matplotlib", "seaborn", "xgboost", "lightgbm", "torch", "shap", "lime"]


@dataclass
class CommandResult:
    name: str
    command: list[str]
    cwd: Path
    returncode: int
    stdout: str
    stderr: str
    started_at: str
    ended_at: str


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    repo_root = find_repo_root(Path(__file__).resolve())
    command_log: list[CommandResult] = []
    try:
        config_path = (repo_root / args.config).resolve() if not Path(args.config).is_absolute() else Path(args.config).resolve()
        original_config = _read_json(config_path)
        validate_config_overrides(original_config, args.task, args.dataset, args.model)
        resolved_config_path, resolved_config = write_resolved_config(repo_root, config_path, original_config, args.seed, args.output_dir)
        validate_processed_splits(repo_root, resolved_config["processed_dir"])
        model = select_model(resolved_config, args.model, args.explain, args.analyze)
        commands = build_command_plan(resolved_config_path, model, args.explain, args.analyze)

        if args.dry_run:
            print("Dry run successful. Planned commands:")
            for name, command in commands.items():
                print(f"{name}: {' '.join(command)}")
            return 0

        run_result = _run("run", commands["run"], repo_root / "ml-service")
        command_log.append(run_result)
        if run_result.returncode != 0:
            raise RuntimeError(run_result.stderr or run_result.stdout)
        run_dir = parse_run_dir(run_result.stdout)

        if args.explain:
            explain_result = _run("explain", commands["explain"](run_dir), repo_root / "ml-service")
            command_log.append(explain_result)
            if explain_result.returncode != 0:
                raise RuntimeError(explain_result.stderr or explain_result.stdout)

        if args.analyze:
            analyze_result = _run("analyze", commands["analyze"](run_dir), repo_root / "ml-service")
            command_log.append(analyze_result)
            if analyze_result.returncode != 0:
                raise RuntimeError(analyze_result.stderr or analyze_result.stdout)

        metrics = _read_json(run_dir / "metrics.json")
        generate_model_cards(run_dir, metrics, resolved_config, model)
        write_reproducibility_artifacts(
            repo_root=repo_root,
            run_dir=run_dir,
            config_path=config_path,
            resolved_config_path=resolved_config_path,
            config=resolved_config,
            model=model,
            command_log=command_log,
            user_command=[sys.executable, *sys.argv],
            explain=args.explain,
            analyze=args.analyze,
        )
        validate_run_artifacts(run_dir, model, expect_explain=args.explain, expect_analyze=args.analyze)
        print(f"Reproducible run written to {run_dir}")
        print(f"Metrics: {run_dir / 'metrics.json'}")
        print(f"Model card: {run_dir / 'model_cards' / f'{model}.md'}")
        if args.explain:
            print(f"Explanations: {run_dir / 'explanations'}")
        if args.analyze:
            print(f"Analysis: {run_dir / 'analysis' / model}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ThreatForge reproducible experiment wrapper")
    parser.add_argument("--config", required=True)
    parser.add_argument("--task")
    parser.add_argument("--dataset")
    parser.add_argument("--model")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--output-dir")
    parser.add_argument("--explain", action="store_true")
    parser.add_argument("--analyze", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def find_repo_root(start: Path) -> Path:
    for candidate in [start, *start.parents]:
        if (candidate / ".git").exists() and (candidate / "ml-service").exists():
            return candidate
    raise FileNotFoundError("Could not locate ThreatForge repo root")


def validate_config_overrides(config: dict[str, Any], task: str | None, dataset: str | None, model: str | None) -> None:
    if task and config.get("task") != task:
        raise ValueError(f"--task {task} does not match config task {config.get('task')}")
    if dataset and config.get("dataset_id") != dataset:
        raise ValueError(f"--dataset {dataset} does not match config dataset_id {config.get('dataset_id')}")
    if model and model not in config.get("models", []):
        raise ValueError(f"--model {model} is not present in config models: {', '.join(config.get('models', []))}")


def write_resolved_config(
    repo_root: Path,
    config_path: Path,
    config: dict[str, Any],
    seed: int | None,
    output_dir: str | None,
) -> tuple[Path, dict[str, Any]]:
    resolved = dict(config)
    if seed is not None:
        resolved["seed"] = seed
    if output_dir is not None:
        resolved["output_dir"] = output_dir
    resolved_dir = repo_root / "experiments" / "runs" / "_resolved_configs"
    resolved_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = resolved_dir / f"{config_path.stem}_{timestamp}.json"
    payload = {
        "_source_config": str(config_path),
        "_resolved_at": datetime.now(timezone.utc).isoformat(),
        **resolved,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path, resolved


def validate_processed_splits(repo_root: Path, processed_dir_value: str) -> None:
    processed_dir = Path(processed_dir_value)
    if not processed_dir.is_absolute():
        processed_dir = repo_root / processed_dir
    missing = [name for name in REQUIRED_SPLITS if not (processed_dir / name).exists()]
    if missing:
        command = "cd ml-service && python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42"
        raise FileNotFoundError(
            f"Processed split files are missing in {processed_dir}: {', '.join(missing)}. "
            f"Run Phase 4 preprocessing first: {command}"
        )


def select_model(config: dict[str, Any], model: str | None, explain: bool, analyze: bool) -> str:
    models = list(config.get("models", []))
    if model:
        return model
    if len(models) == 1:
        return models[0]
    if explain or analyze:
        raise ValueError("--model is required when --explain or --analyze is used with a multi-model config")
    return models[0]


def build_command_plan(resolved_config_path: Path, model: str, explain: bool, analyze: bool) -> dict[str, Any]:
    run_command = [sys.executable, "-m", "experiments.cli", "run", "--config", str(resolved_config_path)]
    plan: dict[str, Any] = {"run": run_command}
    if explain:
        plan["explain"] = lambda run_dir: [
            sys.executable,
            "-m",
            "experiments.cli",
            "explain",
            "--run-dir",
            str(run_dir),
            "--model",
            model,
        ]
    if analyze:
        plan["analyze"] = lambda run_dir: [
            sys.executable,
            "-m",
            "experiments.cli",
            "analyze",
            "--run-dir",
            str(run_dir),
            "--model",
            model,
        ]
    return plan


def parse_run_dir(stdout: str) -> Path:
    for line in stdout.splitlines():
        if "Experiment run written to" in line:
            return Path(line.split("Experiment run written to", 1)[1].strip()).resolve()
    raise ValueError("Could not parse run directory from experiment CLI output")


def generate_model_cards(run_dir: Path, metrics_payload: dict[str, Any], config: dict[str, Any], selected_model: str | None = None) -> list[Path]:
    cards_dir = run_dir / "model_cards"
    cards_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for model_name, metrics in metrics_payload.get("models", {}).items():
        if selected_model and model_name != selected_model:
            continue
        if metrics.get("status") != "ok":
            continue
        path = cards_dir / f"{model_name}.md"
        path.write_text(_model_card_text(run_dir, model_name, metrics, metrics_payload, config), encoding="utf-8")
        written.append(path)
    return written


def validate_run_artifacts(run_dir: Path, model: str, expect_explain: bool = False, expect_analyze: bool = False) -> None:
    required = [
        run_dir / "config.json",
        run_dir / "run_metadata.json",
        run_dir / "metrics.json",
        run_dir / "predictions_test.parquet",
        run_dir / "models" / f"{model}.joblib",
        run_dir / "tables" / "model_comparison.csv",
        run_dir / "plots" / f"confusion_matrix_{model}.png",
        run_dir / "model_cards" / f"{model}.md",
        run_dir / "reproducibility_manifest.json",
        run_dir / "command_log.txt",
        run_dir / "environment_snapshot.json",
        run_dir / "notes.md",
    ]
    if expect_explain:
        required.append(run_dir / "explanations" / "explanation_summary.json")
    if expect_analyze:
        required.append(run_dir / "analysis" / model / "analysis_summary.json")
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        raise FileNotFoundError("Run artifact validation failed. Missing: " + "; ".join(missing))


def write_reproducibility_artifacts(
    repo_root: Path,
    run_dir: Path,
    config_path: Path,
    resolved_config_path: Path,
    config: dict[str, Any],
    model: str,
    command_log: list[CommandResult],
    user_command: list[str],
    explain: bool,
    analyze: bool,
) -> None:
    env = environment_snapshot(repo_root)
    (run_dir / "environment_snapshot.json").write_text(json.dumps(env, indent=2, default=str), encoding="utf-8")
    (run_dir / "command_log.txt").write_text(_command_log_text(user_command, command_log), encoding="utf-8")
    (run_dir / "notes.md").write_text(_notes_text(config, model, command_log), encoding="utf-8")
    manifest = {
        "schema_version": "1.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "git_commit": env["git_commit"],
        "git_branch": env["git_branch"],
        "git_dirty": env["git_dirty"],
        "python_version": env["python_version"],
        "platform": env["platform"],
        "config_path": str(config_path),
        "resolved_config_path": str(resolved_config_path),
        "dataset_id": config["dataset_id"],
        "task": config["task"],
        "seed": config.get("seed", 42),
        "processed_dir": config["processed_dir"],
        "processed_metadata_path": str(Path(config["processed_dir"]) / "metadata.json"),
        "run_dir": str(run_dir),
        "models": config.get("models", []),
        "commands": {result.name: " ".join(result.command) for result in command_log},
        "artifact_paths": {
            "metrics": str(run_dir / "metrics.json"),
            "predictions": str(run_dir / "predictions_test.parquet"),
            "tables": str(run_dir / "tables"),
            "plots": str(run_dir / "plots"),
            "explanations": str(run_dir / "explanations") if explain else None,
            "analysis": str(run_dir / "analysis" / model) if analyze else None,
        },
        "safety": {
            "raw_data_committed": False,
            "processed_data_committed": False,
            "malware_binaries_used": False,
        },
    }
    (run_dir / "reproducibility_manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")


def environment_snapshot(repo_root: Path) -> dict[str, Any]:
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "python_executable": sys.executable,
        "python_version": sys.version,
        "platform": platform.platform(),
        "working_directory": str(Path.cwd()),
        "packages": {name: _package_version(name) for name in PACKAGE_NAMES},
        "git_branch": _git(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"]),
        "git_commit": _git(repo_root, ["rev-parse", "HEAD"]),
        "git_dirty": bool(_git(repo_root, ["status", "--short"])),
    }


def _run(name: str, command: list[str], cwd: Path) -> CommandResult:
    started = datetime.now(timezone.utc).isoformat()
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    ended = datetime.now(timezone.utc).isoformat()
    if completed.stdout:
        print(completed.stdout, end="")
    if completed.stderr:
        print(completed.stderr, end="", file=sys.stderr)
    return CommandResult(name, command, cwd, completed.returncode, completed.stdout, completed.stderr, started, ended)


def _model_card_text(run_dir: Path, model_name: str, metrics: dict[str, Any], metrics_payload: dict[str, Any], config: dict[str, Any]) -> str:
    explanation_available = (run_dir / "explanations" / "explanation_summary.json").exists()
    analysis_available = (run_dir / "analysis" / model_name / "analysis_summary.json").exists()
    metric_lines = "\n".join(
        f"- {key}: {metrics.get(key)}"
        for key in ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "false_positive_rate", "false_negative_rate", "latency_ms_per_sample", "train_seconds"]
    )
    return f"""# Model Card: {model_name}

## Intended Use
Research evaluation for ThreatForge's applied cybersecurity prototype.

## Not Intended For
Production SOC replacement, autonomous blocking, malware attribution, or guaranteed attack detection.

## Task
{metrics_payload.get("task")}

## Dataset
- Dataset ID: {metrics_payload.get("dataset_id")}
- Processed split path: {config.get("processed_dir")}
- Metadata path: {Path(config.get("processed_dir", "")) / "metadata.json"}

## Training Configuration
- Config seed: {config.get("seed", 42)}
- Model stage: {metrics.get("model_stage")}
- Hyperparameters: `{json.dumps(metrics.get("hyperparameters", {}), default=str)}`

## Metrics
{metric_lines}

## Explainability
Available: {explanation_available}
Path: {run_dir / "explanations"}

## Error Analysis
Available: {analysis_available}
Path: {run_dir / "analysis" / model_name}

## Limitations
- Dataset benchmark results do not guarantee real-world detection.
- Dataset age, imbalance, label quality, and feature leakage can affect conclusions.
- Explanation artifacts are decision-support evidence, not proof of malicious activity.
- This model is not production-ready without further validation.

## Safety Notes
- No raw malware execution is required for this run.
- Raw datasets must not be committed.
- Processed artifacts and model binaries remain local/generated.
"""


def _command_log_text(user_command: list[str], results: list[CommandResult]) -> str:
    lines = ["# Command Log", "", "## User Command", " ".join(user_command), ""]
    for result in results:
        lines.extend(
            [
                f"## {result.name}",
                f"cwd: {result.cwd}",
                f"started_at: {result.started_at}",
                f"ended_at: {result.ended_at}",
                f"exit_code: {result.returncode}",
                f"command: {' '.join(result.command)}",
                "",
                "stdout:",
                result.stdout.strip(),
                "",
                "stderr:",
                result.stderr.strip(),
                "",
            ]
        )
    return "\n".join(lines)


def _notes_text(config: dict[str, Any], model: str, results: list[CommandResult]) -> str:
    return f"""# Reproducibility Notes

## Run Purpose
Reproduce ThreatForge research experiment outputs for reviewer inspection.

## Dataset
{config.get("dataset_id")}

## Model
{model}

## Seed
{config.get("seed", 42)}

## Commands
{chr(10).join(f"- {' '.join(result.command)}" for result in results)}

## Reviewer Notes
Add manual observations here after inspecting metrics, explanations, and error analysis.

## Limitations
Do not make final claims until this run uses the intended real dataset and artifacts have been reviewed.
"""


def _package_version(name: str) -> str | None:
    try:
        import importlib.metadata

        package_name = "scikit-learn" if name == "sklearn" else name
        return importlib.metadata.version(package_name)
    except Exception:
        return None


def _git(repo_root: Path, args: list[str]) -> str:
    executable = shutil.which("git")
    if not executable:
        return ""
    completed = subprocess.run([executable, *args], cwd=repo_root, text=True, capture_output=True)
    return completed.stdout.strip() if completed.returncode == 0 else ""


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    raise SystemExit(main())
