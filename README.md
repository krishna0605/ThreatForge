<div align="center">

# ThreatForge

**Threat detection, made clear**

Upload a file and learn whether it is safe to use, what was found, and what to do next.

[Live demo](https://threat-forge.vercel.app/) · [Documentation](https://threat-forge.vercel.app/documentation) · [Report a bug](../../issues)

[![CI](https://github.com/krishna0605/ThreatForge/actions/workflows/ci.yml/badge.svg)](https://github.com/krishna0605/ThreatForge/actions/workflows/ci.yml)

</div>

![A finished scan in ThreatForge](docs/images/scan.webp)

## What it does

Every file goes through the checks that fit its kind, and ends with one verdict, one score from 0 to 100 and a clear next step.

| Check | What it looks at |
|---|---|
| File details | The real kind of the file, recognized by its contents and not by its name |
| Randomness | Whether the contents look packed or encrypted |
| Program structure | Sections, libraries and functions of Windows programs |
| Detection rules | YARA rules that come with ThreatForge, and your own |
| Malware model | A machine learning model for Windows programs |
| Hidden data | Signs of data hidden inside a picture |
| Network traffic | Unusual traffic in network captures (`.pcap` and `.pcapng`) |
| Text inside the file | Web addresses, IP addresses and suspicious words |

Around the scans there is more:

- **Reports** to print, save as a PDF or share with a link that expires
- **Rules** with an editor that checks your YARA rule while you type and tries it on a text or a file
- **Threats** that your scans have in common, and a map of the places they point to
- **Research** results that show how well different models recognize threats
- **Accounts** with two-step sign-in, Google sign-in, sessions, API keys and an activity log

| Dashboard | Rule editor |
|---|---|
| ![Dashboard with recent scans](docs/images/dashboard.webp) | ![Editor for a detection rule](docs/images/rule.webp) |
| **Dark theme** | **Research** |
| ![A scan in the dark theme](docs/images/scan-dark.webp) | ![Results of the network models](docs/images/research.webp) |

## How it is built

| Part | Built with | Runs on |
|---|---|---|
| `frontend/` | Next.js 16, React 19, TypeScript, Tailwind CSS 4, TanStack Query | Vercel |
| `backend/` | Python 3.11, Flask, YARA, pefile | Render |
| `hf-ml-service/` | FastAPI, NumPy, Pillow | Hugging Face Spaces |
| Database and sign-in | Supabase (PostgreSQL) | Supabase |
| Queue | Redis | |

`ml-service/`, `experiments/`, `datasets/` and `research/` belong to the research part. How the parts work together is described in [docs/architecture.md](docs/architecture.md), and every request in [docs/api_reference.md](docs/api_reference.md).

## Run it on your computer

You need Docker, Node.js 20 or newer and Python 3.11 or newer.

```bash
git clone https://github.com/krishna0605/ThreatForge.git
cd ThreatForge

python local/start.py        # database, sign-in, backend and analysis
npm --prefix frontend ci
python local/start.py web    # opens on http://localhost:3000
```

The first start creates a demo account and writes it to `local/.env`. No outside service or account is needed. [More about the local setup](local/README.md)

## How it is built

| Folder | What it is | Built with |
|---|---|---|
| [`frontend`](frontend) | Website | Next.js, React, TypeScript, Tailwind CSS |
| [`backend`](backend) | Accounts, scans, rules and reports | Python, Flask, YARA, Supabase, Redis |
| [`hf-ml-service`](hf-ml-service) | Models that analyze the files | Python, FastAPI, NumPy |
| [`ml-service`](ml-service), [`experiments`](experiments), [`research`](research) | Experiments on public data sets | scikit-learn, XGBoost, PyTorch |

## Good to know

ThreatForge is made for defense and learning. A result helps you decide, but it does not prove that a file is safe or harmful. Please read the [limitations](LIMITATIONS.md) and the [safety rules](ETHICS_AND_SAFETY.md).

Ideas and pull requests are welcome. [How to contribute](CONTRIBUTING.md)

## License

[MIT](LICENSE) © [Krishna Kapoor](https://creative-engineer.dev/)
