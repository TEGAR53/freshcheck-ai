"""Mesin analisis AIoT FreshCheck AI untuk kesegaran buah dan deteksi anomali."""

import random
from typing import Any

FRUIT_PROFILES: dict[str, dict[str, Any]] = {
    "umum": {
        "kode": "umum",
        "nama": "Buah Umum",
        "suhu_ideal_min": 10.0,
        "suhu_ideal_max": 25.0,
        "suhu_maks_aman": 28.0,
        "rh_ideal_min": 55.0,
        "rh_ideal_max": 75.0,
        "chilling_min": None,
        "base_hari_segar": (4, 7),
        "base_hari_waspada": (1, 3),
        "catatan_simpan": "Simpan di ruang sejuk bersirkulasi baik atau chiller 10–15 °C.",
    },
    "pisang": {
        "kode": "pisang",
        "nama": "Pisang",
        "suhu_ideal_min": 13.0,
        "suhu_ideal_max": 20.0,
        "suhu_maks_aman": 26.0,
        "rh_ideal_min": 65.0,
        "rh_ideal_max": 85.0,
        "chilling_min": 12.0,
        "base_hari_segar": (4, 6),
        "base_hari_waspada": (1, 2),
        "catatan_simpan": "Simpan di suhu sejuk 13–20 °C; hindari kulkas < 12 °C agar kulit tidak menghitam.",
    },
    "apel": {
        "kode": "apel",
        "nama": "Apel",
        "suhu_ideal_min": 1.0,
        "suhu_ideal_max": 10.0,
        "suhu_maks_aman": 22.0,
        "rh_ideal_min": 75.0,
        "rh_ideal_max": 90.0,
        "chilling_min": 0.0,
        "base_hari_segar": (7, 14),
        "base_hari_waspada": (2, 4),
        "catatan_simpan": "Simpan di lemari pendingin 1–6 °C dalam wadah terpisah dari buah penghasil etilen.",
    },
    "stroberi": {
        "kode": "stroberi",
        "nama": "Stroberi",
        "suhu_ideal_min": 0.0,
        "suhu_ideal_max": 6.0,
        "suhu_maks_aman": 18.0,
        "rh_ideal_min": 75.0,
        "rh_ideal_max": 85.0,
        "chilling_min": 0.0,
        "base_hari_segar": (2, 4),
        "base_hari_waspada": (0.5, 1),
        "catatan_simpan": "Sangat rentan jamur; segera dinginkan pada 0–6 °C dalam wadah berpori tanpa dicuci dulu.",
    },
}


def normalize_fruit_code(jenis_buah: str | None) -> str:
    """Menormalisasi kode jenis buah ke kunci profil yang valid."""
    if not jenis_buah:
        return "umum"
    cleaned = jenis_buah.strip().lower()
    return cleaned if cleaned in FRUIT_PROFILES else "umum"


def normalize_status(status: str | None, skor: int) -> str:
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


def compute_esp32_score(
    suhu_udara: float, suhu_buah: float, kelembapan: float
) -> tuple[int, str]:
    """Menghitung skor kesegaran dan status mengikuti logika persis firmware ESP32."""
    skor = 100.0
    if suhu_udara > 28.0:
        skor -= (suhu_udara - 28.0) * 4.0
    if suhu_buah > 28.0:
        skor -= (suhu_buah - 28.0) * 6.0
    if kelembapan > 75.0:
        skor -= (kelembapan - 75.0) * 2.0
    elif kelembapan < 40.0:
        skor -= (40.0 - kelembapan) * 1.0

    selisih = suhu_buah - suhu_udara
    if selisih > 1.5:
        skor -= (selisih - 1.5) * 8.0

    skor_int = max(0, min(100, int(round(skor))))
    if skor_int >= 75:
        status = "SEGAR"
    elif skor_int >= 45:
        status = "WASPADA"
    else:
        status = "TIDAK SEGAR"
    return skor_int, status


def _estimate_shelf_life(
    status: str,
    skor: int,
    suhu_buah: float,
    kelembapan: float,
    selisih_suhu: float,
    profile: dict[str, Any],
) -> str:
    """Menghitung estimasi sisa masa simpan buah berdasarkan kondisi dan profil buah."""
    if status == "TIDAK SEGAR" or selisih_suhu > 2.8:
        if skor < 25 or selisih_suhu > 3.0:
            return "< 6 jam (Kritis — segera sortir/buang)"
        return "6 – 12 jam (Harus segera diolah atau dipisahkan)"

    suhu_berlebih = max(0.0, suhu_buah - profile["suhu_maks_aman"])
    rh_berlebih = max(0.0, kelembapan - profile["rh_ideal_max"])

    if status == "WASPADA":
        low, high = profile["base_hari_waspada"]
        if profile["kode"] == "stroberi":
            if suhu_buah > 24.0 or selisih_suhu > 1.5:
                return "6 – 12 jam"
            return "12 – 24 jam"
        if suhu_berlebih > 2.0 or selisih_suhu > 1.5 or rh_berlebih > 10.0:
            return f"{max(12, int(low * 12))} – {max(24, int(high * 12))} jam"
        return f"{low} – {high} hari"

    low, high = profile["base_hari_segar"]
    faktor = 1.0
    if suhu_buah > profile["suhu_ideal_max"]:
        faktor -= min(0.45, (suhu_buah - profile["suhu_ideal_max"]) * 0.04)
    if kelembapan > profile["rh_ideal_max"]:
        faktor -= min(0.25, (kelembapan - profile["rh_ideal_max"]) * 0.015)
    if selisih_suhu > 1.0:
        faktor -= 0.15
    faktor = max(0.35, faktor)

    adj_low = max(1, round(low * faktor))
    adj_high = max(adj_low + 1, round(high * faktor))
    return f"{adj_low} – {adj_high} hari"


def analyze_fruit_condition(
    suhu_udara: float,
    kelembapan: float,
    suhu_buah: float,
    skor: int,
    status: str,
    jenis_buah: str = "umum",
) -> dict[str, Any]:
    """Menghasilkan analisis FreshCheck AI: anomali fermentasi, estimasi simpan, dan rekomendasi."""
    fruit_code = normalize_fruit_code(jenis_buah)
    profile = FRUIT_PROFILES[fruit_code]
    selisih_suhu = round(suhu_buah - suhu_udara, 2)
    anomali_fermentasi = selisih_suhu > 1.5

    if selisih_suhu > 2.5:
        level_fermentasi = "Tinggi (Indikasi Pembusukan Aktif)"
    elif selisih_suhu > 1.5:
        level_fermentasi = "Terdeteksi (Anomali Fermentasi > 1.5 °C)"
    elif selisih_suhu > 0.8:
        level_fermentasi = "Pemanasan Ringan"
    else:
        level_fermentasi = "Normal"

    estimasi_simpan = _estimate_shelf_life(
        status=status,
        skor=skor,
        suhu_buah=suhu_buah,
        kelembapan=kelembapan,
        selisih_suhu=selisih_suhu,
        profile=profile,
    )

    saran_tindakan: list[str] = []
    faktor_risiko: list[str] = []

    if anomali_fermentasi:
        faktor_risiko.append(
            f"Selisih suhu buah terhadap udara mencapai +{selisih_suhu:.1f} °C (> 1.5 °C), menandakan panas metabolik/fermentasi awal"
        )
        saran_tindakan.append(
            "Pisahkan buah yang suhunya melonjak agar gas etilen dan pembusukan tidak menular ke buah lain."
        )

    if suhu_buah > profile["suhu_maks_aman"]:
        faktor_risiko.append(
            f"suhu inti buah ({suhu_buah:.1f} °C) melampaui batas aman {profile['nama']} ({profile['suhu_maks_aman']:.0f} °C)"
        )
        if profile["chilling_min"] and profile["chilling_min"] >= 12.0:
            saran_tindakan.append(
                f"Pindahkan ke ruang berpendingin ringan ({profile['suhu_ideal_min']:.0f}–{profile['suhu_ideal_max']:.0f} °C), hindari suhu terlalu dingin (< 12 °C)."
            )
        else:
            saran_tindakan.append(
                f"Segera pindahkan ke suhu dingin ({profile['suhu_ideal_min']:.0f}–{profile['suhu_ideal_max']:.0f} °C) untuk memperlambat laju respirasi."
            )
    elif suhu_udara > profile["suhu_ideal_max"]:
        faktor_risiko.append(
            f"suhu ruang ({suhu_udara:.1f} °C) lebih hangat dari rentang ideal {profile['nama']} ({profile['suhu_ideal_min']:.0f}–{profile['suhu_ideal_max']:.0f} °C)"
        )
        saran_tindakan.append(
            f"Turunkan suhu lingkungan mendekati {profile['suhu_ideal_min']:.0f}–{profile['suhu_ideal_max']:.0f} °C."
        )

    if kelembapan > profile["rh_ideal_max"]:
        faktor_risiko.append(
            f"kelembapan udara tinggi ({kelembapan:.1f}%, batas ideal {profile['rh_ideal_max']:.0f}%) yang memicu pertumbuhan kapang/jamur"
        )
        saran_tindakan.append(
            "Tingkatkan ventilasi atau gunakan penyerap kelembapan untuk mencegah embun dan jamur."
        )
    elif kelembapan < 40.0:
        faktor_risiko.append(
            f"udara terlalu kering ({kelembapan:.1f}%) yang berisiko membuat kulit buah keriput"
        )
        saran_tindakan.append(
            "Gunakan wadah tertutup berpori agar kelembapan alami buah tetap terjaga."
        )

    if status == "TIDAK SEGAR":
        saran_tindakan.insert(
            0,
            "Segera lakukan penyortiran: pisahkan buah busuk, dan olah/konsumsi buah yang masih layak secepatnya.",
        )
        analisis_kondisi = (
            f"Kondisi KRITIS untuk {profile['nama']} (skor {skor}%). "
            + (
                "Terdeteksi " + "; ".join(faktor_risiko) + "."
                if faktor_risiko
                else "Penurunan kualitas signifikan terdeteksi oleh kombinasi sensor."
            )
        )
    elif status == "WASPADA":
        saran_tindakan.append(
            "Prioritaskan untuk segera dikonsumsi atau dipindahkan ke penyimpanan dingin terkontrol."
        )
        analisis_kondisi = (
            f"Kondisi WASPADA untuk {profile['nama']} (skor {skor}%). "
            + (
                "Faktor perhatian: " + "; ".join(faktor_risiko) + "."
                if faktor_risiko
                else "Kualitas mulai menurun dan memerlukan penyesuaian suhu/kelembapan."
            )
        )
    else:
        if not saran_tindakan:
            saran_tindakan.append(profile["catatan_simpan"])
            saran_tindakan.append(
                "Pertahankan pemantauan berkala untuk memastikan selisih suhu buah tetap di bawah 1.5 °C."
            )
        if faktor_risiko:
            analisis_kondisi = (
                f"Buah {profile['nama']} masih tergolong SEGAR (skor {skor}%), namun perlu perhatian pada: "
                + "; ".join(faktor_risiko)
                + "."
            )
        else:
            analisis_kondisi = (
                f"Buah {profile['nama']} dalam kondisi SEGAR optimal (skor {skor}%). "
                f"Suhu buah ({suhu_buah:.1f} °C), suhu udara ({suhu_udara:.1f} °C), dan kelembapan ({kelembapan:.1f}%) berada dalam batas aman tanpa tanda fermentasi."
            )

    rekomendasi_ringkas = " ".join(saran_tindakan[:2])

    return {
        "selisih_suhu": selisih_suhu,
        "anomali_fermentasi": anomali_fermentasi,
        "level_fermentasi": level_fermentasi,
        "estimasi_simpan": estimasi_simpan,
        "rekomendasi": rekomendasi_ringkas,
        "analisis_kondisi": analisis_kondisi,
        "saran_tindakan": saran_tindakan,
        "jenis_buah": fruit_code,
        "profil_buah": {
            "kode": profile["kode"],
            "nama": profile["nama"],
            "suhu_ideal": f"{profile['suhu_ideal_min']:.0f} – {profile['suhu_ideal_max']:.0f} °C",
            "kelembapan_ideal": f"{profile['rh_ideal_min']:.0f} – {profile['rh_ideal_max']:.0f} %",
            "suhu_maks_aman": profile["suhu_maks_aman"],
            "catatan_simpan": profile["catatan_simpan"],
        },
    }


def generate_simulation_reading(kondisi: str) -> dict[str, Any]:
    """Menghasilkan 1 pembacaan sensor realistis sesuai target kondisi (segar/waspada/tidak_segar)."""
    target = (kondisi or "segar").strip().lower().replace(" ", "_")

    for _ in range(25):
        if target == "segar":
            suhu_udara = round(random.uniform(23.5, 27.4), 1)
            kelembapan = round(random.uniform(55.0, 73.5), 1)
            suhu_buah = round(suhu_udara + random.uniform(-0.3, 0.7), 1)
        elif target == "waspada":
            suhu_udara = round(random.uniform(28.6, 30.8), 1)
            kelembapan = round(random.uniform(76.5, 83.0), 1)
            suhu_buah = round(suhu_udara + random.uniform(1.1, 1.8), 1)
        elif target in {"tidak_segar", "tidaksegar", "kritis"}:
            suhu_udara = round(random.uniform(30.5, 34.0), 1)
            kelembapan = round(random.uniform(83.0, 94.0), 1)
            suhu_buah = round(suhu_udara + random.uniform(2.0, 3.6), 1)
        else:
            suhu_udara = round(random.uniform(24.0, 27.0), 1)
            kelembapan = round(random.uniform(58.0, 72.0), 1)
            suhu_buah = round(suhu_udara + random.uniform(0.0, 0.6), 1)

        skor, status = compute_esp32_score(suhu_udara, suhu_buah, kelembapan)
        expected_status = (
            "SEGAR"
            if target == "segar"
            else "WASPADA"
            if target == "waspada"
            else "TIDAK SEGAR"
        )
        if status == expected_status:
            return {
                "suhu_udara": suhu_udara,
                "kelembapan": kelembapan,
                "suhu_buah": suhu_buah,
                "skor": skor,
                "status": status,
            }

    presets = {
        "segar": (25.8, 65.0, 26.2),
        "waspada": (29.5, 79.0, 31.1),
        "tidak_segar": (32.2, 88.5, 35.0),
    }
    u, k, b = presets.get(target, presets["segar"])
    skor, status = compute_esp32_score(u, b, k)
    return {
        "suhu_udara": u,
        "kelembapan": k,
        "suhu_buah": b,
        "skor": skor,
        "status": status,
    }
