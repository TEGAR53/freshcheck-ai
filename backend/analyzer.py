"""Mesin Rule-Based Analysis FreshCheck AI terintegrasi dengan profil buah SQLite."""

import random
from typing import Any, Optional

DISCLAIMER_TEXT = (
    "Hasil analisis dan estimasi sisa masa simpan merupakan perhitungan rule-based "
    "berdasarkan parameter lingkungan (suhu dan kelembapan), bukan sertifikasi keamanan "
    "pangan atau deteksi pembusukan secara biologis. Lakukan pemeriksaan fisik langsung "
    "sebelum konsumsi."
)

# Profil fallback apabila database belum diinisialisasi atau pemanggilan langsung.
FRUIT_PROFILES: dict[str, dict[str, Any]] = {
    "umum": {
        "id": "umum",
        "kode": "umum",
        "nama": "Buah Umum",
        "kategori": "Umum",
        "suhu_min": 10.0,
        "suhu_max": 25.0,
        "suhu_ideal_min": 10.0,
        "suhu_ideal_max": 25.0,
        "suhu_maks_aman": 28.0,
        "rh_min": 40.0,
        "rh_max": 75.0,
        "rh_ideal_min": 40.0,
        "rh_ideal_max": 75.0,
        "selisih_toleransi": 1.5,
        "chilling_min": None,
        "base_hari_segar_min": 4.0,
        "base_hari_segar_max": 7.0,
        "base_hari_waspada_min": 1.0,
        "base_hari_waspada_max": 3.0,
        "base_hari_segar": (4, 7),
        "base_hari_waspada": (1, 3),
        "deskripsi": (
            "Profil bawaan umum untuk pemantauan penyimpanan buah campuran. "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Simpan di ruang sejuk bersirkulasi baik atau chiller 10-15 °C.",
        "catatan_simpan": "Simpan di ruang sejuk bersirkulasi baik atau chiller 10-15 °C.",
        "is_default": 1,
        "is_active": 1,
    },
    "pisang": {
        "id": "pisang",
        "kode": "pisang",
        "nama": "Pisang",
        "kategori": "Buah Tropis",
        "suhu_min": 13.0,
        "suhu_max": 20.0,
        "suhu_ideal_min": 13.0,
        "suhu_ideal_max": 20.0,
        "suhu_maks_aman": 26.0,
        "rh_min": 65.0,
        "rh_max": 85.0,
        "rh_ideal_min": 65.0,
        "rh_ideal_max": 85.0,
        "selisih_toleransi": 1.5,
        "chilling_min": 12.0,
        "base_hari_segar_min": 4.0,
        "base_hari_segar_max": 6.0,
        "base_hari_waspada_min": 1.0,
        "base_hari_waspada_max": 2.0,
        "base_hari_segar": (4, 6),
        "base_hari_waspada": (1, 2),
        "deskripsi": (
            "Buah klimakterik tropis yang sensitif terhadap suhu terlalu dingin (< 12 °C). "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Simpan di suhu sejuk 13-20 °C; hindari kulkas < 12 °C agar kulit tidak menghitam.",
        "catatan_simpan": "Simpan di suhu sejuk 13-20 °C; hindari kulkas < 12 °C agar kulit tidak menghitam.",
        "is_default": 1,
        "is_active": 0,
    },
    "apel": {
        "id": "apel",
        "kode": "apel",
        "nama": "Apel",
        "kategori": "Buah Sedang",
        "suhu_min": 1.0,
        "suhu_max": 10.0,
        "suhu_ideal_min": 1.0,
        "suhu_ideal_max": 10.0,
        "suhu_maks_aman": 22.0,
        "rh_min": 70.0,
        "rh_max": 90.0,
        "rh_ideal_min": 70.0,
        "rh_ideal_max": 90.0,
        "selisih_toleransi": 1.5,
        "chilling_min": 0.0,
        "base_hari_segar_min": 7.0,
        "base_hari_segar_max": 14.0,
        "base_hari_waspada_min": 2.0,
        "base_hari_waspada_max": 4.0,
        "base_hari_segar": (7, 14),
        "base_hari_waspada": (2, 4),
        "deskripsi": (
            "Buah berumur simpan relatif panjang di lingkungan dingin dan lembap terkontrol. "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Simpan di lemari pendingin 1-6 °C dalam wadah terpisah dari buah penghasil etilen.",
        "catatan_simpan": "Simpan di lemari pendingin 1-6 °C dalam wadah terpisah dari buah penghasil etilen.",
        "is_default": 1,
        "is_active": 0,
    },
    "stroberi": {
        "id": "stroberi",
        "kode": "stroberi",
        "nama": "Stroberi",
        "kategori": "Buah Beri / Sensitif",
        "suhu_min": 0.0,
        "suhu_max": 6.0,
        "suhu_ideal_min": 0.0,
        "suhu_ideal_max": 6.0,
        "suhu_maks_aman": 18.0,
        "rh_min": 75.0,
        "rh_max": 85.0,
        "rh_ideal_min": 75.0,
        "rh_ideal_max": 85.0,
        "selisih_toleransi": 1.2,
        "chilling_min": 0.0,
        "base_hari_segar_min": 2.0,
        "base_hari_segar_max": 4.0,
        "base_hari_waspada_min": 0.5,
        "base_hari_waspada_max": 1.0,
        "base_hari_segar": (2, 4),
        "base_hari_waspada": (0.5, 1),
        "deskripsi": (
            "Buah lunak dengan laju respirasi tinggi yang mudah mengalami kerusakan fisik/jamur di suhu ruang. "
            "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan."
        ),
        "rekomendasi_simpan": "Segera dinginkan pada 0-6 °C dalam wadah berpori tanpa dicuci sebelum disimpan.",
        "catatan_simpan": "Segera dinginkan pada 0-6 °C dalam wadah berpori tanpa dicuci sebelum disimpan.",
        "is_default": 1,
        "is_active": 0,
    },
}


def normalize_fruit_code(jenis_buah: Optional[str]) -> str:
    """Menormalisasi kode jenis buah ke slug lowercase."""
    if not jenis_buah:
        return "umum"
    return jenis_buah.strip().lower().replace(" ", "_")


def normalize_profile_dict(profile: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Menyamakan bentuk dictionary profil dari DB maupun fallback konstanta."""
    if not profile:
        return dict(FRUIT_PROFILES["umum"])

    pid = profile.get("id") or profile.get("kode") or "umum"
    suhu_min = float(
        profile["suhu_min"]
        if "suhu_min" in profile
        else profile.get("suhu_ideal_min", 10.0)
    )
    suhu_max = float(
        profile["suhu_max"]
        if "suhu_max" in profile
        else profile.get("suhu_ideal_max", 25.0)
    )
    suhu_maks_aman = float(profile.get("suhu_maks_aman", max(suhu_max, 28.0)))
    rh_min = float(
        profile["rh_min"] if "rh_min" in profile else profile.get("rh_ideal_min", 40.0)
    )
    rh_max = float(
        profile["rh_max"] if "rh_max" in profile else profile.get("rh_ideal_max", 75.0)
    )
    selisih_tol = float(profile.get("selisih_toleransi", 1.5))
    chilling_min = profile.get("chilling_min")
    if chilling_min is not None:
        chilling_min = float(chilling_min)

    segar_min = float(
        profile.get(
            "base_hari_segar_min",
            profile.get("base_hari_segar", (3.0, 6.0))[0],
        )
    )
    segar_max = float(
        profile.get(
            "base_hari_segar_max",
            profile.get("base_hari_segar", (3.0, 6.0))[1],
        )
    )
    waspada_min = float(
        profile.get(
            "base_hari_waspada_min",
            profile.get("base_hari_waspada", (1.0, 2.0))[0],
        )
    )
    waspada_max = float(
        profile.get(
            "base_hari_waspada_max",
            profile.get("base_hari_waspada", (1.0, 2.0))[1],
        )
    )
    rekom = profile.get("rekomendasi_simpan") or profile.get(
        "catatan_simpan", "Simpan sesuai parameter profil."
    )
    desk = profile.get("deskripsi") or (
        "Profil penyimpanan buah kustom. Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan."
    )

    return {
        "id": pid,
        "kode": pid,
        "nama": profile.get("nama", pid.title()),
        "kategori": profile.get("kategori", "Kustom"),
        "suhu_min": suhu_min,
        "suhu_max": suhu_max,
        "suhu_maks_aman": suhu_maks_aman,
        "rh_min": rh_min,
        "rh_max": rh_max,
        "selisih_toleransi": selisih_tol,
        "chilling_min": chilling_min,
        "base_hari_segar_min": segar_min,
        "base_hari_segar_max": segar_max,
        "base_hari_waspada_min": waspada_min,
        "base_hari_waspada_max": waspada_max,
        "deskripsi": desk,
        "rekomendasi_simpan": rekom,
        "is_default": int(profile.get("is_default", 0)),
        "is_active": int(profile.get("is_active", 0)),
        "created_at": profile.get("created_at"),
        "updated_at": profile.get("updated_at"),
    }


def format_profile_public(profile: dict[str, Any]) -> dict[str, Any]:
    """Mengembalikan payload profil buah yang konsisten untuk API dan UI."""
    p = normalize_profile_dict(profile)
    return {
        **p,
        "suhu_ideal": f"{p['suhu_min']:.0f} - {p['suhu_max']:.0f} °C",
        "kelembapan_ideal": f"{p['rh_min']:.0f} - {p['rh_max']:.0f} %",
        "catatan_simpan": p["rekomendasi_simpan"],
        "parameter_note": "Parameter batas merupakan konfigurasi aplikasi yang dapat disesuaikan, bukan standar sertifikasi keamanan pangan.",
    }


def normalize_status(status: Optional[str], skor: int) -> str:
    """Menormalisasi status kesegaran atau menghitung ulang dari skor jika tidak dikenali."""
    if status:
        upper = status.strip().upper().replace("_", " ")
        if upper in {"SEGAR", "WASPADA", "TIDAK SEGAR"}:
            return upper
    if skor >= 75:
        return "SEGAR"
    if skor >= 45:
        return "WASPADA"
    return "TIDAK SEGAR"


def compute_profile_score(
    suhu_udara: float,
    suhu_buah: float,
    kelembapan: float,
    profile: Optional[dict[str, Any]] = None,
) -> tuple[int, str, dict[str, Any]]:
    """
    Menghitung skor kondisi (0-100) dan status secara deterministik menggunakan Rule-Based Analysis
    berdasarkan parameter profil buah aktif.
    """
    p = normalize_profile_dict(profile)
    suhu_min = p["suhu_min"]
    suhu_maks_aman = p["suhu_maks_aman"]
    rh_min = p["rh_min"]
    rh_max = p["rh_max"]
    selisih_tol = p["selisih_toleransi"]
    chilling_min = p["chilling_min"]

    skor = 100.0
    penalti_suhu_udara = 0.0
    penalti_suhu_buah = 0.0
    penalti_kelembapan = 0.0
    penalti_selisih = 0.0

    # 1. Penalti suhu udara (terlalu panas atau terlalu dingin)
    if suhu_udara > suhu_maks_aman:
        penalti_suhu_udara = (suhu_udara - suhu_maks_aman) * 4.0
    elif suhu_udara < suhu_min:
        bobot_dingin = (
            3.0 if (chilling_min is not None and suhu_udara < chilling_min) else 2.0
        )
        penalti_suhu_udara = (suhu_min - suhu_udara) * bobot_dingin

    # 2. Penalti suhu permukaan buah
    if suhu_buah > suhu_maks_aman:
        penalti_suhu_buah = (suhu_buah - suhu_maks_aman) * 6.0
    elif suhu_buah < suhu_min:
        bobot_dingin_buah = (
            4.0 if (chilling_min is not None and suhu_buah < chilling_min) else 2.5
        )
        penalti_suhu_buah = (suhu_min - suhu_buah) * bobot_dingin_buah

    # 3. Penalti kelembapan relatif (RH)
    if kelembapan > rh_max:
        penalti_kelembapan = (kelembapan - rh_max) * 2.0
    elif kelembapan < rh_min:
        penalti_kelembapan = (rh_min - kelembapan) * 1.0

    # 4. Penalti anomali perbedaan suhu permukaan buah dan udara (Delta T)
    selisih = suhu_buah - suhu_udara
    if selisih > selisih_tol:
        penalti_selisih = (selisih - selisih_tol) * 8.0

    total_penalti = (
        penalti_suhu_udara
        + penalti_suhu_buah
        + penalti_kelembapan
        + penalti_selisih
    )
    skor -= total_penalti

    skor_int = max(0, min(100, int(round(skor))))
    if skor_int >= 75:
        status = "SEGAR"
    elif skor_int >= 45:
        status = "WASPADA"
    else:
        status = "TIDAK SEGAR"

    breakdown = {
        "skor_awal": 100,
        "penalti_suhu_udara": round(penalti_suhu_udara, 2),
        "penalti_suhu_buah": round(penalti_suhu_buah, 2),
        "penalti_kelembapan": round(penalti_kelembapan, 2),
        "penalti_selisih_suhu": round(penalti_selisih, 2),
        "total_penalti": round(total_penalti, 2),
        "skor_akhir": skor_int,
        "profil_id": p["id"],
    }
    return skor_int, status, breakdown


def compute_esp32_score(
    suhu_udara: float, suhu_buah: float, kelembapan: float
) -> tuple[int, str]:
    """Menghitung skor dan status dengan profil default umum (kompatibilitas firmware)."""
    skor_int, status, _ = compute_profile_score(
        suhu_udara, suhu_buah, kelembapan, FRUIT_PROFILES["umum"]
    )
    return skor_int, status


def _estimate_shelf_life(
    status: str,
    skor: int,
    suhu_buah: float,
    kelembapan: float,
    selisih_suhu: float,
    p: dict[str, Any],
) -> str:
    """Menghitung estimasi sisa masa simpan (indikatif berbasis parameter lingkungan)."""
    selisih_tol = p["selisih_toleransi"]
    if status == "TIDAK SEGAR" or selisih_suhu > selisih_tol + 1.3:
        if skor < 25 or selisih_suhu > selisih_tol + 1.5:
            return "Estimasi < 6 jam (Kondisi lingkungan kritis - periksa fisik buah)"
        return "Estimasi 6 - 12 jam (Perlu pemeriksaan fisik & penanganan segera)"

    suhu_berlebih = max(0.0, suhu_buah - p["suhu_maks_aman"])
    rh_berlebih = max(0.0, kelembapan - p["rh_max"])

    if status == "WASPADA":
        low = p["base_hari_waspada_min"]
        high = p["base_hari_waspada_max"]
        if high <= 1.0:
            if suhu_buah > p["suhu_maks_aman"] or selisih_suhu > selisih_tol:
                return "Estimasi 6 - 12 jam"
            return "Estimasi 12 - 24 jam"
        if suhu_berlebih > 2.0 or selisih_suhu > selisih_tol or rh_berlebih > 10.0:
            low_h = max(12, int(round(low * 12)))
            high_h = max(24, int(round(high * 12)))
            return f"Estimasi {low_h} - {high_h} jam"
        return f"Estimasi {low:g} - {high:g} hari"

    low = p["base_hari_segar_min"]
    high = p["base_hari_segar_max"]
    faktor = 1.0
    if suhu_buah > p["suhu_max"]:
        faktor -= min(0.45, (suhu_buah - p["suhu_max"]) * 0.04)
    elif suhu_buah < p["suhu_min"]:
        faktor -= min(0.30, (p["suhu_min"] - suhu_buah) * 0.04)
    if kelembapan > p["rh_max"]:
        faktor -= min(0.25, (kelembapan - p["rh_max"]) * 0.015)
    elif kelembapan < p["rh_min"]:
        faktor -= min(0.20, (p["rh_min"] - kelembapan) * 0.01)
    if selisih_suhu > max(0.8, selisih_tol * 0.65):
        faktor -= 0.15
    faktor = max(0.35, faktor)

    adj_low = max(1, round(low * faktor))
    adj_high = max(adj_low + 1, round(high * faktor))
    return f"Estimasi {adj_low} - {adj_high} hari"


def analyze_fruit_condition(
    suhu_udara: float,
    kelembapan: float,
    suhu_buah: float,
    skor: Optional[int] = None,
    status: Optional[str] = None,
    jenis_buah: str = "umum",
    profile: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Menghasilkan analisis Rule-Based FreshCheck AI menggunakan parameter profil buah.
    Jika skor/status tidak diberikan, keduanya dihitung dari profil agar konsisten.
    """
    if profile is not None:
        p = normalize_profile_dict(profile)
    else:
        code = normalize_fruit_code(jenis_buah)
        p = normalize_profile_dict(FRUIT_PROFILES.get(code, FRUIT_PROFILES["umum"]))

    calc_skor, calc_status, breakdown = compute_profile_score(
        suhu_udara=suhu_udara,
        suhu_buah=suhu_buah,
        kelembapan=kelembapan,
        profile=p,
    )
    final_skor = calc_skor if skor is None else max(0, min(100, int(round(skor))))
    final_status = (
        calc_status if status is None else normalize_status(status, final_skor)
    )

    selisih_suhu = round(suhu_buah - suhu_udara, 2)
    selisih_tol = p["selisih_toleransi"]
    anomali_suhu = selisih_suhu > selisih_tol

    if selisih_suhu > selisih_tol + 1.5:
        level_anomali_suhu = f"Anomali Termal Tinggi (> {selisih_tol + 1.5:.1f} °C)"
    elif anomali_suhu:
        level_anomali_suhu = f"Anomali Selisih Suhu (> {selisih_tol:.1f} °C)"
    elif selisih_suhu > max(0.6, selisih_tol * 0.55):
        level_anomali_suhu = "Peningkatan Termal Ringan"
    else:
        level_anomali_suhu = "Normal"

    estimasi_simpan = _estimate_shelf_life(
        status=final_status,
        skor=final_skor,
        suhu_buah=suhu_buah,
        kelembapan=kelembapan,
        selisih_suhu=selisih_suhu,
        p=p,
    )

    saran_tindakan: list[str] = []
    faktor_risiko: list[str] = []

    if anomali_suhu:
        faktor_risiko.append(
            f"selisih suhu permukaan buah terhadap udara (+{selisih_suhu:.1f} °C) "
            f"melampaui toleransi profil ({selisih_tol:.1f} °C), yang dapat mengindikasikan "
            "peningkatan laju respirasi atau akumulasi panas lokal (perlu inspeksi fisik)"
        )
        saran_tindakan.append(
            "Periksa kondisi fisik buah secara langsung dan pisahkan buah yang mengalami peningkatan suhu permukaan dari tumpukan lain."
        )

    if suhu_buah > p["suhu_maks_aman"] or suhu_udara > p["suhu_maks_aman"]:
        faktor_risiko.append(
            f"suhu lingkungan/buah ({max(suhu_buah, suhu_udara):.1f} °C) melampaui batas maksimum aman {p['nama']} ({p['suhu_maks_aman']:.1f} °C)"
        )
        if p["chilling_min"] is not None and p["chilling_min"] >= 12.0:
            saran_tindakan.append(
                f"Pindahkan ke ruang sejuk ({p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C); hindari suhu terlalu dingin (< {p['chilling_min']:.0f} °C)."
            )
        else:
            saran_tindakan.append(
                f"Turunkan suhu penyimpanan menuju rentang ideal {p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C untuk memperlambat laju respirasi."
            )
    elif suhu_buah < p["suhu_min"] or suhu_udara < p["suhu_min"]:
        min_t = min(suhu_buah, suhu_udara)
        faktor_risiko.append(
            f"suhu terlalu rendah ({min_t:.1f} °C, di bawah batas minimum profil {p['suhu_min']:.1f} °C)"
        )
        if p["chilling_min"] is not None and min_t < p["chilling_min"]:
            saran_tindakan.append(
                f"Risiko chilling injury: segera naikkan suhu ruang ke kisaran {p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C."
            )
        else:
            saran_tindakan.append(
                f"Sesuaikan suhu penyimpanan agar kembali berada di rentang {p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C."
            )
    elif suhu_udara > p["suhu_max"]:
        faktor_risiko.append(
            f"suhu udara ({suhu_udara:.1f} °C) berada di atas rentang ideal ({p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C)"
        )
        saran_tindakan.append(
            f"Optimalkan pendinginan agar suhu ruang mendekati {p['suhu_min']:.0f}-{p['suhu_max']:.0f} °C."
        )

    if kelembapan > p["rh_max"]:
        faktor_risiko.append(
            f"kelembapan udara tinggi ({kelembapan:.1f}%, batas atas profil {p['rh_max']:.0f}%) yang meningkatkan risiko kondensasi"
        )
        saran_tindakan.append(
            "Tingkatkan sirkulasi udara atau gunakan penyerap kelembapan untuk mengurangi risiko embun."
        )
    elif kelembapan < p["rh_min"]:
        faktor_risiko.append(
            f"kelembapan udara rendah ({kelembapan:.1f}%, batas bawah profil {p['rh_min']:.0f}%) yang dapat memicu penguapan air kulit buah"
        )
        saran_tindakan.append(
            "Gunakan wadah berpori terkontrol agar kelembapan di sekitar buah tetap terjaga."
        )

    if final_status == "TIDAK SEGAR":
        saran_tindakan.insert(
            0,
            "Lakukan inspeksi fisik menyeluruh: pisahkan buah dengan tanda kerusakan dan evaluasi kelayakan sebelum penanganan lebih lanjut.",
        )
        analisis_kondisi = (
            f"Kondisi KRITIS pada parameter lingkungan untuk {p['nama']} (skor {final_skor}%). "
            + (
                "Terdeteksi " + "; ".join(faktor_risiko) + "."
                if faktor_risiko
                else "Deviasi kombinasi suhu dan kelembapan berada di luar ambang aman profil."
            )
        )
    elif final_status == "WASPADA":
        saran_tindakan.append(
            "Lakukan pengecekan fisik berkala dan sesuaikan suhu/kelembapan penyimpanan agar kondisi tidak memburuk."
        )
        analisis_kondisi = (
            f"Kondisi WASPADA untuk {p['nama']} (skor {final_skor}%). "
            + (
                "Faktor perhatian: " + "; ".join(faktor_risiko) + "."
                if faktor_risiko
                else "Beberapa parameter mulai mendekati batas toleransi profil."
            )
        )
    else:
        if not saran_tindakan:
            saran_tindakan.append(p["rekomendasi_simpan"])
            saran_tindakan.append(
                f"Pertahankan pemantauan rutin agar selisih suhu permukaan buah tetap <= {selisih_tol:.1f} °C."
            )
        if faktor_risiko:
            analisis_kondisi = (
                f"Kondisi lingkungan {p['nama']} tergolong SEGAR (skor {final_skor}%), "
                f"namun perlu perhatian pada: {'; '.join(faktor_risiko)}."
            )
        else:
            analisis_kondisi = (
                f"Parameter lingkungan untuk {p['nama']} berada pada rentang SEGAR (skor {final_skor}%). "
                f"Suhu permukaan buah ({suhu_buah:.1f} °C), suhu udara ({suhu_udara:.1f} °C), "
                f"dan kelembapan ({kelembapan:.1f}%) sesuai konfigurasi profil."
            )

    rekomendasi_ringkas = " ".join(saran_tindakan[:2])

    return {
        "skor": final_skor,
        "status": final_status,
        "selisih_suhu": selisih_suhu,
        "anomali_suhu": anomali_suhu,
        "anomali_fermentasi": anomali_suhu,
        "level_anomali_suhu": level_anomali_suhu,
        "level_fermentasi": level_anomali_suhu,
        "estimasi_simpan": estimasi_simpan,
        "rekomendasi": rekomendasi_ringkas,
        "analisis_kondisi": analisis_kondisi,
        "saran_tindakan": saran_tindakan,
        "score_breakdown": breakdown,
        "disclaimer": DISCLAIMER_TEXT,
        "jenis_buah": p["id"],
        "profil_buah": format_profile_public(p),
    }


def generate_simulation_reading(
    kondisi: str, profile: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    """
    Menghasilkan 1 pembacaan sensor simulasi realistis yang konsisten dengan
    parameter profil buah aktif untuk menghasilkan status target (SEGAR/WASPADA/TIDAK SEGAR).
    """
    p = normalize_profile_dict(profile)
    target = (kondisi or "segar").strip().lower().replace(" ", "_")
    expected_status = (
        "SEGAR"
        if target == "segar"
        else "WASPADA"
        if target == "waspada"
        else "TIDAK SEGAR"
    )

    suhu_mid = (p["suhu_min"] + p["suhu_max"]) / 2.0
    rh_mid = (p["rh_min"] + p["rh_max"]) / 2.0
    tol = p["selisih_toleransi"]

    for _ in range(30):
        if expected_status == "SEGAR":
            suhu_udara = round(
                random.uniform(max(0.5, p["suhu_min"] + 0.5), max(p["suhu_min"] + 1.0, p["suhu_max"] - 0.5)),
                1,
            )
            kelembapan = round(
                random.uniform(min(98.0, p["rh_min"] + 2.0), max(p["rh_min"] + 4.0, p["rh_max"] - 2.0)),
                1,
            )
            suhu_buah = round(suhu_udara + random.uniform(-0.2, min(0.7, tol * 0.6)), 1)
        elif expected_status == "WASPADA":
            suhu_udara = round(
                random.uniform(p["suhu_maks_aman"] + 0.8, p["suhu_maks_aman"] + 3.5), 1
            )
            kelembapan = round(
                min(97.0, random.uniform(p["rh_max"] + 2.0, min(96.0, p["rh_max"] + 9.0))),
                1,
            )
            suhu_buah = round(suhu_udara + random.uniform(tol * 0.7, tol + 0.6), 1)
        else:
            suhu_udara = round(
                random.uniform(p["suhu_maks_aman"] + 3.5, p["suhu_maks_aman"] + 7.5), 1
            )
            kelembapan = round(
                min(99.0, random.uniform(max(p["rh_max"] + 6.0, 82.0), 96.0)), 1
            )
            suhu_buah = round(suhu_udara + random.uniform(tol + 0.8, tol + 2.6), 1)

        skor, status, _ = compute_profile_score(suhu_udara, suhu_buah, kelembapan, p)
        if status == expected_status:
            return {
                "suhu_udara": suhu_udara,
                "kelembapan": kelembapan,
                "suhu_buah": suhu_buah,
                "skor": skor,
                "status": status,
            }

    # Fallback deterministik dihitung langsung terhadap profil aktif
    if expected_status == "SEGAR":
        u, k, b = round(suhu_mid, 1), round(rh_mid, 1), round(suhu_mid + 0.2, 1)
    elif expected_status == "WASPADA":
        u = round(p["suhu_maks_aman"] + 2.0, 1)
        k = round(min(95.0, p["rh_max"] + 4.0), 1)
        b = round(u + max(0.8, tol * 0.85), 1)
    else:
        u = round(p["suhu_maks_aman"] + 5.5, 1)
        k = round(min(98.0, p["rh_max"] + 12.0), 1)
        b = round(u + tol + 2.0, 1)

    skor, status, _ = compute_profile_score(u, b, k, p)
    return {
        "suhu_udara": u,
        "kelembapan": k,
        "suhu_buah": b,
        "skor": skor,
        "status": status,
    }
