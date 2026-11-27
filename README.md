# RuteKurir

Mobile-first courier route and package manifest assistant (MVP).

## Architecture

- **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS + `vite-plugin-pwa` + IndexedDB offline snapshot & pending status sync queue.
- **Backend (`backend/`)**: FastAPI + SQLAlchemy + Alembic + Google OR-Tools + Argon2id/JWT auth.
- **Database**: PostgreSQL + PostGIS via Docker Compose (`docker-compose.yml`).
- **External Provider Adapters**:
  - Geocoding: Google Geocoding API (`GOOGLE_MAPS_API_KEY`)
  - Routing Matrix: Google Routes API (`GOOGLE_MAPS_API_KEY`)
  - Receipt OCR: Google Cloud Vision (`GOOGLE_CLOUD_VISION_API_KEY`)

## Prerequisites

- Node.js 20+ and npm
- Python 3.11+
- Docker and Docker Compose

## Local Setup

### 1. Environment Variables

```bash
cp .env.example .env
```

Key variables in `.env`:
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg://rutekurir:rutekurir@localhost:5432/rutekurir`)
- `JWT_SECRET_KEY`: Secret key for signing JWT bearer tokens
- `GOOGLE_MAPS_API_KEY`: Required for address geocoding and traffic-aware route matrix calculation
- `GOOGLE_CLOUD_VISION_API_KEY`: Required for receipt photo OCR extraction

### 2. Start PostgreSQL + PostGIS

```bash
docker compose up -d db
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

Install dependencies, run migrations, and start FastAPI:

```bash
pip install -r requirements.txt
alembic upgrade head
pytest -v
uvicorn app.main:app --reload --port 8000
```

### 4. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://localhost:8000`.

Production build check:

```bash
npm run build
```
