"""Mesin analitik historis dan generator laporan monitoring FreshCheck AI (CSV & PDF)."""

import csv
from datetime import datetime, timedelta
import io
from typing import Any, Optional

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from backend import database
from backend.analyzer import DISCLAIMER_TEXT, format_profile_public

RANGE_DELTAS: dict[str, tuple[timedelta, str]] = {
    "1h": (timedelta(hours=1), "1 Jam Terakhir"),
    "6h": (timedelta(hours=6), "6 Jam Terakhir"),
    "24h": (timedelta(hours=24), "24 Jam Terakhir"),
    "7d": (timedelta(days=7), "7 Hari Terakhir"),
}

STATUS_SEVERITY = {
    "SEGAR": 1,
    "WASPADA": 2,
    "TIDAK SEGAR": 3,
}


def _pdf_safe(text: Any) -> str:
    """Membersihkan karakter non-Latin-1 agar font standar FPDF tidak gagal render."""
    s = str(text if text is not None else "-")
    replacements = {
        "°C": " deg C",
        "°": " deg",
        "ΔT": "Delta T",
        "Δ": "Delta ",
        "–": "-",
        "—": "-",
        "≤": "<=",
        "≥": ">=",
        "•": "*",
        "’": "'",
        "“": '"',
        "”": '"',
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    return s.encode("latin-1", errors="replace").decode("latin-1")


def resolve_time_range(
    range_key: str = "24h",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> tuple[str, str, str, float]:
    """Mengembalikan (start_iso, end_iso, label, window_hours) dari parameter filter waktu."""
    now = datetime.now()
    if start_date or end_date:
        try:
            start_dt = (
                datetime.fromisoformat(
                    f"{start_date}T00:00:00" if len(start_date) == 10 else start_date
                )
                if start_date
                else now - timedelta(hours=24)
            )
            end_dt = (
                datetime.fromisoformat(
                    f"{end_date}T23:59:59" if len(end_date) == 10 else end_date
                )
                if end_date
                else now
            )
        except ValueError as exc:
            raise ValueError("Format tanggal tidak valid. Gunakan format YYYY-MM-DD atau ISO.") from exc
        if start_dt > end_dt:
            raise ValueError("Tanggal mulai tidak boleh lebih besar dari tanggal akhir.")
        window_hours = max(0.01, (end_dt - start_dt).total_seconds() / 3600.0)
        label = f"{start_dt.strftime('%d/%m/%Y %H:%M')} - {end_dt.strftime('%d/%m/%Y %H:%M')}"
        return (
            start_dt.isoformat(timespec="seconds"),
            end_dt.isoformat(timespec="seconds"),
            label,
            window_hours,
        )

    key = (range_key or "24h").strip().lower()
    if key not in RANGE_DELTAS:
        key = "24h"
    delta, label = RANGE_DELTAS[key]
    start_dt = now - delta
    return (
        start_dt.isoformat(timespec="seconds"),
        now.isoformat(timespec="seconds"),
        label,
        delta.total_seconds() / 3600.0,
    )


def downsample_series(
    rows: list[dict[str, Any]], max_points: int = 120
) -> tuple[list[dict[str, Any]], bool]:
    """
    Melakukan agregasi bucket kronologis jika jumlah titik data melebihi max_points.
    Menjaga status terburuk per bucket agar lonjakan kritis tetap terlihat pada grafik.
    """
    if len(rows) <= max_points or max_points < 2:
        return rows, False

    bucket_size = len(rows) / float(max_points)
    aggregated: list[dict[str, Any]] = []
    for idx in range(max_points):
        start_i = int(round(idx * bucket_size))
        end_i = int(round((idx + 1) * bucket_size))
        chunk = rows[start_i:end_i]
        if not chunk:
            continue
        n = len(chunk)
        worst_row = max(
            chunk, key=lambda r: STATUS_SEVERITY.get(str(r.get("status", "")), 0)
        )
        aggregated.append(
            {
                "timestamp": chunk[-1]["timestamp"],
                "suhu_udara": round(sum(float(r["suhu_udara"]) for r in chunk) / n, 2),
                "kelembapan": round(sum(float(r["kelembapan"]) for r in chunk) / n, 2),
                "suhu_buah": round(sum(float(r["suhu_buah"]) for r in chunk) / n, 2),
                "selisih_suhu": round(
                    sum(float(r["selisih_suhu"]) for r in chunk) / n, 2
                ),
                "skor": round(sum(float(r["skor"]) for r in chunk) / n, 1),
                "status": worst_row["status"],
            }
        )
    return aggregated, True


def compute_period_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Menghitung statistik aktual seluruh data LIVE pada periode terpilih."""
    if not rows:
        return {
            "total_records": 0,
            "avg_temp": None,
            "max_temp": None,
            "min_temp": None,
            "avg_fruit_temp": None,
            "max_fruit_temp": None,
            "min_fruit_temp": None,
            "avg_humidity": None,
            "max_humidity": None,
            "min_humidity": None,
            "avg_score": None,
            "min_score": None,
            "max_score": None,
            "count_segar": 0,
            "count_waspada": 0,
            "count_tidak_segar": 0,
        }

    temps = [float(r["suhu_udara"]) for r in rows]
    fruit_temps = [float(r["suhu_buah"]) for r in rows]
    rhs = [float(r["kelembapan"]) for r in rows]
    scores = [float(r["skor"]) for r in rows]

    count_segar = sum(1 for r in rows if r["status"] == "SEGAR")
    count_waspada = sum(1 for r in rows if r["status"] == "WASPADA")
    count_tidak_segar = sum(1 for r in rows if r["status"] == "TIDAK SEGAR")

    n = len(rows)
    return {
        "total_records": n,
        "avg_temp": round(sum(temps) / n, 2),
        "max_temp": round(max(temps), 2),
        "min_temp": round(min(temps), 2),
        "avg_fruit_temp": round(sum(fruit_temps) / n, 2),
        "max_fruit_temp": round(max(fruit_temps), 2),
        "min_fruit_temp": round(min(fruit_temps), 2),
        "avg_humidity": round(sum(rhs) / n, 2),
        "max_humidity": round(max(rhs), 2),
        "min_humidity": round(min(rhs), 2),
        "avg_score": round(sum(scores) / n, 1),
        "min_score": int(min(scores)),
        "max_score": int(max(scores)),
        "count_segar": count_segar,
        "count_waspada": count_waspada,
        "count_tidak_segar": count_tidak_segar,
    }


def build_analytics_payload(
    range_key: str = "24h", max_points: int = 120
) -> dict[str, Any]:
    """Menyusun data analitik historis dari tabel sensor_logs (LIVE)."""
    start_iso, end_iso, label, _ = resolve_time_range(range_key=range_key)
    raw_rows = database.get_logs_in_range(start_iso, end_iso)
    stats = compute_period_stats(raw_rows)
    series, is_downsampled = downsample_series(raw_rows, max_points=max_points)

    return {
        "has_data": len(raw_rows) > 0,
        "range": range_key,
        "range_label": label,
        "start_time": start_iso,
        "end_time": end_iso,
        "total_records": len(raw_rows),
        "sampled_records": len(series),
        "is_downsampled": is_downsampled,
        "stats": stats,
        "series": [
            {
                "timestamp": r["timestamp"],
                "suhu_udara": r["suhu_udara"],
                "kelembapan": r["kelembapan"],
                "suhu_buah": r["suhu_buah"],
                "selisih_suhu": r["selisih_suhu"],
                "skor": r["skor"],
                "status": r["status"],
            }
            for r in series
        ],
    }


def _extract_status_transitions(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mencatat titik awal dan setiap perubahan status kesegaran secara kronologis."""
    if not rows:
        return []
    transitions: list[dict[str, Any]] = []
    prev_status: Optional[str] = None
    for row in rows:
        curr_status = str(row["status"])
        if prev_status is None or curr_status != prev_status:
            transitions.append(
                {
                    "timestamp": row["timestamp"],
                    "from_status": prev_status or "AWAL",
                    "to_status": curr_status,
                    "skor": row["skor"],
                    "suhu_udara": row["suhu_udara"],
                    "suhu_buah": row["suhu_buah"],
                    "kelembapan": row["kelembapan"],
                }
            )
            prev_status = curr_status
    return transitions[:50]


def build_report_summary(
    range_key: str = "24h",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    fruit_id: Optional[str] = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Menyusun ringkasan Freshness Report lengkap dari data LIVE SQLite."""
    start_iso, end_iso, label, window_hours = resolve_time_range(
        range_key=range_key, start_date=start_date, end_date=end_date
    )
    raw_rows = database.get_logs_in_range(start_iso, end_iso)
    alerts_in_range = database.get_alerts_in_range(start_iso, end_iso)

    profile_row = (
        database.get_fruit_profile(fruit_id)
        if fruit_id
        else database.get_active_fruit_profile()
    )
    if not profile_row:
        profile_row = database.get_active_fruit_profile()
    profile_pub = format_profile_public(profile_row)

    stats = compute_period_stats(raw_rows)
    transitions = _extract_status_transitions(raw_rows)
    chart_series, is_downsampled = downsample_series(raw_rows, max_points=80)

    # Cek kelengkapan data pengamatan
    if len(raw_rows) == 0:
        is_incomplete = True
        coverage_ratio = 0.0
        completeness_note = (
            "Data tidak tersedia pada rentang waktu yang dipilih. Tidak ada pembacaan "
            "sensor nyata (LIVE) yang direkam dalam periode ini."
        )
    else:
        first_dt = datetime.fromisoformat(raw_rows[0]["timestamp"])
        last_dt = datetime.fromisoformat(raw_rows[-1]["timestamp"])
        actual_hours = max(0.0, (last_dt - first_dt).total_seconds() / 3600.0)
        coverage_ratio = round(min(1.0, actual_hours / max(0.01, window_hours)), 2)
        if len(raw_rows) < 5 or coverage_ratio < 0.5:
            is_incomplete = True
            completeness_note = (
                f"Periode pengamatan tidak lengkap: hanya terdapat {len(raw_rows)} "
                f"sampel data LIVE dari rentang waktu {label} (cakupan sekitar {int(coverage_ratio * 100)}%)."
            )
        else:
            is_incomplete = False
            completeness_note = (
                f"Periode pengamatan memuat {len(raw_rows)} sampel data LIVE aktual "
                f"(dari {raw_rows[0]['timestamp']} hingga {raw_rows[-1]['timestamp']})."
            )

    # Ringkasan alert
    alerts_by_priority: dict[str, int] = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    alerts_by_type: dict[str, int] = {}
    for a in alerts_in_range:
        pr = str(a.get("priority", "MEDIUM")).upper()
        alerts_by_priority[pr] = alerts_by_priority.get(pr, 0) + 1
        at = str(a.get("alert_type", "OTHER"))
        alerts_by_type[at] = alerts_by_type.get(at, 0) + 1

    # Kesimpulan faktual
    if not raw_rows:
        conclusion = (
            f"Tidak ada data monitoring nyata pada periode {label} untuk profil {profile_pub['nama']}. "
            "Hubungkan ESP32 atau pilih periode lain yang memiliki rekaman sensor."
        )
    else:
        conclusion = (
            f"Selama periode {label} ({len(raw_rows)} sampel LIVE), rata-rata suhu udara tercatat "
            f"{stats['avg_temp']:.1f} °C (min {stats['min_temp']:.1f} °C, maks {stats['max_temp']:.1f} °C), "
            f"suhu permukaan buah rata-rata {stats['avg_fruit_temp']:.1f} °C, dan kelembapan rata-rata "
            f"{stats['avg_humidity']:.1f}%. Skor kondisi lingkungan rata-rata adalah {stats['avg_score']:.1f}% "
            f"dengan {stats['count_waspada']} kejadian WASPADA, {stats['count_tidak_segar']} kejadian TIDAK SEGAR, "
            f"serta {len(alerts_in_range)} peringatan tercatat."
        )

    summary = {
        "has_data": len(raw_rows) > 0,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "period": {
            "range": range_key if not (start_date or end_date) else "custom",
            "label": label,
            "start_time": start_iso,
            "end_time": end_iso,
            "first_sample_at": raw_rows[0]["timestamp"] if raw_rows else None,
            "last_sample_at": raw_rows[-1]["timestamp"] if raw_rows else None,
            "is_incomplete": is_incomplete,
            "coverage_ratio": coverage_ratio,
            "completeness_note": completeness_note,
        },
        "fruit_profile": profile_pub,
        "statistics": stats,
        "status_transitions": transitions,
        "alerts_summary": {
            "total": len(alerts_in_range),
            "active": sum(1 for a in alerts_in_range if a["status"] == "ACTIVE"),
            "by_priority": alerts_by_priority,
            "by_type": alerts_by_type,
            "recent": alerts_in_range[:20],
        },
        "chart_series": [
            {
                "timestamp": r["timestamp"],
                "suhu_udara": r["suhu_udara"],
                "suhu_buah": r["suhu_buah"],
                "kelembapan": r["kelembapan"],
                "skor": r["skor"],
                "status": r["status"],
            }
            for r in chart_series
        ],
        "is_downsampled": is_downsampled,
        "conclusion": conclusion,
        "disclaimer": DISCLAIMER_TEXT,
    }
    return summary, raw_rows


def export_report_csv(summary: dict[str, Any], raw_rows: list[dict[str, Any]]) -> bytes:
    """Membuat file CSV Freshness Report dengan metadata, statistik, disclaimer, dan baris aktual."""
    out = io.StringIO()
    writer = csv.writer(out)

    p = summary["fruit_profile"]
    period = summary["period"]
    stats = summary["statistics"]

    writer.writerow(["FRESHCHECK AI - LAPORAN MONITORING KONDISI BUAH"])
    writer.writerow(["Dibuat Pada", summary["generated_at"]])
    writer.writerow(["Profil Buah", f"{p['nama']} ({p['kategori']})"])
    writer.writerow(["Rentang Suhu Ideal (App)", p["suhu_ideal"]])
    writer.writerow(["Rentang Kelembapan Ideal (App)", p["kelembapan_ideal"]])
    writer.writerow(["Periode Monitoring", f"{period['label']} ({period['start_time']} s/d {period['end_time']})"])
    writer.writerow(["Kelengkapan Data", period["completeness_note"]])
    writer.writerow(["Total Sampel LIVE", stats["total_records"]])
    writer.writerow(["Rata-rata Suhu Udara (C)", stats["avg_temp"] if stats["avg_temp"] is not None else "-"])
    writer.writerow(["Suhu Udara Min / Maks (C)", f"{stats['min_temp']} / {stats['max_temp']}" if stats["min_temp"] is not None else "-"])
    writer.writerow(["Rata-rata Kelembapan (%)", stats["avg_humidity"] if stats["avg_humidity"] is not None else "-"])
    writer.writerow(["Rata-rata Skor Kondisi (%)", stats["avg_score"] if stats["avg_score"] is not None else "-"])
    writer.writerow(["Jumlah WASPADA / TIDAK SEGAR", f"{stats['count_waspada']} / {stats['count_tidak_segar']}"])
    writer.writerow(["Jumlah Peringatan", summary["alerts_summary"]["total"]])
    writer.writerow(["Kesimpulan", summary["conclusion"]])
    writer.writerow(["Disclaimer", summary["disclaimer"]])
    writer.writerow([])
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
            "device_id",
            "rekomendasi",
        ]
    )
    for row in raw_rows:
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
                row.get("device_id", "-"),
                row["rekomendasi"],
            ]
        )

    return ("\ufeff" + out.getvalue()).encode("utf-8")


def export_report_pdf(summary: dict[str, Any]) -> bytes:
    """Membuat dokumen PDF Freshness Report menggunakan fpdf2."""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    p = summary["fruit_profile"]
    period = summary["period"]
    stats = summary["statistics"]
    alerts_sum = summary["alerts_summary"]

    # Header
    pdf.set_fill_color(16, 185, 129)
    pdf.rect(0, 0, 210, 24, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_xy(12, 6)
    pdf.cell(
        186,
        7,
        _pdf_safe("FreshCheck AI - Laporan Monitoring Kondisi Buah"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", "", 9)
    pdf.set_x(12)
    pdf.cell(
        186,
        5,
        _pdf_safe(f"Dibuat: {summary['generated_at']} | Sumber Data: Sensor LIVE SQLite"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    pdf.set_xy(10, 30)
    pdf.set_text_color(30, 41, 59)

    def section_title(title: str) -> None:
        pdf.set_x(10)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(190, 7, _pdf_safe(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_draw_color(203, 213, 225)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(2)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(51, 65, 85)

    # 1. Identitas & Periode
    section_title("1. Identitas Profil Buah & Periode Monitoring")
    info_lines = [
        ("Profil Buah", f"{p['nama']} ({p['kategori']})"),
        ("Parameter Ideal (App)", f"Suhu {p['suhu_ideal']}, Kelembapan {p['kelembapan_ideal']}, Batas Aman {p['suhu_maks_aman']:.1f} deg C"),
        ("Periode Laporan", f"{period['label']} ({period['start_time']} s/d {period['end_time']})"),
        ("Kelengkapan Data", period["completeness_note"]),
    ]
    for label, val in info_lines:
        pdf.set_x(10)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(44, 6, _pdf_safe(label + ":"), border=0)
        pdf.set_font("Helvetica", "", 9)
        pdf.multi_cell(
            146,
            6,
            _pdf_safe(val),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    pdf.ln(2)

    # 2. Ringkasan Statistik
    section_title("2. Ringkasan Statistik Lingkungan")
    if not summary["has_data"]:
        pdf.set_x(10)
        pdf.multi_cell(
            190,
            6,
            _pdf_safe("Tidak ada data sensor aktual pada periode yang dipilih."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    else:
        stat_rows = [
            ("Total Sampel LIVE", str(stats["total_records"]), "Skor Kondisi Rata-rata", f"{stats['avg_score']:.1f}%"),
            ("Suhu Udara Rata-rata", f"{stats['avg_temp']:.2f} deg C", "Suhu Udara Min / Maks", f"{stats['min_temp']:.1f} / {stats['max_temp']:.1f} deg C"),
            ("Suhu Buah Rata-rata", f"{stats['avg_fruit_temp']:.2f} deg C", "Kelembapan Rata-rata", f"{stats['avg_humidity']:.1f}%"),
            ("Kejadian WASPADA", str(stats["count_waspada"]), "Kejadian TIDAK SEGAR", str(stats["count_tidak_segar"])),
            ("Total Peringatan", str(alerts_sum["total"]), "Peringatan Aktif", str(alerts_sum["active"])),
        ]
        for k1, v1, k2, v2 in stat_rows:
            pdf.set_x(10)
            pdf.set_font("Helvetica", "B", 8.5)
            pdf.cell(42, 6, _pdf_safe(k1), border=1)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.cell(53, 6, _pdf_safe(v1), border=1)
            pdf.set_font("Helvetica", "B", 8.5)
            pdf.cell(45, 6, _pdf_safe(k2), border=1)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.cell(
                50,
                6,
                _pdf_safe(v2),
                border=1,
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
    pdf.ln(3)

    # 3. Grafik Tren Kondisi (Vector Chart sederhana)
    section_title("3. Grafik Tren Suhu Udara & Skor Kondisi")
    series = summary.get("chart_series", [])
    if len(series) >= 2:
        gx, gy, gw, gh = 14, pdf.get_y() + 2, 180, 38
        pdf.set_draw_color(203, 213, 225)
        pdf.set_fill_color(248, 250, 252)
        pdf.rect(gx, gy, gw, gh, style="DF")

        # Plot skor (0-100) dalam hijau dan suhu udara (0-50C) dalam oranye
        n_pts = len(series)
        for i in range(n_pts - 1):
            x1 = gx + (i / (n_pts - 1)) * gw
            x2 = gx + ((i + 1) / (n_pts - 1)) * gw

            s1 = max(0.0, min(100.0, float(series[i]["skor"])))
            s2 = max(0.0, min(100.0, float(series[i + 1]["skor"])))
            y1_s = gy + gh - (s1 / 100.0) * gh
            y2_s = gy + gh - (s2 / 100.0) * gh
            pdf.set_draw_color(16, 185, 129)
            pdf.line(x1, y1_s, x2, y2_s)

            t1 = max(0.0, min(50.0, float(series[i]["suhu_udara"])))
            t2 = max(0.0, min(50.0, float(series[i + 1]["suhu_udara"])))
            y1_t = gy + gh - (t1 / 50.0) * gh
            y2_t = gy + gh - (t2 / 50.0) * gh
            pdf.set_draw_color(249, 115, 22)
            pdf.line(x1, y1_t, x2, y2_t)

        pdf.set_xy(10, gy + gh + 2)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(
            190,
            5,
            _pdf_safe(
                f"Garis Hijau: Skor Kondisi (0-100%) | Garis Oranye: Suhu Udara (skala 0-50 deg C) | Titik sampel: {n_pts}"
            ),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    else:
        pdf.set_x(10)
        pdf.cell(
            190,
            6,
            _pdf_safe("Minimal 2 titik data diperlukan untuk menampilkan grafik tren."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    pdf.ln(2)

    # 4. Riwayat Perubahan Status
    section_title("4. Riwayat Perubahan Status")
    transitions = summary.get("status_transitions", [])
    if not transitions:
        pdf.set_x(10)
        pdf.cell(
            190,
            6,
            _pdf_safe("Belum ada perubahan status tercatat pada periode ini."),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    else:
        pdf.set_x(10)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(42, 6, "Waktu", border=1)
        pdf.cell(52, 6, "Transisi Status", border=1)
        pdf.cell(20, 6, "Skor", border=1)
        pdf.cell(76, 6, "Nilai Sensor", border=1, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Helvetica", "", 8)
        for tr in transitions[:15]:
            pdf.set_x(10)
            pdf.cell(42, 5.5, _pdf_safe(tr["timestamp"]), border=1)
            pdf.cell(52, 5.5, _pdf_safe(f"{tr['from_status']} -> {tr['to_status']}"), border=1)
            pdf.cell(20, 5.5, _pdf_safe(f"{tr['skor']}%"), border=1)
            pdf.cell(
                76,
                5.5,
                _pdf_safe(f"U:{tr['suhu_udara']:.1f}C | B:{tr['suhu_buah']:.1f}C | RH:{tr['kelembapan']:.0f}%"),
                border=1,
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
    pdf.ln(3)

    # 5. Kesimpulan & Disclaimer
    section_title("5. Kesimpulan & Catatan Batasan Analisis")
    pdf.set_x(10)
    pdf.multi_cell(
        190,
        5.5,
        _pdf_safe(summary["conclusion"]),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(2)
    pdf.set_x(10)
    pdf.set_fill_color(254, 243, 199)
    pdf.set_draw_color(245, 158, 11)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.multi_cell(
        190,
        5,
        _pdf_safe("CATATAN PENTING: " + summary["disclaimer"]),
        border=1,
        fill=True,
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )

    raw_bytes = pdf.output()
    return bytes(raw_bytes)
