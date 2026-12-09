# Dokumentasi Pengembangan FreshCheck AI (v2.0)

Dokumen ini merangkum hasil pengembangan sistem **FreshCheck AI** beserta dokumentasi teknis rumus Rule-Based Analysis untuk keperluan demonstrasi dan pemeliharaan sistem.

---

## 1. Ringkasan Fitur Baru

1. **Device Health Monitoring** (`GET /api/device/status`):
   - Memantau status koneksi ESP32 secara dinamis berdasarkan timestamp terakhir (`ONLINE` <= 6 detik, `RECONNECTING` 6–10 detik, `OFFLINE` > 10 detik — dapat dikonfigurasi via env var).
   - Membedakan perangkat offline dengan sensor error (`CONNECTED`, `ERROR`, `NO DATA`, `UNVERIFIED`) untuk `DHT22` dan `DS18B20`.
   - Menampilkan waktu data terakhir diterima (`last_seen`), interval pengiriman aktual vs target, jumlah paket valid/error, dan informasi perangkat.
   - Tidak mengarang informasi Wi-Fi RSSI karena firmware belum mengirimkan nilai RSSI.

2. **Advanced Monitoring Analytics** (`GET /api/analytics?range=1h|6h|24h|7d`):
   - Filter rentang waktu aktual: `1 Jam`, `6 Jam`, `24 Jam`, `7 Hari`.
   - 4 grafik historis responsif (Suhu Udara, Kelembapan, Suhu Permukaan Buah, Skor Kondisi) dengan agregasi/downsampling otomatis ketika jumlah titik melebihi batas (`max_points=120`) sambil menjaga status terburuk per bucket.
   - 9 statistik aktual dari `sensor_logs` (rata-rata, min, maks suhu udara & kelembapan, rata-rata skor, serta jumlah kejadian `WASPADA` dan `TIDAK SEGAR`).

3. **Fruit Profile Management** (`GET/POST/PUT/DELETE /api/fruits`, `POST /api/fruits/{id}/activate`):
   - Penyimpanan profil buah di database SQLite (`fruit_profiles`) dengan dukungan tambah, lihat detail, edit, aktifkan, dan hapus (minimal tersisa 1 profil).
   - Parameter profil aktif digunakan secara konsisten oleh backend analyzer, smart alerts, dashboard, dan sinkronisasi ESP32 (`/api/device/config`).
   - Dilengkapi keterangan bahwa parameter default merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan.

4. **Smart Alert History** (`GET /api/alerts`, `PATCH /api/alerts/{id}/read`, `PATCH /api/alerts/read-all`, `DELETE /api/alerts`):
   - Mendukung 9 jenis peringatan (`TEMPERATURE_TOO_HIGH`, `TEMPERATURE_TOO_LOW`, `HUMIDITY_TOO_HIGH`, `HUMIDITY_TOO_LOW`, `TEMPERATURE_ANOMALY`, `DEVICE_OFFLINE`, `SENSOR_NO_DATA`, `STATUS_WASPADA`, `STATUS_TIDAK_SEGAR`) dengan prioritas `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`.
   - Menggunakan mekanisme **event transition & deduplication** (`dedup_key` + status `ACTIVE`/`RESOLVED`) sehingga kondisi yang berulang tidak membuat duplikat setiap 2 detik.
   - Hanya dipicu oleh jalur data **LIVE** (data simulasi tidak pernah memicu alert).

5. **Freshness Report** (`GET /api/reports/summary`, `GET /api/reports/export?format=csv|pdf`):
   - Menyusun ringkasan periode (`1h`, `6h`, `24h`, `7d`, atau rentang tanggal kustom), identitas profil buah, statistik aktual, grafik perubahan kondisi, riwayat transisi status, ringkasan peringatan, indikator kelengkapan data, dan kesimpulan faktual.
   - Mendukung preview di web serta unduhan **CSV** (UTF-8 BOM) dan **PDF** (`fpdf2`).
   - Mencantumkan disclaimer eksplisit bahwa hasil analisis adalah estimasi berbasis parameter lingkungan, bukan sertifikasi keamanan pangan atau deteksi pembusukan biologis.

6. **Pemisahan Ketat LIVE MODE vs SIMULATION MODE**:
   - **LIVE MODE** membaca dan menulis ke `sensor_logs` dan memperbarui `device_status` serta `alerts`.
   - **SIMULATION MODE** (`POST /api/simulate`) menyimpan data ke tabel terpisah `simulation_logs`, menampilkan badge `SIMULATION MODE` + tombol **Kembali ke LIVE MODE**, dan tidak memengaruhi Device Health, Alerts, Analytics, maupun Laporan.

---

## 2. Dokumentasi Rumus Rule-Based Analysis (Untuk Demo Dosen)

Implementasi berada pada `backend/analyzer.py::compute_profile_score` dan disinkronkan ke `esp32/FreshCheck_AI.ino::hitungSkorKesegaran`.

### A. Parameter Profil Aktif
Setiap profil buah memiliki parameter:
- `suhu_min`, `suhu_max`: rentang suhu penyimpanan ideal aplikasi (°C).
- `suhu_maks_aman`: ambang batas atas suhu aman sebelum penalti panas diberlakukan (°C).
- `rh_min`, `rh_max`: rentang kelembapan relatif ideal (%).
- `selisih_toleransi`: ambang selisih suhu permukaan buah terhadap suhu udara (`ΔT = suhu_buah - suhu_udara`, °C).
- `chilling_min` (opsional): ambang batas suhu terlalu dingin (*chilling injury*, misal `12.0 °C` untuk pisang).

### B. Rumus Skor (Skala Terkunci 0–100)
Skor dimulai dari **100.0**, lalu dikurangi total penalti:

$$\text{Skor} = \text{clamp}\Big(\text{round}\big(100 - (P_{\text{udara}} + P_{\text{buah}} + P_{\text{RH}} + P_{\Delta T})\big),\ 0,\ 100\Big)$$

Dengan komponen penalti:

| Komponen | Kondisi Pemicu | Rumus Penalti | Alasan Teknis |
| :--- | :--- | :--- | :--- |
| $P_{\text{udara}}$ | `suhu_udara > suhu_maks_aman` | `(suhu_udara - suhu_maks_aman) * 4.0` | Lingkungan ruang penyimpanan terlalu panas mempercepat respirasi. |
| $P_{\text{udara}}$ | `suhu_udara < suhu_min` | `(suhu_min - suhu_udara) * (3.0 jika < chilling_min else 2.0)` | Suhu ruang terlalu dingin berisiko merusak jaringan buah sensitif dingin. |
| $P_{\text{buah}}$ | `suhu_buah > suhu_maks_aman` | `(suhu_buah - suhu_maks_aman) * 6.0` | Suhu permukaan buah langsung (DS18B20) diberi bobot lebih tinggi daripada suhu udara. |
| $P_{\text{buah}}$ | `suhu_buah < suhu_min` | `(suhu_min - suhu_buah) * (4.0 jika < chilling_min else 2.5)` | Pendinginan berlebih pada permukaan buah mempercepat *chilling injury*. |
| $P_{\text{RH}}$ | `kelembapan > rh_max` | `(kelembapan - rh_max) * 2.0` | Kelembapan berlebih meningkatkan risiko kondensasi pada permukaan buah. |
| $P_{\text{RH}}$ | `kelembapan < rh_min` | `(rh_min - kelembapan) * 1.0` | Udara terlalu kering mempercepat penguapan air kulit buah. |
| $P_{\Delta T}$ | `ΔT = suhu_buah - suhu_udara > selisih_toleransi` | `(ΔT - selisih_toleransi) * 8.0` | Peningkatan suhu buah relatif terhadap udara menjadi indikator anomali termal lokal yang perlu diperiksa secara fisik. |

### C. Klasifikasi Status & Contoh Perhitungan
- **SEGAR**: `Skor >= 75`
- **WASPADA**: `45 <= Skor <= 74`
- **TIDAK SEGAR**: `Skor < 45`

**Contoh Kasus (Profil `Buah Umum`: `suhu_min=10`, `suhu_maks_aman=28`, `rh_min=40`, `rh_max=75`, `selisih_toleransi=1.5`):**
- Input sensor: `suhu_udara = 30.0 °C`, `suhu_buah = 32.0 °C`, `kelembapan = 80.0%` (`ΔT = +2.0 °C`).
- $P_{\text{udara}} = (30.0 - 28.0) \times 4.0 = 8.0$
- $P_{\text{buah}} = (32.0 - 28.0) \times 6.0 = 24.0$
- $P_{\text{RH}} = (80.0 - 75.0) \times 2.0 = 10.0$
- $P_{\Delta T} = (2.0 - 1.5) \times 8.0 = 4.0$
- $\text{Skor} = 100 - (8 + 24 + 10 + 4) = 54 \rightarrow$ Status **WASPADA**.

---

## 3. Daftar File yang Dibuat dan Diubah

| Status | Path File | Keterangan |
| :--- | :--- | :--- |
| Baru | `backend/config.py` | Konfigurasi timeout, device default, CORS, dan path DB berbasis env var. |
| Baru | `backend/alerts_engine.py` | Logika deduplikasi & transisi event untuk 9 jenis Smart Alert. |
| Baru | `backend/reports.py` | Agregasi analitik, downsampling, ringkasan laporan, export CSV & PDF (`fpdf2`). |
| Diubah | `backend/database.py` | Migrasi aman SQLite, tabel `simulation_logs`, `fruit_profiles`, `alerts`, `device_status`, dan fungsi CRUD terparameter. |
| Diubah | `backend/analyzer.py` | Rule-based scoring berbasis profil DB, `score_breakdown`, kalimat objektif & disclaimer. |
| Diubah | `backend/main.py` | Endpoint baru (Device Health, Config Sync, Analytics, Fruits CRUD, Alerts, Reports), pemisahan LIVE/SIMULATION, perbaikan CORS. |
| Diubah | `frontend/index.html` | Navigasi 5 tab, panel Device Health, banner Simulation Mode, modal konfirmasi/form/detail. |
| Diubah | `frontend/app.js` | Orkestrator routing tab, sinkronisasi mode LIVE vs SIMULATION, polling 2 detik. |
| Baru | `frontend/js/api.js` | Wrapper `fetch` dan klien seluruh endpoint REST API. |
| Baru | `frontend/js/ui.js` | Toast, modal konfirmasi aksesibel, helper format waktu & badge, sanitasi HTML. |
| Baru | `frontend/js/dashboard.js` | Render status utama, skor breakdown, Device Health, grafik real-time, tabel riwayat. |
| Baru | `frontend/js/analytics.js` | Filter rentang waktu, 9 statistik, dan 4 grafik historis Chart.js. |
| Baru | `frontend/js/profiles.js` | Manajemen CRUD & aktivasi profil buah. |
| Baru | `frontend/js/alerts.js` | Filter, badge unread, modal detail, dan kontrol status baca/hapus peringatan. |
| Baru | `frontend/js/reports.js` | Filter periode laporan, preview grafik & tabel transisi, tautan export CSV/PDF. |
| Diubah | `esp32/FreshCheck_AI.ino` | Sinkronisasi parameter profil aktif via `/api/device/config` & pelaporan diagnostik sensor error. |
| Diubah | `requirements.txt` | Penambahan dependensi `fpdf2>=2.8.0`. |
| Baru | `tests/test_freshcheck_api.py` | Suite pengujian otomatis kategori A–G menggunakan `pytest` dan DB sementara terisolasi. |
| Baru | `DOCS_PENGEMBANGAN.md` | Dokumentasi teknis pengembangan & rumus analisis. |
| Diubah | `README.md` | Pembaruan struktur folder, daftar fitur, dan tabel endpoint API. |

---

## 4. Daftar Lengkap REST API Endpoint

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/` | Halaman dashboard web FreshCheck AI |
| `POST` | `/api/sensor` | Menerima data sensor atau diagnostik sensor error dari ESP32 |
| `GET` | `/api/device/status` | Status kesehatan ESP32, status sensor, dan statistik transmisi |
| `GET` | `/api/device/config` | Parameter profil buah aktif untuk sinkronisasi firmware ESP32 |
| `GET` | `/api/latest?fruit=&mode=live\|simulation` | Pembacaan terbaru + analisis + Device Health |
| `GET` | `/api/history?limit=30&mode=live\|simulation` | Riwayat pembacaan terbaru (LIVE atau SIMULATION terpisah) |
| `GET` | `/api/export?mode=live\|simulation` | Unduh riwayat pembacaan dalam format CSV |
| `POST` | `/api/simulate` | Membuat 1 data simulasi pada `simulation_logs` |
| `DELETE` | `/api/history?mode=live\|simulation` | Menghapus riwayat sesuai mode |
| `GET` | `/api/analytics?range=1h\|6h\|24h\|7d` | Data grafik historis & statistik aktual dari `sensor_logs` |
| `GET` | `/api/fruits` | Daftar seluruh profil buah & profil aktif |
| `GET` | `/api/fruits/{fruit_id}` | Detail profil buah |
| `POST` | `/api/fruits` | Tambah profil buah baru |
| `PUT` | `/api/fruits/{fruit_id}` | Edit profil buah |
| `POST` / `PATCH` | `/api/fruits/{fruit_id}/activate` | Aktifkan profil buah |
| `DELETE` | `/api/fruits/{fruit_id}` | Hapus profil buah |
| `GET` | `/api/alerts` | Daftar peringatan dengan filter jenis, prioritas, status, tanggal, dan status baca |
| `GET` | `/api/alerts/{alert_id}` | Detail satu peringatan |
| `PATCH` | `/api/alerts/{alert_id}/read` | Tandai satu peringatan sudah dibaca |
| `PATCH` | `/api/alerts/read-all` | Tandai semua peringatan sudah dibaca |
| `DELETE` | `/api/alerts` | Hapus seluruh riwayat peringatan |
| `GET` | `/api/reports/summary` | Ringkasan laporan monitoring aktual |
| `GET` | `/api/reports/export?format=csv\|pdf` | Ekspor laporan dalam format CSV atau PDF |

---

## 5. Skema Database & Migrasi Aman

`backend/database.py::init_db()` menjalankan migrasi idempoten (`CREATE TABLE IF NOT EXISTS` dan `ALTER TABLE ... ADD COLUMN` setelah mengecek `PRAGMA table_info`) sehingga data pada database versi sebelumnya tetap utuh:

1. `sensor_logs`: data sensor LIVE nyata (ditambah kolom `fruit_id`, `device_id`, `raw_esp32_skor`, `raw_esp32_status`).
2. `simulation_logs`: penyimpanan terpisah untuk data simulasi.
3. `fruit_profiles`: penyimpanan profil buah (`id` sebagai PK, batas suhu/RH/ΔT, rekomendasi, flag `is_default` & `is_active`).
4. `alerts`: riwayat peringatan dengan `dedup_key`, `status` (`ACTIVE`/`RESOLVED`), `priority`, `is_read`, `created_at`, `resolved_at`.
5. `device_status`: status konektivitas, kesehatan `dht22_status` & `ds18b20_status`, `last_seen`, `measured_interval_sec`, `packets_received`, `packets_error`.

---

## 6. Perubahan Firmware ESP32 (`esp32/FreshCheck_AI.ino`)

1. **Sinkronisasi Profil Aktif**: ESP32 memanggil `GET /api/device/config` saat boot dan setiap 30 detik (serta membaca `active_profile` dari respons `POST /api/sensor`) tanpa menambah library eksternal baru, sehingga perhitungan skor di ESP32 selalu konsisten dengan profil buah aktif di website. Jika server/Wi-Fi tidak tersedia, firmware tetap menggunakan profil bawaan `umum`.
2. **Diagnostik Sensor Terpisah dari Offline**: Ketika `DHT22` atau `DS18B20` gagal terbaca, ESP32 tidak lagi diam (`return` tanpa kirim), melainkan mengirim paket diagnostik ke `/api/sensor` (`dht22_ok` / `ds18b20_ok`) agar backend tetap mencatat ESP32 `ONLINE` sambil menandai sensor terkait `ERROR` dan memicu alert `SENSOR_NO_DATA`.
3. **Kompatibilitas Mundur**: Backend tetap menerima payload 5-field dari firmware versi lama.

---

## 7. Cara Menjalankan & Menguji

### Menjalankan Server
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Buka `http://localhost:8000` di browser.

### Menjalankan Pengujian Otomatis
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Hasil Pengujian yang Telah Dijalankan
- `.\.venv\Scripts\python.exe -m pytest -v`: **7 passed, 0 failed** (mencakup uji Device Health, Analytics 1h/6h/24h/7d & downsampling, Fruit Profiles CRUD & konsistensi skor, Smart Alerts deduplikasi & resolusi, Freshness Report preview + CSV + PDF, isolasi Simulation vs Live, serta regresi endpoint & migrasi database legacy 10 kolom).
- Verifikasi migrasi DB workspace (`database.init_db()`) & seluruh aset frontend (`/`, `/static/app.js`, `/static/js/*.js`): seluruhnya mengembalikan HTTP `200`.
- Validasi sintaks JavaScript via `node --check` pada seluruh file JS di `frontend/`: lulus tanpa error (`JS_SYNTAX_OK`).

---

## 8. Keterbatasan yang Masih Tersisa

1. **Belum Ada Sistem Autentikasi Multi-User**: Akses dashboard dan endpoint API (termasuk `DELETE`) masih bersifat terbuka untuk jaringan lokal demi kemudahan demo.
2. **Belum Ada Pembacaan RSSI Wi-Fi & Pengukuran Gas**: Firmware belum mengirimkan kekuatan sinyal Wi-Fi (`WiFi.RSSI()`), dan sensor saat ini hanya mengukur suhu udara, kelembapan, serta suhu permukaan buah (tidak mengukur kadar gas etilen atau aktivitas mikroba).
3. **Pengujian Hardware Fisik**: Pengujian pada tahap ini dilakukan via `pytest` (`TestClient` HTTP) terhadap backend/database/PDF/CSV serta pengecekan statis JS; pengunggahan dan uji langsung ke board fisik ESP32 DevKit V1 dilakukan terpisah melalui Arduino IDE sesuai konfigurasi Wi-Fi & IPv4 laptop pengguna.
