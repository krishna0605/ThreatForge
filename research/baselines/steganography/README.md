# Steganography Baselines

## Purpose

Phase 5 steganography baselines compare simple statistical and classical ML methods before improved models.

## Models

- `lsb_heuristic_baseline`
- `chi_square_heuristic_baseline`
- `histogram_random_forest`

## Command

Run from `ml-service/` after generated LSB/statistical processed splits exist:

```bash
python -m experiments.cli run --config ../experiments/configs/stego_baselines_generated_lsb.json
```

## Boundary

Phase 5 stego baselines use numeric/statistical metadata. They do not add CNNs, ALASKA2 preprocessing, BOSSBase preprocessing, or image tensor extraction.
