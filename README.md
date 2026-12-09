# FreshCheck AI — Sistem Monitoring Kondisi Penyimpanan Buah Berbasis IoT & ESP32

**FreshCheck AI** adalah sistem monitoring kondisi penyimpanan buah real-time berbasis **IoT** yang menggabungkan perangkat keras **ESP32 DevKit V1** (sensor DHT22 & DS18B20, indikator LED 3 warna, serta buzzer pasif 4000 Hz) dengan backend **FastAPI + SQLite** dan dashboard web multi-fitur berbahasa Indonesia.

Untuk rincian teknis pengembangan v2.0, rumus *Rule-Based Analysis*, dan laporan hasil pengujian, lihat [DOCS_PENGEMBANGAN.md](DOCS_PENGEMBANGAN.md).

---

## 1. Fitur Utama

- **Real-Time Monitoring (LIVE MODE) & Simulation Mode Terpisah**: Data sensor nyata (`sensor_logs`) dipisahkan sepenuhnya dari data demo simulasi (`simulation_logs`).
- **Device Health Monitoring**: Pemantauan status koneksi ESP32 (`ONLINE`, `RECONNECTING`, `OFFLINE`), status sensor `DHT22` & `DS18B20`, timestamp penerimaan terakhir, interval transmisi, dan jumlah paket.
- **Advanced Monitoring Analytics**: Grafik historis 4 metrik (Suhu Udara, Kelembapan, Suhu Buah, Skor Kondisi) dengan filter `1 Jam`, `6 Jam`, `24 Jam`, dan `7 Hari` serta 9 statistik periode.
- **Fruit Profile Management**: Pengelolaan CRUD profil buah langsung di SQLite dengan sinkronisasi otomatis ke perhitungan skor backend dan firmware ESP32.
- **Smart Alert History**: Riwayat peringatan berbasis transisi status dan deduplikasi (tanpa duplikasi tiap 2 detik), filter multi-parameter, penanda dibaca, dan modal detail.
- **Freshness Report**: Ringkasan laporan periode aktual dengan preview grafik, tabel perubahan status, catatan kelengkapan data, disclaimer analisis lingkungan, serta ekspor **CSV** dan **PDF**.

---

## 2. Struktur Folder

```text
freshcheck-ai/
├── backend/
│   ├── __init__.py         # Inisialisasi paket backend
│   ├── config.py           # Konfigurasi timeout, device default, dan CORS
│   ├── database.py         # Migrasi aman & query SQLite (5 tabel)
│   ├── analyzer.py         # Rule-Based Analysis terintegrasi profil buah
│   ├── alerts_engine.py    # Mesin Smart Alert berbasis transisi & deduplikasi
│   ├── reports.py          # Analitik historis & generator laporan CSV/PDF
│   └── main.py             # Aplikasi FastAPI & seluruh REST API endpoint
├── frontend/
│   ├── index.html          # Halaman Dashboard Web (Tailwind CSS + Chart.js)
│   ├── styles.css          # Tema visual Light/Dark Mode & token aksesibilitas
│   ├── app.js              # Orkestrator navigasi tab, mode LIVE/SIM, & polling 2s
│   └── js/
│       ├── api.js          # Klien REST API
│       ├── ui.js           # Komponen toast, modal konfirmasi, formatter
│       ├── dashboard.js    # Tampilan monitoring utama & Device Health
│       ├── analytics.js    # Grafik historis & statistik periode
│       ├── profiles.js     # Manajemen CRUD profil buah
│       ├── alerts.js       # Halaman Smart Alert History & filter
│       └── reports.js      # Preview & ekspor Freshness Report
├── esp32/
│   └── FreshCheck_AI/
│       ├── FreshCheck_AI.ino   # Firmware ESP32 v2.1.0 (respons cepat 250 ms + sinkronisasi profil)
│       └── secrets.example.h   # Template konfigurasi Wi-Fi & IP server (salin ke secrets.h)
├── tests/
│   └── test_freshcheck_api.py # Suite pengujian otomatis pytest (A-G)
├── requirements.txt             # Dependensi Python
├── DESIGN.md                    # Panduan desain visual & kontras warna UI
├── DOCS_PENGEMBANGAN.md         # Dokumentasi teknis v2.0 & rumus Rule-Based
├── Laporan_Teknis_FreshCheck_AI.pdf # Laporan teknis & panduan presentasi
└── README.md                    # Dokumentasi proyek
```

---

## 3. Konfigurasi Pin Hardware (ESP32 DevKit V1)

| Komponen | Pin ESP32 | Fungsi |
| :--- | :--- | :--- |
| **DHT22** | `D4` (GPIO 4) | Membaca `suhu_udara` (°C) dan `kelembapan` (%) |
| **DS18B20 Waterproof** | `D18` (GPIO 18) | Membaca `suhu_buah` (°C) langsung |
| **LED Hijau** | `D25` (GPIO 25) | Menyala saat status **SEGAR** (Skor >= 75) |
| **LED Kuning** | `D26` (GPIO 26) | Menyala saat status **WASPADA** (Skor 45 – 74) |
| **LED Merah** | `D27` (GPIO 27) | Menyala saat status **TIDAK SEGAR** (Skor < 45) |
| **Buzzer Pasif** | `D33` (GPIO 33) | Bunyi lurus `4000 Hz` (`tone()`) hanya saat **TIDAK SEGAR** |

---

## 4. Instalasi & Menjalankan Server Backend (Windows)

### A. Install Dependencies Python
```powershell
python -m pip install -r requirements.txt
```

### B. Menjalankan Server
Jika memakai virtual environment `.venv` di workspace:
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```
Atau dengan Python sistem:
```powershell
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Buka dashboard di browser:
- Laptop: `http://localhost:8000`
- HP / perangkat lain di Wi-Fi sama: `http://<IP_LAPTOP>:8000`

### C. Menjalankan Pengujian Otomatis
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 5. Upload Firmware ke ESP32 (`esp32/FreshCheck_AI/FreshCheck_AI.ino`)

1. Buka `esp32/FreshCheck_AI/FreshCheck_AI.ino` di **Arduino IDE**.
2. Pastikan library terpasang: `DHT sensor library` + `Adafruit Unified Sensor`, `OneWire`, dan `DallasTemperature` (tidak memerlukan library JSON tambahan).
3. Salin file `esp32/FreshCheck_AI/secrets.example.h` menjadi `esp32/FreshCheck_AI/secrets.h` (di folder yang sama, di-ignore oleh Git), lalu isi konfigurasi jaringan Anda:
   ```cpp
   const char *WIFI_SSID = "NAMA_WIFI_ANDA";
   const char *WIFI_PASSWORD = "PASSWORD_WIFI_ANDA";
   const char *SERVER_URL = "http://<IP_LAPTOP>:8000/api/sensor";
   const char *CONFIG_URL = "http://<IP_LAPTOP>:8000/api/device/config";
   ```
4. Pilih board **DOIT ESP32 DEVKIT V1**, pilih COM Port, lalu **Upload**.

---

## 6. Ringkasan REST API

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/` | Halaman Web Dashboard FreshCheck AI |
| `POST` | `/api/sensor` | Menerima data sensor / diagnostik sensor error dari ESP32 |
| `GET` | `/api/device/status` | Status kesehatan perangkat ESP32 dan sensor |
| `GET` | `/api/device/config` | Parameter profil aktif untuk sinkronisasi firmware ESP32 |
| `GET` | `/api/latest?fruit=&mode=live\|simulation` | Data terbaru + analisis + Device Health |
| `GET` | `/api/history?limit=30&mode=live\|simulation` | Riwayat pembacaan terbaru |
| `GET` | `/api/export?mode=live\|simulation` | Unduh riwayat pembacaan dalam format CSV |
| `POST` | `/api/simulate` | Membuat 1 data simulasi pada `simulation_logs` |
| `DELETE` | `/api/history?mode=live\|simulation` | Menghapus log sesuai mode |
| `GET` | `/api/analytics?range=1h\|6h\|24h\|7d` | Data grafik & statistik historis LIVE |
| `GET` / `POST` | `/api/fruits` | Daftar & tambah profil buah SQLite |
| `PUT` / `DELETE` | `/api/fruits/{id}` | Ubah & hapus profil buah |
| `POST` | `/api/fruits/{id}/activate` | Aktifkan profil buah |
| `GET` / `DELETE` | `/api/alerts` | Daftar (dengan filter) & reset riwayat peringatan |
| `PATCH` | `/api/alerts/{id}/read` & `/api/alerts/read-all` | Tandai peringatan sudah dibaca |
| `GET` | `/api/reports/summary` | Ringkasan laporan monitoring aktual |
| `GET` | `/api/reports/export?format=csv\|pdf` | Ekspor laporan dalam format CSV atau PDF |
