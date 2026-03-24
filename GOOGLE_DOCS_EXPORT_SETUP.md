# Google Docs resume export — setup & how it works

ResumeForge can create a **Google Doc** on your Drive from the current application version (summary, tailored bullets, skills). The backend uses the **Google Docs API** and **Google Drive API** with **OAuth 2.0**. Everything else stays local.

---

## Step-by-step: one-time Google Cloud setup

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a project (or pick an existing one).

2. Enable **Google Docs API**: APIs & Services → Library → search “Google Docs API” → Enable.

3. Enable **Google Drive API** the same way.

4. Go to **APIs & Services → OAuth consent screen**. Choose **External** (or Internal if on Workspace), fill app name, support email, and developer contact. Add scopes if prompted; the app will request Docs + Drive file access.

5. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**.

6. Choose application type **Web application** (not Desktop). This allows the backend callback URL below.

7. Under **Authorized redirect URIs**, click **+ ADD URI** and paste the **exact** URL shown in the app: **Settings → Integrations** (yellow “Fix redirect_uri_mismatch” box) → **Copy**. It must match **character-for-character** (including `http` vs `https`, `localhost` vs `127.0.0.1`, and port).  
   If your API runs on another host/port, set `GOOGLE_OAUTH_REDIRECT_URI` in `.env` to that same URL, restart the backend, then copy the new value from Integrations into Google Cloud again.

8. Create the client and **download JSON**. Rename or save it as `credentials.json`.

9. Place the file at **`backend/data/credentials.json`** (or set `GOOGLE_CREDENTIALS_PATH` in `.env` to an absolute path).

10. Restart the ResumeForge backend (e.g. `./run-dev.sh` or your Docker/backend process).

11. In the app, open **Settings → Integrations** and click **Connect Google account**. Complete Google sign-in in the new tab. You should be redirected back to Settings with a success message.

12. Open an application that already has a generated version with bullets. On **Resume Analysis**, click **Write resume to Google Docs**. When it finishes, a new tab opens with your Doc; **Open last export** appears for that version.

---

## Optional environment variables

| Variable | Purpose |
|----------|---------|
| `GOOGLE_CREDENTIALS_PATH` | Path to OAuth client JSON (default: `backend/data/credentials.json`). |
| `GOOGLE_OAUTH_REDIRECT_URI` | Must match the redirect URI in Google Cloud (default: `http://localhost:8000/api/auth/google/callback`). |
| `GOOGLE_OAUTH_SUCCESS_REDIRECT` | Where Google sends the browser after success (default: `http://localhost:5173/settings?google_auth=success`). Change if Vite uses another port. |

Token storage: after login, refresh token is saved as **`data/google_token.json`** at the repo root (do not commit it).

---

## How the flow works (technical)

1. **Integrations** calls `GET /api/auth/google` which returns an `authorization_url`. Your browser opens Google’s consent screen.

2. Google redirects to **`GET /api/auth/google/callback`** with an auth `code`. The backend exchanges it for credentials and writes `google_token.json`.

3. **`POST /api/applications/{id}/versions/{versionId}/export-to-docs`**:
   - Loads profile, application, and version (selected bullets, summary, competencies).
   - **Document title** on Drive defaults to `Resume — {company} — {role}`. In **Settings → Integrations**, you can set **Document title template** with placeholders such as `<FirstName_LastName>`, `<JobRole>`, and `<Company>` (see the Integrations UI).
   - Builds structured resume data **from the saved version only** (no LLM).
   - If a `.docx` template exists under `data/templates/`, fills it and uploads to Drive (Google converts it to a Google Doc). Otherwise builds plain text in a fixed section order and inserts it with the Docs API.
   - Sets **anyone with the link can view** and stores the Doc URL on `export_doc_url` for that version.

---

## Testing

- **Unit / API tests (isolated DB):** from `backend/` run:
  ```bash
  python -m pytest tests/ -v
  ```
- **E2E API suite:** from `backend/` run:
  ```bash
  python -m pytest ../scripts/e2e_test.py -v
  ```

---

## Troubleshooting

- **`(insecure_transport) OAuth 2 MUST utilize https`** — Normal for **local** `http://localhost` redirects. The backend sets `OAUTHLIB_INSECURE_TRANSPORT=1` automatically when `GOOGLE_OAUTH_REDIRECT_URI` uses `http://localhost` or `http://127.0.0.1`. **Restart the backend** after updating. If you use another http host, set in `.env`: `OAUTHLIB_INSECURE_TRANSPORT=1`. For a public server, use **HTTPS** and do not set this.
- **`exchange_failed` … `(invalid_grant) Bad Request`** — Usually one of these:
  1. **Redirect URI mismatch** — After Google sends you back, look at the browser address bar. The part **before** `?code=` must be **identical** (scheme + host + port + path) to:
     - `GOOGLE_OAUTH_REDIRECT_URI` in `.env`, and  
     - one row under **Authorized redirect URIs** for your Web OAuth client.  
     **`http://localhost:8000/...` and `http://127.0.0.1:8000/...` are different** — add **both** in Google Cloud if you’re unsure, and set `.env` to the one your browser actually uses.
  2. **Code already used or expired** — Click **Connect Google account** again; complete sign-in within a few minutes; do **not** refresh or bookmark the callback URL.
  3. **Wrong `credentials.json`** — Must be the JSON for the **same** Web client that lists that redirect URI. If you recreated the client, re-download JSON and replace `backend/data/credentials.json`.
  4. **Stale consent** — In [Google Account → Third-party access](https://myaccount.google.com/permissions), remove access for this app, then try **Connect** again.
  5. **`(invalid_grant) Missing code verifier`** — The OAuth library sends PKCE (`code_challenge`) on the authorize URL; the token step must send the same `code_verifier`. The backend stores the verifier with your `state` and passes it on callback. If you still see this on an **old** build, **restart the backend** and click **Connect Google account** again (do not reuse an old callback URL).
  The backend logs a **warning** if the callback URL and `GOOGLE_OAUTH_REDIRECT_URI` don’t match (`OAuth redirect mismatch`).
- **`exchange_failed` after signing in** — The toast should show a **second line** with Google’s error. Check backend logs for `Google OAuth token exchange failed`.
  - **`redirect_uri_mismatch`** (in the message) — Fix redirect URIs in Google Cloud and `.env` as in (1) above.
  - **Wrong client type** — Downloaded JSON must be for **Web application**, with a top-level `"web"` key. A **Desktop** / **installed** client often breaks this flow; create a new **Web** OAuth client and replace `credentials.json`.
- **`503` on Connect** — `credentials.json` missing or wrong path; check `GOOGLE_CREDENTIALS_PATH`.
- **`redirect_uri_mismatch`** — Redirect URI in Google Cloud must exactly match `GOOGLE_OAUTH_REDIRECT_URI`.
- **`400` on export — Google account not connected** — Complete Integrations flow; ensure `google_token.json` exists (default: **`data/google_token.json`** at the **repo root**, next to `resumeforge.db`).
- **Integrations shows “credentials.json missing” but the file exists** — Default client path is **`backend/data/credentials.json`**. Restart the backend after moving the file, or set `GOOGLE_CREDENTIALS_PATH` in `.env` to the full path. Older builds looked for **`data/credentials.json`** at the repo root instead.
- **`{"detail":"Not Found"}` or terminal `GET /auth/google/callback 404`** — The API lives at **`/api/auth/google/callback`**. If Google redirects to **`/auth/google/callback`** (missing `/api`), the backend now also registers that path as an alias, but `GOOGLE_OAUTH_REDIRECT_URI` and the URI in Google Cloud must be **the same string** the app sends in the OAuth request (recommended: `http://localhost:8000/api/auth/google/callback`). Fix `.env`, restart, and try Connect again.
- **Doc created but link doesn’t open** — Check you’re signed into the same Google account; verify Drive permissions in Google Cloud project.
