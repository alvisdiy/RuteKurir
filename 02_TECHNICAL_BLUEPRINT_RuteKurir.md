# RuteKurir --- Technical Blueprint

**Versi:** 1.0\
**Tujuan:** Memberi batas teknis yang cukup untuk vibecoding tanpa
membangun arsitektur berlebihan.

## 1. Prinsip Arsitektur

Bangun **modular monolith**. Satu frontend, satu backend API, satu
database. Pisahkan kode berdasarkan domain, tetapi jangan pecah menjadi
microservices.

Prinsip: - Selesaikan alur end-to-end paling kecil terlebih dahulu. -
Provider eksternal dibungkus adapter agar bisa diganti. - Simpan data
paket terpisah dari delivery stop. - Jangan mengarang hasil geocoding
atau routing ketika provider gagal. - Jangan menambahkan abstraksi
sebelum ada kebutuhan nyata.

## 2. Stack yang Direkomendasikan

  -----------------------------------------------------------------------
  Bagian                              Teknologi
  ----------------------------------- -----------------------------------
  Frontend                            React, TypeScript, Vite

  Styling                             Tailwind CSS

  PWA                                 vite-plugin-pwa

  Client storage                      IndexedDB

  Backend                             Python FastAPI

  ORM & migration                     SQLAlchemy, Alembic

  Database                            PostgreSQL + PostGIS

  OCR                                 PaddleOCR atau provider OCR cloud

  Geocoding                           Google Geocoding API atau provider
                                      setara

  Routing matrix                      Google Routes API atau provider
                                      traffic-aware setara

  Optimizer                           Google OR-Tools

  Map UI                              Google Maps JavaScript API atau
                                      provider setara

  Local environment                   Docker Compose
  -----------------------------------------------------------------------

Catatan: pilihan provider final harus mempertimbangkan ketersediaan
Indonesia, cakupan jalan, traffic data, harga, kuota, dan ketentuan
penggunaan. Jangan menanam ketergantungan provider ke seluruh aplikasi.

## 3. Arsitektur Tingkat Tinggi

``` text
React PWA
  ├── Dashboard / Manifest / Packages
  ├── Receipt Scanner
  ├── Route Planner / Active Delivery
  └── IndexedDB (offline cache + pending updates)
             |
             v
        FastAPI Backend
  ├── Auth & User
  ├── Depot & Manifest
  ├── Package & Delivery Stop
  ├── OCR Adapter
  ├── Geocoding Adapter
  ├── Routing Matrix Adapter
  └── Route Optimization Service
             |
             v
      PostgreSQL + PostGIS
```

OCR, geocoding, dan routing merupakan modul backend, bukan microservices
terpisah.

## 4. Struktur Folder

``` text
rutekurir/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── dashboard/
│   │   │   ├── manifests/
│   │   │   ├── packages/
│   │   │   ├── scanner/
│   │   │   ├── routes/
│   │   │   └── settings/
│   │   ├── lib/
│   │   └── styles/
│   └── public/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   │   ├── ocr/
│   │   │   ├── geocoding/
│   │   │   └── routing/
│   │   └── main.py
│   ├── alembic/
│   └── tests/
├── docker-compose.yml
├── .env.example
└── README.md
```

Jangan membuat folder atau layer tambahan hanya untuk terlihat
enterprise. Struktur ini boleh disederhanakan selama proyek masih kecil.

## 5. Model Data Minimum

### users

-   id
-   email
-   password_hash
-   created_at

### depots

-   id
-   user_id
-   name
-   address
-   location (PostGIS Point)
-   created_at

### manifests

-   id
-   user_id
-   depot_id
-   manifest_date
-   status: draft / ready / active / completed
-   return_to_depot
-   created_at
-   updated_at

### packages

-   id
-   manifest_id
-   recipient_name
-   tracking_number (nullable)
-   address_text
-   normalized_address (nullable)
-   location (nullable PostGIS Point)
-   delivery_status: pending / delivered / failed
-   failure_note (nullable)
-   source: manual / bulk / csv / ocr
-   created_at
-   updated_at

### delivery_stops

-   id
-   manifest_id
-   address_key
-   address_text
-   location (PostGIS Point)
-   stop_status: pending / in_progress / completed / failed
-   created_at

### route_versions

-   id
-   manifest_id
-   version_number
-   status: current / superseded
-   departure_at
-   total_duration_seconds (nullable)
-   provider (nullable)
-   created_at

### route_stops

-   id
-   route_version_id
-   delivery_stop_id (nullable untuk depot jika diperlukan)
-   sequence_number
-   estimated_duration_seconds (nullable)
-   created_at

### ocr_jobs (opsional pada tahap awal OCR)

-   id
-   manifest_id
-   status: queued / processing / completed / failed
-   image_storage_key
-   extracted_payload (JSON)
-   error_message (nullable)
-   created_at

**Penting:** satu delivery stop dapat berisi banyak packages. Jangan
menyimpan satu baris paket sebagai satu titik kunjungan jika beberapa
paket menuju alamat yang sama.

## 6. Relasi dan Aturan Data

-   User memiliki banyak depot dan manifest.
-   Manifest memiliki banyak package dan delivery stop.
-   Delivery stop memiliki banyak package melalui relasi yang eksplisit.
    Untuk implementasi sederhana, gunakan `delivery_stop_id` nullable
    pada `packages`; pastikan stop hanya dapat dihubungkan ke paket
    dalam manifest yang sama.
-   Route version memiliki banyak route stops.
-   Route version lama dipertahankan untuk histori, bukan ditimpa tanpa
    jejak.
-   Semua query data wajib dibatasi berdasarkan `user_id`.
-   Nomor resi boleh null; jika ada, terapkan pemeriksaan duplikat
    sesuai kebutuhan bisnis.
-   Gunakan koordinat dengan urutan longitude/latitude sesuai kontrak
    provider dan tipe PostGIS.

## 7. API Minimum

  Method       Endpoint                                   Fungsi
  ------------ ------------------------------------------ ----------------------
  POST         `/api/auth/register`                       Registrasi
  POST         `/api/auth/login`                          Login
  GET/PUT      `/api/users/me`                            Profil
  GET/POST     `/api/depots`                              Daftar/buat depot
  PUT/DELETE   `/api/depots/{id}`                         Ubah/hapus depot
  GET/POST     `/api/manifests`                           Daftar/buat manifest
  GET/PUT      `/api/manifests/{id}`                      Detail/ubah manifest
  POST         `/api/manifests/{id}/packages`             Tambah paket
  POST         `/api/manifests/{id}/packages/bulk`        Tambah massal
  POST         `/api/manifests/{id}/packages/import`      Import CSV
  PUT/DELETE   `/api/packages/{id}`                       Ubah/hapus paket
  POST         `/api/manifests/{id}/ocr`                  Unggah foto resi
  GET          `/api/ocr-jobs/{id}`                       Status dan hasil OCR
  POST         `/api/manifests/{id}/validate-addresses`   Geocode alamat
  POST         `/api/manifests/{id}/optimize`             Buat versi rute
  GET          `/api/manifests/{id}/route`                Ambil rute aktif
  POST         `/api/packages/{id}/status`                Ubah status paket
  GET          `/api/manifests/{id}/summary`              Ringkasan manifest

Endpoint dapat disederhanakan saat implementasi. Jangan membangun
endpoint yang belum dipakai UI.

## 8. Logika Optimasi Rute

Alur: 1. Ambil depot dan delivery stops yang memiliki koordinat valid.
2. Pertahankan stop yang sudah selesai sebagai histori dan jangan
masukkan ulang sebagai stop pending. 3. Minta provider routing membuat
matriks durasi antar titik berdasarkan waktu keberangkatan. 4. Gunakan
durasi perjalanan sebagai biaya antar node. 5. Jalankan OR-Tools untuk
mencari urutan stop dengan total durasi rendah. 6. Simpan hasil sebagai
route version baru. 7. Kembalikan urutan, estimasi durasi, dan informasi
provider ke frontend.

Untuk MVP, gunakan satu kendaraan dan satu depot. Jika return-to-depot
aktif, tambahkan depot sebagai titik akhir.

**Jangan** gunakan Haversine atau jarak garis lurus sebagai pengganti
diam-diam untuk traffic-aware routing. Jika provider gagal, tampilkan
kegagalan dan beri pengguna opsi mencoba lagi.

Traffic-aware berarti estimasi berdasarkan data provider pada waktu
tertentu, bukan jaminan kondisi jalan aktual. Catat waktu pembuatan rute
dan provider yang digunakan.

## 9. OCR dan Geocoding

### OCR

-   Upload foto → validasi file → proses OCR → hasil terstruktur
    sementara.
-   Tampilkan field penerima, nomor resi, dan alamat untuk diperiksa.
-   Minta konfirmasi pengguna sebelum membuat package.
-   Simpan foto secara privat; hindari public bucket.

### Geocoding

-   Kirim alamat yang sudah dikoreksi.
-   Simpan alamat asli, alamat hasil normalisasi, koordinat, dan
    metadata provider seperlunya.
-   Jika hasil ambigu atau tidak ditemukan, minta koreksi pengguna.
-   Jangan otomatis memilih hasil pertama tanpa pemeriksaan yang
    memadai.

## 10. PWA dan Offline

Offline MVP: - App shell dapat dibuka. - Manifest dan paket yang pernah
dibuka dapat ditampilkan dari IndexedDB. - Perubahan status dapat masuk
antrean lokal dan disinkronkan ketika online. - Tampilkan indikator
pending sync dan konflik jika ada.

Tetap membutuhkan internet: - OCR. - Geocoding baru. - Traffic-aware
routing. - Sinkronisasi server.

Jangan menjanjikan optimasi lalu lintas offline.

## 11. Keamanan Minimum

-   Password hash dengan Argon2id atau algoritma password hashing yang
    teruji.
-   Gunakan HTTPS pada deployment.
-   Simpan secret dan API key di environment backend.
-   Terapkan authorization/ownership check pada setiap resource.
-   Batasi ukuran dan tipe file upload.
-   Jangan mencatat alamat lengkap, nomor telepon, atau isi resi ke log
    biasa.
-   Lindungi file resi dengan akses privat.
-   Terapkan backup database sebelum penggunaan nyata.

## 12. Testing Minimum

-   Unit test untuk pengelompokan paket ke stop.
-   Unit test untuk validasi perubahan status.
-   Unit test untuk pemetaan hasil optimizer ke sequence.
-   Integration test CRUD manifest dan package.
-   Test bahwa user A tidak dapat membaca data user B.
-   Test alamat gagal geocode tidak masuk optimizer.
-   Test stop completed tidak hilang ketika optimasi ulang.
-   Test antrean offline tersinkron saat koneksi pulih.

## 13. Batasan yang Harus Dijaga

-   Tidak ada microservices.
-   Tidak ada Kubernetes.
-   Tidak ada message broker pada awal proyek.
-   Tidak ada Redux/Zustand kecuali kebutuhan state benar-benar tumbuh.
-   Tidak ada event sourcing.
-   Tidak ada abstraksi generik untuk satu implementasi.
-   Tidak ada algoritma optimasi buatan sendiri sebelum baseline
    OR-Tools diuji.
-   Jangan implementasikan semua provider sekaligus; pilih satu provider
    per kebutuhan dan bungkus dengan adapter tipis.
