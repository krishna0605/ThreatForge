# Dataset Card: Generated LSB Steganography Examples

## Name

Generated LSB Steganography Examples

## Source

Internal generated dataset to be created later from owned or permissively licensed source images.

## Citation

No external dataset citation. Use related steganalysis literature for methodology.

## Task

Secondary steganography detection.

## Access Steps

1. Select only owned or permissively licensed source images.
2. Generate small cover/stego examples locally in a later phase.
3. Store generated files under `datasets/raw/generated_lsb_stego/` or `datasets/interim/generated_lsb_stego/`.
4. Do not commit generated image files unless a tiny safe sample is explicitly approved.

## File Types Expected

- PNG or lossless image files.
- Metadata describing embedding method.
- Optional CSV/JSON metadata generated later.

## Approximate Size

Small if used for prototype examples.

## Labels and Classes

- Cover.
- LSB stego.

## Feature Types

- LSB distribution.
- Chi-square statistics.
- Histogram features.
- Image metadata.

## License and Terms Notes

All source images must be owned or permissively licensed. Generated derivatives must not violate source licenses.

## Safety Notes

- Safe from a malware perspective.
- Keep generated data local and ignored.
- Avoid using private or sensitive images.

## Known Limitations

- Synthetic LSB examples are less realistic than ALASKA2 or BOSSBase.
- Useful for prototype validation but not enough for strong research claims.

## Planned Preprocessing

- Generate cover/stego pairs.
- Compute statistical features.
- Keep related pairs together when splitting to avoid leakage.

## Current Local Status

- Safe deterministic generated metadata is present locally under the ignored raw dataset folder.
- The metadata includes LSB/statistical features and safe synthetic `pixel_*` features for the small-CNN path.
- Phase 4 preprocessing has produced ignored train, validation, test, and metadata split artifacts.
- Current cleaned row count: 120.
- Current split sizes: 84 train, 18 validation, 18 test.
- Phase 5-8 stego baseline, improved, explanation, and error-analysis artifacts now exist locally.

## Related Papers

- P011
- P012
