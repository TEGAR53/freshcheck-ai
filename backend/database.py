"""Lapisan database SQLite dan migrasi skema aman untuk FreshCheck AI."""

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3
from typing import Any, Iterator, Optional

from backend import config

DB_PATH: Path = config.DB_PATH

DEFAULT_FRUIT_PROFILES: list[dict[str, Any]] = [
    {
        "id": "umum",
        "nama": "Buah Umum",
        "kategori": "Umum",
        "suhu_min": 10.0,
        "suhu_max": 25.0,
        "suhu_maks_aman": 28.0,
        "rh_min": 40.0,
        "rh_max": 75.0,
        "selisih_toleransi": 1.5,
        "chilling_min": None,
        "base_hari_segar_min": 4.0,
        "base_hari_segar_max": 7.0,
        "base_hari_waspada_min": 1.0,
        "base_hari_waspada_max": 3.0,
        "deskripsi": (
            "Profil bawaan umum untuk pemantauan penyimpanan buah campuran. "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Simpan di ruang sejuk bersirkulasi baik atau chiller 10-15 °C.",
        "is_default": 1,
        "is_active": 1,
    },
    {
        "id": "pisang",
        "nama": "Pisang",
        "kategori": "Buah Tropis",
        "suhu_min": 13.0,
        "suhu_max": 20.0,
        "suhu_maks_aman": 26.0,
        "rh_min": 65.0,
        "rh_max": 85.0,
        "selisih_toleransi": 1.5,
        "chilling_min": 12.0,
        "base_hari_segar_min": 4.0,
        "base_hari_segar_max": 6.0,
        "base_hari_waspada_min": 1.0,
        "base_hari_waspada_max": 2.0,
        "deskripsi": (
            "Buah klimakterik tropis yang sensitif terhadap suhu terlalu dingin (< 12 °C). "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Simpan di suhu sejuk 13-20 °C; hindari kulkas < 12 °C agar kulit tidak menghitam.",
        "is_default": 1,
        "is_active": 0,
    },
    {
        "id": "apel",
        "nama": "Apel",
        "kategori": "Buah Sedang",
        "suhu_min": 1.0,
        "suhu_max": 10.0,
        "suhu_maks_aman": 22.0,
        "rh_min": 70.0,
        "rh_max": 90.0,
        "selisih_toleransi": 1.5,
        "chilling_min": 0.0,
        "base_hari_segar_min": 7.0,
        "base_hari_segar_max": 14.0,
        "base_hari_waspada_min": 2.0,
        "base_hari_waspada_max": 4.0,
        "deskripsi": (
            "Buah berumur simpan relatif panjang di lingkungan dingin dan lembap terkontrol. "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Simpan di lemari pendingin 1-6 °C dalam wadah terpisah dari buah penghasil etilen.",
        "is_default": 1,
        "is_active": 0,
    },
    {
        "id": "stroberi",
        "nama": "Stroberi",
        "kategori": "Buah Beri / Sensitif",
        "suhu_min": 0.0,
        "suhu_max": 6.0,
        "suhu_maks_aman": 18.0,
        "rh_min": 75.0,
        "rh_max": 85.0,
        "selisih_toleransi": 1.2,
        "chilling_min": 0.0,
        "base_hari_segar_min": 2.0,
        "base_hari_segar_max": 4.0,
        "base_hari_waspada_min": 0.5,
        "base_hari_waspada_max": 1.0,
        "deskripsi": (
            "Buah lunak dengan laju respirasi tinggi yang mudah mengalami kerusakan fisik/jamur di suhu ruang. "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Segera dinginkan pada 0-6 °C dalam wadah berpori tanpa dicuci sebelum disimpan.",
        "is_default": 1,
        "is_active": 0,
    },
]


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def get_connection() -> sqlite3.Connection:
    """Membuat koneksi SQLite baru dengan PRAGMA foreign_keys aktif dan row_factory dict-like."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db_session() -> Iterator[sqlite3.Connection]:
    """Context manager koneksi SQLite dengan commit/rollback otomatis."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(
    conn: sqlite3.Connection, table_name: str, column_name: str, column_def: str
) -> None:
    """Menambahkan kolom ke tabel yang sudah ada jika belum tersedia."""
    cols = {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    if column_name not in cols:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")


def init_db() -> None:
    """Inisialisasi dan migrasi aman seluruh tabel FreshCheck AI tanpa menghapus data lama."""
    now_iso = _now_iso()
    with db_session() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sensor_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                suhu_udara REAL NOT NULL,
                kelembapan REAL NOT NULL,
                suhu_buah REAL NOT NULL,
                selisih_suhu REAL NOT NULL,
                skor INTEGER NOT NULL,
                status TEXT NOT NULL,
                estimasi_simpan TEXT NOT NULL,
                rekomendasi TEXT NOT NULL,
                fruit_id TEXT NOT NULL DEFAULT 'umum',
                device_id TEXT NOT NULL DEFAULT 'esp32-freshcheck-01',
                raw_esp32_skor INTEGER,
                raw_esp32_status TEXT
            )
            """
        )

        # Migrasi aman untuk DB versi lama (10 kolom)
        _ensure_column(conn, "sensor_logs", "fruit_id", "TEXT NOT NULL DEFAULT 'umum'")
        _ensure_column(
            conn,
            "sensor_logs",
            "device_id",
            f"TEXT NOT NULL DEFAULT '{config.DEFAULT_DEVICE_ID}'",
        )
        _ensure_column(conn, "sensor_logs", "raw_esp32_skor", "INTEGER")
        _ensure_column(conn, "sensor_logs", "raw_esp32_status", "TEXT")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS simulation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                suhu_udara REAL NOT NULL,
                kelembapan REAL NOT NULL,
                suhu_buah REAL NOT NULL,
                selisih_suhu REAL NOT NULL,
                skor INTEGER NOT NULL,
                status TEXT NOT NULL,
                estimasi_simpan TEXT NOT NULL,
                rekomendasi TEXT NOT NULL,
                fruit_id TEXT NOT NULL DEFAULT 'umum'
            )
            """
        )
        _ensure_column(
            conn, "simulation_logs", "fruit_id", "TEXT NOT NULL DEFAULT 'umum'"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS fruit_profiles (
                id TEXT PRIMARY KEY,
                nama TEXT NOT NULL,
                kategori TEXT NOT NULL,
                suhu_min REAL NOT NULL,
                suhu_max REAL NOT NULL,
                suhu_maks_aman REAL NOT NULL,
                rh_min REAL NOT NULL,
                rh_max REAL NOT NULL,
                selisih_toleransi REAL NOT NULL DEFAULT 1.5,
                chilling_min REAL,
                base_hari_segar_min REAL NOT NULL DEFAULT 3.0,
                base_hari_segar_max REAL NOT NULL DEFAULT 6.0,
                base_hari_waspada_min REAL NOT NULL DEFAULT 1.0,
                base_hari_waspada_max REAL NOT NULL DEFAULT 2.0,
                deskripsi TEXT NOT NULL,
                rekomendasi_simpan TEXT NOT NULL,
                is_default INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_type TEXT NOT NULL,
                priority TEXT NOT NULL,
                created_at TEXT NOT NULL,
                resolved_at TEXT,
                suhu_udara REAL,
                kelembapan REAL,
                suhu_buah REAL,
                selisih_suhu REAL,
                skor INTEGER,
                fruit_id TEXT,
                device_id TEXT,
                sensor_summary TEXT NOT NULL DEFAULT '-',
                description TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                is_read INTEGER NOT NULL DEFAULT 0,
                dedup_key TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS device_status (
                device_id TEXT PRIMARY KEY,
                device_name TEXT NOT NULL,
                last_seen TEXT,
                last_valid_data_at TEXT,
                dht22_status TEXT NOT NULL DEFAULT 'NO DATA',
                ds18b20_status TEXT NOT NULL DEFAULT 'NO DATA',
                last_transmission_status TEXT NOT NULL DEFAULT 'NO DATA',
                expected_interval_sec INTEGER NOT NULL DEFAULT 2,
                measured_interval_sec REAL,
                packets_received INTEGER NOT NULL DEFAULT 0,
                packets_error INTEGER NOT NULL DEFAULT 0,
                firmware_version TEXT,
                last_error_message TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )

        # Indeks performa query historis, analitik, dan deduplikasi alert
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sensor_logs_ts ON sensor_logs(timestamp)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sensor_logs_fruit ON sensor_logs(fruit_id)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sensor_logs_status ON sensor_logs(status)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_sim_logs_ts ON simulation_logs(timestamp)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_alerts_created ON alerts(created_at)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_alerts_dedup_status ON alerts(dedup_key, status)"
        )

        # Seed profil buah default hanya jika tabel masih kosong
        profile_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM fruit_profiles"
        ).fetchone()["cnt"]
        if profile_count == 0:
            for item in DEFAULT_FRUIT_PROFILES:
                conn.execute(
                    """
                    INSERT INTO fruit_profiles (
                        id, nama, kategori, suhu_min, suhu_max, suhu_maks_aman,
                        rh_min, rh_max, selisih_toleransi, chilling_min,
                        base_hari_segar_min, base_hari_segar_max,
                        base_hari_waspada_min, base_hari_waspada_max,
                        deskripsi, rekomendasi_simpan, is_default, is_active,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["id"],
                        item["nama"],
                        item["kategori"],
                        item["suhu_min"],
                        item["suhu_max"],
                        item["suhu_maks_aman"],
                        item["rh_min"],
                        item["rh_max"],
                        item["selisih_toleransi"],
                        item["chilling_min"],
                        item["base_hari_segar_min"],
                        item["base_hari_segar_max"],
                        item["base_hari_waspada_min"],
                        item["base_hari_waspada_max"],
                        item["deskripsi"],
                        item["rekomendasi_simpan"],
                        item["is_default"],
                        item["is_active"],
                        now_iso,
                        now_iso,
                    ),
                )
        else:
            active_cnt = conn.execute(
                "SELECT COUNT(*) AS cnt FROM fruit_profiles WHERE is_active = 1"
            ).fetchone()["cnt"]
            if active_cnt == 0:
                first = conn.execute(
                    "SELECT id FROM fruit_profiles ORDER BY is_default DESC, created_at ASC LIMIT 1"
                ).fetchone()
                if first:
                    conn.execute(
                        "UPDATE fruit_profiles SET is_active = 1 WHERE id = ?",
                        (first["id"],),
                    )

        # Seed device_status default jika masih kosong
        dev_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM device_status"
        ).fetchone()["cnt"]
        if dev_count == 0:
            conn.execute(
                """
                INSERT INTO device_status (
                    device_id, device_name, last_seen, last_valid_data_at,
                    dht22_status, ds18b20_status, last_transmission_status,
                    expected_interval_sec, measured_interval_sec,
                    packets_received, packets_error, firmware_version,
                    last_error_message, updated_at
                ) VALUES (?, ?, NULL, NULL, 'NO DATA', 'NO DATA', 'NO DATA', ?, NULL, 0, 0, NULL, NULL, ?)
                """,
                (
                    config.DEFAULT_DEVICE_ID,
                    config.DEFAULT_DEVICE_NAME,
                    config.DEFAULT_EXPECTED_INTERVAL_SEC,
                    now_iso,
                ),
            )


# ====================================================================
# LIVE SENSOR LOGS (Hanya Data Sensor Nyata / ESP32)
# ====================================================================

def insert_sensor_log(record: dict[str, Any]) -> dict[str, Any]:
    """Menyimpan satu pembacaan sensor nyata ke tabel sensor_logs."""
    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sensor_logs (
                timestamp, suhu_udara, kelembapan, suhu_buah, selisih_suhu,
                skor, status, estimasi_simpan, rekomendasi,
                fruit_id, device_id, raw_esp32_skor, raw_esp32_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["timestamp"],
                record["suhu_udara"],
                record["kelembapan"],
                record["suhu_buah"],
                record["selisih_suhu"],
                record["skor"],
                record["status"],
                record["estimasi_simpan"],
                record["rekomendasi"],
                record.get("fruit_id", "umum"),
                record.get("device_id", config.DEFAULT_DEVICE_ID),
                record.get("raw_esp32_skor"),
                record.get("raw_esp32_status"),
            ),
        )
        row_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM sensor_logs WHERE id = ?",
            (row_id,),
        ).fetchone()
    return dict(row)


def get_latest_log() -> Optional[dict[str, Any]]:
    """Mengambil satu pembacaan sensor nyata terbaru."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM sensor_logs ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def get_history_logs(limit: int = 30) -> list[dict[str, Any]]:
    """Mengambil riwayat pembacaan sensor nyata terbaru (terbaru ke terlama)."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM sensor_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_logs_in_range(
    start_iso: str, end_iso: str, fruit_id: Optional[str] = None
) -> list[dict[str, Any]]:
    """Mengambil riwayat sensor nyata dalam rentang waktu [start_iso, end_iso] urut kronologis."""
    with db_session() as conn:
        if fruit_id:
            rows = conn.execute(
                """
                SELECT * FROM sensor_logs
                WHERE timestamp >= ? AND timestamp <= ? AND fruit_id = ?
                ORDER BY timestamp ASC, id ASC
                """,
                (start_iso, end_iso, fruit_id),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM sensor_logs
                WHERE timestamp >= ? AND timestamp <= ?
                ORDER BY timestamp ASC, id ASC
                """,
                (start_iso, end_iso),
            ).fetchall()
    return [dict(row) for row in rows]


def get_all_logs() -> list[dict[str, Any]]:
    """Mengambil seluruh riwayat sensor nyata urut kronologis."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM sensor_logs ORDER BY id ASC"
        ).fetchall()
    return [dict(row) for row in rows]


def clear_logs() -> int:
    """Menghapus seluruh log sensor nyata dan mereset sequence ID."""
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM sensor_logs")
        deleted = cursor.rowcount if cursor.rowcount is not None else 0
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'sensor_logs'")
    return deleted


# ====================================================================
# SIMULATION LOGS (Terpisah Sepenuhnya dari Data LIVE)
# ====================================================================

def insert_simulation_log(record: dict[str, Any]) -> dict[str, Any]:
    """Menyimpan satu pembacaan simulasi ke tabel simulation_logs."""
    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO simulation_logs (
                timestamp, suhu_udara, kelembapan, suhu_buah, selisih_suhu,
                skor, status, estimasi_simpan, rekomendasi, fruit_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["timestamp"],
                record["suhu_udara"],
                record["kelembapan"],
                record["suhu_buah"],
                record["selisih_suhu"],
                record["skor"],
                record["status"],
                record["estimasi_simpan"],
                record["rekomendasi"],
                record.get("fruit_id", "umum"),
            ),
        )
        row_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM simulation_logs WHERE id = ?",
            (row_id,),
        ).fetchone()
    return dict(row)


def get_latest_simulation_log() -> Optional[dict[str, Any]]:
    """Mengambil satu pembacaan simulasi terbaru."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM simulation_logs ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def get_simulation_history_logs(limit: int = 30) -> list[dict[str, Any]]:
    """Mengambil riwayat data simulasi terbaru (terbaru ke terlama)."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM simulation_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_all_simulation_logs() -> list[dict[str, Any]]:
    """Mengambil seluruh riwayat data simulasi urut kronologis."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM simulation_logs ORDER BY id ASC"
        ).fetchall()
    return [dict(row) for row in rows]


def clear_simulation_logs() -> int:
    """Menghapus seluruh log simulasi dan mereset sequence ID."""
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM simulation_logs")
        deleted = cursor.rowcount if cursor.rowcount is not None else 0
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'simulation_logs'")
    return deleted


# ====================================================================
# FRUIT PROFILES CRUD
# ====================================================================

def list_fruit_profiles() -> list[dict[str, Any]]:
    """Mengembalikan seluruh profil buah dari SQLite."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT * FROM fruit_profiles
            ORDER BY is_active DESC, is_default DESC, nama ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_fruit_profile(fruit_id: str) -> Optional[dict[str, Any]]:
    """Mengambil satu profil buah berdasarkan ID."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM fruit_profiles WHERE id = ?",
            (fruit_id,),
        ).fetchone()
    return dict(row) if row else None


def get_active_fruit_profile() -> dict[str, Any]:
    """Mengambil profil buah yang sedang aktif (fallback ke profil pertama jika perlu)."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM fruit_profiles WHERE is_active = 1 LIMIT 1"
        ).fetchone()
        if not row:
            row = conn.execute(
                "SELECT * FROM fruit_profiles ORDER BY is_default DESC, created_at ASC LIMIT 1"
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE fruit_profiles SET is_active = 1 WHERE id = ?",
                    (row["id"],),
                )
    if not row:
        return dict(DEFAULT_FRUIT_PROFILES[0])
    return dict(row)


def create_fruit_profile(data: dict[str, Any]) -> dict[str, Any]:
    """Menambahkan profil buah baru ke SQLite."""
    now_iso = _now_iso()
    with db_session() as conn:
        if data.get("is_active"):
            conn.execute("UPDATE fruit_profiles SET is_active = 0")
        conn.execute(
            """
            INSERT INTO fruit_profiles (
                id, nama, kategori, suhu_min, suhu_max, suhu_maks_aman,
                rh_min, rh_max, selisih_toleransi, chilling_min,
                base_hari_segar_min, base_hari_segar_max,
                base_hari_waspada_min, base_hari_waspada_max,
                deskripsi, rekomendasi_simpan, is_default, is_active,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
            """,
            (
                data["id"],
                data["nama"],
                data["kategori"],
                data["suhu_min"],
                data["suhu_max"],
                data["suhu_maks_aman"],
                data["rh_min"],
                data["rh_max"],
                data.get("selisih_toleransi", 1.5),
                data.get("chilling_min"),
                data.get("base_hari_segar_min", 3.0),
                data.get("base_hari_segar_max", 6.0),
                data.get("base_hari_waspada_min", 1.0),
                data.get("base_hari_waspada_max", 2.0),
                data["deskripsi"],
                data["rekomendasi_simpan"],
                1 if data.get("is_active") else 0,
                now_iso,
                now_iso,
            ),
        )
        row = conn.execute(
            "SELECT * FROM fruit_profiles WHERE id = ?", (data["id"],)
        ).fetchone()
    return dict(row)


def update_fruit_profile(
    fruit_id: str, data: dict[str, Any]
) -> Optional[dict[str, Any]]:
    """Memperbarui profil buah yang sudah ada."""
    now_iso = _now_iso()
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM fruit_profiles WHERE id = ?", (fruit_id,)
        ).fetchone()
        if not existing:
            return None

        conn.execute(
            """
            UPDATE fruit_profiles
            SET nama = ?,
                kategori = ?,
                suhu_min = ?,
                suhu_max = ?,
                suhu_maks_aman = ?,
                rh_min = ?,
                rh_max = ?,
                selisih_toleransi = ?,
                chilling_min = ?,
                base_hari_segar_min = ?,
                base_hari_segar_max = ?,
                base_hari_waspada_min = ?,
                base_hari_waspada_max = ?,
                deskripsi = ?,
                rekomendasi_simpan = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                data.get("nama", existing["nama"]),
                data.get("kategori", existing["kategori"]),
                data.get("suhu_min", existing["suhu_min"]),
                data.get("suhu_max", existing["suhu_max"]),
                data.get("suhu_maks_aman", existing["suhu_maks_aman"]),
                data.get("rh_min", existing["rh_min"]),
                data.get("rh_max", existing["rh_max"]),
                data.get("selisih_toleransi", existing["selisih_toleransi"]),
                data["chilling_min"] if "chilling_min" in data else existing["chilling_min"],
                data.get("base_hari_segar_min", existing["base_hari_segar_min"]),
                data.get("base_hari_segar_max", existing["base_hari_segar_max"]),
                data.get("base_hari_waspada_min", existing["base_hari_waspada_min"]),
                data.get("base_hari_waspada_max", existing["base_hari_waspada_max"]),
                data.get("deskripsi", existing["deskripsi"]),
                data.get("rekomendasi_simpan", existing["rekomendasi_simpan"]),
                now_iso,
                fruit_id,
            ),
        )
        row = conn.execute(
            "SELECT * FROM fruit_profiles WHERE id = ?", (fruit_id,)
        ).fetchone()
    return dict(row)


def set_active_fruit_profile(fruit_id: str) -> Optional[dict[str, Any]]:
    """Mengaktifkan salah satu profil buah di SQLite."""
    now_iso = _now_iso()
    with db_session() as conn:
        target = conn.execute(
            "SELECT * FROM fruit_profiles WHERE id = ?", (fruit_id,)
        ).fetchone()
        if not target:
            return None
        conn.execute("UPDATE fruit_profiles SET is_active = 0")
        conn.execute(
            "UPDATE fruit_profiles SET is_active = 1, updated_at = ? WHERE id = ?",
            (now_iso, fruit_id),
        )
        row = conn.execute(
            "SELECT * FROM fruit_profiles WHERE id = ?", (fruit_id,)
        ).fetchone()
    return dict(row)


def delete_fruit_profile(fruit_id: str) -> bool:
    """Menghapus profil buah. Menolak penghapusan jika hanya tersisa satu profil."""
    with db_session() as conn:
        total = conn.execute(
            "SELECT COUNT(*) AS cnt FROM fruit_profiles"
        ).fetchone()["cnt"]
        target = conn.execute(
            "SELECT * FROM fruit_profiles WHERE id = ?", (fruit_id,)
        ).fetchone()
        if not target:
            return False
        if total <= 1:
            raise ValueError("Minimal harus ada satu profil buah tersisa di sistem.")

        was_active = bool(target["is_active"])
        conn.execute("DELETE FROM fruit_profiles WHERE id = ?", (fruit_id,))

        if was_active:
            fallback = conn.execute(
                "SELECT id FROM fruit_profiles WHERE id = 'umum' LIMIT 1"
            ).fetchone()
            if not fallback:
                fallback = conn.execute(
                    "SELECT id FROM fruit_profiles ORDER BY is_default DESC, created_at ASC LIMIT 1"
                ).fetchone()
            if fallback:
                conn.execute(
                    "UPDATE fruit_profiles SET is_active = 1 WHERE id = ?",
                    (fallback["id"],),
                )
    return True


# ====================================================================
# DEVICE STATUS & DIAGNOSTICS
# ====================================================================

def get_device_status(device_id: Optional[str] = None) -> Optional[dict[str, Any]]:
    """Mengambil baris status perangkat dari tabel device_status."""
    with db_session() as conn:
        if device_id:
            row = conn.execute(
                "SELECT * FROM device_status WHERE device_id = ?", (device_id,)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM device_status ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
    return dict(row) if row else None


def upsert_device_status(
    device_id: str, updates: dict[str, Any]
) -> dict[str, Any]:
    """Memperbarui atau membuat catatan kesehatan perangkat IoT."""
    now_iso = _now_iso()
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM device_status WHERE device_id = ?", (device_id,)
        ).fetchone()

        measured_interval = updates.get("measured_interval_sec")
        new_last_seen = updates.get("last_seen", now_iso)
        if measured_interval is None and existing and existing["last_seen"] and new_last_seen:
            try:
                prev_dt = datetime.fromisoformat(existing["last_seen"])
                curr_dt = datetime.fromisoformat(new_last_seen)
                delta = (curr_dt - prev_dt).total_seconds()
                if 0.0 < delta <= 120.0:
                    measured_interval = round(delta, 2)
                else:
                    measured_interval = existing["measured_interval_sec"]
            except ValueError:
                measured_interval = existing["measured_interval_sec"]

        inc_received = int(updates.get("inc_received", 0))
        inc_error = int(updates.get("inc_error", 0))

        if existing:
            conn.execute(
                """
                UPDATE device_status
                SET device_name = ?,
                    last_seen = ?,
                    last_valid_data_at = ?,
                    dht22_status = ?,
                    ds18b20_status = ?,
                    last_transmission_status = ?,
                    expected_interval_sec = ?,
                    measured_interval_sec = ?,
                    packets_received = packets_received + ?,
                    packets_error = packets_error + ?,
                    firmware_version = ?,
                    last_error_message = ?,
                    updated_at = ?
                WHERE device_id = ?
                """,
                (
                    updates.get("device_name") or existing["device_name"],
                    new_last_seen,
                    updates.get("last_valid_data_at", existing["last_valid_data_at"]),
                    updates.get("dht22_status", existing["dht22_status"]),
                    updates.get("ds18b20_status", existing["ds18b20_status"]),
                    updates.get(
                        "last_transmission_status", existing["last_transmission_status"]
                    ),
                    updates.get("expected_interval_sec", existing["expected_interval_sec"]),
                    measured_interval,
                    inc_received,
                    inc_error,
                    updates.get("firmware_version") or existing["firmware_version"],
                    (
                        updates["last_error_message"]
                        if "last_error_message" in updates
                        else existing["last_error_message"]
                    ),
                    now_iso,
                    device_id,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO device_status (
                    device_id, device_name, last_seen, last_valid_data_at,
                    dht22_status, ds18b20_status, last_transmission_status,
                    expected_interval_sec, measured_interval_sec,
                    packets_received, packets_error, firmware_version,
                    last_error_message, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    device_id,
                    updates.get("device_name") or config.DEFAULT_DEVICE_NAME,
                    new_last_seen,
                    updates.get("last_valid_data_at"),
                    updates.get("dht22_status", "NO DATA"),
                    updates.get("ds18b20_status", "NO DATA"),
                    updates.get("last_transmission_status", "NO DATA"),
                    updates.get("expected_interval_sec", config.DEFAULT_EXPECTED_INTERVAL_SEC),
                    measured_interval,
                    inc_received,
                    inc_error,
                    updates.get("firmware_version"),
                    updates.get("last_error_message"),
                    now_iso,
                ),
            )

        row = conn.execute(
            "SELECT * FROM device_status WHERE device_id = ?", (device_id,)
        ).fetchone()
    return dict(row)


# ====================================================================
# SMART ALERTS CRUD
# ====================================================================

def get_active_alert_by_dedup_key(dedup_key: str) -> Optional[dict[str, Any]]:
    """Mengambil alert aktif berdasarkan dedup_key untuk mencegah duplikasi."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT * FROM alerts
            WHERE dedup_key = ? AND status = 'ACTIVE'
            ORDER BY id DESC LIMIT 1
            """,
            (dedup_key,),
        ).fetchone()
    return dict(row) if row else None


def insert_alert(record: dict[str, Any]) -> dict[str, Any]:
    """Menyimpan peringatan baru ke tabel alerts."""
    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO alerts (
                alert_type, priority, created_at, resolved_at,
                suhu_udara, kelembapan, suhu_buah, selisih_suhu, skor,
                fruit_id, device_id, sensor_summary, description,
                recommendation, status, is_read, dedup_key
            ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', 0, ?)
            """,
            (
                record["alert_type"],
                record["priority"],
                record["created_at"],
                record.get("suhu_udara"),
                record.get("kelembapan"),
                record.get("suhu_buah"),
                record.get("selisih_suhu"),
                record.get("skor"),
                record.get("fruit_id"),
                record.get("device_id"),
                record.get("sensor_summary", "-"),
                record["description"],
                record["recommendation"],
                record["dedup_key"],
            ),
        )
        row_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM alerts WHERE id = ?", (row_id,)
        ).fetchone()
    return dict(row)


def resolve_alert_by_dedup_key(dedup_key: str, resolved_at: str) -> int:
    """Menandai alert ACTIVE sebagai RESOLVED ketika kondisi kembali normal."""
    with db_session() as conn:
        cursor = conn.execute(
            """
            UPDATE alerts
            SET status = 'RESOLVED', resolved_at = ?
            WHERE dedup_key = ? AND status = 'ACTIVE'
            """,
            (resolved_at, dedup_key),
        )
        return cursor.rowcount if cursor.rowcount is not None else 0


def list_alerts(
    alert_type: Optional[str] = None,
    priority: Optional[str] = None,
    status: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    is_read: Optional[bool] = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Mengambil riwayat peringatan dengan filter terparameter."""
    clauses: list[str] = []
    params: list[Any] = []

    if alert_type:
        clauses.append("alert_type = ?")
        params.append(alert_type)
    if priority:
        clauses.append("priority = ?")
        params.append(priority.upper())
    if status:
        clauses.append("status = ?")
        params.append(status.upper())
    if date_from:
        clauses.append("created_at >= ?")
        params.append(f"{date_from}T00:00:00" if len(date_from) == 10 else date_from)
    if date_to:
        clauses.append("created_at <= ?")
        params.append(f"{date_to}T23:59:59" if len(date_to) == 10 else date_to)
    if is_read is not None:
        clauses.append("is_read = ?")
        params.append(1 if is_read else 0)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = f"SELECT * FROM alerts {where_sql} ORDER BY id DESC LIMIT ?"
    params.append(limit)

    with db_session() as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return [dict(row) for row in rows]


def get_alert_by_id(alert_id: int) -> Optional[dict[str, Any]]:
    """Mengambil detail satu peringatan berdasarkan ID."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert_id,)
        ).fetchone()
    return dict(row) if row else None


def get_alerts_in_range(start_iso: str, end_iso: str) -> list[dict[str, Any]]:
    """Mengambil peringatan dalam rentang waktu tertentu untuk laporan."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT * FROM alerts
            WHERE created_at >= ? AND created_at <= ?
            ORDER BY created_at DESC, id DESC
            """,
            (start_iso, end_iso),
        ).fetchall()
    return [dict(row) for row in rows]


def mark_alert_read(alert_id: int) -> Optional[dict[str, Any]]:
    """Menandai satu peringatan sudah dibaca."""
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert_id,)
        ).fetchone()
        if not existing:
            return None
        conn.execute("UPDATE alerts SET is_read = 1 WHERE id = ?", (alert_id,))
        row = conn.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert_id,)
        ).fetchone()
    return dict(row)


def mark_all_alerts_read() -> int:
    """Menandai seluruh peringatan sebagai sudah dibaca."""
    with db_session() as conn:
        cursor = conn.execute("UPDATE alerts SET is_read = 1 WHERE is_read = 0")
        return cursor.rowcount if cursor.rowcount is not None else 0


def get_alert_counts() -> dict[str, int]:
    """Mengembalikan ringkasan jumlah peringatan total, belum dibaca, dan aktif."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN is_read = 0 THEN 1 ELSE 0 END) AS unread,
                SUM(CASE WHEN status = 'ACTIVE' THEN 1 ELSE 0 END) AS active,
                SUM(CASE WHEN status = 'ACTIVE' AND priority = 'CRITICAL' THEN 1 ELSE 0 END) AS critical_active
            FROM alerts
            """
        ).fetchone()
    return {
        "total": int(row["total"] or 0),
        "unread": int(row["unread"] or 0),
        "active": int(row["active"] or 0),
        "critical_active": int(row["critical_active"] or 0),
    }


def clear_alerts() -> int:
    """Menghapus seluruh riwayat peringatan dan mereset sequence ID."""
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM alerts")
        deleted = cursor.rowcount if cursor.rowcount is not None else 0
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'alerts'")
    return deleted
