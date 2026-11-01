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
| `hf-ml-service/` | FastAPI, scikit-learn, Pillow | Hugging Face Spaces |
| Database and sign-in | Supabase (PostgreSQL) | Supabase |
| Queue | Redis | |

`ml-service/`, `experiments/`, `datasets/` and `research/` belong to the research part. How the parts work together is described in [docs/architecture.md](docs/architecture.md), and every request in [docs/api_reference.md](docs/api_reference.md).

## Run it on your computer

You need Docker, Node.js 20 or newer and Python 3.11 or newer.

```bash
git clone https://github.com/krishna0605/ThreatForge.git
cd ThreatForge

python local/start.py        # database, sign-in, backend and analysis service
npm --prefix frontend ci
python local/start.py web    # the website on http://localhost:3000
```

The first start creates an empty database, all secrets and a demo account. You find the account in `local/.env`. Nothing uses a live service or sends email. More in [local/README.md](local/README.md).

To use your own Supabase project instead, copy `.env.example` to `.env`, fill it in and run `docker compose up`. This also starts Prometheus, Loki, Tempo and Grafana.

## Tests

```bash
cd backend && python -m pytest                   # backend
cd hf-ml-service && python -m pytest             # analysis service
cd frontend && npm test                          # components and helpers
cd frontend && npm run build && npm run test:browser   # whole pages in real browsers
```

The browser tests run in Chrome, Firefox, Safari's engine and on a phone screen. They also check every page for accessibility.

## Research

ThreatForge is also a research prototype for explainable detection of network attacks, with malware and hidden data as smaller topics. The results are measured on public data sets. They do not promise how well a model works on your files.

[Overview](RESEARCH.md) · [Results](RESULTS.md) · [Data sets](DATASETS.md) · [Reproduce it](REPRODUCIBILITY.md) · [Limitations](LIMITATIONS.md)

## Responsible use

ThreatForge is made for defense and learning. A result supports a decision, but it is not proof that a file is safe or harmful. Do not use it for scanning without permission, running malware, surveillance or as the only protection of a real system. See [Ethics and safety](ETHICS_AND_SAFETY.md).

## Contributing

Ideas and pull requests are welcome. Please run the tests above first.

## License

MIT License

---

Built by [Krishna](https://creative-engineer.dev/)
