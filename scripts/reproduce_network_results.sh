#!/usr/bin/env bash
set -euo pipefail

PYTHON_BIN="${PYTHON:-python}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  echo "Python command '${PYTHON_BIN}' was not found." >&2
  exit 1
fi

if [ ! -d "ml-service" ]; then
  echo "ml-service directory was not found. Run this script from the ThreatForge repository." >&2
  exit 1
fi

required=(
  "datasets/processed/cicids2017/train.parquet"
  "datasets/processed/cicids2017/val.parquet"
  "datasets/processed/cicids2017/test.parquet"
  "datasets/processed/cicids2017/metadata.json"
)

missing=()
for path in "${required[@]}"; do
  if [ ! -f "${path}" ]; then
    missing+=("${path}")
  fi
done

if [ "${#missing[@]}" -gt 0 ]; then
  echo "Processed CICIDS2017 splits are missing:"
  printf '  - %s\n' "${missing[@]}"
  echo
  echo "Run Phase 4 preprocessing first:"
  echo "  cd ml-service"
  echo "  ${PYTHON_BIN} -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42"
  exit 1
fi

"${PYTHON_BIN}" experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze

echo
echo "Reproduction complete. Check the printed run directory for metrics, explanations, analysis, and model cards."
