# Dataset Safety Checklist

## Before Downloading

- Confirm the dataset supports the current research scope.
- Verify source URL and terms from the official publisher when possible.
- Record the dataset in `datasets/dataset_manifest.json`.
- Create or update the matching card in `datasets/cards/`.
- Check whether an account, request form, or competition terms are required.
- Confirm enough local disk space is available.
- Confirm the target path is under `datasets/raw/<dataset_id>/`.
- Confirm the target path is ignored by Git.

## While Storing Locally

- Store raw files only under `datasets/raw/`.
- Store temporary cleaned files only under `datasets/interim/`.
- Store processed train/validation/test artifacts only under `datasets/processed/`.
- Keep archives local and ignored.
- Do not rename files in a way that hides their dataset source or version.
- Keep notes about download date and source version.

## Before Preprocessing

- Verify labels/classes are documented in the dataset card.
- Verify feature types are documented.
- Check for obvious duplicates, missing labels, and invalid values.
- Identify leakage-prone fields before modeling.
- Decide whether the task is binary, multiclass, or both.
- Keep preprocessing outputs ignored.

## Before Committing

- Run `git status --short`.
- Confirm no raw dataset files are staged.
- Confirm no packet captures are staged.
- Confirm no archives are staged.
- Confirm no executable binaries are staged.
- Confirm no `.csv`, `.parquet`, `.npy`, `.pkl`, or `.joblib` artifacts are staged unless explicitly allowed.
- Commit only metadata, cards, manifests, docs, and `.gitkeep` placeholders.

## Malware-Specific Rules

- Use EMBER feature vectors or metadata only.
- Do not download raw malware samples for ThreatForge.
- Do not execute unknown binaries.
- Do not automate malware downloads.
- Do not commit executable samples, packed binaries, DLLs, APKs, scripts, or payloads.
- If future work ever requires raw samples, it must happen outside this repo in an isolated offline environment and must receive a separate safety review.

## Packet-Capture and Privacy Rules

- Treat packet captures as sensitive even if public.
- Do not commit `.pcap` or `.pcapng` files.
- Prefer flow CSVs for local experimentation, but do not commit them.
- Document whether IP addresses, timestamps, or ports could create leakage.
- Do not mix private traffic with public datasets.

## Steganography Image-Dataset Rules

- Use public challenge datasets only under their terms.
- Generated examples must use owned or permissively licensed source images.
- Do not commit large image sets.
- Avoid mixing cover/stego pairs across train/test splits in later phases.
- Defer CNN-heavy work until the network anomaly track is reproducible.

## License Verification Checklist

For every dataset card, confirm:

- Source URL.
- Citation.
- Access method.
- License or usage terms.
- Whether redistribution is allowed.
- Whether raw data can be downloaded locally.
- Whether derived artifacts may be published.
- Whether the dataset requires attribution.
- Whether the dataset includes safety or privacy restrictions.
