<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.webp">
  <img alt="ThreatForge. Threat detection, made clear. Check a file before you open it. See what was found and what to do next." src="docs/images/banner-light.webp">
</picture>

<p align="center">
  <a href="https://threat-forge.vercel.app/"><b>Live demo</b></a> &nbsp;·&nbsp;
  <a href="https://threat-forge.vercel.app/documentation">Documentation</a> &nbsp;·&nbsp;
  <a href="docs/architecture.md">Architecture</a> &nbsp;·&nbsp;
  <a href="RESEARCH.md">Research</a>
</p>

<p align="center">
  <a href="https://github.com/krishna0605/ThreatForge/actions/workflows/ci.yml"><img alt="Tests" src="https://github.com/krishna0605/ThreatForge/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-204fff"></a>
</p>

Upload a file. ThreatForge runs every check that fits it and gives you one verdict, one score from 0 to 100 and a clear next step.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/scan-dark.webp">
  <img alt="A finished scan with its verdict, score and next step" src="docs/images/scan.webp">
</picture>

## What it checks

| Check | Question it answers |
|---|---|
| File details | Is the file really what its name says? |
| Malware model | Does this Windows program look like known malware? |
| Detection rules | Does a YARA rule match, one of ours or one of yours? |
| Program structure | Do its sections, libraries and functions look unusual? |
| Randomness | Is something packed or encrypted inside? |
| Hidden data | Is data hidden in this picture? |
| Network traffic | Does this capture contain unusual traffic? |
| Text | Which web addresses, IP addresses and suspicious words are inside? |

Every scan becomes a report that you can save as a PDF or share with a link that expires.

## Run it on your computer

You need Docker, Python 3.11 and Node.js 20, or newer versions.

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
