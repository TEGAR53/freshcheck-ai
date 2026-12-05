# FreshCheck AI — Sistem Monitoring Kesegaran Buah Berbasis AIoT & ESP32

**FreshCheck AI** adalah sistem monitoring kesegaran buah real-time berbasis **AIoT** yang menggabungkan perangkat keras **ESP32 DevKit V1** (sensor DHT22 & DS18B20, indikator LED 3 warna, serta buzzer pasif 4000 Hz) dengan backend **FastAPI + SQLite** dan dashboard web modern berbahasa Indonesia.

---

## 1. Struktur Folder

```text
freshcheck-ai/
├── backend/
│   ├── __init__.py       # Inisialisasi paket backend
│   ├── analyzer.py       # Logika skor, profil buah, deteksi anomali fermentasi & AI
│   ├── database.py       # Koneksi & query SQLite (tabel sensor_logs)
│   └── main.py           # Aplikasi FastAPI & seluruh REST API endpoint
├── frontend/
│   ├── index.html        # Halaman Dashboard Web (Tailwind CSS + Chart.js)
│   └── app.js            # Polling real-time 2 detik, grafik, tabel, & simulasi
├── esp32/
│   └── FreshCheck_AI.ino # Firmware ESP32 untuk Arduino IDE
├── requirements.txt      # Dependensi Python
└── README.md             # Dokumentasi proyek
```

---

## 2. Konfigurasi Pin Hardware (ESP32 DevKit V1)

| Komponen | Pin ESP32 | Fungsi |
| :--- | :--- | :--- |
| **DHT22** | `D4` (GPIO 4) | Membaca `suhu_udara` (°C) dan `kelembapan` (%) |
| **DS18B20 Waterproof** | `D18` (GPIO 18) | Membaca `suhu_buah` (°C) langsung |
| **LED Hijau** | `D25` (GPIO 25) | Menyala saat status **SEGAR** (Skor &ge; 75) |
| **LED Kuning** | `D26` (GPIO 26) | Menyala saat status **WASPADA** (Skor 45 – 74) |
| **LED Merah** | `D27` (GPIO 27) | Menyala saat status **TIDAK SEGAR** (Skor &lt; 45) |
| **Buzzer Pasif** | `D33` (GPIO 33) | Bunyi lurus `4000 Hz` (`tone()`) hanya saat **TIDAK SEGAR** |

---

## 3. Instalasi & Menjalankan Server Backend (Windows)

### A. Install Dependencies Python
Buka terminal (PowerShell / Command Prompt) di folder `freshcheck-ai`, lalu jalankan:

```powershell
python -m pip install -r requirements.txt
```

> **Catatan jika memakai Laragon di Windows:** Jika perintah `python` tidak dikenali, gunakan path Python milik Laragon, misalnya:
> ```powershell
> & "D:\laragon\bin\python\python-3.10\python.exe" -m pip install -r requirements.txt
> ```

### B. Menjalankan Server agar Bisa Diakses ESP32 di Jaringan Lokal
Jalankan Uvicorn dengan `--host 0.0.0.0 --port 8000`:

```powershell
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Atau jika menggunakan Python Laragon:

```powershell
& "D:\laragon\bin\python\python-3.10\python.exe" -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Setelah berjalan, buka dashboard di browser laptop/HP pada jaringan yang sama:
- Di laptop: `http://localhost:8000`
- Di HP / perangkat lain: `http://<IP_LAPTOP>:8000`

---

## 4. Cara Cek IP Laptop di Windows (untuk Konfigurasi ESP32)

1. Tekan **Win + R**, ketik `cmd`, lalu tekan **Enter** (atau buka **PowerShell**).
2. Jalankan perintah:
   ```cmd
   ipconfig
   ```
3. Cari bagian **Wireless LAN adapter Wi-Fi** (atau Ethernet jika memakai kabel).
4. Lihat baris **IPv4 Address**, misalnya `192.168.1.10`.
5. Pastikan **Windows Defender Firewall** mengizinkan koneksi masuk pada port `8000` (atau jaringan Wi-Fi disetel ke *Private network*).

---

## 5. Upload Firmware ke ESP32 (`esp32/FreshCheck_AI.ino`)

1. Buka file `esp32/FreshCheck_AI.ino` menggunakan **Arduino IDE**.
2. Pastikan library berikut sudah terpasang melalui **Library Manager**:
   - `DHT sensor library` (by Adafruit) + `Adafruit Unified Sensor`
   - `OneWire`
   - `DallasTemperature`
   *(Library `WiFi.h` dan `HTTPClient.h` sudah bawaan board package ESP32).*
3. Ubah konfigurasi berikut di bagian atas kode:
   ```cpp
   const char* WIFI_SSID     = "NAMA_WIFI_ANDA";
   const char* WIFI_PASSWORD = "PASSWORD_WIFI_ANDA";
   const char* SERVER_URL    = "http://192.168.1.10:8000/api/sensor"; // IPv4 laptop Anda
   ```
4. Pilih board **DOIT ESP32 DEVKIT V1**, atur COM Port yang sesuai, lalu klik **Upload**.
5. Buka **Serial Monitor** di baud rate **115200** untuk memantau pembacaan sensor dan status HTTP POST.

---

## 6. Spesifikasi REST API

| Method | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/` | Halaman Web Dashboard FreshCheck AI |
| `POST` | `/api/sensor` | Menerima data JSON dari ESP32, melakukan analisis AI, dan menyimpan ke SQLite |
| `GET` | `/api/latest?fruit=umum` | Mengembalikan data terbaru + analisis AI sesuai profil buah (`umum`, `pisang`, `apel`, `stroberi`) |
| `GET` | `/api/history?limit=30` | Mengembalikan riwayat pembacaan terbaru untuk grafik & tabel |
| `GET` | `/api/export` | Mengunduh seluruh riwayat `sensor_logs` dalam format CSV |
| `POST` | `/api/simulate` | Membuat 1 data simulasi (`segar`, `waspada`, `tidak_segar`) untuk testing tanpa ESP32 |
| `DELETE` | `/api/history` | Menghapus/reset seluruh log data di SQLite untuk keperluan demo |
