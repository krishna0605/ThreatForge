# Dataset Card: CICIDS2017

## Name

CICIDS2017

## Source

Official publisher reference: https://www.unb.ca/cic/datasets/ids-2017.html

## Citation

Sharafaldin, I., Lashkari, A. H., & Ghorbani, A. A. (2018). Toward generating a new intrusion detection dataset and intrusion traffic characterization.

## Task

Primary network anomaly detection.

## Access Steps

1. Visit the official CIC/UNB dataset page.
2. Verify current access terms and download requirements.
3. Download only to `datasets/raw/cicids2017/`.
4. Do not commit raw files, flow CSVs, archives, or packet captures.

## File Types Expected

- Packet captures.
- Flow CSV files.
- Archives.
- Documentation files.

## Approximate Size

Large. Confirm size from the official source before downloading.

## Labels and Classes

- Benign.
- Multiple attack classes such as brute force, DoS/DDoS, web attacks, infiltration, botnet, and port scan depending on available files.

## Feature Types

- Flow duration.
- Protocol and ports.
- Packet counts.
- Byte counts.
- Packet length statistics.
- Flow rates.
- TCP/flow flags.
- Inter-arrival timing.

## License and Terms Notes

Verify official terms before download. Use for research only and cite the original dataset paper.

## Safety Notes

- Safe to handle on the development machine.
- Raw packet captures and large CSV files must stay ignored.
- Do not commit `.pcap`, `.pcapng`, `.csv`, archives, or processed files.

## Known Limitations

- Older benchmark.
- Lab-generated traffic.
- Class imbalance.
- Possible feature leakage or dataset artifacts.
- Real SOC traffic may differ substantially.

## Planned Preprocessing

- Load flow CSVs.
- Normalize column names.
- Remove duplicates.
- Handle missing and infinite values.
- Map labels to binary and optional multiclass targets.
- Remove or flag leakage-prone fields.
- Create deterministic train/validation/test splits.

## Current Local Status

- Raw flow CSV archive/content is present locally under the ignored raw dataset folder.
- Phase 4 preprocessing has produced ignored train, validation, test, and metadata split artifacts.
- Current cleaned row count: 2,574,264.
- Current split sizes: 1,801,984 train, 386,140 validation, 386,140 test.
- Phase 5-9 network baseline, improved, explainability, analysis, and reproducibility artifacts now exist locally.

## Related Papers

- P001
- P004
- P005
