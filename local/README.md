# Running ThreatForge on your own computer

`python local/start.py` starts the database, sign-in, the backend and the analysis service in
Docker, with an empty database and a demo account. `python local/start.py web` then starts the
website on http://localhost:3000.

- The demo account and all secrets are made up on the first start and kept in `local/.env`.
- `python local/start.py samples <folder>` scans every file in a folder as the demo account.
- `python local/start.py check` sends about 70 test files through the system and compares each
  result with the expected one. Then it switches the models, the queue and the database off,
  kills the backend during a scan, and checks that every scan still ends. The files are made
  inside a container. It takes about a minute and a half.
- `python local/start.py installed 500` scans 500 programs of this Windows computer and lists the
  ones that raise a warning. More than 2% is a mistake. It takes a minute for every 90 programs.
- `python local/start.py railway` starts the backend a second time, under the conditions it has on
  Railway, and tests it with 40 people at once, a new version and a crash. It takes two minutes.
  See [docs/railway.md](../docs/railway.md).
- `python local/start.py stop` stops everything. `reset` also deletes the data.

Nothing here uses a live service or sends email.
