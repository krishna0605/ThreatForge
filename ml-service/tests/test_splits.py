import pandas as pd

from data.schemas import ProcessedDataset
from data.splits.split_train_val_test import split_dataset
from data.splits.validate_splits import validate_split_frames


def test_splitter_is_deterministic_with_seed():
    frame = pd.DataFrame(
        {
            "feature": list(range(20)),
            "target_binary": [0, 1] * 10,
            "target_multiclass": ["benign", "attack"] * 10,
        }
    )
    processed = ProcessedDataset(
        dataset_id="cicids2017",
        task="network_anomaly_detection",
        frame=frame,
        features=["feature"],
        targets=["target_binary", "target_multiclass"],
    )

    first = split_dataset(processed, seed=42)
    second = split_dataset(processed, seed=42)

    assert first.train["feature"].tolist() == second.train["feature"].tolist()
    assert len(first.train) == 14
    assert len(first.val) == 3
    assert len(first.test) == 3


def test_split_validation_detects_duplicate_rows_across_splits():
    train = pd.DataFrame({"feature": [1, 2], "target_binary": [0, 1]})
    val = pd.DataFrame({"feature": [1], "target_binary": [0]})
    test = pd.DataFrame({"feature": [3], "target_binary": [1]})

    errors = validate_split_frames(train, val, test)

    assert "Duplicate rows found across train and val splits" in errors


def test_stego_splitter_uses_source_image_groups():
    frame = pd.DataFrame(
        {
            "feature": list(range(12)),
            "target_binary": [0, 1] * 6,
            "source_image_id": [f"img_{idx // 2}" for idx in range(12)],
        }
    )
    processed = ProcessedDataset(
        dataset_id="generated_lsb_stego",
        task="steganography_detection",
        frame=frame,
        features=["feature", "source_image_id"],
        targets=["target_binary"],
    )

    split = split_dataset(processed, seed=42)
    train_groups = set(split.train["source_image_id"])
    val_groups = set(split.val["source_image_id"])
    test_groups = set(split.test["source_image_id"])

    assert not (train_groups & val_groups)
    assert not (train_groups & test_groups)
    assert not (val_groups & test_groups)

