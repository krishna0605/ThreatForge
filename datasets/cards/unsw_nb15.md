# Dataset Card: UNSW-NB15

## Name

UNSW-NB15

## Source

Official dataset page: https://research.unsw.edu.au/projects/unsw-nb15-dataset

## Citation

Moustafa, N., & Slay, J. (2015). UNSW-NB15: A comprehensive data set for network intrusion detection systems.

## Task

Secondary network anomaly detection and validation.

## Access Steps

1. Visit the official UNSW dataset page.
2. Verify current access terms and file list.
3. Download only to `datasets/raw/unsw_nb15/`.
4. Do not commit raw files, CSVs, archives, or processed artifacts.

## File Types Expected

- CSV files.
- Feature-list documentation.
- Train/test split files if provided.

## Approximate Size

Moderate to large. Confirm current source files before downloading.

## Labels and Classes

- Benign/normal.
- Attack categories such as analysis, backdoor, DoS, exploits, fuzzers, generic, reconnaissance, shellcode, and worms depending on the official split.

## Feature Types

- Flow and connection attributes.
- Protocol/service/state.
- Packet and byte counts.
- Timing attributes.
- Engineered statistical features.

## License and Terms Notes

Verify terms on the official UNSW page before download. Cite the dataset paper and official dataset page.

## Safety Notes

- Safe to handle on the development machine.
- Raw and processed files stay local and ignored.
- Do not commit CSVs or archives.

## Known Limitations

- Different feature schema from CICIDS2017.
- Published train/test split choices may affect comparability.
- Feature alignment with CICIDS2017 is non-trivial.

## Planned Preprocessing

- Load official CSV splits or full dataset files.
- Normalize categorical values.
- Encode protocol/service/state carefully.
- Map labels to binary and optional multiclass targets.
- Create comparable metrics, but do not force features to match CICIDS2017 until a cross-dataset task is explicitly designed.

## Related Papers

- P002
- P003

## Current Local Status

- Raw CSV content is present locally under the ignored raw dataset folder.
- Phase 4 preprocessing has produced ignored train, validation, test, and metadata split artifacts.
- Current cleaned row count: 257,673.
- Current split sizes: 180,371 train, 38,651 validation, 38,651 test.
- This remains a secondary validation dataset; no Phase 5-9 model run is required for the primary report yet.
