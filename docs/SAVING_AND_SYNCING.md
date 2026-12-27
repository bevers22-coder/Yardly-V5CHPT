# Save Yardly changes and sync your computer with GitHub

This guide explains the three separate places Yardly can exist:

- **GitHub `main`:** the shared, committed copy of the project.
- **Your computer or Codespace:** a working copy. It can be behind GitHub.
- **Render:** a deployed copy built from a particular GitHub commit. It does not edit your source files.

## 1. Download a copy to your Windows computer

The easiest option is to download the current main branch as a ZIP:

[Download Yardly from GitHub](https://github.com/bevers22-coder/Yardly-V5CHPT/archive/refs/heads/main.zip)

Extract the ZIP into a folder you can find, such as `Documents\Yardly`. This is a snapshot, not a Git-connected folder. To send future edits back to GitHub, use the Git clone method below instead.

## 2. Recommended: clone the repository with Git

Install Git for Windows if needed. Open PowerShell in the folder where you want the project, then run:

```powershell
git clone https://github.com/bevers22-coder/Yardly-V5CHPT.git
cd Yardly-V5CHPT
git checkout main
git pull origin main
git log -1 --oneline
```

The last command displays the newest commit in your local copy. Compare it with the latest commit shown on GitHub.

## 3. Update an existing copy safely

In the terminal inside your existing Yardly folder:

```powershell
git status
git fetch origin
git checkout main
git pull --ff-only origin main
git log -1 --oneline
```

If `git status` reports modified files, do not use `git reset --hard` or force-push. Those commands can permanently discard work. Commit or back up your changes before attempting to merge.

If the folder is a Codespace, these commands update that Codespace. They do not copy the files to your Windows desktop automatically.

## 4. Save your edits to GitHub

After editing files in your local clone or Codespace:

```powershell
git status
git add .
git commit -m "Describe what changed"
git push origin main
```

Refresh the GitHub repository page and check the latest commit. If Git asks you to sign in, complete Git Credential Manager's sign-in flow; never paste a GitHub password or token into source code.

## 5. Confirm Render deployed the same commit

Render should be connected to:

- Repository: `bevers22-coder/Yardly-V5CHPT`
- Branch: `main`
- Runtime: Docker
- Root Directory: blank for an existing manually created service (repository root)
- Dockerfile Path: `./Dockerfile`
- Docker Context Directory: `.`
- Health Check Path: `/api/health`

The repository's `render.yaml` sets `rootDir: .` for Blueprint-managed services. A manually created service may keep its old dashboard setting until you edit it in Render.

After a push, open the service's Events/Deploys page. A successful deployment should identify the same commit SHA as GitHub's latest `main` commit. Then check:

- `https://YOUR-SERVICE.onrender.com/`
- `https://YOUR-SERVICE.onrender.com/api/health`
- `https://YOUR-SERVICE.onrender.com/api/services`

The health response should say `"status": "healthy"`, `"database": "connected"` (or the database check's healthy result), and `"frontend": true`.

## 6. Important data warning for the current free preview

The current Render Blueprint uses the Free plan and stores SQLite at `/tmp/yardly.sqlite3`. This is a temporary preview configuration. Render's filesystem is ephemeral without a persistent disk, so saved searches and provider applications can be lost when the service restarts or redeploys.

Do not collect real customer information or treat the free preview as a production marketplace. Persistent disks require a paid Render service; managed PostgreSQL is the better long-term database direction. Do not change the Render plan or add a paid database without reviewing and approving the cost first.

## Troubleshooting

- **GitHub has the commit, computer does not:** run the safe update commands in section 3.
- **Computer has edits, GitHub does not:** run the commit/push commands in section 4.
- **Render is behind:** confirm auto-deploy is enabled for `main`, then deploy the latest commit from the Render dashboard.
- **Render says Root Directory `App.jsx` does not exist:** clear the Root Directory field completely; do not enter `App.jsx` or `src`.
- **Build fails:** open the failed deploy and inspect the first error in the build logs. Do not keep changing settings without identifying the error.
- **The app starts but health check fails:** inspect runtime logs and confirm the container is listening on Render's supplied `PORT`.
