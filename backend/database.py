"""Lapisan database SQLite untuk FreshCheck AI."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "freshcheck.db"


def get_connection() -> sqlite3.Connection:
    """Membuat koneksi SQLite baru dengan row_factory dict-like."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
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


def init_db() -> None:
    """Inisialisasi tabel sensor_logs jika belum ada."""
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
                rekomendasi TEXT NOT NULL
            )
            """
        )


def insert_sensor_log(record: dict) -> dict:
    """Menyimpan satu pembacaan sensor ke tabel sensor_logs."""
    with db_session() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sensor_logs (
                timestamp,
                suhu_udara,
                kelembapan,
                suhu_buah,
                selisih_suhu,
                skor,
                status,
                estimasi_simpan,
                rekomendasi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            ),
        )
        row_id = cursor.lastrowid
        row = conn.execute(
            "SELECT * FROM sensor_logs WHERE id = ?",
            (row_id,),
        ).fetchone()
    return dict(row)


def get_latest_log() -> dict | None:
    """Mengambil satu pembacaan sensor terbaru."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM sensor_logs ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return dict(row) if row else None


def get_history_logs(limit: int = 30) -> list[dict]:
    """Mengambil riwayat pembacaan terbaru (diurutkan dari terbaru ke terlama)."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM sensor_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_all_logs() -> list[dict]:
    """Mengambil seluruh riwayat pembacaan untuk keperluan export CSV."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM sensor_logs ORDER BY id ASC"
        ).fetchall()
    return [dict(row) for row in rows]


def clear_logs() -> int:
    """Menghapus seluruh log sensor dan mereset sequence ID."""
    with db_session() as conn:
        cursor = conn.execute("DELETE FROM sensor_logs")
        deleted = cursor.rowcount if cursor.rowcount is not None else 0
        conn.execute(
            "DELETE FROM sqlite_sequence WHERE name = 'sensor_logs'"
        )
    return deleted
