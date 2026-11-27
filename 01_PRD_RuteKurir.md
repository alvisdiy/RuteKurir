# RuteKurir --- Product Requirements Document (PRD)

**Versi:** 1.0\
**Tanggal:** 27 November 2026\
**Status:** Draft untuk implementasi MVP

## 1. Ringkasan Produk

RuteKurir adalah aplikasi web progresif (PWA) mobile-first untuk
membantu satu kurir mengelola paket harian dan menentukan urutan
pengantaran yang efisien. Kurir memasukkan banyak alamat melalui input
manual, paste massal, CSV, atau foto resi. Aplikasi membantu memvalidasi
alamat, mengelompokkan paket pada tujuan yang sama, menyusun rute
berdasarkan estimasi waktu perjalanan dan kondisi lalu lintas, lalu
mencatat hasil pengantaran.

Produk ini berfokus pada alur kerja satu kurir, bukan sistem dispatch
untuk perusahaan logistik besar.

## 2. Masalah yang Diselesaikan

Kurir yang menerima banyak paket harus: - Memasukkan dan memeriksa
banyak alamat secara manual. - Menentukan urutan kunjungan dengan
perkiraan sendiri. - Menghadapi alamat tidak lengkap, duplikat, atau
sulit ditemukan. - Berpindah antara daftar paket, peta, dan aplikasi
navigasi. - Mencatat paket berhasil atau gagal diantar.

RuteKurir menggabungkan pengelolaan paket, pemetaan, optimasi urutan
kunjungan, dan pencatatan status dalam satu alur.

## 3. Tujuan dan Bukan Tujuan

### Tujuan MVP

1.  Membuat manifest/pengiriman harian.
2.  Menambahkan paket melalui input manual, paste massal, dan CSV.
3.  Memindai foto resi dengan OCR dan memberi kesempatan pengguna
    mengoreksi hasilnya.
4.  Memvalidasi serta mengubah alamat menjadi koordinat.
5.  Mengelompokkan beberapa paket yang memiliki tujuan sama.
6.  Menghasilkan urutan kunjungan berdasarkan estimasi durasi perjalanan
    yang mempertimbangkan lalu lintas jika provider mendukung.
7.  Menampilkan rute dan daftar stop pada peta.
8.  Memungkinkan kurir membuka navigasi eksternal dan memperbarui status
    paket.

### Bukan Tujuan MVP

-   Multi-kurir, dispatch, atau pembagian wilayah otomatis.
-   Sistem pembayaran, marketplace, atau pelacakan pelanggan.
-   Integrasi langsung ke sistem perusahaan ekspedisi.
-   Prediksi lalu lintas buatan sendiri.
-   Optimasi multi-depot atau banyak kendaraan.
-   Menjamin waktu tiba akurat; estimasi provider dapat berubah.

## 4. Target Pengguna

**Pengguna utama:** satu kurir yang mengantarkan banyak paket dalam satu
hari.

Karakteristik: - Lebih sering memakai ponsel Android. - Membutuhkan alur
cepat dan mudah dipahami. - Dapat memasukkan alamat dari teks maupun
foto resi. - Membutuhkan daftar stop yang jelas dan mudah diperbarui
saat bekerja.

## 5. Alur Pengguna Utama

1.  Pengguna masuk ke aplikasi.
2.  Pengguna memilih atau mengatur depot/titik awal.
3.  Pengguna membuat manifest untuk tanggal pengiriman.
4.  Pengguna menambahkan paket melalui form, paste massal, CSV, atau
    foto resi.
5.  Untuk hasil OCR, pengguna memeriksa dan mengoreksi nama penerima
    serta alamat sebelum menyimpan.
6.  Sistem memvalidasi alamat dan mendapatkan koordinat.
7.  Sistem menggabungkan paket dengan lokasi tujuan yang sama menjadi
    satu delivery stop.
8.  Pengguna meminta optimasi rute.
9.  Sistem mengambil estimasi durasi antar titik dari provider routing,
    lalu menghitung urutan stop.
10. Pengguna meninjau rute, urutan stop, dan estimasi perjalanan.
11. Pengguna memulai pengantaran, membuka navigasi untuk stop
    berikutnya, dan memperbarui status.
12. Setelah selesai, pengguna melihat ringkasan manifest.

## 6. Ruang Lingkup Fitur MVP

  -----------------------------------------------------------------------
  Fitur                   Kebutuhan               Prioritas
  ----------------------- ----------------------- -----------------------
  Akun pengguna           Registrasi, login,      Must
                          logout                  

  Pengaturan depot        Simpan titik awal dan   Must
                          opsi kembali ke depot   

  Manifest harian         Buat, buka, dan tutup   Must
                          manifest                

  Input paket             Manual, paste massal,   Must
                          CSV                     

  OCR resi                Unggah foto, ekstrak    Should
                          teks, koreksi sebelum   
                          simpan                  

  Validasi alamat         Geocoding dan           Must
                          penanganan alamat       
                          ambigu                  

  Pengelompokan tujuan    Beberapa paket pada     Must
                          satu alamat menjadi     
                          satu stop               

  Optimasi rute           Urutan stop berdasarkan Must
                          estimasi durasi         
                          perjalanan              

  Peta rute               Tampilkan depot, stop,  Must
                          urutan, dan status      

  Navigasi                Buka stop di aplikasi   Must
                          peta eksternal          

  Status pengantaran      Delivered atau failed   Must
                          beserta catatan         
                          opsional                

  Riwayat                 Daftar manifest yang    Should
                          sudah selesai           

  Offline                 Buka app shell dan      Should
                          manifest tersimpan      
  -----------------------------------------------------------------------

## 7. Kebutuhan Fungsional

### FR-01 --- Akun

-   Pengguna dapat membuat akun dan login.
-   Data pengguna hanya dapat diakses oleh pemiliknya.

### FR-02 --- Depot

-   Pengguna dapat menyimpan nama dan lokasi depot.
-   Pengguna dapat menentukan apakah rute harus kembali ke depot.

### FR-03 --- Manifest

-   Pengguna dapat membuat manifest berdasarkan tanggal.
-   Manifest memiliki status draft, ready, active, atau completed.
-   Paket dan stop terhubung ke manifest yang sesuai.

### FR-04 --- Paket

-   Paket minimal menyimpan penerima, alamat, dan status.
-   Nomor resi bersifat opsional, tetapi jika tersedia harus diperiksa
    duplikatnya.
-   Pengguna dapat mengedit dan menghapus paket sebelum manifest
    selesai.

### FR-05 --- OCR

-   Pengguna dapat mengunggah foto resi.
-   Sistem menampilkan hasil ekstraksi untuk ditinjau.
-   Sistem tidak boleh menyimpan hasil OCR sebagai data final tanpa
    konfirmasi pengguna.
-   Jika OCR gagal, pengguna tetap dapat memasukkan data manual.

### FR-06 --- Geocoding

-   Alamat diubah menjadi koordinat melalui provider.
-   Sistem menampilkan hasil dan tingkat/indikasi kecocokan jika
    tersedia.
-   Alamat ambigu atau gagal harus dapat diedit manual; jangan diam-diam
    memilih lokasi yang salah.

### FR-07 --- Optimasi

-   Sistem membuat matriks durasi perjalanan antar lokasi.
-   Optimasi menggunakan estimasi durasi, bukan jarak garis lurus.
-   Waktu keberangkatan digunakan jika provider mendukung estimasi lalu
    lintas.
-   Stop yang sudah selesai tidak boleh dipindahkan ke belakang atau
    dihapus dari histori rute.
-   Pengguna dapat meminta optimasi ulang setelah perubahan bermakna.

### FR-08 --- Pengantaran

-   Pengguna dapat membuka navigasi untuk stop terpilih.
-   Pengguna dapat menandai paket delivered atau failed.
-   Status failed dapat menyimpan alasan/catatan.
-   Status tersimpan dan tercermin pada daftar serta peta.

## 8. Kebutuhan Non-Fungsional

-   Mobile-first dan nyaman digunakan pada layar ponsel.
-   Tampilan responsif untuk desktop.
-   Waktu respons UI terasa cepat; proses provider eksternal menampilkan
    loading dan error state.
-   Data antar pengguna terisolasi.
-   Foto resi dan data pribadi tidak boleh dapat diakses publik.
-   API key provider disimpan di backend, bukan di frontend.
-   Validasi file upload berdasarkan tipe dan ukuran.
-   Aplikasi tetap dapat membuka shell dan data manifest yang sudah
    tersimpan saat offline.
-   Fitur yang membutuhkan internet harus menyatakan keterbatasannya
    secara jelas.

## 9. Aturan Produk dan Edge Cases

-   Beberapa paket di alamat yang sama menjadi satu stop, tetapi tetap
    merupakan paket terpisah.
-   Alamat tanpa koordinat tidak boleh masuk ke proses optimasi.
-   Jika satu atau lebih alamat gagal divalidasi, tampilkan daftar
    masalah dan minta pengguna memperbaikinya.
-   Jika provider routing gagal atau kuota habis, tampilkan error dan
    jangan membuat rute palsu menggunakan jarak garis lurus.
-   Jika lalu lintas real-time tidak tersedia, labeli hasil sebagai
    estimasi tanpa data lalu lintas.
-   Optimasi ulang harus mempertahankan stop yang sudah selesai.
-   Koneksi internet terputus tidak boleh menghilangkan perubahan status
    lokal yang belum tersinkron.

## 10. Kriteria Penerimaan MVP

MVP dianggap layak diuji ketika: 1. Pengguna dapat membuat manifest dan
memasukkan minimal 30 paket. 2. Pengguna dapat mengoreksi hasil OCR
sebelum menyimpan. 3. Paket dengan alamat sama dapat dikelompokkan
menjadi satu stop. 4. Semua stop yang dioptimasi memiliki koordinat
valid. 5. Rute ditampilkan dengan urutan stop yang konsisten antara peta
dan daftar. 6. Pengguna dapat menandai paket delivered/failed. 7. Stop
selesai tetap tercatat ketika rute dihitung ulang. 8. Data manifest
dapat dibuka kembali setelah aplikasi ditutup. 9. Error dari OCR,
geocoding, atau routing ditampilkan secara jelas.

**Target pengukuran awal untuk diuji, bukan klaim performa:** OCR field
accuracy ≥90% pada foto resi yang terbaca; ≥95% alamat uji berhasil
divalidasi; optimasi 30 stop selesai ≤10 detik di luar waktu tunggu
provider.

## 11. Metrik Keberhasilan

-   Waktu dari input paket sampai rute siap.
-   Persentase alamat yang berhasil divalidasi.
-   Persentase hasil OCR yang perlu koreksi besar.
-   Jumlah paket yang selesai per manifest.
-   Jumlah kegagalan geocoding/routing.
-   Perbandingan estimasi total durasi rute sebelum dan sesudah
    optimasi.

Metrik harus dikumpulkan dari penggunaan nyata. Jangan mengklaim
penghematan waktu sebelum ada data lapangan.

## 12. Keputusan yang Sengaja Ditunda

-   Provider OCR final.
-   Provider peta/routing final dan batas biaya.
-   Dukungan banyak kurir.
-   Bukti foto tanda terima.
-   Notifikasi pelanggan.
-   Sinkronisasi dengan platform ekspedisi.

Keputusan tersebut tidak boleh menghambat pembangunan fondasi MVP.
