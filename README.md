# RuteKurir

Mobile-first courier route and package manifest assistant (MVP).

## Current Milestone: M0 — Foundation

This repository currently contains the M0 foundation:
- **Frontend:** React + TypeScript + Vite + Tailwind CSS (`frontend/`)
- **Backend:** FastAPI + SQLAlchemy + Alembic (`backend/`)
- **Database:** PostgreSQL + PostGIS via Docker Compose (`docker-compose.yml`)

## Prerequisites

- Node.js 20+ and npm
- Python 3.11+
- Docker and Docker Compose

## Local Setup

### 1. Environment Variables

Copy the example environment file at the repository root:

```bash
cp .env.example .env
```

For M2 address validation (geocoding), set `GOOGLE_MAPS_API_KEY` in `.env`. Without it, `POST /api/manifests/{id}/validate-addresses` returns `503 Service Unavailable` instead of faking coordinates.

### 2. Start PostgreSQL + PostGIS

```bash
docker compose up -d db
```

Verify the container is healthy:

```bash
docker compose ps
```

### 3. Backend Setup & Database Migration

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:
- **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
- **macOS/Linux:** `source .venv/bin/activate`

Install dependencies and run migrations:

```bash
pip install -r requirements.txt
alembic upgrade head
```

Run tests:

```bash
pytest
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload --port 8000
```

Health check:
- `GET http://localhost:8000/health` (or `GET http://localhost:8000/api/health`)

### 4. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://localhost:8000`.

To run a production build check:

```bash
npm run build
```
