# The backend on Railway

One service answers the requests and runs the scans. A small Redis keeps the queue, and a volume keeps uploaded files until they are scanned. [`.railway/railway.ts`](../.railway/railway.ts) describes all of it. The database, the models and the website stay where they are.

`python local/start.py railway` runs the same setup on your computer: production settings, https, one CPU, 512 MB, and the real distance to the database and the models. It checks:

| Situation | Measured |
|---|---|
| 40 people open pages while 12 files are scanned | 95% of the pages within 0.09 s, no errors |
| A new version replaces the old one | 1.9 s without an answer, no scan lost |
| The backend is killed during a scan | Answers after 2.3 s, open scans finished after 35 s |
| Redis restarts | No scan lost |
| Two files of 50 MB | Highest memory use 119 MB |

## Cost

Railway bills what is used: $10 per GB of memory and $20 per CPU for a full month, $0.15 per GB of storage. The backend needs about 0.12 GB and is idle most of the time, Redis about 0.01 GB. That makes about $1.50 a month, and the Hobby plan includes $5 for all your projects together. The limits in the file only stop a mistake from becoming expensive.

## Switch from Render to Railway

The new version has to be on GitHub first, and the database needs all migrations.

1. **Tools.** Node.js 22 or newer is needed.
   ```bash
   npm install -g @railway/cli
   npm --prefix .railway ci
   railway login
   railway init --name threatforge
   ```
   If PowerShell says that running scripts is disabled, use the Command Prompt, or write `railway.cmd` and `npm.cmd`.
2. **GitHub.** Railway needs to see the repository. Open the [Railway app on GitHub](https://github.com/apps/railway-app/installations/new), choose the account and allow `ThreatForge`.
3. **Secrets.** In the Railway dashboard open the project, then Settings → Shared Variables, and click `{}` next to production. In the editor that opens, paste these seven from Render (service → Environment) as `NAME=value`, with exactly the same values, and click Update Variables:
   `SECRET_KEY`, `JWT_SECRET_KEY`, `ENCRYPTION_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `ML_SERVICE_URL`, `ML_API_KEY`.
   Railway keeps them as staged changes until you click Deploy. With another `JWT_SECRET_KEY` everyone is signed out. With another `ENCRYPTION_KEY` nobody can use their second step any more.
4. **Look first, then create.** The first command changes nothing. It should list a backend, Redis and a volume, and nothing to delete.
   ```bash
   railway config plan
   railway config apply
   ```
5. **Address.** `railway domain --service backend` creates one that ends in `.up.railway.app`.
6. **Check.** All three parts have to be "ready":
   ```bash
   curl https://ADDRESS.up.railway.app/api/health/ready
   ```
7. **Website.** In Vercel → Settings → Environment Variables, replace the Render address with the new one in `NEXT_PUBLIC_API_URL` and `BACKEND_URL`: only `https://ADDRESS.up.railway.app`, without `/api` and without a slash at the end. Write down the old values. Then Deployments → Redeploy. The address is built into the website, so nothing changes before that.
8. **Try it.** Sign in, scan a file, open its report, and look at Settings → Security: the address of your session has to be your own.
9. **Scheduled checks.** Add the new address as the GitHub secret `BACKEND_PRODUCTION_URL`. The checks use it from then on.
10. **Email.** Weekly summaries go out on Monday mornings when `RESEND_API_KEY` is set. Set it for one backend only, or people get them twice.

Set a hard limit under [Workspace → Usage](https://railway.com/workspace/usage) if you want to be sure. When it is reached, Railway stops everything in the workspace.

## Go back to Render

This works as long as the service on Render exists. Both use the same database, so nothing has to be copied.

1. In Vercel, put the Render address back into `NEXT_PUBLIC_API_URL` and `BACKEND_URL`, and redeploy. It takes about two minutes.
2. Delete the GitHub secret `BACKEND_PRODUCTION_URL`.

Scans that wait on Railway are still finished there. Once the website has run on Railway without trouble, delete the service on Render. That cannot be undone, and this way back ends with it.

## Afterwards

- A push to `main` that changes `backend/` starts a new version, as soon as the checks on GitHub are green. If one fails, the old version keeps running. The old version stops first, because only one can use the volume, so there is a gap of a few seconds. If the new version does not answer, the deployment is marked as failed: roll back.
- An older version: Railway → backend → Deployments → ⋮ → Rollback. The Hobby plan keeps old versions for 72 hours. After that, undo the commit on GitHub instead.
- Changes to the setup go into `.railway/railway.ts`, then `railway config plan` and `railway config apply`. Railway stops reading the older `railway.toml` files on 1 January 2027, so there is none.
