# DESIGN.md: FreshCheck AI

## Identitas & Design Read

Reading this as: real-time IoT fruit storage monitoring console for storage operators and lecturers, in a calm field-instrument language, dial ENERGY 1 / RHYTHM 2 / MOTION 1.

Dial: ENERGY 1 / RHYTHM 2 / MOTION 1

FreshCheck AI dirancang sebagai instrumen telemetri rantai dingin buah (*Cold-Chain Telemetry Instrument*). Fokus utama antarmuka adalah keterbacaan angka sensor, keputusan status kondisi (`SEGAR`, `WASPADA`, `TIDAK SEGAR`), dan pemisahan tegas antara pembacaan fisik ESP32 (`MODE LIVE`) dengan pengujian demo (`MODE SIMULASI`).

---

## Palet Warna Terverifikasi (`contrast-check.py`)

Seluruh pasangan warna telah diverifikasi memenuhi WCAG AA (`>= 4.5:1` teks normal, `>= 3.0:1` teks besar & batas kontrol 1.4.11). Palet dibatasi pada netral hangat, satu warna merek hijau hutan (*Forest Brand*), serta warna status semantik terkendali (`SEGAR`, `WASPADA`, `KRITIS`).

### Light Mode (`:root`)

```css
:root {
  --bg-canvas: #F7F8F5;
  --bg-surface: #FFFFFF;
  --bg-inset: #EEF1EC;
  --ink-primary: #111827;      /* 17.74:1 di atas #FFFFFF */
  --ink-secondary: #4B5563;    /* 7.56:1 di atas #FFFFFF, 7.09:1 di #F7F8F5, 6.63:1 di #EEF1EC */
  --border-subtle: #D1D5DB;
  --border-control: #6B7280;   /* 4.83:1 di atas #FFFFFF (non-teks >= 3:1) */
  --brand: #046C4E;            /* #FFFFFF di atas #046C4E = 6.44:1 */
  --brand-hover: #03543F;      /* #FFFFFF di atas #03543F = 8.96:1 */
  --brand-ink: #FFFFFF;
  --focus-ring: #046C4E;       /* 6.44:1 di atas #FFFFFF */

  --segar-bg: #ECFDF5;
  --segar-ink: #046C4E;        /* 6.11:1 di atas #ECFDF5 */
  --segar-border: #046C4E;

  --waspada-bg: #FEF3C7;
  --waspada-ink: #92400E;      /* 6.37:1 di atas #FEF3C7 */
  --waspada-btn-bg: #92400E;   /* #FFFFFF di atas #92400E = 7.09:1 */
  --waspada-btn-ink: #FFFFFF;

  --kritis-bg: #FEE2E2;
  --kritis-ink: #991B1B;       /* 6.80:1 di atas #FEE2E2 */
  --kritis-btn-bg: #B91C1C;    /* #FFFFFF di atas #B91C1C = 6.47:1 */
  --kritis-btn-ink: #FFFFFF;

  --chart-air: #C2410C;
  --chart-fruit: #B91C1C;
  --chart-rh: #0369A1;
  --chart-score: #046C4E;
}
```

### Dark Mode (`[data-theme="dark"]`)

```css
[data-theme="dark"] {
  --bg-canvas: #0F1412;
  --bg-surface: #171F1C;
  --bg-inset: #202B27;
  --ink-primary: #F3F6F4;      /* 15.45:1 di atas #171F1C */
  --ink-secondary: #C0CCC6;    /* 10.16:1 di atas #171F1C, 8.84:1 di #202B27 */
  --border-subtle: #2D3B35;
  --border-control: #879A91;   /* 5.65:1 di atas #171F1C */
  --brand: #34D399;            /* #052E20 di atas #34D399 = 7.70:1 */
  --brand-hover: #10B981;
  --brand-ink: #052E20;
  --focus-ring: #34D399;       /* 8.74:1 di atas #171F1C */

  --segar-bg: #063325;
  --segar-ink: #6EE7B7;        /* 9.14:1 di atas #063325 */
  --segar-border: #34D399;

  --waspada-bg: #3B2606;
  --waspada-ink: #FCD34D;      /* 9.94:1 di atas #3B2606 */
  --waspada-btn-bg: #F59E0B;   /* #111827 di atas #F59E0B = 8.26:1 */
  --waspada-btn-ink: #111827;

  --kritis-bg: #3F1215;
  --kritis-ink: #FCA5A5;       /* 8.45:1 di atas #3F1215 */
  --kritis-btn-bg: #B91C1C;    /* #FFFFFF di atas #B91C1C = 6.47:1 */
  --kritis-btn-ink: #FFFFFF;

  --chart-air: #FB923C;
  --chart-fruit: #F87171;
  --chart-rh: #38BDF8;
  --chart-score: #34D399;
}
```

---

## Sistem Desain & Aturan Konsistensi

1. **Skala Radius (3 tingkat, R-11)**:
   - `12px`: Panel utama, kartu metrik, dan modal dialog.
   - `8px`: Tombol aksi, tab navigasi, input formulir, dan kotak inset.
   - `6px`: Tag status instrumen (`.fc-tag` berbentuk persegi panjang membulat, bukan kapsul penuh pada label biasa).
2. **Elevasi & Blur (R-10, R-12)**:
   - Nol `backdrop-blur` di seluruh halaman (header solid `var(--bg-surface)`, backdrop modal gelap solid transparan).
   - Bayangan (`box-shadow`) hanya digunakan pada modal mengambang dan notifikasi toast agar lapisan dialog jelas terpisah dari bidang dasar.
3. **Tipografi (R-06)**:
   - `Plus Jakarta Sans` dipilih karena keterbacaan tinggi pada angka desimal ukuran besar maupun tabel rapat, dilengkapi `font-variant-numeric: tabular-nums` agar angka suhu/skor tidak bergeser saat pembaruan real-time.
   - Label menggunakan *sentence case* yang tenang, tanpa pengulangan huruf kapital penuh yang agresif.
4. **Motif Identitas (Part 3)**:
   - Garis atas status `3px` pada kartu putusan utama (`SEGAR` / `WASPADA` / `TIDAK SEGAR`) berpadu dengan bilah skala terkalibrasi (`0% - 45% - 75% - 100%`) yang mencerminkan instrumen ukur lapangan.
5. **Komposisi & Hirarki (R-05, R-14, R-19)**:
   - Grid telemetri utama bersifat asimetris (`7:5`): kolom kiri menonjolkan **Kondisi Termal Buah (`DS18B20` & selisih suhu)** sebagai metrik penentu utama, sedangkan kolom kanan menampilkan **Lingkungan Ruang (`DHT22`)** sebagai konteks pendukung.
   - Gerakan mematuhi dial `MOTION 1`: hanya transisi hover/progres singkat (`150ms`), nol animasi pulse/ping berulang, dan seluruh transisi dinonaktifkan di bawah `@media (prefers-reduced-motion: reduce)`.
6. **Ikon (R-04)**:
   - Ikon merek memakai logo termometer/perisai datar berwarna merek solid (tanpa gradient); panel analisis memakai ikon pengukur termal relevan (bukan ikon bohlam generik); seluruh ikon dekoratif diberi `aria-hidden="true"`.
7. **Bahasa Antarmuka**:
   - Bahasa Indonesia konsisten untuk seluruh navigasi, judul grafik berbentuk pertanyaan, statistik, filter, pesan status, dan tombol (istilah teknis hardware seperti `ESP32`, `DHT22`, `DS18B20`, `CSV`, `PDF` tetap dipertahankan).

---

## Catatan Alasan Keputusan Desain (R-31)

| Keputusan | Alasan Satu Baris |
| :--- | :--- |
| Palet hijau hutan + netral hangat (`#F7F8F5` / `#171F1C`) | Memberikan nuansa instrumen pemantauan pertanian yang tenang dengan rasio kontras tinggi di mode terang maupun gelap. |
| Tombol & toggle Mode Gelap | Operator ruang pendingin sering memantau layar dalam kondisi pencahayaan redup maupun ruang terang. |
| Grid telemetri asimetris `7:5` | Suhu permukaan buah dan selisih suhu merupakan penentu utama anomali, sehingga mendapat porsi visual lebih besar dari suhu udara ruang. |
| Tag status `6px` persegi membulat | Membedakan penanda status instrumen dari tombol aksi (`8px`) serta menghindari tampilan kapsul AI generik. |
| Nol `backdrop-blur` & nol animasi pulse | Menjaga teks terbaca tajam di atas latar mana pun serta menghilangkan gangguan gerak konstan bagi pengguna sensitif gerak. |
| Header solid + `tabular-nums` | Mencegah pergeseran angka telemetri saat pembaruan SSE masuk tiap beberapa ratus milidetik. |
