# ☁️ CampusCloud Pro

A full-stack cloud platform that provisions **Static Sites**, **App Services**, **Postgres Databases**, and **Blob Storage** on top of [Coolify](https://coolify.io). Built for simplicity — one Google sign-in, one flat project tier, resources that just work.

> Built per the v2 implementation guide (`docs/`). See `docs/1_requirements.md` for the full spec.

---

## ✨ Features

| Resource | How it's provisioned |
|---|---|
| **Static Site** | Deploy from a **git repo** (Coolify builds it) **or** upload a **zip** (backend extracts securely, builds a `nginx` image, pushes to private registry, deploys). |
| **App Service** | Deploy from a **Docker image** (you provide the image, Coolify runs it). |
| **Postgres DB** | Coolify-managed Postgres with **public exposure** — you get a `host:port` connection string. Credentials shown **once** at creation. |
| **Blob Storage** | MinIO S3-compatible service via Coolify's services API. |

- 🔐 **Google OAuth** — single sign-in, session stored in an httpOnly cookie (nothing sensitive in the browser).
- 🗂️ **Projects** — group resources; one flat user tier (no teams/roles).
- 🔄 **Status poller** — backend worker syncs resource state from Coolify every 5s.
- 📜 **Deployments** — per-resource deployment history.
- 🛡️ **Secure zip handling** — zip-slip + zip-bomb guards, static Dockerfile (never `RUN`s user content).

---

## 🏗️ Architecture

```
┌────────────┐     ┌──────────────────┐     ┌──────────────────────┐
│  Frontend  │────▶│   FastAPI backend │────▶│   Coolify API (VM)    │
│  Vite+React│ HTTP│  SQLAlchemy async │ HTTP│  Laravel/Sanctum      │
│  Tailwind  │     │  docker-py        │     │  Provisions resources │
└────────────┘     └────────┬─────────┘     └──────────────────────┘
                            │
                   ┌────────┴─────────┐
                   │  Platform DB     │   ← backend's own metadata
                   │  (Postgres 5433) │     (NOT user resources)
                   └──────────────────┘
```

- **Backend**: FastAPI · SQLAlchemy 2.0 async · asyncpg · Alembic · httpx · docker-py · google-auth · python-jose
- **Frontend**: Vite · React 18 · TypeScript · Tailwind · @tanstack/react-query · @react-oauth/google · react-router-dom
- **Infra**: Coolify 4.x on Azure VM · private Docker registry (`registry:2`)

---

## 📁 Project Structure

```
Simpli-Cloud/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routes (auth, projects, 4 resource types, deployments)
│   │   ├── builder/        # image_builder.py (zip→nginx image), zip_ingest.py (secure extract)
│   │   ├── coolify/        # client.py (httpx wrapper), helpers.py, storage.py
│   │   ├── core/           # config, security (JWT), deps
│   │   ├── models/         # SQLAlchemy models
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── workers/        # status_poller.py
│   │   └── main.py
│   ├── alembic/            # DB migrations
│   ├── tests/              # zip security tests (8/8 pass)
│   ├── scripts/            # smoke_test_coolify.py (integration test)
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── components/     # UI primitives
│   │   ├── hooks/          # useAuth, useProjects, useResources (react-query)
│   │   ├── lib/            # api.ts (typed API client)
│   │   ├── pages/          # Login, Dashboard, Project, NewResource, ResourceDetail
│   │   └── App.tsx
│   └── package.json
└── docs/                   # 14 design docs (requirements → devops)
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- A running **Coolify** instance with API enabled
- A **Postgres** DB for the platform metadata
- A **private Docker registry** (for zip-upload static sites)
- A **Google OAuth Client ID** (see below)

### 1. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Configure environment
cp .env.example .env
# Edit .env — fill in COOLIFY_*, REGISTRY_*, GOOGLE_CLIENT_ID, JWT_SECRET, DATABASE_URL

# Run DB migrations
alembic upgrade head

# Start the API (status poller starts automatically)
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Health check: `curl http://localhost:8000/health` → `{"ok":true}`

#### Key env vars (see `.env.example` for all)

| Var | Purpose |
|---|---|
| `DATABASE_URL` | Platform metadata DB (asyncpg). **Not** user Postgres resources. |
| `COOLIFY_BASE_URL` | Your Coolify instance URL. |
| `COOLIFY_API_TOKEN` | API token from Coolify (enable API in instance settings). |
| `COOLIFY_SERVER_UUID` | Target server UUID from Coolify. |
| `ROOT_DOMAIN` | Wildcard domain for generated subdomains (e.g. `cloud.itsyahya.me`). |
| `REGISTRY_HOST` / `REGISTRY_USER` / `REGISTRY_PASSWORD` | Private Docker registry creds for zip-upload images. |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID (see below). |
| `JWT_SECRET` | Secret for signing session JWTs — **change this**. |
| `CORS_ORIGINS` | JSON array of allowed frontend origins, e.g. `["http://localhost:5173"]`. |
| `DOCKER_HOST` | Leave empty for local socket, or `ssh://user@host` for remote Docker. |

### 2. Frontend

```bash
cd frontend
npm install

# Configure environment
cp .env.example .env
# Edit .env — set VITE_GOOGLE_CLIENT_ID (must match backend's GOOGLE_CLIENT_ID)

# Start dev server
npm run dev
```

Open `http://localhost:5173` → redirects to `/login`.

#### Frontend env vars

| Var | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend URL. Empty = same origin (use `http://localhost:8000` for local dev). |
| `VITE_GOOGLE_CLIENT_ID` | Google OAuth client ID (same as backend). |

### 3. Production build

```bash
cd frontend && npm run build   # outputs to frontend/dist/
```

---

## 🔑 Google OAuth Setup

The backend and frontend both need a Google OAuth Client ID. Since this was built autonomously, you'll need to create one:

1. Go to the [Google Cloud Console](https://console.cloud.google.com/apis/credentials).
2. Create or select a project.
3. **APIs & Services → Credentials → Create Credentials → OAuth client ID**.
4. Application type: **Web application**.
5. Add **Authorized JavaScript origins**:
   - `http://localhost:5173` (frontend dev)
   - Your production frontend URL
6. Add **Authorized redirect URIs** (if using redirect flow — the current frontend uses the popup/credential flow, so this is optional but good to have).
7. Copy the **Client ID** (looks like `xxxxx.apps.googleusercontent.com`).
8. Set it in **both** places:
   - `backend/.env` → `GOOGLE_CLIENT_ID=xxxxx.apps.googleusercontent.com`
   - `frontend/.env` → `VITE_GOOGLE_CLIENT_ID=xxxxx.apps.googleusercontent.com`
9. Restart both servers.

> The backend verifies the Google ID token on `/auth/login`, issues a session JWT, and sets it as an httpOnly cookie. No passwords, no local user management.

---

## 🧪 Testing

### Zip security tests
```bash
cd backend && pytest tests/ -v
```
8 tests covering zip-slip prevention, zip-bomb detection, entry limits, and safe extraction.

### Coolify integration smoke test
```bash
cd backend && python scripts/smoke_test_coolify.py
```
Creates + deletes an app service (nginx), a Postgres DB, and a MinIO storage instance against the live Coolify instance. **Requires** a working Coolify + registry.

---

## 🔧 Coolify Setup Notes

This platform was built against Coolify 4.1.2. Key setup steps that were required:

1. **Enable the API** — Coolify disables the API by default. In the Coolify DB:
   ```sql
   UPDATE instance_settings SET is_api_enabled = true;
   ```
2. **Create an API token** — via the UI (Profile → API Tokens) or programmatically. The token must be scoped to a team.
3. **Note your server UUID** — found in the Coolify UI under Servers.
4. **Configure a wildcard domain** — Coolify needs a wildcard domain to auto-generate subdomains (e.g. `cloud.itsyahya.me` → `*.cloud.itsyahya.me`).
5. **Provision a private registry** — a `registry:2` container with htpasswd auth. Log the backend's Docker daemon into it.

---

## 📚 Documentation

The `docs/` folder contains the full design documentation:

| Doc | Topic |
|---|---|
| `1_requirements.md` | Functional + non-functional requirements |
| `2_agile.md` | Sprint plan, user stories |
| `3_ux_design.md` | UX flows, wireframes |
| `4_db_design.md` | Platform DB schema |
| `5_api_design.md` | REST API contract |
| `6_backend_arch.md` | Backend architecture |
| `7_frontend_arch.md` | Frontend architecture |
| `8_backend_implementation.md` | Backend implementation guide |
| `9_frontend_implementation.md` | Frontend implementation guide |
| `10_ui_design.md` | UI component design |
| `11_testing.md` | Test strategy |
| `12_devops.md` | DevOps / deployment |
| `13_docs.md` | Documentation plan |
| `14_prompts.md` | AI prompts used |

---

## 📝 License

See [LICENSE](LICENSE).
