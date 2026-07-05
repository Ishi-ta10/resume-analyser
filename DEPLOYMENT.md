# Deployment Guide — Resume Analyser + Interview Prep Agent

Deploy the whole project for **free**, using only free tiers of open, widely-used
services. This guide is written for someone doing it for the first time — it
tells you exactly where to click and where to log in.

---

## What you're deploying (the free stack)

```
   Browser ──▶  Frontend (React)          ──▶  Backend (FastAPI)        ──▶  Supabase (Postgres + pgvector)
               hosted on VERCEL                hosted on HUGGING FACE          + Groq (LLM API)
               https://…vercel.app            SPACES (Docker, 16 GB RAM)
               free                           https://…hf.space
                                              free
```

| Layer | Service | Free tier | Why this one |
|-------|---------|-----------|--------------|
| Backend API | **Hugging Face Spaces** (Docker) | 16 GB RAM, 2 vCPU | The backend loads PyTorch + sentence-transformers + spaCy. It needs real RAM. Render/Railway free tiers (512 MB) crash on this. |
| Frontend | **Vercel** | Generous, hobby | One-click Vite/React hosting, auto-deploys from GitHub. |
| Database | **Supabase** | 500 MB DB | Already set up in this project. |
| LLM | **Groq** | Free API quota | Already set up in this project. |
| Code hosting | **GitHub** | Unlimited public repos | Vercel deploys from here. |

**Deployment order matters:** Backend first (to get its URL) → Frontend second
(it needs the backend URL). Supabase + Groq are already running.

**Accounts you'll need** (all free, sign up with email or GitHub):
GitHub · Hugging Face · Vercel · (Supabase + Groq you already have).

---

## Part 0 — Push your code to GitHub

Vercel deploys from GitHub, so your code needs to live there first. Your secrets
(`.env` files) are already git-ignored, so they will **not** be uploaded.

### 0.1 Create a GitHub account / sign in
1. Go to **https://github.com** and sign in (or **Sign up** — it's free).

### 0.2 Commit your code locally
Open a terminal in the project folder and run these one at a time:

```powershell
cd "c:\Users\v-kusneha\OneDrive - Microsoft\Desktop\resume-analyser"
git init
git add .
git commit -m "Initial commit: resume analyser + interview prep agent"
```

### 0.3 Create the GitHub repository
1. Go to **https://github.com/new**.
2. **Repository name**: `resume-analyser` (or anything you like).
3. Leave it **Public** (or Private — both work).
4. **Do NOT** tick "Add a README", ".gitignore", or "license" (you already have files).
5. Click the green **Create repository** button.

### 0.4 Connect and push
GitHub now shows a page with commands. Use the **"…or push an existing
repository"** block. It looks like this (use *your* URL):

```powershell
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/resume-analyser.git
git push -u origin main
```

- When it asks you to log in, a browser window opens → click **Authorize**.
- Refresh your GitHub repo page; you should now see the `backend/` and
  `frontend/` folders.

> ✅ Check: your repo should contain `backend/`, `frontend/`, `README.md`, and
> `DEPLOYMENT.md`, but **no** `.env` files and **no** `.venv/` folder.

---

## Part 1 — Collect your keys (Supabase + Groq)

You'll paste these into the hosting dashboards later. Open a notepad and copy
each one as you go.

### 1.1 Supabase keys
1. Go to **https://supabase.com/dashboard** and open your project
   (`svqosfqqqggiuuytrajm`).
2. Left sidebar → **Settings** (gear icon) → **API**.
3. Copy and save:
   - **Project URL** → e.g. `https://svqosfqqqggiuuytrajm.supabase.co`
   - **`service_role` key** (under *Project API keys*) → the long `eyJ…` token.
     ⚠️ This is a **secret** — only used on the backend, never in the frontend.
   - **`anon` / `public` key** → the public key used by the frontend.

> Your database is already created and seeded (tables + the `match_jd_chunks`
> function + 12 JD chunks), so there's nothing to run again. You only need the
> keys above.

### 1.2 Groq API key
1. Go to **https://console.groq.com** and sign in.
2. Left sidebar → **API Keys** → **Create API Key**.
3. Give it a name (e.g. `resume-analyser`) → **Submit** → copy the key
   (starts with `gsk_…`). You can't see it again later, so save it now.

---

## Part 2 — Deploy the backend to Hugging Face Spaces

### 2.1 Create a Hugging Face account
1. Go to **https://huggingface.co/join** and sign up (free). Verify your email.

### 2.2 Create a Space
1. Top-right → click your **avatar** → **New Space**
   (or go to **https://huggingface.co/new-space**).
2. Fill in:
   - **Owner**: your username.
   - **Space name**: `resume-analyser-api`.
   - **License**: `mit` (or leave default).
   - **Select the Space SDK**: click **Docker** → then choose the **Blank** template.
   - **Space hardware**: **CPU basic · 2 vCPU · 16 GB · FREE** (the default).
   - **Visibility**: **Public** (free).
3. Click **Create Space**.

You now have an empty Space. Note its git address (shown on the page):
`https://huggingface.co/spaces/YOUR-USERNAME/resume-analyser-api`

### 2.3 Create a write token (so you can push code)
1. Go to **https://huggingface.co/settings/tokens**.
2. Click **New token** (or **Create new token**).
3. **Name**: `deploy`. **Type / Role**: **Write**.
4. Click **Create token** → **copy** it (starts with `hf_…`) and save it.

### 2.4 Push the backend into the Space

You'll copy the contents of your `backend/` folder into the Space's git repo.
Run these in your terminal, one block at a time. Replace `YOUR-USERNAME`.

**Step A — clone the (empty) Space next to your project:**
```powershell
cd "c:\Users\v-kusneha\OneDrive - Microsoft\Desktop"
git clone https://huggingface.co/spaces/YOUR-USERNAME/resume-analyser-api hf-space
```
- If it asks to log in: **username** = your HF username, **password** = the
  `hf_…` **write token** from step 2.3 (not your account password).

**Step B — copy your backend files into the clone** (this safely skips
`.venv`, caches, and secrets):
```powershell
robocopy ".\resume-analyser\backend" ".\hf-space" /E /XD .venv __pycache__ ".\resume-analyser\backend\ml\artifacts" /XF .env
```
> `robocopy` prints a summary and exits with a code of 1 (that means "files
> copied" — it's success, not an error).

**Step C — commit and push to the Space:**
```powershell
cd ".\hf-space"
git add .
git commit -m "Deploy FastAPI backend"
git push
```
- Same login as before if prompted: HF username + `hf_…` write token.

As soon as you push, Hugging Face starts **building the Docker image**.

### 2.5 Add your secrets to the Space
The backend needs its keys. **Do this while it builds.**
1. Open your Space page → click the **Settings** tab (top of the Space).
2. Scroll to **Variables and secrets** → click **New secret** for each of these:

   | Name | Value |
   |------|-------|
   | `SUPABASE_URL` | your Supabase Project URL |
   | `SUPABASE_KEY` | your Supabase **service_role** key (`eyJ…`) |
   | `GROQ_API_KEY` | your Groq key (`gsk_…`) |
   | `FRONTEND_ORIGINS` | `http://localhost:5173` (you'll add the Vercel URL later) |

3. After adding secrets, click **Restart this Space** (Settings → **Factory
   rebuild** or the **Restart** button) so they take effect.

### 2.6 Watch the build and get your backend URL
1. Click the **Logs** tab (or **App** → **Logs**). First build takes several
   minutes (it installs PyTorch, spaCy, downloads the embedding model).
2. When it says the app is running (uvicorn on port 7860), click the **App** tab.
3. **Get the direct API URL:** click the **⋮** menu (top-right of the Space) →
   **Embed this Space** → copy the **Direct URL**. It looks like:
   `https://YOUR-USERNAME-resume-analyser-api.hf.space`
4. **Test it:** open `https://YOUR-USERNAME-resume-analyser-api.hf.space/health`
   in a browser. You should see `{"status":"ok"}`.
   Also try `…/docs` to see the interactive API.

> 📌 Save this backend URL — the frontend needs it next.

---

## Part 3 — Deploy the frontend to Vercel

### 3.1 Create a Vercel account
1. Go to **https://vercel.com/signup**.
2. Click **Continue with GitHub** → **Authorize Vercel**. (Logging in with
   GitHub makes importing your repo one click.)

### 3.2 Import your repository
1. Vercel dashboard → **Add New…** → **Project**.
2. Find `resume-analyser` in the list → click **Import**.
   - If you don't see it, click **Adjust GitHub App Permissions** and grant
     Vercel access to the repo, then come back.

### 3.3 Configure the project (important!)
On the **Configure Project** screen:
1. **Root Directory** → click **Edit** → select the **`frontend`** folder →
   **Continue**. *(This is the most important step — the app lives in `frontend/`.)*
2. **Framework Preset** should auto-detect **Vite**. Leave Build Command
   (`npm run build`) and Output Directory (`dist`) as-is.
3. Expand **Environment Variables** and add these three (Name → Value):

   | Name | Value |
   |------|-------|
   | `VITE_API_URL` | your HF backend URL, e.g. `https://YOUR-USERNAME-resume-analyser-api.hf.space` (no trailing slash) |
   | `VITE_SUPABASE_URL` | your Supabase Project URL |
   | `VITE_SUPABASE_ANON_KEY` | your Supabase **anon / public** key |

4. Click **Deploy**. Wait ~1–2 minutes for the build.

### 3.4 Get your live site
1. When it finishes you'll see **Congratulations** and a preview.
2. Click **Continue to Dashboard** → your site URL is shown, e.g.
   `https://resume-analyser-xxxx.vercel.app`. Click **Visit** to open it.

---

## Part 4 — Wire the two together

The backend already accepts any `*.vercel.app` address (built into its CORS
rules), so it works immediately. To also list your exact URL explicitly:

1. Back on the **Hugging Face Space → Settings → Variables and secrets**.
2. Edit the `FRONTEND_ORIGINS` secret to:
   `http://localhost:5173,https://resume-analyser-xxxx.vercel.app`
   (use your real Vercel URL).
3. **Restart the Space**.

---

## Part 5 — Test the whole thing end to end

1. Open your Vercel URL.
2. Upload a resume (you can use `sample_resume.docx` from this project).
   - The very first request may take ~30–60 s if the Space was asleep — that's
     the backend waking up. It's fast after that.
3. Enter a target role → **Analyze gaps** → you should see the fit score gauge,
   matched skills, and missing skills.
4. Start the mock interview → answer a question → you should get STAR scoring.

If all of that works — **you're deployed.** 🎉

---

## Troubleshooting

**Frontend loads but says "Could not reach the backend"**
- The backend Space may be asleep. Open your `…hf.space/health` URL once to wake
  it, then retry.
- Check `VITE_API_URL` in Vercel (Settings → Environment Variables) has the exact
  HF URL with **no trailing slash**. If you change it, click **Deployments → ⋮ →
  Redeploy** (Vite bakes env vars in at build time).

**Browser console shows a CORS error**
- Make sure you're visiting the `*.vercel.app` URL (allowed automatically). For a
  custom domain, add it to the `FRONTEND_ORIGINS` secret on the Space and restart.

**Backend build fails on Hugging Face**
- Open the **Logs** tab and read the last error. Most common: a typo in
  `requirements.txt` or a network hiccup — click **Factory rebuild** to retry.

**Analyze/interview returns a 500 error**
- Usually a wrong/missing secret. Re-check `SUPABASE_URL`, `SUPABASE_KEY`
  (must be the **service_role** key), and `GROQ_API_KEY` on the Space, then
  **Restart**.

**Everything is slow on the first click after a while**
- Free Hugging Face CPU Spaces **pause after ~48 h of no traffic** and cold-start
  on the next visit (~30–60 s). This is normal for the free tier; subsequent
  requests are fast.

---

## Updating your app later

- **Frontend change:** `git push` to GitHub → Vercel auto-redeploys.
- **Backend change:** copy the changed files into the `hf-space` folder again
  (repeat Part 2.4 Steps B–C) → `git push` → the Space rebuilds automatically.

---

## Cost summary

Everything above stays on **free tiers**: Hugging Face Spaces (free CPU),
Vercel (Hobby), Supabase (Free), Groq (free quota), GitHub (free). No credit
card is required for any of them.
