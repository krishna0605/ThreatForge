from __future__ import annotations

import pandas as pd


LEAKAGE_NAME_HINTS = {
    "flow_id",
    "source_ip",
    "src_ip",
    "destination_ip",
    "dst_ip",
    "timestamp",
    "time",
}


def leakage_warnings(columns: list[str]) -> list[str]:
    warnings: list[str] = []
    normalized = {column.lower() for column in columns}
    for hint in sorted(LEAKAGE_NAME_HINTS):
        if hint in normalized:
            warnings.append(f"Potential leakage/context column present: {hint}")
    return warnings


def row_hashes(frame: pd.DataFrame) -> pd.Series:
    return pd.util.hash_pandas_object(frame, index=False).astype(str)

