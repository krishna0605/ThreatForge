# Running ThreatForge on your own computer

`python local/start.py` starts the database, sign-in, the backend and the analysis service in
Docker, with an empty database and a demo account. `python local/start.py web` then starts the
website on http://localhost:3000.

- The demo account and all secrets are made up on the first start and kept in `local/.env`.
- `python local/start.py samples <folder>` scans every file in a folder as the demo account.
- `python local/start.py stop` stops everything. `reset` also deletes the data.

Nothing here uses a live service or sends email.
