# API Reference

All endpoints below need the `Authorization: Bearer <access token>` header unless noted otherwise. Your own programs can send `X-API-Key: <key>` instead to start scans and read results.

## Scans and Reports

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/api/scans` | Upload one file and start its scan. Answers `202` with `scan_id` |
| `GET` | `/api/scans` | List scans, one page at a time |
| `GET` | `/api/scans/<scan_id>` | Status, score, checks and findings. During a scan `progress` names the state of each check |
| `POST` | `/api/scans/<scan_id>/retry` | Run the checks again that could not run |
| `PUT` | `/api/scans/<scan_id>/review` | Mark as reviewed, with an optional private `note` |
| `DELETE` | `/api/scans/<scan_id>` | Delete a scan and its findings |
| `GET` | `/api/reports` | List finished scans, with the same filters as `/api/scans` |
| `POST` | `/api/reports/batch-delete` | Delete several scans at once (`ids`) |
| `GET` | `/api/dashboard/overview` | Counts, the last 7 days and what raised concern |

`GET /api/scans` and `GET /api/reports` accept these query parameters:

- `q`: part of a file name, or a SHA-256 value
- `show`: `to_review`, `reviewed`, or one result: `clean`, `suspicious`, `malicious`, `incomplete`. Scans also know `running`, `failed` and `finished`
- `days`: only scans from the last given number of days
- `sort`: order of the list
- `page` and `per_page`

`GET /api/dashboard/overview` accepts `offset`, the difference to UTC in minutes, so that days start at midnight where the person is.

### Score and result

| Score | Result |
| --- | --- |
| 0 to 29 | `clean` |
| 30 to 79 | `suspicious` |
| 80 to 100 | `malicious` |

A scan is `incomplete` when a needed check could not run and nothing serious was found. It has a score of 0, but that does not mean the file is clean.

`score_parts` lists the steps to the score, and their `points` add up to it. It is missing for scans that were rated in an earlier way.

| `kind` | Meaning |
| --- | --- |
| `worst` | Start of the range of the worst finding (`severity`, `title`) |
| `sure` | How sure the check is, as `share` from 0 to 1. `measured` is `false` for checks that only know yes or no, which count as half sure |
| `more` | 2 points for each further serious finding (`count`) |
| `limit` | What goes beyond the end of the range is taken off again |
| `two_checks` | Two different checks found something high |

Each finding names its `check`, the `id` of an entry in `checks`.

### Checks

`options` of `POST /api/scans` switches single checks off, for example `{"enable_lookup": false}`.

| `id` | Option | Result |
| --- | --- | --- |
| `file` | | Kind, size and checksums |
| `signature` | `enable_pe` | `state`: `genuine`, `changed`, `withdrawn`, `unknown` (no known authority confirms the maker) or `none`, with `signer`, `country`, `authority` and `signed_at` |
| `known_files` | `enable_lookup` | `software` and `malware`: the entry of a public list, or `null`. `asked`: the lists that answered |
| `entropy` | `enable_entropy` | How random the contents are, from 0 to 8 |
| `program` | `enable_pe` | Sections and functions of a Windows program |
| `rules` | `enable_yara` | The rules that matched, and where |
| `malware` | `enable_ml` | Answer of the malware model |
| `hidden_data` | `enable_stego` | Hidden data in a picture |
| `network` | `enable_pcap` | Attacks in a network capture |
| `strings` | | Addresses and commands in the file |

## Rules

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/rules` | Built-in rules and your own |
| `GET` | `/api/rules/<rule_id>` | One rule with its text |
| `POST` | `/api/rules` | Add a rule: `name`, `rule_content`, `category`, `severity` |
| `PUT` | `/api/rules/<rule_id>` | Change any of these, or `is_enabled` |
| `DELETE` | `/api/rules/<rule_id>` | Delete your own rule |
| `POST` | `/api/rules/validate` | Check a rule. Every mistake comes with its line |
| `POST` | `/api/rules/test` | Try `rule_content` on a `text` or a `file` of up to 10 MB, as a form |

Built-in rules can be read and copied, but not changed. A rule with a mistake is not saved.

## Threats

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/threats/attacks` | Weaknesses that attackers use now, from the catalog of CISA. Accepts `q`, `ransomware=true`, `page` and `per_page` |
| `GET` | `/api/threats/findings` | The latest serious findings in your files |
| `GET` | `/api/threats/places` | Countries behind the internet addresses in your files. An estimate |

`/api/threats/attacks` answers `503` when the catalog cannot be reached and no earlier copy exists.

## Notifications

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/notifications` | Messages in the app |
| `PUT` | `/api/notifications/<id>/read`, `/api/notifications/read-all` | Mark as read |
| `GET`, `PUT` | `/api/notifications/preferences` | What is sent by email and to the browser. `email_ready` and `push_key` say what this server can send |
| `PUT`, `DELETE` | `/api/notifications/push` | Connect or disconnect this browser |
| `POST` | `/api/notifications/test` | Send a test message |

## Account and security

| Method | Path | Purpose |
| --- | --- | --- |
| `GET`, `PUT` | `/api/auth/me` | Your profile |
| `POST` | `/api/auth/login`, `/api/auth/google` | Sign in with a password, or with the token Supabase gave out after Google. Answers with tokens, or with `mfa_required` and a `temp_token` |
| `POST` | `/api/auth/mfa/verify-login` | Finish a sign-in with a code. Send the `temp_token` as the bearer token |
| `POST` | `/api/auth/forgot-password`, `/api/auth/reset-password` | Send a link by email, then save a new password with the token from that link. This signs out every device |
| `PUT` | `/api/auth/change-password` | Change the password and sign out all other devices |
| `POST` | `/api/auth/mfa/enroll`, `/verify`, `/disable` | Set up, turn on and turn off the second step |
| `GET`, `DELETE` | `/api/security/sessions` | Signed-in devices, or sign out all others |
| `DELETE` | `/api/security/sessions/<session_id>` | Sign out one device |
| `GET`, `PUT` | `/api/security/preferences` | Sign-out after a time without use, whether the allowlist is on, and `google_second_step` for a code after Google |
| `GET`, `POST` | `/api/security/allowlist` | Addresses that new sign-ins and API keys may come from |
| `DELETE` | `/api/security/allowlist/<entry_id>` | Remove an address |
| `GET` | `/api/security/activity` | What happened in your account, newest first. `before` loads older entries |
| `GET`, `POST` | `/api/api-keys` | List keys, or create one with `label` and `expires_in_days`. The key itself is shown once |
| `DELETE` | `/api/api-keys/<key_id>` | Delete a key. It stops working at once |

Codes can be tried 10 times a minute and 20 times an hour for one account.

The allowlist can only be turned on when it contains the address in use, so nobody locks themselves out.

## Report Research Evidence

Scan and report answers can carry an optional `research_evidence` object.

Affected endpoints:

- `GET /api/scans/<scan_id>`
- `GET /api/scans/<scan_id>/report`
- `GET /api/reports/<report_id>`
- `GET /api/shared/<token>`

When evidence is available, the object can include prediction label, risk score, confidence, top features, matched rules, analyst explanation, recommended action, optional MITRE ATT&CK mappings, limitations, and repo-relative artifact references. When unavailable, `enabled` is `false` and the payload includes a limitation explaining that research artifacts were not available.

The backend must not expose raw dataset files, processed parquet files, model binaries, packet captures, image datasets, archives, or absolute local paths in `research_evidence`.

`GET /api/scans/<scan_id>/export/pdf` remains a compatibility endpoint. PDF generation is performed in the frontend through lazy-loaded client-side code.

## Research APIs

All research endpoints require the normal authenticated backend JWT.

### `GET /api/research/overview`

Returns research title, primary task, summary, research questions, indexed artifact counts, latest experiment, and artifact availability flags.

Empty indexed-state response is valid and expected before real experiment runs are indexed.

### `GET /api/research/datasets`

Returns dataset governance records from `datasets/dataset_manifest.json`.

Supported query parameters:

- `task`
- `priority`
- `status`

The response uses repo-relative paths only and does not list raw dataset files.

### `GET /api/research/experiments`

Returns paginated indexed experiment runs.

Supported query parameters:

- `dataset_id`
- `task`
- `model`
- `stage`
- `status`
- `page`
- `per_page`

`per_page` is capped at `100`.

### `GET /api/research/experiments/<id-or-run-id>`

Returns one indexed experiment run with model summaries, artifact availability, metrics summary, and limitations.

Missing runs return:

```json
{
  "error": "Research experiment not found",
  "code": "research_experiment_not_found"
}
```

### `GET /api/research/results`

Returns flattened model metrics for comparison tables.

Supported query parameters:

- `dataset_id`
- `task`
- `model`
- `stage`

### `GET /api/research/explainability`

Returns the samples that have an explanation, each one once.

### `GET /api/research/explainability/<sample_id>`

Returns one indexed sample explanation.

Supported query parameters:

- `experiment_id`
- `run_id`
- `model`

Missing explanations return `404`.

### `GET /api/research/error-analysis`

Returns indexed false-positive, false-negative, high-confidence error, and case-study rows.

Supported query parameters:

- `experiment_id`
- `run_id`
- `model`
- `error_type`
- `limit`

`limit` is capped at `100`.

## Error Shape

Research API errors use:

```json
{
  "error": "Human-readable message",
  "code": "machine_readable_code"
}
```

List endpoints return empty arrays with `200` when no research artifacts are indexed.

## ML-Service Research APIs

The FastAPI ML-service has endpoints for research. They use the ML-service API key, not the backend JWT.

Required header:

```http
X-API-Key: <ML_API_KEY>
```

### `GET /research/metrics`

Returns summarized local experiment metrics from generated run files.

Supported query parameters:

- `dataset_id`
- `task`
- `model`
- `stage`
- `limit`

The endpoint returns empty metrics with `200` when no local runs exist.

### `GET /research/models`

Returns runtime model-registry metadata and research model summaries.

Supported query parameters:

- `source`: `all`, `runtime`, or `research`
- `task`
- `active_only`

Runtime models come from the ML-service model registry. Research models come from local generated metrics summaries.

### `POST /research/explain`

Generates explanations for a completed experiment run.

Request:

```json
{
  "run_dir": "experiments/runs/<run_id>",
  "model": "xgboost_classifier",
  "sample_count": 20,
  "top_k": 5
}
```

The endpoint validates that `run_dir` resolves under `experiments/runs`, rejects `_resolved_configs`, and never exposes model binaries or raw dataset files.

### `POST /predict?research_mode=true`

Adds opt-in runtime explanation context to the existing malware prediction response.

Default `/predict` responses are unchanged. Research mode adds a lightweight explanation from existing static indicators and does not run SHAP or LIME.

## ML-Service Research Error Shape

ML-service research API errors use:

```json
{
  "error": {
    "code": "machine_readable_code",
    "message": "Human-readable message",
    "details": {}
  }
}
```

Auth failures still use the existing ML-service API-key behavior.
