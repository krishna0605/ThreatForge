# Dataset Card: ALASKA2 Image Steganalysis

## Name

ALASKA2 Image Steganalysis

## Source

IEEE Signal Processing Society challenge page: https://signalprocessingsociety.org/publications-resources/data-challenges/alaska-2-steganalysis-challenge

Official ALASKA site: https://alaska.utt.fr/

## Citation

Cogranne, R., Giboulot, Q., & Bas, P. (2020). ALASKA#2: Challenging academic research on steganalysis with realistic images.

## Task

Secondary steganography detection.

## Access Steps

1. Review the official ALASKA page and competition access requirements.
2. Verify terms and account requirements.
3. Download only after the primary network pipeline is stable.
4. Store raw files under `datasets/raw/alaska2/`.
5. Do not commit image data or archives.

## File Types Expected

- Image files.
- Labels or competition metadata.
- Archives.

## Approximate Size

Large image dataset. Confirm current size before download.

## Labels and Classes

- Cover images.
- Stego images or stego-method labels depending on challenge files.

## Feature Types

- Raw image pixels.
- Image metadata.
- Statistical image features generated later.
- Optional CNN inputs in later work.

## License and Terms Notes

Verify challenge and dataset terms before download. Cite the ALASKA2 challenge paper.

## Safety Notes

- Safe from a malware perspective.
- Large data must stay ignored.
- Account/competition terms may apply.

## Known Limitations

- Storage and compute heavy.
- More computer-vision focused than the primary network anomaly thesis.
- CNN work can distract from the first report.

## Planned Preprocessing

- Defer until primary network pipeline is reproducible.
- If used, normalize image handling and prevent source-image leakage between splits.

## Current Local Status

- The ALASKA2 archive is present locally under the ignored raw dataset folder.
- It has not been extracted or processed for the current report workflow.
- Current experiments use generated LSB statistical/tensor metadata instead of ALASKA2 image tensors.

## Related Papers

- P011
- P012
- P013
