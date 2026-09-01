# Dataset Card: BOSSBase

## Name

BOSSBase

## Source

Download page: https://dde.binghamton.edu/download/

## Citation

Use BOSSBase documentation and steganalysis literature when this dataset is activated.

## Task

Secondary steganography detection.

## Access Steps

1. Review the official download page and terms.
2. Confirm whether request/access steps are required.
3. Download only after the primary network track and simple stego baselines are stable.
4. Store raw files under `datasets/raw/bossbase/`.
5. Do not commit images or archives.

## File Types Expected

- Image files.
- Archives.
- Optional metadata.

## Approximate Size

Moderate to large. Confirm current download size before use.

## Labels and Classes

- Usually cover images; stego variants may need to be generated depending on experiment design.

## Feature Types

- Raw image pixels.
- Statistical image features.
- Residual/rich-model inspired features.
- Optional CNN inputs later.

## License and Terms Notes

Verify official terms before download or generation of derived stego images.

## Safety Notes

- Safe from a malware perspective.
- Do not commit image data or generated stego files.
- Use only authorized datasets and derived files.

## Known Limitations

- May require generating stego images separately.
- Less realistic than ALASKA2 for modern heterogeneous image settings.
- Secondary to network anomaly detection.

## Planned Preprocessing

- Defer until generated LSB/statistical baselines are implemented.
- If used, keep cover/stego pairs grouped to avoid train/test leakage.

## Related Papers

- P011
- P012

## Current Local Status

- The BOSSBase archive is present locally under the ignored raw dataset folder.
- It has not been extracted or processed for the current report workflow.
- Current experiments use generated LSB statistical/tensor metadata instead of BOSSBase image tensors.
