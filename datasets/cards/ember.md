# Dataset Card: EMBER

## Name

EMBER

## Source

Official repository: https://github.com/elastic/ember

Paper: https://arxiv.org/abs/1804.04637

## Citation

Anderson, H. S., & Roth, P. (2018). EMBER: An open dataset for training static PE malware machine learning models.

## Task

Secondary malware feature classification.

## Access Steps

1. Use the official repository and paper as the source.
2. Verify current instructions and terms.
3. Download feature-vector data only to `datasets/raw/ember/`.
4. Do not download, store, execute, or commit raw malware binaries.

## File Types Expected

- JSONL or feature-vector files.
- Metadata.
- Optional generated vectorized feature arrays.

## Approximate Size

Large. Confirm current release size before downloading.

## Labels and Classes

- Benign.
- Malicious.
- Unlabeled or unlabeled-like records may exist depending on release format.

## Feature Types

- Static PE metadata.
- Byte histogram features.
- String features.
- Section features.
- Imports/exports.
- Header metadata.

## License and Terms Notes

Verify repository license and dataset terms before download. Cite the EMBER paper.

## Safety Notes

- Only feature vectors or metadata are allowed.
- Raw malware samples are out of scope.
- Do not execute unknown binaries.
- Do not automate malware sample downloads.

## Known Limitations

- Windows PE focus.
- Dataset age may affect modern malware relevance.
- Feature vectors are safer but less flexible than raw samples.

## Planned Preprocessing

- Load feature-vector files.
- Validate labels.
- Remove corrupted records.
- Preserve interpretable feature names where possible.
- Split deterministically if a predefined split is not used.

## Related Papers

- P006
- P007
- P009
- P010

## Current Local Status

- EMBER feature-vector files are present locally under the ignored raw dataset folder.
- Phase 4 preprocessing has produced ignored train, validation, test, and metadata split artifacts from a deterministic streamed feature subset.
- Current cleaned row count: 17,012.
- Current split sizes: 11,908 train, 2,552 validation, 2,552 test.
- Phase 5-8 malware baseline, improved, explanation, and error-analysis artifacts now exist locally.
