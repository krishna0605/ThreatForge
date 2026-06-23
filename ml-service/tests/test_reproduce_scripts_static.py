from pathlib import Path


def test_reproduce_scripts_exist_call_wrapper_and_do_not_download_datasets():
    repo_root = Path(__file__).resolve().parents[2]
    ps1 = repo_root / "scripts" / "reproduce_network_results.ps1"
    sh = repo_root / "scripts" / "reproduce_network_results.sh"

    assert ps1.exists()
    assert sh.exists()
    combined = ps1.read_text(encoding="utf-8") + "\n" + sh.read_text(encoding="utf-8")

    assert "experiments/run_experiment.py" in combined
    assert "data.cli preprocess --dataset cicids2017" in combined
    assert "curl " not in combined.lower()
    assert "wget " not in combined.lower()
    assert "Invoke-WebRequest" not in combined
    assert "download" not in combined.lower()
