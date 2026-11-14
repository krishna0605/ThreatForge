# Architecture

How the parts of ThreatForge work together. The requests are listed in [api_reference.md](api_reference.md), and operation is described in [RUNBOOK.md](RUNBOOK.md).

## Overview

```mermaid
flowchart LR
    Browser --> Web["Website<br>Next.js"]
    Browser --> API["Backend<br>Flask"]
    Browser -. "Google sign-in" .-> Auth["Supabase sign-in"]
    API --> DB["Supabase<br>PostgreSQL"]
    API --> Queue["Redis queue"]
    Queue --> Worker["Scan worker"]
    Worker --> ML["Analysis service<br>FastAPI"]
    Worker --> DB
```

- The **website** holds no data. Signed-in pages load everything from the backend. In development the requests go through `/api/proxy`, in production straight to the address in `NEXT_PUBLIC_API_URL`.
- The **backend** is the only part that writes to the database. Row-level security is on for all tables, and people can only read their own rows.
- The **scan worker** is a thread inside the backend. It takes jobs from Redis. Without Redis it uses a queue in memory.
- The **analysis service** keeps nothing. It receives a file, returns numbers and deletes the file.

## One scan

1. `POST /api/scans` checks size and kind, stores the file for a short time and answers with the number of the scan.
2. The worker runs the checks one after another (`backend/app/services/scanner.py`). A check that does not fit the file is marked "Not needed". A check that fails is marked too and never stops the others.
3. Findings become one score and one verdict (`verdict.py`):

   | Worst finding | Score | Verdict |
   |---|---|---|
   | Note or low | 0 to 29 | Clean |
   | Medium or high | 30 to 79 | Suspicious |
   | Critical, or high findings from two different checks | 80 to 100 | Malicious |

   When a check failed, the verdict is "Incomplete" instead of "Clean".
4. The page asks for the state of the scan until it is finished. Failed checks can be run again as long as the file is still there.

Files are read and never started.

## Models

| Model | Type | Input |
|---|---|---|
| Malware | 1,200 decision trees, trained on 800,000 real programs | 1,237 numbers of a Windows program |
| Hidden data | Logistic regression | 4 numbers of a picture |
| Network traffic | Isolation forest | 4 numbers of a network capture |

The model files are part of the release. The service compares size and checksum with `app/ml/models/model_registry.json` before it loads one.

The malware model finds 93.3% of the malware in its test and flags 0.97% of ordinary programs, see [models.md](models.md). The other two were trained on generated numbers, so treat their results as a hint. The models on the research pages are different ones and are not used for scans.

## Sign-in

- Email and password, or Google through Supabase
- The backend gives out its own tokens: one hour for access, 30 days for renewal
- Two-step sign-in with codes from an app, plus recovery codes
- Every session can be ended from the settings, and an allow list can limit sign-ins and API keys to known networks
- API keys let a program scan files for a person. Only a checksum of the key is stored

## Website

`frontend/src/app` has two groups with their own layout: `(site)` for public pages and `(work)` for signed-in pages.

| Folder | Contents |
|---|---|
| `components/site` | Public pages, sign-in and artwork |
| `components/work` | Dashboard, scans, reports, rules, settings, research |
| `components/result` | A scan result, used on the scan page, in reports and in shared reports |
| `lib` | Requests, sign-in and wording of results |
| `styles/design.css` | Colors, type and basic elements for both themes |

## Checks before a release

GitHub Actions runs style checks, all tests, browser tests in three engines, a check for known security problems in packages and a build of every image. `release.yml` publishes the analysis service only from a commit that passed.
