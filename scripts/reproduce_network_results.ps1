param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

if (-not (Get-Command $Python -ErrorAction SilentlyContinue)) {
    Write-Error "Python command '$Python' was not found."
}

if (-not (Test-Path "ml-service")) {
    Write-Error "ml-service directory was not found. Run this script from the ThreatForge repository."
}

$required = @(
    "datasets/processed/cicids2017/train.parquet",
    "datasets/processed/cicids2017/val.parquet",
    "datasets/processed/cicids2017/test.parquet",
    "datasets/processed/cicids2017/metadata.json"
)

$missing = @($required | Where-Object { -not (Test-Path $_) })
if ($missing.Count -gt 0) {
    Write-Host "Processed CICIDS2017 splits are missing:"
    $missing | ForEach-Object { Write-Host "  - $_" }
    Write-Host ""
    Write-Host "Run Phase 4 preprocessing first:"
    Write-Host "  cd ml-service"
    Write-Host "  $Python -m data.cli preprocess --dataset cicids2017 --manifest ../datasets/dataset_manifest.json --seed 42"
    exit 1
}

& $Python experiments/run_experiment.py --config experiments/configs/network_xgboost_cicids2017.json --model xgboost_classifier --explain --analyze
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Reproduction complete. Check the printed run directory for metrics, explanations, analysis, and model cards."
