import numpy as np
import pandas as pd

from data.preprocessors.network_preprocessor import NetworkPreprocessor
from data.schemas import LoadedDataset


def test_network_preprocessor_maps_labels_and_handles_infinity():
    frame = pd.DataFrame(
        {
            "duration": [1, 2, 3, 4],
            "protocol": ["tcp", "udp", "tcp", "icmp"],
            "bad_value": [1.0, np.inf, 3.0, 4.0],
            "label": ["BENIGN", "BENIGN", "PortScan", "DoS"],
        }
    )
    loaded = LoadedDataset(
        dataset_id="cicids2017",
        task="network_anomaly_detection",
        frame=frame,
        source_files=["fixture.csv"],
    )

    processed = NetworkPreprocessor().preprocess(loaded)

    assert "target_binary" in processed.frame.columns
    assert processed.frame["target_binary"].tolist() == [0, 0, 1, 1]
    assert "protocol" in processed.metadata["categorical_mappings"]
    assert processed.frame["bad_value"].isna().sum() == 0
    assert "duration" in processed.features

