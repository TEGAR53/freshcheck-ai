"""Mesin Smart Alert berbasis transisi kondisi dan deduplikasi untuk data LIVE."""

from datetime import datetime
from typing import Any, Optional

from backend import config, database
from backend.analyzer import normalize_profile_dict

ALERT_LABELS: dict[str, str] = {
    "TEMPERATURE_TOO_HIGH": "Suhu Terlalu Tinggi",
    "TEMPERATURE_TOO_LOW": "Suhu Terlalu Rendah",
    "HUMIDITY_TOO_HIGH": "Kelembapan Terlalu Tinggi",
    "HUMIDITY_TOO_LOW": "Kelembapan Terlalu Rendah",
    "TEMPERATURE_ANOMALY": "Anomali Selisih Suhu",
    "DEVICE_OFFLINE": "Perangkat Offline",
    "SENSOR_NO_DATA": "Sensor Bermasalah / No Data",
    "STATUS_WASPADA": "Status WASPADA",
    "STATUS_TIDAK_SEGAR": "Status TIDAK SEGAR",
}


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _trigger_or_resolve(
    condition_active: bool,
    dedup_key: str,
    alert_type: str,
    priority: str,
    now_iso: str,
    description: str,
    recommendation: str,
    sensor_summary: str,
    suhu_udara: Optional[float] = None,
    kelembapan: Optional[float] = None,
    suhu_buah: Optional[float] = None,
    selisih_suhu: Optional[float] = None,
    skor: Optional[int] = None,
    fruit_id: Optional[str] = None,
    device_id: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """
    Menerapkan deduplikasi berbasis state transition:
    - Jika kondisi aktif dan belum ada alert ACTIVE dengan dedup_key sama -> buat alert baru.
    - Jika kondisi aktif dan alert ACTIVE sudah ada -> jangan buat duplikat.
    - Jika kondisi kembali normal dan ada alert ACTIVE -> ubah menjadi RESOLVED.
    """
    existing_active = database.get_active_alert_by_dedup_key(dedup_key)
    if condition_active:
        if existing_active:
            return None
        return database.insert_alert(
            {
                "alert_type": alert_type,
                "priority": priority,
                "created_at": now_iso,
                "suhu_udara": suhu_udara,
                "kelembapan": kelembapan,
                "suhu_buah": suhu_buah,
                "selisih_suhu": selisih_suhu,
                "skor": skor,
                "fruit_id": fruit_id,
                "device_id": device_id,
                "sensor_summary": sensor_summary,
                "description": description,
                "recommendation": recommendation,
                "dedup_key": dedup_key,
            }
        )

    if existing_active:
        database.resolve_alert_by_dedup_key(dedup_key, now_iso)
    return None


def evaluate_device_offline_alert(
    device_row: Optional[dict[str, Any]],
    connection_status: str,
    elapsed_sec: Optional[float],
    now_iso: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Membuat atau menyelesaikan alert DEVICE_OFFLINE berdasarkan status koneksi aktual."""
    if not device_row:
        return None
    ts = now_iso or _now_iso()
    device_id = device_row["device_id"]
    has_ever_connected = bool(device_row.get("last_seen"))
    is_offline = has_ever_connected and connection_status == "OFFLINE"

    elapsed_txt = (
        f"{int(round(elapsed_sec))} detik"
        if elapsed_sec is not None
        else f"> {config.DEVICE_OFFLINE_TIMEOUT_SEC} detik"
    )
    return _trigger_or_resolve(
        condition_active=is_offline,
        dedup_key=f"{device_id}:DEVICE_OFFLINE",
        alert_type="DEVICE_OFFLINE",
        priority="HIGH",
        now_iso=ts,
        description=(
            f"Perangkat {device_row.get('device_name', device_id)} tidak mengirim data selama {elapsed_txt} "
            f"(batas timeout {config.DEVICE_OFFLINE_TIMEOUT_SEC} detik)."
        ),
        recommendation="Periksa catu daya ESP32, koneksi Wi-Fi lokal, dan pastikan server FastAPI dapat dijangkau.",
        sensor_summary=f"Last seen: {device_row.get('last_seen') or '-'}",
        device_id=device_id,
    )


def evaluate_sensor_error_alert(
    device_id: str,
    dht22_status: str,
    ds18b20_status: str,
    now_iso: Optional[str] = None,
    error_message: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Membuat atau menyelesaikan alert SENSOR_NO_DATA saat ESP32 online tetapi sensor gagal dibaca."""
    ts = now_iso or _now_iso()
    problem_sensors: list[str] = []
    if dht22_status in {"ERROR", "NO DATA"}:
        problem_sensors.append(f"DHT22 ({dht22_status})")
    if ds18b20_status in {"ERROR", "NO DATA"}:
        problem_sensors.append(f"DS18B20 ({ds18b20_status})")

    has_sensor_issue = len(problem_sensors) > 0
    detail = f" Detail: {error_message}." if error_message else ""
    return _trigger_or_resolve(
        condition_active=has_sensor_issue,
        dedup_key=f"{device_id}:SENSOR_NO_DATA",
        alert_type="SENSOR_NO_DATA",
        priority="HIGH",
        now_iso=ts,
        description=(
            f"ESP32 terhubung tetapi pembacaan sensor tidak valid: {', '.join(problem_sensors)}.{detail}"
        ),
        recommendation="Periksa kabel jumper GPIO 4 (DHT22) / GPIO 18 (DS18B20), resistor pull-up, dan tegangan suplai sensor.",
        sensor_summary=f"DHT22: {dht22_status} | DS18B20: {ds18b20_status}",
        device_id=device_id,
    )


def evaluate_reading_alerts(
    reading: dict[str, Any],
    profile: dict[str, Any],
    device_id: str,
    now_iso: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    Mengevaluasi seluruh kondisi peringatan dari pembacaan sensor LIVE yang valid.
    Menggunakan deduplikasi per jenis kondisi agar tidak spam setiap 2 detik.
    """
    ts = now_iso or _now_iso()
    p = normalize_profile_dict(profile)
    created_alerts: list[dict[str, Any]] = []

    suhu_udara = float(reading["suhu_udara"])
    kelembapan = float(reading["kelembapan"])
    suhu_buah = float(reading["suhu_buah"])
    selisih_suhu = float(reading["selisih_suhu"])
    skor = int(reading["skor"])
    status = str(reading["status"])
    fruit_id = p["id"]
    fruit_name = p["nama"]

    sensor_summary = (
        f"Udara {suhu_udara:.1f} °C | Buah {suhu_buah:.1f} °C | "
        f"RH {kelembapan:.1f}% | ΔT {selisih_suhu:+.2f} °C | Skor {skor}%"
    )

    # Data valid diterima -> pastikan alert offline & sensor error terselesaikan
    database.resolve_alert_by_dedup_key(f"{device_id}:DEVICE_OFFLINE", ts)
    database.resolve_alert_by_dedup_key(f"{device_id}:SENSOR_NO_DATA", ts)

    max_temp = max(suhu_udara, suhu_buah)
    min_temp = min(suhu_udara, suhu_buah)
    temp_high = max_temp > p["suhu_maks_aman"]
    temp_low = min_temp < p["suhu_min"]
    rh_high = kelembapan > p["rh_max"]
    rh_low = kelembapan < p["rh_min"]
    temp_anomaly = selisih_suhu > p["selisih_toleransi"]
    is_waspada = status == "WASPADA"
    is_tidak_segar = status == "TIDAK SEGAR"

    checks = [
        (
            temp_high,
            f"{device_id}:TEMPERATURE_TOO_HIGH",
            "TEMPERATURE_TOO_HIGH",
            "CRITICAL" if (max_temp - p["suhu_maks_aman"]) >= 4.0 else "HIGH",
            (
                f"Suhu ({max_temp:.1f} °C) melampaui batas aman maksimum {fruit_name} "
                f"({p['suhu_maks_aman']:.1f} °C)."
            ),
            f"Turunkan suhu penyimpanan menuju rentang ideal {p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C.",
        ),
        (
            temp_low,
            f"{device_id}:TEMPERATURE_TOO_LOW",
            "TEMPERATURE_TOO_LOW",
            (
                "HIGH"
                if (p["chilling_min"] is not None and min_temp < p["chilling_min"])
                else "MEDIUM"
            ),
            (
                f"Suhu ({min_temp:.1f} °C) berada di bawah batas minimum {fruit_name} "
                f"({p['suhu_min']:.1f} °C)."
            ),
            (
                f"Naikkan suhu penyimpanan ke rentang {p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C untuk menghindari chilling injury."
                if (p["chilling_min"] is not None and min_temp < p["chilling_min"])
                else f"Sesuaikan suhu ruang agar berada di atas {p['suhu_min']:.0f} °C."
            ),
        ),
        (
            rh_high,
            f"{device_id}:HUMIDITY_TOO_HIGH",
            "HUMIDITY_TOO_HIGH",
            "HIGH" if kelembapan > p["rh_max"] + 10.0 else "MEDIUM",
            (
                f"Kelembapan relatif ({kelembapan:.1f}%) melebihi batas atas {fruit_name} "
                f"({p['rh_max']:.0f}%)."
            ),
            "Tingkatkan ventilasi atau gunakan penyerap kelembapan untuk mencegah kondensasi.",
        ),
        (
            rh_low,
            f"{device_id}:HUMIDITY_TOO_LOW",
            "HUMIDITY_TOO_LOW",
            "MEDIUM" if kelembapan < p["rh_min"] - 10.0 else "LOW",
            (
                f"Kelembapan relatif ({kelembapan:.1f}%) di bawah batas minimum {fruit_name} "
                f"({p['rh_min']:.0f}%)."
            ),
            "Gunakan wadah berpori terkontrol untuk menjaga kelembapan di sekitar buah.",
        ),
        (
            temp_anomaly,
            f"{device_id}:TEMPERATURE_ANOMALY",
            "TEMPERATURE_ANOMALY",
            "CRITICAL" if selisih_suhu > p["selisih_toleransi"] + 1.5 else "HIGH",
            (
                f"Perbedaan suhu permukaan buah terhadap udara (+{selisih_suhu:.2f} °C) "
                f"melampaui ambang toleransi ({p['selisih_toleransi']:.1f} °C)."
            ),
            "Lakukan pemeriksaan fisik langsung pada buah untuk memastikan tidak ada penumpukan panas atau kerusakan lokal.",
        ),
        (
            is_waspada,
            f"{device_id}:STATUS_WASPADA",
            "STATUS_WASPADA",
            "MEDIUM",
            f"Kondisi penyimpanan {fruit_name} memasuki status WASPADA dengan skor {skor}%.",
            "Lakukan penyesuaian suhu/kelembapan penyimpanan dan inspeksi fisik berkala.",
        ),
        (
            is_tidak_segar,
            f"{device_id}:STATUS_TIDAK_SEGAR",
            "STATUS_TIDAK_SEGAR",
            "CRITICAL",
            f"Kondisi penyimpanan {fruit_name} memasuki status kritis TIDAK SEGAR (skor {skor}%).",
            "Segera periksa fisik buah, pisahkan buah yang mengalami kerusakan, dan lakukan penanganan.",
        ),
    ]

    for active, dkey, atype, prio, desc, rec in checks:
        created = _trigger_or_resolve(
            condition_active=active,
            dedup_key=dkey,
            alert_type=atype,
            priority=prio,
            now_iso=ts,
            description=desc,
            recommendation=rec,
            sensor_summary=sensor_summary,
            suhu_udara=suhu_udara,
            kelembapan=kelembapan,
            suhu_buah=suhu_buah,
            selisih_suhu=selisih_suhu,
            skor=skor,
            fruit_id=fruit_id,
            device_id=device_id,
        )
        if created:
            created_alerts.append(created)

    return created_alerts
