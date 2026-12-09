"""Suite pengujian otomatis menyeluruh (Kategori A-G) untuk FreshCheck AI."""

from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
import sys

from fastapi.testclient import TestClient
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend import config, database  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Membuat TestClient dengan database SQLite terisolasi per pengujian."""
    db_file = tmp_path / "test_freshcheck.db"
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(database, "DB_PATH", db_file)
    database.init_db()
    with TestClient(app) as tc:
        yield tc


# ====================================================================
# A. DEVICE HEALTH TESTS
# ====================================================================

def test_device_health_online_reconnecting_offline_and_sensor_error(client):
    # Awalnya sebelum paket masuk -> OFFLINE & NO DATA
    r0 = client.get("/api/device/status")
    assert r0.status_code == 200
    d0 = r0.json()
    assert d0["connection_status"] == "OFFLINE"
    assert d0["dht22_status"] == "NO DATA"
    assert d0["ds18b20_status"] == "NO DATA"

    # Kirim data valid -> ONLINE & CONNECTED
    r1 = client.post(
        "/api/sensor",
        json={
            "device_id": "esp32-freshcheck-01",
            "firmware_version": "2.0.0",
            "suhu_udara": 22.0,
            "kelembapan": 60.0,
            "suhu_buah": 22.4,
            "dht22_ok": True,
            "ds18b20_ok": True,
        },
    )
    assert r1.status_code == 201
    d1 = client.get("/api/device/status").json()
    assert d1["connection_status"] == "ONLINE"
    assert d1["dht22_status"] == "CONNECTED"
    assert d1["ds18b20_status"] == "CONNECTED"
    assert d1["packets_received"] == 1
    assert d1["firmware_version"] == "2.0.0"

    # Kirim diagnostik sensor error -> ESP32 tetap ONLINE, sensor ERROR, sensor_logs tidak bertambah
    r_err = client.post(
        "/api/sensor",
        json={
            "device_id": "esp32-freshcheck-01",
            "dht22_ok": False,
            "ds18b20_ok": True,
            "suhu_buah": 22.4,
            "sensor_error": "DHT22 gagal membaca (Pin D4).",
        },
    )
    assert r_err.status_code == 200
    body_err = r_err.json()
    assert body_err["sensor_valid"] is False
    assert body_err["device_health"]["connection_status"] == "ONLINE"
    assert body_err["device_health"]["dht22_status"] == "ERROR"
    assert body_err["device_health"]["packets_error"] == 1
    assert len(database.get_all_logs()) == 1

    # Nilai di luar batas fisik ditolak Pydantic (422)
    r_bad = client.post(
        "/api/sensor",
        json={"suhu_udara": 150.0, "kelembapan": 50.0, "suhu_buah": 25.0},
    )
    assert r_bad.status_code == 422

    # Simulasi waktu last_seen mundur 8 detik -> RECONNECTING
    ts_8s = (datetime.now() - timedelta(seconds=8)).isoformat(timespec="seconds")
    with database.db_session() as conn:
        conn.execute(
            "UPDATE device_status SET last_seen = ? WHERE device_id = ?",
            (ts_8s, "esp32-freshcheck-01"),
        )
    d_rec = client.get("/api/device/status").json()
    assert d_rec["connection_status"] == "RECONNECTING"

    # Simulasi waktu last_seen mundur 15 detik -> OFFLINE & memicu alert DEVICE_OFFLINE
    ts_15s = (datetime.now() - timedelta(seconds=15)).isoformat(timespec="seconds")
    with database.db_session() as conn:
        conn.execute(
            "UPDATE device_status SET last_seen = ? WHERE device_id = ?",
            (ts_15s, "esp32-freshcheck-01"),
        )
    d_off = client.get("/api/device/status").json()
    assert d_off["connection_status"] == "OFFLINE"
    alerts = client.get("/api/alerts?alert_type=DEVICE_OFFLINE").json()["data"]
    assert len(alerts) == 1
    assert alerts[0]["status"] == "ACTIVE"


# ====================================================================
# B. ANALYTICS TESTS
# ====================================================================

def test_analytics_time_ranges_stats_empty_and_downsampling(client):
    # Empty state
    empty = client.get("/api/analytics?range=24h").json()
    assert empty["has_data"] is False
    assert empty["total_records"] == 0
    assert empty["stats"]["avg_temp"] is None

    # Masukkan 4 data dengan timestamp berbeda (20m lalu, 3h lalu, 12h lalu, 3d lalu)
    now = datetime.now()
    samples = [
        (now - timedelta(minutes=20), 20.0, 60.0, 20.5, 100, "SEGAR"),
        (now - timedelta(hours=3), 30.0, 80.0, 31.0, 58, "WASPADA"),
        (now - timedelta(hours=12), 34.0, 90.0, 37.5, 10, "TIDAK SEGAR"),
        (now - timedelta(days=3), 24.0, 65.0, 24.2, 95, "SEGAR"),
    ]
    for dt, u, rh, b, sk, st in samples:
        database.insert_sensor_log(
            {
                "timestamp": dt.isoformat(timespec="seconds"),
                "suhu_udara": u,
                "kelembapan": rh,
                "suhu_buah": b,
                "selisih_suhu": round(b - u, 2),
                "skor": sk,
                "status": st,
                "estimasi_simpan": "-",
                "rekomendasi": "-",
            }
        )

    a1h = client.get("/api/analytics?range=1h").json()
    assert a1h["total_records"] == 1
    assert a1h["stats"]["avg_temp"] == 20.0

    a6h = client.get("/api/analytics?range=6h").json()
    assert a6h["total_records"] == 2
    assert a6h["stats"]["count_waspada"] == 1

    a24h = client.get("/api/analytics?range=24h").json()
    assert a24h["total_records"] == 3
    assert a24h["stats"]["count_tidak_segar"] == 1
    assert a24h["stats"]["max_temp"] == 34.0
    assert a24h["stats"]["min_temp"] == 20.0

    a7d = client.get("/api/analytics?range=7d").json()
    assert a7d["total_records"] == 4

    # Uji downsampling ketika titik data > max_points
    for i in range(150):
        database.insert_sensor_log(
            {
                "timestamp": (now - timedelta(minutes=10) + timedelta(seconds=i * 2)).isoformat(timespec="seconds"),
                "suhu_udara": 24.0,
                "kelembapan": 60.0,
                "suhu_buah": 24.3,
                "selisih_suhu": 0.3,
                "skor": 95,
                "status": "SEGAR",
                "estimasi_simpan": "-",
                "rekomendasi": "-",
            }
        )
    ds = client.get("/api/analytics?range=1h&max_points=50").json()
    assert ds["total_records"] == 151
    assert ds["is_downsampled"] is True
    assert ds["sampled_records"] == 50


# ====================================================================
# C. FRUIT PROFILE MANAGEMENT TESTS
# ====================================================================

def test_fruit_profile_crud_validation_and_score_consistency(client):
    res = client.get("/api/fruits").json()
    assert res["active_fruit_id"] == "umum"
    assert len(res["fruits"]) == 4

    # Validasi suhu_min >= suhu_max ditolak
    bad = client.post(
        "/api/fruits",
        json={
            "nama": "Anggur",
            "kategori": "Beri",
            "suhu_min": 15.0,
            "suhu_max": 10.0,
            "suhu_maks_aman": 20.0,
            "rh_min": 60.0,
            "rh_max": 80.0,
            "deskripsi": "Profil uji invalid",
            "rekomendasi_simpan": "Simpan dingin",
        },
    )
    assert bad.status_code == 422

    # Tambah profil baru
    created = client.post(
        "/api/fruits",
        json={
            "id": "mangga_uji",
            "nama": "Mangga Harum Manis",
            "kategori": "Buah Tropis",
            "suhu_min": 10.0,
            "suhu_max": 15.0,
            "suhu_maks_aman": 20.0,
            "rh_min": 70.0,
            "rh_max": 85.0,
            "selisih_toleransi": 1.2,
            "deskripsi": "Profil uji mangga untuk verifikasi CRUD.",
            "rekomendasi_simpan": "Simpan sejuk 10-15 C.",
        },
    )
    assert created.status_code == 201
    assert created.json()["fruit"]["id"] == "mangga_uji"

    # Edit profil
    updated = client.put(
        "/api/fruits/mangga_uji",
        json={
            "nama": "Mangga Gedong",
            "kategori": "Buah Tropis",
            "suhu_min": 10.0,
            "suhu_max": 14.0,
            "suhu_maks_aman": 18.0,
            "rh_min": 70.0,
            "rh_max": 85.0,
            "selisih_toleransi": 1.2,
            "deskripsi": "Profil uji mangga diperbarui.",
            "rekomendasi_simpan": "Simpan sejuk 10-14 C.",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["fruit"]["nama"] == "Mangga Gedong"

    # Aktifkan mangga_uji -> skor untuk suhu 24 C harus turun karena maks_aman mangga_uji = 18 C
    act = client.post("/api/fruits/mangga_uji/activate")
    assert act.status_code == 200
    assert act.json()["active_fruit_id"] == "mangga_uji"

    sensor_res = client.post(
        "/api/sensor",
        json={"suhu_udara": 24.0, "kelembapan": 75.0, "suhu_buah": 24.5},
    ).json()
    assert sensor_res["data"]["fruit_id"] == "mangga_uji"
    # Penalti udara (24-18)*4=24, buah (24.5-18)*6=39 -> total penalti 63 -> skor 37 (TIDAK SEGAR)
    assert sensor_res["data"]["skor"] == 37
    assert sensor_res["data"]["status"] == "TIDAK SEGAR"

    # Hapus profil kustom -> profil aktif kembali ke default ('umum')
    deleted = client.delete("/api/fruits/mangga_uji")
    assert deleted.status_code == 200
    assert deleted.json()["active_fruit_id"] == "umum"

    # Tidak boleh menghapus hingga 0 profil
    for fid in ["pisang", "apel", "stroberi"]:
        assert client.delete(f"/api/fruits/{fid}").status_code == 200
    last_del = client.delete("/api/fruits/umum")
    assert last_del.status_code == 400


# ====================================================================
# D. SMART ALERTS TESTS (TRANSITION & DEDUPLICATION)
# ====================================================================

def test_smart_alerts_deduplication_resolution_and_actions(client):
    # 1. Kirim kondisi WASPADA berulang 4 kali -> alert tidak terduplikasi
    for _ in range(4):
        client.post(
            "/api/sensor",
            json={"suhu_udara": 30.0, "kelembapan": 80.0, "suhu_buah": 31.2},
        )
    waspada_alerts = client.get("/api/alerts?alert_type=STATUS_WASPADA").json()["data"]
    assert len(waspada_alerts) == 1
    assert waspada_alerts[0]["status"] == "ACTIVE"

    # 2. Kirim kondisi TIDAK SEGAR -> alert CRITICAL tercipta, STATUS_WASPADA ter-resolve
    client.post(
        "/api/sensor",
        json={"suhu_udara": 33.0, "kelembapan": 90.0, "suhu_buah": 36.0},
    )
    crit_alerts = client.get("/api/alerts?priority=CRITICAL").json()["data"]
    assert len(crit_alerts) >= 1
    waspada_after = client.get("/api/alerts?alert_type=STATUS_WASPADA").json()["data"]
    assert waspada_after[0]["status"] == "RESOLVED"

    # 3. Kembali SEGAR -> seluruh alert kondisi selesai (RESOLVED)
    client.post(
        "/api/sensor",
        json={"suhu_udara": 22.0, "kelembapan": 60.0, "suhu_buah": 22.2},
    )
    active_now = client.get("/api/alerts?status=ACTIVE").json()["data"]
    assert len(active_now) == 0

    # 4. Masuk WASPADA lagi setelah sembuh -> membuat kejadian alert baru (total 2)
    client.post(
        "/api/sensor",
        json={"suhu_udara": 30.0, "kelembapan": 80.0, "suhu_buah": 31.2},
    )
    waspada_final = client.get("/api/alerts?alert_type=STATUS_WASPADA").json()["data"]
    assert len(waspada_final) == 2

    # 5. Tandai satu & semua dibaca
    first_id = waspada_final[0]["id"]
    assert client.patch(f"/api/alerts/{first_id}/read").status_code == 200
    assert client.patch("/api/alerts/read-all").status_code == 200
    counts = client.get("/api/alerts").json()["counts"]
    assert counts["unread"] == 0

    # 6. Clear alerts
    assert client.delete("/api/alerts").status_code == 200
    assert client.get("/api/alerts").json()["counts"]["total"] == 0


# ====================================================================
# E. REPORTS TESTS
# ====================================================================

def test_reports_summary_csv_pdf_and_empty_state(client):
    # Empty state report + PDF/CSV tetap aman
    empty_sum = client.get("/api/reports/summary?range=24h").json()
    assert empty_sum["has_data"] is False
    assert empty_sum["period"]["is_incomplete"] is True
    assert "bukan sertifikasi keamanan pangan" in empty_sum["disclaimer"]

    empty_pdf = client.get("/api/reports/export?format=pdf&range=24h")
    assert empty_pdf.status_code == 200
    assert empty_pdf.content.startswith(b"%PDF-")

    # Tambah data simulasi -> pastikan TIDAK masuk laporan!
    client.post("/api/simulate", json={"kondisi": "tidak_segar", "fruit_id": "umum"})
    still_empty = client.get("/api/reports/summary?range=24h").json()
    assert still_empty["has_data"] is False

    # Tambah data LIVE (SEGAR lalu WASPADA)
    client.post("/api/sensor", json={"suhu_udara": 21.0, "kelembapan": 60.0, "suhu_buah": 21.2})
    client.post("/api/sensor", json={"suhu_udara": 30.0, "kelembapan": 80.0, "suhu_buah": 31.2})

    rep = client.get("/api/reports/summary?range=24h").json()
    assert rep["has_data"] is True
    assert rep["statistics"]["total_records"] == 2
    assert len(rep["status_transitions"]) == 2
    assert rep["alerts_summary"]["total"] >= 1

    csv_res = client.get("/api/reports/export?format=csv&range=24h")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "FRESHCHECK AI - LAPORAN" in csv_res.text

    pdf_res = client.get("/api/reports/export?format=pdf&range=24h")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")


# ====================================================================
# F. SIMULATION VS LIVE ISOLATION TESTS
# ====================================================================

def test_simulation_does_not_pollute_live_data_or_alerts_or_device(client):
    sim = client.post("/api/simulate", json={"kondisi": "tidak_segar", "fruit_id": "umum"})
    assert sim.status_code == 201
    assert sim.json()["data"]["status"] == "TIDAK SEGAR"

    # LIVE tetap kosong, device tetap OFFLINE, alerts tetap 0
    latest_live = client.get("/api/latest?mode=live").json()
    assert latest_live["has_data"] is False
    assert latest_live["device_health"]["connection_status"] == "OFFLINE"
    assert latest_live["alert_counts"]["total"] == 0

    # Simulation mode mengembalikan data simulasi
    latest_sim = client.get("/api/latest?mode=simulation").json()
    assert latest_sim["has_data"] is True
    assert latest_sim["data"]["status"] == "TIDAK SEGAR"

    # Reset simulation hanya menghapus simulation_logs
    client.post("/api/sensor", json={"suhu_udara": 22.0, "kelembapan": 60.0, "suhu_buah": 22.1})
    del_sim = client.delete("/api/history?mode=simulation")
    assert del_sim.status_code == 200
    assert client.get("/api/latest?mode=simulation").json()["has_data"] is False
    assert client.get("/api/latest?mode=live").json()["has_data"] is True


# ====================================================================
# G. REGRESSION & SAFE LEGACY MIGRATION TESTS
# ====================================================================

def test_legacy_routes_and_safe_db_migration(tmp_path, monkeypatch):
    # Simulasikan database versi lama (hanya tabel sensor_logs 10 kolom berisi 1 baris)
    legacy_db = tmp_path / "legacy_freshcheck.db"
    conn = sqlite3.connect(legacy_db)
    conn.execute(
        """
        CREATE TABLE sensor_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            suhu_udara REAL NOT NULL,
            kelembapan REAL NOT NULL,
            suhu_buah REAL NOT NULL,
            selisih_suhu REAL NOT NULL,
            skor INTEGER NOT NULL,
            status TEXT NOT NULL,
            estimasi_simpan TEXT NOT NULL,
            rekomendasi TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        INSERT INTO sensor_logs (
            timestamp, suhu_udara, kelembapan, suhu_buah, selisih_suhu,
            skor, status, estimasi_simpan, rekomendasi
        ) VALUES ('2026-12-01T10:00:00', 24.0, 62.0, 24.5, 0.5, 100, 'SEGAR', '4 - 7 hari', 'Simpan sejuk')
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(config, "DB_PATH", legacy_db)
    monkeypatch.setattr(database, "DB_PATH", legacy_db)
    database.init_db()

    # Pastikan baris lama tetap utuh setelah migrasi
    rows = database.get_all_logs()
    assert len(rows) == 1
    assert rows[0]["suhu_udara"] == 24.0
    assert rows[0]["fruit_id"] == "umum"

    with TestClient(app) as tc:
        assert tc.get("/").status_code == 200
        assert tc.get("/static/app.js").status_code == 200
        assert tc.get("/static/js/api.js").status_code == 200
        assert tc.get("/api/device/config").status_code == 200

        # Payload legacy 5 field dari firmware lama
        legacy_post = tc.post(
            "/api/sensor",
            json={
                "suhu_udara": 25.0,
                "kelembapan": 65.0,
                "suhu_buah": 25.4,
                "skor": 100,
                "status": "SEGAR",
            },
        )
        assert legacy_post.status_code == 201
        assert tc.get("/api/history?limit=30").json()["count"] == 2
        assert tc.get("/api/export").status_code == 200
        assert tc.delete("/api/history").status_code == 200
        assert tc.get("/api/history").json()["count"] == 0


def test_sse_broadcaster_publishes_sensor_update_with_alerts(client):
    import time
    from backend.main import broadcaster

    q = broadcaster.subscribe()
    try:
        res = client.post(
            "/api/sensor",
            json={"suhu_udara": 33.0, "kelembapan": 88.0, "suhu_buah": 35.5},
        )
        assert res.status_code == 201
        assert res.json()["alerts_triggered"] >= 1

        msg = None
        for _ in range(20):
            if not q.empty():
                msg = q.get_nowait()
                break
            time.sleep(0.02)

        assert msg is not None
        assert msg["event"] == "sensor_update"
        assert msg["data"]["status"] == "TIDAK SEGAR"
        assert msg["data"]["alerts_triggered"] >= 1
        assert len(msg["data"]["new_alerts"]) >= 1
    finally:
        broadcaster.unsubscribe(q)
