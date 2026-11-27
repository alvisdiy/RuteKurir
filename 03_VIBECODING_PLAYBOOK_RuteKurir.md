# RuteKurir --- Vibecoding Playbook

Dokumen kerja untuk membangun RuteKurir dengan AI coding agent secara
bertahap. Gunakan bersama PRD dan Technical Blueprint. Tujuannya menjaga
agent tetap fokus, menghindari scope creep, dan memastikan aplikasi
benar-benar berjalan.

## 1. Aturan Kerja untuk AI Coding Agent

Salin aturan ini ke `AGENTS.md` atau instruksi proyek:

``` text
You are the senior full-stack engineer working on RuteKurir.

SOURCE OF TRUTH
- Follow 01_PRD_RuteKurir.md for product scope and acceptance criteria.
- Follow 02_TECHNICAL_BLUEPRINT_RuteKurir.md for architecture, stack, data model, and API direction.
- If a detail is not specified, choose the simplest reasonable implementation and document the decision.
- Do not invent product requirements.

ENGINEERING RULES
- Build a working MVP, not an enterprise platform.
- Use a modular monolith. Do not introduce microservices.
- Keep the selected stack: React + TypeScript + Vite + Tailwind on frontend; FastAPI + SQLAlchemy + Alembic + PostgreSQL/PostGIS on backend.
- Do not add libraries, infrastructure, abstractions, or design patterns without a concrete need.
- Do not silently replace real geocoding or traffic-aware routing with mock values, straight-line distance, or hardcoded coordinates.
- External providers must be isolated behind small service adapters.
- Keep secrets in backend environment variables. Never expose private API keys in frontend code.
- Enforce user ownership for every protected resource.
- Preserve completed delivery stops when recalculating a route.
- Keep packages separate from delivery stops because multiple packages can share one destination.
- All user-facing async operations need loading, empty, success, and error states.
- Make the UI mobile-first and usable on Android-sized screens.

VIBECODING WORKFLOW
1. Inspect the existing code before editing.
2. State the exact task and files likely to change.
3. Implement one coherent task only.
4. Run the relevant tests, type checks, and build.
5. Fix errors introduced by the change.
6. Summarize files changed, behavior added, commands run, and known limitations.
7. Do not claim a test passed unless it was actually run.
8. Do not rewrite unrelated files or change the stack without approval.

SCOPE CONTROL
- Do not add features outside the current milestone.
- If a requested feature depends on missing infrastructure, explain the dependency and implement only the safe prerequisite.
- Prefer a small complete vertical slice over many incomplete screens.
- Keep README and .env.example updated when setup or configuration changes.
```

## 2. Milestone Roadmap

  -----------------------------------------------------------------------
  Milestone               Deliverable             Definition of done
  ----------------------- ----------------------- -----------------------
  M0 --- Foundation       Repo, frontend,         Frontend and API run
                          backend, database,      locally; DB migration
                          Docker                  works

  M1 --- Manifest &       Depot, manifest, CRUD   User can create a
  Packages                package, bulk input     manifest and manage
                                                  packages

  M2 --- Stops &          Address validation and  Valid packages map to
  Geocoding               grouping                grouped delivery stops

  M3 --- Route Planner    Map, routing matrix,    Real provider duration
                          optimizer               matrix produces ordered
                                                  route

  M4 --- Active Delivery  Status updates and      User can deliver and
                          navigation handoff      update package status

  M5 --- OCR              Receipt upload,         User confirms extracted
                          extraction, review      data before saving

  M6 --- PWA polish       Offline cache, pending  Previously loaded
                          sync, history           manifest remains
                                                  accessible offline
  -----------------------------------------------------------------------

Build in this order. OCR is not the first milestone: manual entry and
route flow must work before adding image extraction.

## 3. Sprint 1 --- Fondasi yang Harus Dikerjakan Dulu

Tasks: 1. Create repository and folder structure. 2. Initialize React +
TypeScript + Vite. 3. Configure Tailwind and base responsive layout. 4.
Initialize FastAPI app with health endpoint. 5. Configure
PostgreSQL/PostGIS using Docker Compose. 6. Configure SQLAlchemy and
Alembic. 7. Create minimum models: User, Depot, Manifest, Package,
DeliveryStop. 8. Add basic CRUD endpoints for depot, manifest, and
package. 9. Connect frontend to backend. 10. Add `.env.example` and
setup instructions. 11. Run frontend build, backend tests, and database
migration.

Sprint 1 is done only when a user can create a manifest and add a
package through the UI, with data persisted in the database. A polished
static dashboard is not enough.

## 4. Recommended Build Sequence

### Step A --- Foundation

Do not ask the agent to build the entire application in one prompt.
Start with repository inspection and setup. Confirm the frontend,
backend, and database each run independently.

### Step B --- One complete package flow

Implement: create manifest → add package → edit package → delete package
→ reload page → data remains.

### Step C --- Address and stop flow

Add geocoding behind an adapter. Handle success, ambiguous result, no
result, timeout, and quota errors. Then group packages that share a
destination.

### Step D --- Real route flow

Integrate one traffic-aware routing provider. Fetch duration matrix,
optimize pending stops, store route version, and display the same order
on map and list.

### Step E --- Delivery flow

Start route, open navigation for next stop, update package status, and
preserve completed stops during recalculation.

### Step F --- OCR and offline

Add OCR only after manual package and route flows work. Then add offline
cache and sync queue.

## 5. Prompt Template untuk Setiap Task

Gunakan prompt kecil dan spesifik. Ganti bagian dalam kurung siku.

``` text
Read AGENTS.md, 01_PRD_RuteKurir.md, and 02_TECHNICAL_BLUEPRINT_RuteKurir.md first.

TASK
[Describe one specific feature or bug.]

CONTEXT
[Explain the current behavior and relevant existing files.]

REQUIREMENTS
- [Requirement 1]
- [Requirement 2]
- [Requirement 3]

CONSTRAINTS
- Follow the existing architecture and design system.
- Do not add unrelated features.
- Do not use mock data for functionality that must use a real provider.
- Handle loading, empty, success, and error states.
- Keep the implementation mobile-first.

ACCEPTANCE CRITERIA
- [Observable result 1]
- [Observable result 2]
- [Relevant test or build passes]

Before coding, inspect the current implementation and identify the files you will change.
After coding, run relevant checks and report:
1. What changed.
2. Files changed.
3. Tests/build commands and actual results.
4. Known limitations or required environment variables.
```

## 6. Prompt Awal untuk Coding Agent

``` text
We are starting RuteKurir. Do not build the full application yet.

First inspect the repository and the three project documents:
- 01_PRD_RuteKurir.md
- 02_TECHNICAL_BLUEPRINT_RuteKurir.md
- 03_VIBECODING_PLAYBOOK_RuteKurir.md

Your first task is M0 — Foundation only.

Set up:
- React + TypeScript + Vite + Tailwind frontend.
- FastAPI backend with a health endpoint.
- PostgreSQL + PostGIS through Docker Compose.
- SQLAlchemy and Alembic.
- Environment variable examples.
- Basic README setup instructions.

Do not implement OCR, geocoding, routing, optimization, authentication UI, or dashboard features yet.

The result must run locally. Verify frontend build, backend startup, database connection, and migration. If any dependency cannot be installed or verified, report it honestly and do not fake success.
```

## 7. Definition of Done untuk Setiap Fitur

Sebuah task belum selesai hanya karena tampilannya muncul. Pastikan: -
Alur utama bekerja dari UI sampai database/API. - Validasi input
tersedia. - Loading, empty, success, dan error state tersedia sesuai
kebutuhan. - Layout tetap usable di layar ponsel. - Tidak ada data dummy
yang menyamar sebagai data nyata. - Tidak ada secret di source code. -
Tes/build yang relevan benar-benar dijalankan. - README atau
`.env.example` diperbarui jika ada setup baru.

## 8. Strategi Menggunakan Desain Stitch

1.  Generate Dashboard sebagai acuan visual utama.
2.  Gunakan design system yang sama untuk halaman lain.
3.  Prioritaskan Route Planner karena peta dan urutan stop adalah inti
    produk.
4.  Buat Package Management dan Active Delivery berikutnya.
5.  Jadikan desain Stitch sebagai referensi, bukan alasan untuk
    membangun semua halaman sebelum backend siap.
6.  Implementasikan komponen yang benar-benar dipakai; jangan membuat
    design system framework yang berlebihan.

## 9. Checklist Rilis MVP

-   [ ] Pengguna dapat login dan hanya melihat datanya sendiri.
-   [ ] Depot dan manifest dapat dibuat.
-   [ ] Paket dapat ditambahkan manual, massal, dan CSV.
-   [ ] Alamat dapat divalidasi dan dikoreksi.
-   [ ] Paket dengan tujuan sama dikelompokkan menjadi satu stop.
-   [ ] Optimasi menggunakan durasi dari provider routing, bukan jarak
    garis lurus.
-   [ ] Urutan di peta sama dengan urutan di daftar.
-   [ ] Stop completed tetap tersimpan setelah optimasi ulang.
-   [ ] Status delivered/failed dapat diperbarui.
-   [ ] Error provider ditangani tanpa membuat data palsu.
-   [ ] Manifest yang pernah dibuka dapat diakses offline sesuai batasan
    PWA.
-   [ ] Environment secrets tidak masuk repository.
-   [ ] Build dan test utama lulus.

## 10. Hal yang Tidak Perlu Dibangun Sekarang

Jangan membuang waktu MVP untuk: - Microservices, Kubernetes, message
broker. - Multi-tenant enterprise roles dan permission matrix
kompleks. - AI chatbot untuk kurir. - Prediksi ETA model machine
learning. - Dashboard analytics kompleks. - Integrasi banyak
ekspedisi. - Aplikasi native Android/iOS. - Optimasi multi-kendaraan. -
Fitur pelanggan atau live tracking publik.

**Aturan utama:** jika fitur tidak membantu kurir mengubah daftar paket
menjadi rute yang bisa dijalankan dan mencatat hasil pengantaran,
kemungkinan besar fitur itu bukan prioritas MVP.
