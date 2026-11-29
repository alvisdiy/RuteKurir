# RuteKurir

Mobile-first courier route and package manifest assistant (MVP).

## Architecture

- **Frontend (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS + `vite-plugin-pwa` + Leaflet/OpenStreetMap map + IndexedDB offline snapshot & pending status sync queue.
- **Backend (`backend/`)**: FastAPI + SQLAlchemy + Alembic + Google OR-Tools + Argon2id/JWT auth.
- **Database**: PostgreSQL + PostGIS via Docker Compose (`docker-compose.yml`).
- **External Provider Adapters** (selectable via env, **default stack is free — no API key, no signup**):
  - Geocoding: `GEOCODING_PROVIDER=nominatim` (OpenStreetMap Nominatim, no key, 1 req/sec enforced) · `ors` (openrouteservice free key, 3,000/day) · `google` (paid)
  - Routing Matrix: `ROUTING_PROVIDER=osrm` (public OSRM demo server, no key; self-host by changing `OSRM_BASE_URL`) · `ors` (free key, 500 matrix/day) · `google` (paid, traffic-aware)
  - Receipt OCR: `OCR_PROVIDER=rapidocr` (local RapidOCR/PaddleOCR models on CPU, no key) · `google` (paid Cloud Vision)
- **Stop grouping**: packages are grouped into delivery stops by their geocoded pin, not by address text. Pins within 100 m count as one stop even when the address is spelled differently; the same address text geocoded far apart stays two stops.
- **Receipt parsing**: OCR text is parsed per section for Indonesian marketplace labels (the two-column Penerima/Pengirim layout, `Nama` / `Alamat lengkap` fields, and the connote number printed under the barcode). Only the Penerima side is used. Labels in other layouts fall back to single-line `Penerima:` / `No. Resi:` / `Alamat:` fields, and the courier confirms or corrects every extracted field before saving.

> **Free-stack limitations, stated honestly:** OSRM/ORS durations come from
> OpenStreetMap speed profiles — there is **no live traffic data**, so routes
> are labelled "Tanpa data lalu lintas". OSM address coverage in Indonesia is
> thinner than Google's; when geocoding fails or is ambiguous, the courier
> confirms a candidate or drops a manual pin on the map (Leaflet), which is
> saved through the confirm-location endpoint. The public OSRM demo server
> and Nominatim are light-use community services — self-host OSRM/Nominatim
> or switch to a free ORS key before real production use.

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
- No provider key is required with the default free stack. Optional: `ORS_API_KEY` (free openrouteservice key if `GEOCODING_PROVIDER=ors` / `ROUTING_PROVIDER=ors`), `GOOGLE_MAPS_API_KEY` / `GOOGLE_CLOUD_VISION_API_KEY` (only for the paid `google` providers)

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
