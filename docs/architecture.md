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
- The **backend** is the only part that reads or changes the tables. The browser uses Supabase only to sign in and has no access to them. Row-level security is on for every table as a second lock.
- The **scan worker** is a thread inside the backend. It takes jobs from Redis. Without Redis it uses a queue in memory.
  While it works, a job stays in a list of its own in Redis. A worker that is asked to stop hands its open scan over at once. If it crashes, the next worker finds the job there within a minute and starts it again. A file that stops the backend twice is marked as failed.
- The worker also sends the **weekly summary** on Monday mornings to everyone who asked for it. Redis remembers who got it, so nobody gets it twice.
- Questions to the database that do not need each other are asked **at the same time** (`backend/app/services/together.py`), because each one is a trip over the network. The dashboard needs one round of trips, whatever the number of scans, up to 1,000. More scans need a second round.
- The **analysis service** keeps nothing. It receives a file, keeps it in memory while it is rated, and returns numbers.

## One scan

1. `POST /api/scans` checks size and kind, stores the file for a short time and answers with the number of the scan.
2. The worker asks the analysis service first and runs its own checks meanwhile (`backend/app/services/scanner.py`). A check that does not fit the file is marked "Not needed". A check that fails is marked too and never stops the others. The page shows each check as soon as it is done (`scan_progress.py`).
3. Findings become one score and one verdict (`verdict.py`):

   | Worst finding | Score | Verdict |
   |---|---|---|
   | Note or low | 0 to 29 | Clean |
   | Medium or high | 30 to 79 | Suspicious |
   | Critical, or high findings from two different checks | 80 to 100 | Malicious |

   When a check failed, the verdict is "Incomplete" instead of "Clean". The report lists the steps to the score with their points.

   Before that, `weighing.py` looks at the findings together. Packed code counts once, even when a rule notices it too. With a genuine signature or an entry in a list of published software, and a calm malware model, it is only a small sign.
4. The page asks for the state of the scan until it is finished. Failed checks can be run again as long as the file is still there.

Files are read and never started.

### Signatures and public lists

`signature.py` lets `osslsigncode` compare a Windows program with its signature. The authorities are the ones Windows trusts, from the package `mscerts`, with the limits Microsoft sets for each. Then the list of withdrawn certificates of the authority is read. A certificate that was withdrawn after a confirmed signing time does not spoil the signature.

`known_files.py` asks two public lists: the Windows package catalog (winget) for official installers, and CIRCL hashlookup for published files and known malware. Only the checksum and the name that the program gives itself are used. The file never leaves the backend for this.

Lists of malware also hold ordinary libraries that malware brought along. So an entry counts less when the same list names the file as published software, and least when the signature is genuine too.

A list that does not answer changes nothing in the result. Answers are kept in memory for a while. Downloads go to public addresses only, with limits for time and size. `ONLINE_LISTS=off` switches all of this off for a server, and the option "Known files" for one scan.

How the backend is hosted on Railway is described in [railway.md](railway.md).

## Models

| Model | Type | Input |
|---|---|---|
| Malware | 1,200 decision trees, trained on 800,000 real programs | 1,237 numbers of a Windows program |
| Hidden data | Decision trees, trained on 18,000 pictures | 27 numbers of a picture |
| Network traffic | Counting, then decision trees trained on 1.9 million connections | 14 numbers of each connection |

The model files are part of the release. The service compares size and checksum with `app/ml/models/model_registry.json` before it loads one.

What the models learned from, how good they are and where they go wrong is described in [models.md](models.md). The models on the research pages are different ones and are not used for scans.

## Sign-in

- Google through Supabase, or email and password. The backend asks Supabase who the person is and reads the account at the same time
- The backend gives out its own tokens: one hour for access, 30 days for renewal
- After a password, a code from an app if the person turned that on. Each code works once, and there are ten recovery codes
- After Google no code, unless the person wants one. The backend looks inside the token from Supabase, so a password can never pass as Google
- A new password by email ends every session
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
| `app/(work)/work.css` | What only signed-in pages have: the blue light behind them, glass panels and the colors of files |

Text has to reach a contrast of 4.5 to 1 on every background. `__tests__/lib/colors.test.ts` calculates it from the style files, because browser tools cannot measure it on see-through panels.

The login page fetches the code of the page that opens next, and a small script at the top of every signed-in page (`lib/early.ts`) asks for its data while the code is loading.

## Checks before a release

GitHub Actions runs style checks, all tests, browser tests in three engines, a check for known security problems in packages and a build of every image. It also starts the whole system, sends about 70 test files through it and switches parts of it off during scans (`tests/system`). `release.yml` publishes the analysis service only from a commit that passed.
