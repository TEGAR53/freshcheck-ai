"""Aplikasi FastAPI utama untuk FreshCheck AI."""

import asyncio
from contextlib import asynccontextmanager
import csv
from datetime import datetime
import io
import json
import math
import re
from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from backend import alerts_engine, config, database, reports
from backend.analyzer import (
    analyze_fruit_condition,
    format_profile_public,
    generate_simulation_reading,
    normalize_fruit_code,
)

BASE_DIR = config.BASE_DIR
FRONTEND_DIR = BASE_DIR / "frontend"


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _slugify_fruit_id(text: str) -> str:
    slug = re.sub(r"[^a-z0-9_]+", "_", text.strip().lower().replace("-", "_").replace(" ", "_"))
    slug = re.sub(r"_+", "_", slug).strip("_")
    return slug or "buah_kustom"


class SensorPayload(BaseModel):
    """Schema payload JSON dari ESP32 atau klien API (mendukung payload lama & diagnostik)."""

    suhu_udara: Optional[float] = Field(default=None, ge=-40.0, le=85.0)
    kelembapan: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    suhu_buah: Optional[float] = Field(default=None, ge=-40.0, le=100.0)
    skor: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    status: Optional[str] = Field(default=None, max_length=32)
    jenis_buah: Optional[str] = Field(default=None, max_length=64)
    fruit_id: Optional[str] = Field(default=None, max_length=64)
    device_id: Optional[str] = Field(default=None, max_length=64)
    device_name: Optional[str] = Field(default=None, max_length=100)
    firmware_version: Optional[str] = Field(default=None, max_length=32)
    dht22_ok: Optional[bool] = Field(default=None)
    ds18b20_ok: Optional[bool] = Field(default=None)
    sensor_error: Optional[str] = Field(default=None, max_length=255)
    interval_ms: Optional[int] = Field(default=None, ge=500, le=60000)

    @field_validator("suhu_udara", "kelembapan", "suhu_buah", "skor")
    @classmethod
    def check_finite(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return None
        if not math.isfinite(float(value)):
            raise ValueError("Nilai sensor tidak valid (NaN/Inf).")
        return round(float(value), 2)


class SimulatePayload(BaseModel):
    """Schema permintaan simulasi data untuk pengujian tanpa mencemari data LIVE."""

    kondisi: Literal["segar", "waspada", "tidak_segar"] = "segar"
    jenis_buah: Optional[str] = Field(default=None, max_length=64)
    fruit_id: Optional[str] = Field(default=None, max_length=64)


class FruitProfileBase(BaseModel):
    """Validasi parameter profil buah."""

    nama: str = Field(..., min_length=2, max_length=80)
    kategori: str = Field(..., min_length=2, max_length=50)
    suhu_min: float = Field(..., ge=-20.0, le=50.0)
    suhu_max: float = Field(..., ge=-15.0, le=60.0)
    suhu_maks_aman: float = Field(..., ge=-10.0, le=70.0)
    rh_min: float = Field(..., ge=0.0, le=95.0)
    rh_max: float = Field(..., ge=5.0, le=100.0)
    selisih_toleransi: float = Field(default=1.5, ge=0.3, le=10.0)
    chilling_min: Optional[float] = Field(default=None, ge=-20.0, le=30.0)
    base_hari_segar_min: float = Field(default=3.0, ge=0.5, le=90.0)
    base_hari_segar_max: float = Field(default=6.0, ge=0.5, le=120.0)
    base_hari_waspada_min: float = Field(default=0.5, ge=0.1, le=30.0)
    base_hari_waspada_max: float = Field(default=2.0, ge=0.2, le=45.0)
    deskripsi: str = Field(..., min_length=5, max_length=500)
    rekomendasi_simpan: str = Field(..., min_length=5, max_length=500)

    @model_validator(mode="after")
    def check_ranges(self) -> "FruitProfileBase":
        if self.suhu_min >= self.suhu_max:
            raise ValueError("suhu_min harus lebih kecil dari suhu_max.")
        if self.suhu_max > self.suhu_maks_aman:
            raise ValueError("suhu_maks_aman harus lebih besar atau sama dengan suhu_max.")
        if self.rh_min >= self.rh_max:
            raise ValueError("rh_min harus lebih kecil dari rh_max.")
        if self.base_hari_segar_min > self.base_hari_segar_max:
            raise ValueError("base_hari_segar_min tidak boleh lebih besar dari base_hari_segar_max.")
        if self.base_hari_waspada_min > self.base_hari_waspada_max:
            raise ValueError("base_hari_waspada_min tidak boleh lebih besar dari base_hari_waspada_max.")
        if self.chilling_min is not None and self.chilling_min > self.suhu_max:
            raise ValueError("chilling_min tidak boleh lebih besar dari suhu_max.")
        return self


class FruitProfileCreate(FruitProfileBase):
    id: Optional[str] = Field(default=None, min_length=2, max_length=50)
    is_active: bool = False


class FruitProfileUpdate(FruitProfileBase):
    pass


class EventBroadcaster:
    """Broadcaster Server-Sent Events (SSE) ringan dan thread-safe untuk push real-time."""

    def __init__(self) -> None:
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(queue)

    def _dispatch(self, msg: dict[str, Any]) -> None:
        for queue in list(self._subscribers):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(msg)
            except asyncio.QueueFull:
                pass

    def publish(self, event: str, data: dict[str, Any]) -> None:
        if not self._subscribers:
            return
        msg = {"event": event, "data": data}
        if self._loop and self._loop.is_running():
            self._loop.call_soon_threadsafe(self._dispatch, msg)
        else:
            self._dispatch(msg)


broadcaster = EventBroadcaster()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Inisialisasi dan migrasi aman database SQLite saat aplikasi dimulai."""
    broadcaster.set_loop(asyncio.get_running_loop())
    database.init_db()
    yield


app = FastAPI(
    title="FreshCheck AI API",
    description="Backend AIoT Monitoring Kondisi Penyimpanan Buah berbasis ESP32, FastAPI, dan SQLite.",
    version="2.0.0",
    lifespan=lifespan,
)

allow_wildcard_cors = "*" in config.CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=not allow_wildcard_cors,
    allow_methods=["*"],
    allow_headers=["*"],
)

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


def _resolve_profile(fruit_id: Optional[str] = None) -> dict[str, Any]:
    """Mengambil profil buah dari SQLite berdasarkan ID atau profil aktif."""
    if fruit_id:
        cleaned = normalize_fruit_code(fruit_id)
        found = database.get_fruit_profile(cleaned)
        if found:
            return found
    return database.get_active_fruit_profile()


def compute_device_health_snapshot(device_id: Optional[str] = None) -> dict[str, Any]:
    """
    Menghitung status kesehatan perangkat ESP32 dan sensor secara dinamis
    berdasarkan timestamp data terakhir dari database.
    """
    now_dt = datetime.now()
    now_iso = now_dt.isoformat(timespec="seconds")
    row = database.get_device_status(device_id=device_id)

    if not row:
        return {
            "device_id": config.DEFAULT_DEVICE_ID,
            "device_name": config.DEFAULT_DEVICE_NAME,
            "connection_status": "OFFLINE",
            "is_online": False,
            "dht22_status": "NO DATA",
            "ds18b20_status": "NO DATA",
            "sensor_diagnostics_verified": False,
            "last_seen": None,
            "last_valid_data_at": None,
            "elapsed_since_last_seen_sec": None,
            "last_transmission_status": "NO DATA",
            "expected_interval_sec": config.DEFAULT_EXPECTED_INTERVAL_SEC,
            "measured_interval_sec": None,
            "packets_received": 0,
            "packets_error": 0,
            "firmware_version": None,
            "wifi_rssi": None,
            "wifi_rssi_note": "RSSI Wi-Fi belum dikirim oleh firmware.",
            "last_error_message": None,
            "offline_timeout_sec": config.DEVICE_OFFLINE_TIMEOUT_SEC,
            "reconnecting_threshold_sec": config.DEVICE_RECONNECTING_THRESHOLD_SEC,
            "server_time": now_iso,
        }

    last_seen = row.get("last_seen")
    elapsed_sec: Optional[float] = None
    if last_seen:
        try:
            elapsed_sec = max(
                0.0, (now_dt - datetime.fromisoformat(last_seen)).total_seconds()
            )
        except ValueError:
            elapsed_sec = None

    if elapsed_sec is None:
        conn_status = "OFFLINE"
    elif elapsed_sec <= config.DEVICE_RECONNECTING_THRESHOLD_SEC:
        conn_status = "ONLINE"
    elif elapsed_sec <= config.DEVICE_OFFLINE_TIMEOUT_SEC:
        conn_status = "RECONNECTING"
    else:
        conn_status = "OFFLINE"

    # Evaluasi alert offline berbasis transisi
    alerts_engine.evaluate_device_offline_alert(
        device_row=row,
        connection_status=conn_status,
        elapsed_sec=elapsed_sec,
        now_iso=now_iso,
    )

    dht_raw = row.get("dht22_status", "NO DATA")
    ds_raw = row.get("ds18b20_status", "NO DATA")

    # Bedakan perangkat offline vs sensor error: jika perangkat offline,
    # status sensor terakhir ditampilkan apa adanya tetapi diberi tanda belum terverifikasi saat ini.
    diagnostics_verified = conn_status == "ONLINE"
    if conn_status == "OFFLINE" and dht_raw == "NO DATA" and ds_raw == "NO DATA":
        dht_display = "NO DATA"
        ds_display = "NO DATA"
    elif conn_status == "OFFLINE":
        dht_display = dht_raw if dht_raw == "ERROR" else "UNVERIFIED"
        ds_display = ds_raw if ds_raw == "ERROR" else "UNVERIFIED"
    else:
        dht_display = dht_raw
        ds_display = ds_raw

    return {
        "device_id": row["device_id"],
        "device_name": row["device_name"],
        "connection_status": conn_status,
        "is_online": conn_status == "ONLINE",
        "dht22_status": dht_display,
        "ds18b20_status": ds_display,
        "dht22_last_reported": dht_raw,
        "ds18b20_last_reported": ds_raw,
        "sensor_diagnostics_verified": diagnostics_verified,
        "last_seen": last_seen,
        "last_valid_data_at": row.get("last_valid_data_at"),
        "elapsed_since_last_seen_sec": (
            round(elapsed_sec, 1) if elapsed_sec is not None else None
        ),
        "last_transmission_status": row.get("last_transmission_status", "NO DATA"),
        "expected_interval_sec": row.get(
            "expected_interval_sec", config.DEFAULT_EXPECTED_INTERVAL_SEC
        ),
        "measured_interval_sec": row.get("measured_interval_sec"),
        "packets_received": int(row.get("packets_received", 0)),
        "packets_error": int(row.get("packets_error", 0)),
        "firmware_version": row.get("firmware_version"),
        "wifi_rssi": None,
        "wifi_rssi_note": "RSSI Wi-Fi belum dikirim oleh firmware.",
        "last_error_message": row.get("last_error_message"),
        "offline_timeout_sec": config.DEVICE_OFFLINE_TIMEOUT_SEC,
        "reconnecting_threshold_sec": config.DEVICE_RECONNECTING_THRESHOLD_SEC,
        "server_time": now_iso,
    }


def _build_enriched_response(
    row: dict[str, Any], profile: dict[str, Any]
) -> dict[str, Any]:
    """Menggabungkan baris log dengan analisis Rule-Based sesuai profil buah terpilih."""
    analysis = analyze_fruit_condition(
        suhu_udara=row["suhu_udara"],
        kelembapan=row["kelembapan"],
        suhu_buah=row["suhu_buah"],
        profile=profile,
    )
    return {
        **row,
        "skor": analysis["skor"],
        "status": analysis["status"],
        "estimasi_simpan": analysis["estimasi_simpan"],
        "rekomendasi": analysis["rekomendasi"],
        "anomali_suhu": analysis["anomali_suhu"],
        "anomali_fermentasi": analysis["anomali_fermentasi"],
        "level_anomali_suhu": analysis["level_anomali_suhu"],
        "level_fermentasi": analysis["level_fermentasi"],
        "analisis_kondisi": analysis["analisis_kondisi"],
        "saran_tindakan": analysis["saran_tindakan"],
        "score_breakdown": analysis["score_breakdown"],
        "disclaimer": analysis["disclaimer"],
        "jenis_buah": analysis["jenis_buah"],
        "profil_buah": analysis["profil_buah"],
    }


# ====================================================================
# HALAMAN WEB DASHBOARD
# ====================================================================

@app.get("/", include_in_schema=False)
def serve_dashboard():
    """Menyajikan halaman web dashboard FreshCheck AI."""
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(
            status_code=404, detail="File frontend/index.html tidak ditemukan."
        )
    return FileResponse(index_file)


@app.get("/api/stream", include_in_schema=False)
async def stream_events(request: Request):
    """Stream Server-Sent Events (SSE) untuk pembaruan instan ke dashboard."""
    broadcaster.set_loop(asyncio.get_running_loop())
    queue = broadcaster.subscribe()

    async def event_generator():
        try:
            yield ": connected\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                    payload_json = json.dumps(msg["data"], ensure_ascii=False)
                    yield f"event: {msg['event']}\ndata: {payload_json}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            broadcaster.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ====================================================================
# DEVICE HEALTH & FIRMWARE CONFIG SYNC
# ====================================================================

@app.get("/api/device/status")
def get_device_health(device_id: Optional[str] = Query(default=None)):
    """Mengembalikan status kesehatan perangkat ESP32, status sensor, dan statistik transmisi."""
    return compute_device_health_snapshot(device_id=device_id)


@app.get("/api/device/config")
def get_device_config():
    """Menyediakan parameter profil buah aktif untuk sinkronisasi firmware ESP32."""
    profile = format_profile_public(database.get_active_fruit_profile())
    return {
        "device_id": config.DEFAULT_DEVICE_ID,
        "expected_interval_sec": config.DEFAULT_EXPECTED_INTERVAL_SEC,
        "offline_timeout_sec": config.DEVICE_OFFLINE_TIMEOUT_SEC,
        "active_profile": {
            "id": profile["id"],
            "nama": profile["nama"],
            "suhu_min": profile["suhu_min"],
            "suhu_max": profile["suhu_max"],
            "suhu_maks_aman": profile["suhu_maks_aman"],
            "rh_min": profile["rh_min"],
            "rh_max": profile["rh_max"],
            "selisih_toleransi": profile["selisih_toleransi"],
            "chilling_min": profile["chilling_min"],
        },
    }


# ====================================================================
# DATA SENSOR LIVE & POLLING DASHBOARD
# ====================================================================

@app.post("/api/sensor", status_code=201)
def receive_sensor_data(payload: SensorPayload):
    """
    Menerima pembacaan sensor JSON (atau laporan diagnostik sensor error) dari ESP32.
    Data valid disimpan ke sensor_logs (LIVE) dan memicu evaluasi alert berbasis transisi.
    """
    now_iso = _now_iso()
    device_id = (payload.device_id or config.DEFAULT_DEVICE_ID).strip()
    device_name = (payload.device_name or config.DEFAULT_DEVICE_NAME).strip()
    expected_interval = (
        max(1, round(payload.interval_ms / 1000.0))
        if payload.interval_ms
        else config.DEFAULT_EXPECTED_INTERVAL_SEC
    )

    profile = _resolve_profile(payload.fruit_id or payload.jenis_buah)
    compact_cfg = {
        "id": profile["id"],
        "suhu_min": profile["suhu_min"],
        "suhu_max": profile["suhu_max"],
        "suhu_maks_aman": profile["suhu_maks_aman"],
        "rh_min": profile["rh_min"],
        "rh_max": profile["rh_max"],
        "selisih_toleransi": profile["selisih_toleransi"],
        "chilling_min": profile["chilling_min"],
    }

    dht_valid = (
        payload.suhu_udara is not None
        and payload.kelembapan is not None
        and payload.dht22_ok is not False
    )
    ds_valid = payload.suhu_buah is not None and payload.ds18b20_ok is not False

    dht22_status = (
        "CONNECTED"
        if dht_valid
        else ("ERROR" if payload.dht22_ok is False else "NO DATA")
    )
    ds18b20_status = (
        "CONNECTED"
        if ds_valid
        else ("ERROR" if payload.ds18b20_ok is False else "NO DATA")
    )

    if not (dht_valid and ds_valid):
        err_msg = payload.sensor_error or (
            f"Pembacaan sensor gagal (DHT22={dht22_status}, DS18B20={ds18b20_status})."
        )
        database.upsert_device_status(
            device_id,
            {
                "device_name": device_name,
                "last_seen": now_iso,
                "dht22_status": dht22_status,
                "ds18b20_status": ds18b20_status,
                "last_transmission_status": "SENSOR_ERROR",
                "expected_interval_sec": expected_interval,
                "inc_error": 1,
                "firmware_version": payload.firmware_version,
                "last_error_message": err_msg,
            },
        )
        alerts_engine.evaluate_sensor_error_alert(
            device_id=device_id,
            dht22_status=dht22_status,
            ds18b20_status=ds18b20_status,
            now_iso=now_iso,
            error_message=err_msg,
        )
        health_snap = compute_device_health_snapshot(device_id)
        broadcaster.publish(
            "device_update",
            {
                "sensor_valid": False,
                "device_id": device_id,
                "dht22_status": dht22_status,
                "ds18b20_status": ds18b20_status,
                "error_message": err_msg,
            },
        )
        return JSONResponse(
            status_code=200,
            content={
                "accepted": True,
                "sensor_valid": False,
                "message": "Diagnostik sensor error diterima; data tidak disimpan ke sensor_logs.",
                "device_health": health_snap,
                "active_profile": compact_cfg,
            },
        )

    assert payload.suhu_udara is not None
    assert payload.kelembapan is not None
    assert payload.suhu_buah is not None

    analysis = analyze_fruit_condition(
        suhu_udara=payload.suhu_udara,
        kelembapan=payload.kelembapan,
        suhu_buah=payload.suhu_buah,
        profile=profile,
    )

    saved = database.insert_sensor_log(
        {
            "timestamp": now_iso,
            "suhu_udara": round(payload.suhu_udara, 2),
            "kelembapan": round(payload.kelembapan, 2),
            "suhu_buah": round(payload.suhu_buah, 2),
            "selisih_suhu": analysis["selisih_suhu"],
            "skor": analysis["skor"],
            "status": analysis["status"],
            "estimasi_simpan": analysis["estimasi_simpan"],
            "rekomendasi": analysis["rekomendasi"],
            "fruit_id": profile["id"],
            "device_id": device_id,
            "raw_esp32_skor": int(round(payload.skor)) if payload.skor is not None else None,
            "raw_esp32_status": payload.status,
        }
    )

    database.upsert_device_status(
        device_id,
        {
            "device_name": device_name,
            "last_seen": now_iso,
            "last_valid_data_at": now_iso,
            "dht22_status": "CONNECTED",
            "ds18b20_status": "CONNECTED",
            "last_transmission_status": "SUCCESS",
            "expected_interval_sec": expected_interval,
            "inc_received": 1,
            "firmware_version": payload.firmware_version,
            "last_error_message": None,
        },
    )

    created_alerts = alerts_engine.evaluate_reading_alerts(
        reading=saved,
        profile=profile,
        device_id=device_id,
        now_iso=now_iso,
    )

    broadcaster.publish(
        "sensor_update",
        {
            "device_id": device_id,
            "fruit_id": profile["id"],
            "suhu_udara": saved["suhu_udara"],
            "kelembapan": saved["kelembapan"],
            "suhu_buah": saved["suhu_buah"],
            "selisih_suhu": saved["selisih_suhu"],
            "skor": saved["skor"],
            "status": saved["status"],
            "timestamp": saved["timestamp"],
            "alerts_triggered": len(created_alerts),
            "new_alerts": [
                {
                    "id": a["id"],
                    "alert_type": a["alert_type"],
                    "priority": a["priority"],
                    "description": a["description"],
                }
                for a in created_alerts
            ],
        },
    )

    return {
        "message": "Data sensor LIVE berhasil diterima, dianalisis, dan disimpan.",
        "sensor_valid": True,
        "data": {
            **saved,
            "anomali_suhu": analysis["anomali_suhu"],
            "anomali_fermentasi": analysis["anomali_fermentasi"],
            "level_anomali_suhu": analysis["level_anomali_suhu"],
            "level_fermentasi": analysis["level_fermentasi"],
            "analisis_kondisi": analysis["analisis_kondisi"],
            "saran_tindakan": analysis["saran_tindakan"],
            "score_breakdown": analysis["score_breakdown"],
            "disclaimer": analysis["disclaimer"],
            "jenis_buah": analysis["jenis_buah"],
            "profil_buah": analysis["profil_buah"],
        },
        "alerts_triggered": len(created_alerts),
        "active_profile": compact_cfg,
    }


@app.get("/api/latest")
def get_latest_reading(
    fruit: Optional[str] = Query(default=None),
    mode: Literal["live", "simulation"] = Query(default="live"),
):
    """
    Mengembalikan pembacaan terbaru beserta hasil analisis FreshCheck AI dan Device Health.
    LIVE dan SIMULATION dibaca dari tabel yang sepenuhnya terpisah.
    """
    device_health = compute_device_health_snapshot()
    profile = _resolve_profile(fruit)
    profile_pub = format_profile_public(profile)
    server_now = _now_iso()

    latest = (
        database.get_simulation_history_logs(limit=1)[0]
        if mode == "simulation" and database.get_simulation_history_logs(limit=1)
        else (database.get_latest_simulation_log() if mode == "simulation" else database.get_latest_log())
    )

    if not latest:
        return {
            "has_data": False,
            "mode": mode,
            "server_time": server_now,
            "active_fruit_id": profile_pub["id"],
            "profil_buah": profile_pub,
            "device_health": device_health,
            "alert_counts": database.get_alert_counts(),
            "data": None,
        }

    enriched = _build_enriched_response(latest, profile=profile)
    return {
        "has_data": True,
        "mode": mode,
        "server_time": server_now,
        "active_fruit_id": profile_pub["id"],
        "profil_buah": profile_pub,
        "device_health": device_health,
        "alert_counts": database.get_alert_counts(),
        "data": enriched,
    }


@app.get("/api/history")
def get_sensor_history(
    limit: int = Query(default=30, ge=1, le=500),
    mode: Literal["live", "simulation"] = Query(default="live"),
):
    """Mengembalikan riwayat pembacaan terbaru (LIVE atau SIMULATION)."""
    rows = (
        database.get_simulation_history_logs(limit=limit)
        if mode == "simulation"
        else database.get_history_logs(limit=limit)
    )
    return {
        "mode": mode,
        "count": len(rows),
        "data": rows,
    }


@app.get("/api/export")
def export_sensor_csv(
    mode: Literal["live", "simulation"] = Query(default="live"),
):
    """Mengunduh riwayat sensor dalam format CSV (default LIVE sensor_logs)."""
    rows = (
        database.get_all_simulation_logs()
        if mode == "simulation"
        else database.get_all_logs()
    )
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
            "fruit_id",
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
                row.get("fruit_id", "umum"),
                row["rekomendasi"],
            ]
        )

    csv_bytes = ("\ufeff" + output.getvalue()).encode("utf-8")
    prefix = "freshcheck_simulasi" if mode == "simulation" else "freshcheck_riwayat"
    filename = f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/simulate", status_code=201)
async def simulate_sensor_data(
    request: Request,
    kondisi: Optional[Literal["segar", "waspada", "tidak_segar"]] = Query(default=None),
    jenis_buah: Optional[str] = Query(default=None),
    fruit_id: Optional[str] = Query(default=None),
):
    """
    Menghasilkan 1 data simulasi (segar, waspada, atau tidak_segar) ke tabel simulation_logs.
    Tidak pernah mencemari sensor_logs, device_status, alerts, maupun laporan LIVE.
    """
    selected_kondisi = kondisi
    selected_fruit = fruit_id or jenis_buah

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            body = await request.json()
            if isinstance(body, dict):
                if body.get("kondisi") in {"segar", "waspada", "tidak_segar"}:
                    selected_kondisi = body["kondisi"]
                if body.get("fruit_id") or body.get("jenis_buah"):
                    selected_fruit = str(body.get("fruit_id") or body.get("jenis_buah"))
        except Exception:
            pass

    if not selected_kondisi:
        selected_kondisi = "segar"

    profile = _resolve_profile(selected_fruit)
    sim = generate_simulation_reading(selected_kondisi, profile=profile)
    analysis = analyze_fruit_condition(
        suhu_udara=sim["suhu_udara"],
        kelembapan=sim["kelembapan"],
        suhu_buah=sim["suhu_buah"],
        profile=profile,
    )

    saved = database.insert_simulation_log(
        {
            "timestamp": _now_iso(),
            "suhu_udara": sim["suhu_udara"],
            "kelembapan": sim["kelembapan"],
            "suhu_buah": sim["suhu_buah"],
            "selisih_suhu": analysis["selisih_suhu"],
            "skor": analysis["skor"],
            "status": analysis["status"],
            "estimasi_simpan": analysis["estimasi_simpan"],
            "rekomendasi": analysis["rekomendasi"],
            "fruit_id": profile["id"],
        }
    )

    broadcaster.publish(
        "simulation_update",
        {"status": saved["status"], "skor": saved["skor"]},
    )

    return {
        "message": f"Data simulasi kondisi '{selected_kondisi}' berhasil dibuat (SIMULATION MODE).",
        "mode": "simulation",
        "data": {
            **saved,
            "anomali_suhu": analysis["anomali_suhu"],
            "anomali_fermentasi": analysis["anomali_fermentasi"],
            "level_anomali_suhu": analysis["level_anomali_suhu"],
            "level_fermentasi": analysis["level_fermentasi"],
            "analisis_kondisi": analysis["analisis_kondisi"],
            "saran_tindakan": analysis["saran_tindakan"],
            "score_breakdown": analysis["score_breakdown"],
            "disclaimer": analysis["disclaimer"],
            "jenis_buah": analysis["jenis_buah"],
            "profil_buah": analysis["profil_buah"],
        },
    }


@app.delete("/api/history")
def delete_sensor_history(
    mode: Literal["live", "simulation"] = Query(default="live"),
):
    """Menghapus riwayat data pada tabel sesuai mode (sensor_logs atau simulation_logs)."""
    deleted = (
        database.clear_simulation_logs()
        if mode == "simulation"
        else database.clear_logs()
    )
    return {
        "message": f"Seluruh riwayat data {mode.upper()} berhasil direset.",
        "mode": mode,
        "deleted_count": deleted,
    }


# ====================================================================
# ADVANCED MONITORING ANALYTICS
# ====================================================================

@app.get("/api/analytics")
def get_analytics(
    range: Literal["1h", "6h", "24h", "7d"] = Query(default="24h"),
    max_points: int = Query(default=120, ge=20, le=500),
):
    """Mengembalikan data grafik & statistik historis dari data LIVE sensor_logs."""
    return reports.build_analytics_payload(range_key=range, max_points=max_points)


# ====================================================================
# FRUIT PROFILE MANAGEMENT (SQLITE CRUD)
# ====================================================================

@app.get("/api/fruits")
def list_fruit_profiles():
    """Mengembalikan seluruh profil buah dari SQLite beserta ID profil aktif."""
    rows = database.list_fruit_profiles()
    active = next((r for r in rows if r.get("is_active")), rows[0] if rows else None)
    return {
        "active_fruit_id": active["id"] if active else "umum",
        "fruits": [format_profile_public(r) for r in rows],
    }


@app.get("/api/fruits/{fruit_id}")
def get_fruit_profile_detail(fruit_id: str):
    """Mengembalikan detail satu profil buah berdasarkan ID."""
    row = database.get_fruit_profile(normalize_fruit_code(fruit_id))
    if not row:
        raise HTTPException(status_code=404, detail="Profil buah tidak ditemukan.")
    return {"fruit": format_profile_public(row)}


@app.post("/api/fruits", status_code=201)
def create_fruit_profile(payload: FruitProfileCreate):
    """Menambahkan profil buah baru ke SQLite."""
    fruit_id = _slugify_fruit_id(payload.id or payload.nama)
    if database.get_fruit_profile(fruit_id):
        raise HTTPException(
            status_code=409,
            detail=f"Profil buah dengan ID '{fruit_id}' sudah terdaftar.",
        )

    created = database.create_fruit_profile(
        {
            "id": fruit_id,
            **payload.model_dump(exclude={"id"}),
        }
    )
    return {
        "message": f"Profil buah '{created['nama']}' berhasil ditambahkan.",
        "fruit": format_profile_public(created),
    }


@app.put("/api/fruits/{fruit_id}")
def update_fruit_profile(fruit_id: str, payload: FruitProfileUpdate):
    """Memperbarui parameter profil buah yang ada di SQLite."""
    cleaned_id = normalize_fruit_code(fruit_id)
    updated = database.update_fruit_profile(cleaned_id, payload.model_dump())
    if not updated:
        raise HTTPException(status_code=404, detail="Profil buah tidak ditemukan.")
    return {
        "message": f"Profil buah '{updated['nama']}' berhasil diperbarui.",
        "fruit": format_profile_public(updated),
    }


@app.post("/api/fruits/{fruit_id}/activate")
@app.patch("/api/fruits/{fruit_id}/activate")
def activate_fruit_profile(fruit_id: str):
    """Menetapkan salah satu profil buah sebagai profil aktif di sistem."""
    cleaned_id = normalize_fruit_code(fruit_id)
    activated = database.set_active_fruit_profile(cleaned_id)
    if not activated:
        raise HTTPException(status_code=404, detail="Profil buah tidak ditemukan.")
    broadcaster.publish("profile_update", {"active_fruit_id": activated["id"]})
    return {
        "message": f"Profil buah '{activated['nama']}' sekarang aktif.",
        "active_fruit_id": activated["id"],
        "fruit": format_profile_public(activated),
    }


@app.delete("/api/fruits/{fruit_id}")
def delete_fruit_profile(fruit_id: str):
    """Menghapus profil buah dari SQLite (minimal tersisa satu profil)."""
    cleaned_id = normalize_fruit_code(fruit_id)
    try:
        deleted = database.delete_fruit_profile(cleaned_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not deleted:
        raise HTTPException(status_code=404, detail="Profil buah tidak ditemukan.")

    active = database.get_active_fruit_profile()
    return {
        "message": f"Profil buah '{cleaned_id}' berhasil dihapus.",
        "active_fruit_id": active["id"],
    }


# ====================================================================
# SMART ALERT HISTORY
# ====================================================================

@app.get("/api/alerts")
def get_alerts(
    alert_type: Optional[str] = Query(default=None),
    priority: Optional[Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]] = Query(default=None),
    status: Optional[Literal["ACTIVE", "RESOLVED"]] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    is_read: Optional[bool] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    """Mengembalikan riwayat peringatan dengan filter dan statistik belum dibaca."""
    compute_device_health_snapshot()
    rows = database.list_alerts(
        alert_type=alert_type,
        priority=priority,
        status=status,
        date_from=date_from,
        date_to=date_to,
        is_read=is_read,
        limit=limit,
    )
    return {
        "counts": database.get_alert_counts(),
        "count": len(rows),
        "data": rows,
    }


@app.patch("/api/alerts/read-all")
def mark_all_alerts_read():
    """Menandai seluruh peringatan sebagai sudah dibaca."""
    updated = database.mark_all_alerts_read()
    broadcaster.publish("alerts_update", {"action": "read_all"})
    return {
        "message": "Semua peringatan telah ditandai sudah dibaca.",
        "updated_count": updated,
        "counts": database.get_alert_counts(),
    }


@app.get("/api/alerts/{alert_id}")
def get_alert_detail(alert_id: int):
    """Mengembalikan detail satu peringatan berdasarkan ID."""
    row = database.get_alert_by_id(alert_id)
    if not row:
        raise HTTPException(status_code=404, detail="Peringatan tidak ditemukan.")
    return {"data": row}


@app.patch("/api/alerts/{alert_id}/read")
def mark_alert_read(alert_id: int):
    """Menandai satu peringatan sudah dibaca."""
    row = database.mark_alert_read(alert_id)
    if not row:
        raise HTTPException(status_code=404, detail="Peringatan tidak ditemukan.")
    broadcaster.publish("alerts_update", {"action": "read", "id": alert_id})
    return {
        "message": "Peringatan ditandai sudah dibaca.",
        "data": row,
        "counts": database.get_alert_counts(),
    }


@app.delete("/api/alerts")
def clear_alerts_history():
    """Menghapus seluruh riwayat peringatan dari SQLite."""
    deleted = database.clear_alerts()
    broadcaster.publish("alerts_update", {"action": "clear"})
    return {
        "message": "Seluruh riwayat peringatan berhasil dihapus.",
        "deleted_count": deleted,
    }


# ====================================================================
# FRESHNESS REPORT
# ====================================================================

@app.get("/api/reports/summary")
def get_report_summary(
    range: Literal["1h", "6h", "24h", "7d"] = Query(default="24h"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    fruit_id: Optional[str] = Query(default=None),
):
    """Menghasilkan ringkasan laporan monitoring berdasarkan data LIVE SQLite."""
    try:
        summary, _ = reports.build_report_summary(
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            fruit_id=fruit_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return summary


@app.get("/api/reports/export")
def export_report_file(
    format: Literal["csv", "pdf"] = Query(default="csv"),
    range: Literal["1h", "6h", "24h", "7d"] = Query(default="24h"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    fruit_id: Optional[str] = Query(default=None),
):
    """Mengunduh Freshness Report dalam format CSV atau PDF."""
    try:
        summary, raw_rows = reports.build_report_summary(
            range_key=range,
            start_date=start_date,
            end_date=end_date,
            fruit_id=fruit_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if format == "pdf":
        pdf_bytes = reports.export_report_pdf(summary)
        return StreamingResponse(
            iter([pdf_bytes]),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="freshcheck_report_{stamp}.pdf"'
            },
        )

    csv_bytes = reports.export_report_csv(summary, raw_rows)
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="freshcheck_report_{stamp}.csv"'
        },
    )
