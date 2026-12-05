"""Aplikasi FastAPI utama untuk FreshCheck AI."""

from contextlib import asynccontextmanager
import csv
from datetime import datetime
import io
from pathlib import Path
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from backend.analyzer import (
    FRUIT_PROFILES,
    analyze_fruit_condition,
    compute_esp32_score,
    generate_simulation_reading,
    normalize_fruit_code,
    normalize_status,
)
from backend.database import (
    clear_logs,
    get_all_logs,
    get_history_logs,
    get_latest_log,
    init_db,
    insert_sensor_log,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


class SensorPayload(BaseModel):
    """Schema payload JSON yang dikirim oleh ESP32 atau klien API."""

    suhu_udara: float = Field(..., ge=-40.0, le=85.0)
    kelembapan: float = Field(..., ge=0.0, le=100.0)
    suhu_buah: float = Field(..., ge=-40.0, le=100.0)
    skor: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    status: Optional[str] = Field(default=None)
    jenis_buah: Optional[str] = Field(default="umum")

    @field_validator("suhu_udara", "kelembapan", "suhu_buah")
    @classmethod
    def check_finite(cls, value: float) -> float:
        if value != value:
            raise ValueError("Nilai sensor tidak valid (NaN).")
        return round(float(value), 2)


class SimulatePayload(BaseModel):
    """Schema permintaan simulasi data untuk pengujian dashboard."""

    kondisi: Literal["segar", "waspada", "tidak_segar"] = "segar"
    jenis_buah: str = "umum"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Inisialisasi tabel SQLite saat aplikasi dimulai."""
    init_db()
    yield


app = FastAPI(
    title="FreshCheck AI API",
    description="Backend AIoT Monitoring Kesegaran Buah berbasis ESP32, FastAPI, dan SQLite.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


def _build_enriched_response(row: dict, fruit: str = "umum") -> dict:
    """Menggabungkan baris SQLite dengan analisis AI dinamis sesuai jenis buah."""
    analysis = analyze_fruit_condition(
        suhu_udara=row["suhu_udara"],
        kelembapan=row["kelembapan"],
        suhu_buah=row["suhu_buah"],
        skor=row["skor"],
        status=row["status"],
        jenis_buah=fruit,
    )
    return {
        **row,
        "anomali_fermentasi": analysis["anomali_fermentasi"],
        "level_fermentasi": analysis["level_fermentasi"],
        "analisis_kondisi": analysis["analisis_kondisi"],
        "saran_tindakan": analysis["saran_tindakan"],
        "jenis_buah": analysis["jenis_buah"],
        "profil_buah": analysis["profil_buah"],
        "estimasi_simpan": analysis["estimasi_simpan"],
        "rekomendasi": analysis["rekomendasi"],
    }


def _save_and_analyze(
    suhu_udara: float,
    kelembapan: float,
    suhu_buah: float,
    skor: Optional[float] = None,
    status: Optional[str] = None,
    jenis_buah: str = "umum",
) -> dict:
    """Menghitung skor/analisis AI, menyimpan ke SQLite, dan mengembalikan respons lengkap."""
    if skor is None:
        calc_skor, calc_status = compute_esp32_score(suhu_udara, suhu_buah, kelembapan)
        final_skor = calc_skor
        final_status = normalize_status(status, calc_skor) if status else calc_status
    else:
        final_skor = max(0, min(100, int(round(skor))))
        final_status = normalize_status(status, final_skor)

    fruit_code = normalize_fruit_code(jenis_buah)
    analysis = analyze_fruit_condition(
        suhu_udara=suhu_udara,
        kelembapan=kelembapan,
        suhu_buah=suhu_buah,
        skor=final_skor,
        status=final_status,
        jenis_buah=fruit_code,
    )

    now_iso = datetime.now().isoformat(timespec="seconds")
    saved = insert_sensor_log(
        {
            "timestamp": now_iso,
            "suhu_udara": round(suhu_udara, 2),
            "kelembapan": round(kelembapan, 2),
            "suhu_buah": round(suhu_buah, 2),
            "selisih_suhu": analysis["selisih_suhu"],
            "skor": final_skor,
            "status": final_status,
            "estimasi_simpan": analysis["estimasi_simpan"],
            "rekomendasi": analysis["rekomendasi"],
        }
    )

    return {
        **saved,
        "anomali_fermentasi": analysis["anomali_fermentasi"],
        "level_fermentasi": analysis["level_fermentasi"],
        "analisis_kondisi": analysis["analisis_kondisi"],
        "saran_tindakan": analysis["saran_tindakan"],
        "jenis_buah": analysis["jenis_buah"],
        "profil_buah": analysis["profil_buah"],
    }


@app.get("/", include_in_schema=False)
def serve_dashboard():
    """Menyajikan halaman web dashboard FreshCheck AI."""
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="File frontend/index.html tidak ditemukan.")
    return FileResponse(index_file)


@app.get("/api/fruits")
def list_fruit_profiles():
    """Mengembalikan daftar profil buah yang didukung oleh FreshCheck AI."""
    return {
        "fruits": [
            {
                "kode": p["kode"],
                "nama": p["nama"],
                "suhu_ideal": f"{p['suhu_ideal_min']:.0f} – {p['suhu_ideal_max']:.0f} °C",
                "kelembapan_ideal": f"{p['rh_ideal_min']:.0f} – {p['rh_ideal_max']:.0f} %",
                "suhu_maks_aman": p["suhu_maks_aman"],
                "catatan_simpan": p["catatan_simpan"],
            }
            for p in FRUIT_PROFILES.values()
        ]
    }


@app.post("/api/sensor", status_code=201)
def receive_sensor_data(payload: SensorPayload):
    """Menerima pembacaan sensor JSON dari ESP32, melakukan analisis AI, dan menyimpan ke SQLite."""
    result = _save_and_analyze(
        suhu_udara=payload.suhu_udara,
        kelembapan=payload.kelembapan,
        suhu_buah=payload.suhu_buah,
        skor=payload.skor,
        status=payload.status,
        jenis_buah=payload.jenis_buah or "umum",
    )
    return {
        "message": "Data sensor berhasil diterima dan dianalisis.",
        "data": result,
    }


@app.get("/api/latest")
def get_latest_reading(fruit: str = Query(default="umum")):
    """Mengembalikan data sensor terbaru beserta hasil analisis FreshCheck AI."""
    latest = get_latest_log()
    server_now = datetime.now().isoformat(timespec="seconds")
    if not latest:
        fruit_code = normalize_fruit_code(fruit)
        profile = FRUIT_PROFILES[fruit_code]
        return {
            "has_data": False,
            "server_time": server_now,
            "data": None,
            "profil_buah": {
                "kode": profile["kode"],
                "nama": profile["nama"],
                "suhu_ideal": f"{profile['suhu_ideal_min']:.0f} – {profile['suhu_ideal_max']:.0f} °C",
                "kelembapan_ideal": f"{profile['rh_ideal_min']:.0f} – {profile['rh_ideal_max']:.0f} %",
                "suhu_maks_aman": profile["suhu_maks_aman"],
                "catatan_simpan": profile["catatan_simpan"],
            },
        }

    enriched = _build_enriched_response(latest, fruit=fruit)
    return {
        "has_data": True,
        "server_time": server_now,
        "data": enriched,
    }


@app.get("/api/history")
def get_sensor_history(limit: int = Query(default=30, ge=1, le=500)):
    """Mengembalikan riwayat pembacaan terbaru untuk grafik dan tabel."""
    rows = get_history_logs(limit=limit)
    return {
        "count": len(rows),
        "data": rows,
    }


@app.get("/api/export")
def export_sensor_csv():
    """Mengunduh seluruh riwayat data sensor_logs dalam format CSV."""
    rows = get_all_logs()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "timestamp",
            "suhu_udara",
            "kelembapan",
            "suhu_buah",
            "selisih_suhu",
            "skor",
            "status",
            "estimasi_simpan",
            "rekomendasi",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row["id"],
                row["timestamp"],
                row["suhu_udara"],
                row["kelembapan"],
                row["suhu_buah"],
                row["selisih_suhu"],
                row["skor"],
                row["status"],
                row["estimasi_simpan"],
                row["rekomendasi"],
            ]
        )

    csv_bytes = ("\ufeff" + output.getvalue()).encode("utf-8")
    filename = f"freshcheck_riwayat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/simulate", status_code=201)
async def simulate_sensor_data(
    request: Request,
    kondisi: Optional[Literal["segar", "waspada", "tidak_segar"]] = Query(default=None),
    jenis_buah: str = Query(default="umum"),
):
    """Menghasilkan 1 data simulasi (segar, waspada, atau tidak_segar) untuk pengujian tanpa ESP32."""
    selected_kondisi = kondisi
    selected_fruit = jenis_buah

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            body = await request.json()
            if isinstance(body, dict):
                if body.get("kondisi") in {"segar", "waspada", "tidak_segar"}:
                    selected_kondisi = body["kondisi"]
                if body.get("jenis_buah"):
                    selected_fruit = str(body["jenis_buah"])
        except Exception:
            pass

    if not selected_kondisi:
        selected_kondisi = "segar"

    sim = generate_simulation_reading(selected_kondisi)
    result = _save_and_analyze(
        suhu_udara=sim["suhu_udara"],
        kelembapan=sim["kelembapan"],
        suhu_buah=sim["suhu_buah"],
        skor=sim["skor"],
        status=sim["status"],
        jenis_buah=selected_fruit,
    )
    return {
        "message": f"Data simulasi kondisi '{selected_kondisi}' berhasil dibuat.",
        "data": result,
    }


@app.delete("/api/history")
def delete_sensor_history():
    """Menghapus seluruh log data sensor untuk keperluan demo."""
    deleted = clear_logs()
    return {
        "message": "Seluruh riwayat data berhasil direset.",
        "deleted_count": deleted,
    }
