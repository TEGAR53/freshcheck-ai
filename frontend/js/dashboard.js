import {
  escapeHtml,
  formatDateTime,
  formatElapsed,
  formatTimeShort,
  getChartThemeColors,
  sensorStatusBadge,
  statusBadgeClass,
} from "./ui.js";

let sensorChart = null;

export function applyDashboardChartTheme() {
  if (!sensorChart) return;
  const c = getChartThemeColors();
  sensorChart.data.datasets[0].borderColor = c.air;
  sensorChart.data.datasets[0].backgroundColor = `${c.air}1A`;
  sensorChart.data.datasets[1].borderColor = c.fruit;
  sensorChart.data.datasets[1].backgroundColor = `${c.fruit}1A`;
  sensorChart.data.datasets[2].borderColor = c.rh;
  sensorChart.data.datasets[2].backgroundColor = `${c.rh}1A`;

  sensorChart.options.plugins.legend.labels.color = c.inkPrimary;
  sensorChart.options.scales.x.ticks.color = c.inkSecondary;
  sensorChart.options.scales.y.title.color = c.inkSecondary;
  sensorChart.options.scales.y.ticks.color = c.inkSecondary;
  sensorChart.options.scales.y.grid.color = `${c.gridColor}55`;
  sensorChart.options.scales.y1.title.color = c.inkSecondary;
  sensorChart.options.scales.y1.ticks.color = c.inkSecondary;
  sensorChart.update("none");
}

export function initRealtimeChart() {
  const ctx = document.getElementById("sensorChart");
  if (!ctx || typeof Chart === "undefined") return;
  if (sensorChart) {
    sensorChart.destroy();
  }

  const c = getChartThemeColors();
  sensorChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "Suhu Udara (°C)",
          data: [],
          borderColor: c.air,
          backgroundColor: `${c.air}1A`,
          borderWidth: 2.2,
          tension: 0.25,
          pointRadius: 3,
          yAxisID: "y",
        },
        {
          label: "Suhu Buah (°C)",
          data: [],
          borderColor: c.fruit,
          backgroundColor: `${c.fruit}1A`,
          borderWidth: 2.4,
          tension: 0.25,
          pointRadius: 3,
          yAxisID: "y",
        },
        {
          label: "Kelembapan (%)",
          data: [],
          borderColor: c.rh,
          backgroundColor: `${c.rh}1A`,
          borderWidth: 2,
          borderDash: [5, 4],
          tension: 0.25,
          pointRadius: 2.5,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: {
          position: "top",
          labels: {
            usePointStyle: true,
            boxWidth: 8,
            color: c.inkPrimary,
            font: { size: 12, weight: "600" },
          },
        },
        tooltip: { padding: 10, cornerRadius: 8 },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: {
            color: c.inkSecondary,
            maxRotation: 0,
            autoSkip: true,
            maxTicksLimit: 8,
            font: { size: 11 },
          },
        },
        y: {
          type: "linear",
          position: "left",
          title: {
            display: true,
            text: "Suhu (°C)",
            color: c.inkSecondary,
            font: { size: 11, weight: "600" },
          },
          ticks: { color: c.inkSecondary },
          suggestedMin: 10,
          suggestedMax: 40,
          grid: { color: `${c.gridColor}55` },
        },
        y1: {
          type: "linear",
          position: "right",
          title: {
            display: true,
            text: "Kelembapan (%)",
            color: c.inkSecondary,
            font: { size: 11, weight: "600" },
          },
          ticks: { color: c.inkSecondary },
          min: 0,
          max: 100,
          grid: { drawOnChartArea: false },
        },
      },
    },
  });
}

export function updateDeviceHealthUI(health) {
  if (!health) return;

  const badgeDesktop = document.getElementById("deviceStatusBadge");
  const textDesktop = document.getElementById("deviceStatusText");
  const lastUpdateText = document.getElementById("lastUpdateText");
  const badgeMobile = document.getElementById("deviceStatusBadgeMobile");

  const status = health.connection_status || "OFFLINE";
  const lastSeenShort = health.last_seen ? formatTimeShort(health.last_seen) : "Belum ada data";

  if (status === "ONLINE") {
    if (badgeDesktop) badgeDesktop.className = "hidden lg:inline-flex fc-tag fc-tag-segar fc-tabular min-h-[44px]";
    if (textDesktop) textDesktop.textContent = "ESP32 ONLINE";
    if (lastUpdateText) lastUpdateText.textContent = `Update ${lastSeenShort}`;
    if (badgeMobile) {
      badgeMobile.className = "lg:hidden fc-tag fc-tag-segar fc-tabular";
      badgeMobile.innerHTML = `<span class="w-2 h-2 rounded-sm bg-current" aria-hidden="true"></span><span>ONLINE</span>`;
    }
  } else if (status === "RECONNECTING") {
    if (badgeDesktop) badgeDesktop.className = "hidden lg:inline-flex fc-tag fc-tag-waspada fc-tabular min-h-[44px]";
    if (textDesktop) textDesktop.textContent = "MENYAMBUNG ULANG";
    if (lastUpdateText) lastUpdateText.textContent = `Terakhir ${lastSeenShort}`;
    if (badgeMobile) {
      badgeMobile.className = "lg:hidden fc-tag fc-tag-waspada fc-tabular";
      badgeMobile.innerHTML = `<span class="w-2 h-2 rounded-sm bg-current" aria-hidden="true"></span><span>RECONNECT</span>`;
    }
  } else {
    if (badgeDesktop) badgeDesktop.className = "hidden lg:inline-flex fc-tag fc-tag-neutral fc-tabular min-h-[44px]";
    if (textDesktop) textDesktop.textContent = "ESP32 OFFLINE";
    if (lastUpdateText)
      lastUpdateText.textContent = health.last_seen ? `Terakhir ${lastSeenShort}` : "Belum ada data";
    if (badgeMobile) {
      badgeMobile.className = "lg:hidden fc-tag fc-tag-neutral fc-tabular";
      badgeMobile.innerHTML = `<span class="w-2 h-2 rounded-sm bg-current" aria-hidden="true"></span><span>OFFLINE</span>`;
    }
  }

  const dhConnBadge = document.getElementById("dhConnectionBadge");
  if (dhConnBadge) {
    if (status === "ONLINE") {
      dhConnBadge.className = "fc-tag fc-tag-segar self-start sm:self-center";
      dhConnBadge.innerHTML = `<span class="w-2 h-2 rounded-sm bg-current" aria-hidden="true"></span>ONLINE`;
    } else if (status === "RECONNECTING") {
      dhConnBadge.className = "fc-tag fc-tag-waspada self-start sm:self-center";
      dhConnBadge.innerHTML = `<span class="w-2 h-2 rounded-sm bg-current" aria-hidden="true"></span>MENYAMBUNG ULANG`;
    } else {
      dhConnBadge.className = "fc-tag fc-tag-kritis self-start sm:self-center";
      dhConnBadge.innerHTML = `<span class="w-2 h-2 rounded-sm bg-current" aria-hidden="true"></span>OFFLINE`;
    }
  }

  const dhtMeta = sensorStatusBadge(health.dht22_status);
  const dsMeta = sensorStatusBadge(health.ds18b20_status);
  const dhDhtEl = document.getElementById("dhDhtStatus");
  const dhDsEl = document.getElementById("dhDsStatus");

  if (dhDhtEl) {
    dhDhtEl.className = dhtMeta.cls;
    dhDhtEl.textContent = dhtMeta.label;
  }
  if (dhDsEl) {
    dhDsEl.className = dsMeta.cls;
    dhDsEl.textContent = dsMeta.label;
  }

  const setTxt = (id, val) => {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  };

  setTxt("dhDeviceName", health.device_name || "FreshCheck ESP32 DevKit V1");
  setTxt("dhDeviceId", health.device_id || "-");
  setTxt(
    "dhFirmware",
    health.firmware_version ? `v${health.firmware_version}` : "Belum dilaporkan"
  );
  setTxt(
    "dhLastReceived",
    health.last_seen ? formatDateTime(health.last_seen) : "Belum ada data"
  );
  setTxt(
    "dhLastElapsed",
    health.last_seen
      ? `${formatElapsed(health.elapsed_since_last_seen_sec)} (Timeout: ${health.offline_timeout_sec}s)`
      : "Menunggu paket pertama dari ESP32"
  );

  const txMap = {
    SUCCESS: "Diterima Valid",
    SENSOR_ERROR: "Diterima (Sensor Error)",
    "NO DATA": "Belum Ada Transmisi",
  };
  setTxt("dhTxStatus", txMap[health.last_transmission_status] || health.last_transmission_status);
  const intervalStr = health.measured_interval_sec
    ? `${health.measured_interval_sec}s aktual (target ${health.expected_interval_sec}s)`
    : `Target ${health.expected_interval_sec}s`;
  setTxt("dhTxInterval", intervalStr);
  setTxt(
    "dhPacketStats",
    `${health.packets_received ?? 0} valid / ${health.packets_error ?? 0} error`
  );
  setTxt("dhRssiNote", health.wifi_rssi_note || "RSSI Wi-Fi belum dikirim oleh firmware.");

  const errWrap = document.getElementById("dhErrorBanner");
  const errText = document.getElementById("dhErrorMessage");
  if (errWrap && errText) {
    if (health.last_error_message) {
      errWrap.classList.remove("hidden");
      errText.textContent = health.last_error_message;
    } else {
      errWrap.classList.add("hidden");
    }
  }
}

export function updateModeBanner(mode) {
  const simBanner = document.getElementById("simulationModeBanner");
  const navModeBadge = document.getElementById("navModeBadge");
  const exportBtn = document.getElementById("dashboardExportCsvBtn");
  const historySubtitle = document.getElementById("historyTableSubtitle");
  const resetBtnLabel = document.getElementById("resetDataBtnLabel");

  if (mode === "simulation") {
    if (simBanner) simBanner.classList.remove("hidden");
    if (navModeBadge) {
      navModeBadge.textContent = "MODE SIMULASI";
      navModeBadge.className = "fc-tag fc-tag-sim";
    }
    if (exportBtn) exportBtn.setAttribute("href", "/api/export?mode=simulation");
    if (historySubtitle) {
      historySubtitle.textContent =
        "Menampilkan 15 data MODE SIMULASI terakhir (terpisah dari data LIVE, Peringatan, Analitik, dan Laporan).";
    }
    if (resetBtnLabel) resetBtnLabel.textContent = "Reset Simulasi";
  } else {
    if (simBanner) simBanner.classList.add("hidden");
    if (navModeBadge) {
      navModeBadge.textContent = "MODE LIVE";
      navModeBadge.className = "fc-tag fc-tag-segar";
    }
    if (exportBtn) exportBtn.setAttribute("href", "/api/export?mode=live");
    if (historySubtitle) {
      historySubtitle.textContent =
        "Menampilkan 15 data sensor LIVE terakhir dari SQLite. Klik Simulasi untuk mencoba demo terpisah.";
    }
    if (resetBtnLabel) resetBtnLabel.textContent = "Reset Data LIVE";
  }
}

export function updateMainBannerAndCards(latestPayload, mode) {
  const criticalAlert = document.getElementById("criticalAlertBanner");
  const banner = document.getElementById("mainStatusBanner");
  const iconBox = document.getElementById("statusIconBox");
  const statusText = document.getElementById("mainStatusText");
  const statusSubtext = document.getElementById("mainStatusSubtext");
  const scoreValue = document.getElementById("scoreValue");
  const scoreBar = document.getElementById("scoreProgressBar");
  const fruitPill = document.getElementById("fruitPill");
  const breakdownBox = document.getElementById("scoreBreakdownPills");

  const profile = latestPayload.data?.profil_buah || latestPayload.profil_buah;
  if (profile) {
    if (fruitPill) fruitPill.textContent = profile.nama;
    const setTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    setTxt("profileNameLabel", profile.nama);
    setTxt("profileTempIdeal", profile.suhu_ideal);
    setTxt("profileRhIdeal", profile.kelembapan_ideal);
    setTxt(
      "cardSuhuUdaraNote",
      `Ideal ${profile.suhu_min.toFixed(0)}-${profile.suhu_max.toFixed(0)} °C • Maks aman ${profile.suhu_maks_aman.toFixed(0)} °C`
    );
    setTxt(
      "cardKelembapanNote",
      `Rentang profil: ${profile.rh_min.toFixed(0)} - ${profile.rh_max.toFixed(0)}%`
    );
    setTxt(
      "cardSuhuBuahNote",
      `Batas aman ${profile.nama}: <= ${profile.suhu_maks_aman.toFixed(0)} °C`
    );
    setTxt(
      "cardSelisihNoteDefault",
      `Ambang selisih profil: > ${Number(profile.selisih_toleransi || 1.5).toFixed(1)} °C`
    );
  }

  if (!latestPayload.has_data || !latestPayload.data) {
    if (criticalAlert) criticalAlert.classList.add("hidden");
    banner.className = "fc-panel fc-verdict p-5 sm:p-6 space-y-5";
    iconBox.className = "w-16 h-16 rounded-xl fc-inset fc-text-secondary flex items-center justify-center shrink-0";
    iconBox.removeAttribute("style");
    statusText.textContent = "MENUNGGU DATA";
    statusText.className = "fc-text-primary text-3xl sm:text-4xl font-extrabold tracking-tight mt-1";
    statusText.removeAttribute("style");
    statusSubtext.textContent =
      mode === "simulation"
        ? "Belum ada data simulasi. Tekan tombol Segar, Waspada, atau Tidak Segar di bawah."
        : "Menunggu data LIVE dari ESP32 atau gunakan tombol Simulasi Data untuk demo terpisah.";
    scoreValue.textContent = "--";
    scoreBar.style.width = "0%";
    scoreBar.style.backgroundColor = "var(--border-control)";
    if (breakdownBox) breakdownBox.innerHTML = "";

    document.getElementById("cardSuhuUdara").textContent = "--";
    document.getElementById("cardKelembapan").textContent = "--";
    document.getElementById("cardSuhuBuah").textContent = "--";
    document.getElementById("cardSelisihSuhu").textContent = "--";
    const fermBadge = document.getElementById("fermentationBadge");
    fermBadge.textContent = "Menunggu";
    fermBadge.className = "fc-tag fc-tag-neutral";
    const aiLevel = document.getElementById("aiFermentationLevel");
    aiLevel.textContent = "Menunggu";
    aiLevel.className = "fc-tag fc-tag-neutral";
    document.getElementById("aiEstimasiSimpan").textContent = "--";
    document.getElementById("aiAnalisisKondisi").textContent =
      "Belum ada pembacaan sensor untuk dianalisis.";
    document.getElementById(
      "aiSaranList"
    ).innerHTML = `<li class="flex items-start gap-2 fc-text-secondary"><span class="mt-1.5 w-1.5 h-1.5 rounded-sm bg-current shrink-0" aria-hidden="true"></span><span>Kirim data dari ESP32 atau jalankan simulasi untuk melihat rekomendasi tindakan.</span></li>`;
    return;
  }

  const d = latestPayload.data;
  const status = d.status;
  const modeNote = mode === "simulation" ? " (Mode Simulasi)" : "";

  if (status === "SEGAR") {
    criticalAlert.classList.add("hidden");
    banner.className = "fc-panel fc-verdict fc-verdict-segar p-5 sm:p-6 space-y-5";
    iconBox.className = "w-16 h-16 rounded-xl flex items-center justify-center shrink-0";
    iconBox.setAttribute("style", "background-color: var(--brand); color: var(--brand-ink);");
    iconBox.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" /></svg>`;
    statusText.textContent = "SEGAR";
    statusText.className = "text-3xl sm:text-4xl font-extrabold tracking-tight mt-1";
    statusText.setAttribute("style", "color: var(--segar-ink);");
    statusSubtext.textContent = `Parameter lingkungan sesuai profil${modeNote}. Pembacaan terakhir: ${formatDateTime(d.timestamp)}.`;
    scoreBar.style.backgroundColor = "var(--segar-border)";
  } else if (status === "WASPADA") {
    criticalAlert.classList.add("hidden");
    banner.className = "fc-panel fc-verdict fc-verdict-waspada p-5 sm:p-6 space-y-5";
    iconBox.className = "w-16 h-16 rounded-xl flex items-center justify-center shrink-0";
    iconBox.setAttribute("style", "background-color: var(--waspada-btn-bg); color: var(--waspada-btn-ink);");
    iconBox.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>`;
    statusText.textContent = "WASPADA";
    statusText.className = "text-3xl sm:text-4xl font-extrabold tracking-tight mt-1";
    statusText.setAttribute("style", "color: var(--waspada-ink);");
    statusSubtext.textContent = `Parameter mulai menyimpang dari rentang ideal${modeNote}. Lakukan inspeksi fisik atau sesuaikan suhu ruang.`;
    scoreBar.style.backgroundColor = "var(--waspada-btn-bg)";
  } else {
    if (mode === "live") {
      criticalAlert.classList.remove("hidden");
    } else {
      criticalAlert.classList.add("hidden");
    }
    banner.className = "fc-panel fc-verdict fc-verdict-kritis p-5 sm:p-6 space-y-5";
    iconBox.className = "w-16 h-16 rounded-xl flex items-center justify-center shrink-0";
    iconBox.setAttribute("style", "background-color: var(--kritis-btn-bg); color: var(--kritis-btn-ink);");
    iconBox.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="w-8 h-8" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>`;
    statusText.textContent = "TIDAK SEGAR";
    statusText.className = "text-3xl sm:text-4xl font-extrabold tracking-tight mt-1";
    statusText.setAttribute("style", "color: var(--kritis-ink);");
    statusSubtext.textContent = `Kondisi kritis terdeteksi${modeNote}. Segera periksa fisik buah dan pisahkan buah yang mengalami kerusakan.`;
    scoreBar.style.backgroundColor = "var(--kritis-btn-bg)";
  }

  scoreValue.textContent = d.skor;
  scoreBar.style.width = `${Math.max(0, Math.min(100, d.skor))}%`;

  if (breakdownBox && d.score_breakdown) {
    const b = d.score_breakdown;
    breakdownBox.innerHTML = `
      <span class="fc-tag fc-tag-neutral">Udara: -${b.penalti_suhu_udara}</span>
      <span class="fc-tag fc-tag-neutral">Buah: -${b.penalti_suhu_buah}</span>
      <span class="fc-tag fc-tag-neutral">RH: -${b.penalti_kelembapan}</span>
      <span class="fc-tag fc-tag-neutral">Selisih &Delta;T: -${b.penalti_selisih_suhu}</span>
    `;
  }

  document.getElementById("cardSuhuUdara").textContent = Number(d.suhu_udara).toFixed(1);
  document.getElementById("cardKelembapan").textContent = Number(d.kelembapan).toFixed(1);
  document.getElementById("cardSuhuBuah").textContent = Number(d.suhu_buah).toFixed(1);

  const selisih = Number(d.selisih_suhu);
  const selisihSign = selisih > 0 ? `+${selisih.toFixed(2)}` : selisih.toFixed(2);
  document.getElementById("cardSelisihSuhu").textContent = selisihSign;

  const tol = Number(profile?.selisih_toleransi || 1.5);
  const cardSelisihBox = document.getElementById("cardSelisihBox");
  const fermBadge = document.getElementById("fermentationBadge");
  const cardSelisihNote = document.getElementById("cardSelisihNote");

  if (d.anomali_suhu || d.anomali_fermentasi) {
    cardSelisihBox.className = "fc-inset p-4 transition-colors duration-150";
    cardSelisihBox.setAttribute("style", "background-color: var(--kritis-bg); border-color: var(--kritis-btn-bg);");
    fermBadge.textContent = `Anomali > ${tol.toFixed(1)} °C`;
    fermBadge.className = "fc-tag fc-tag-kritis-solid";
    cardSelisihNote.textContent =
      "Peningkatan termal melampaui ambang profil; perlu verifikasi fisik.";
    cardSelisihNote.className = "text-xs font-semibold mt-2";
    cardSelisihNote.setAttribute("style", "color: var(--kritis-ink);");
  } else if (selisih > Math.max(0.6, tol * 0.55)) {
    cardSelisihBox.className = "fc-inset p-4 transition-colors duration-150";
    cardSelisihBox.setAttribute("style", "background-color: var(--waspada-bg); border-color: var(--waspada-ink);");
    fermBadge.textContent = "Peningkatan Ringan";
    fermBadge.className = "fc-tag fc-tag-waspada";
    cardSelisihNote.textContent = "Selisih suhu mulai meningkat, tetap pantau berkala.";
    cardSelisihNote.className = "text-xs font-semibold mt-2";
    cardSelisihNote.setAttribute("style", "color: var(--waspada-ink);");
  } else {
    cardSelisihBox.className = "fc-inset p-4 transition-colors duration-150";
    cardSelisihBox.removeAttribute("style");
    fermBadge.textContent = "Normal";
    fermBadge.className = "fc-tag fc-tag-segar";
    cardSelisihNote.textContent = `Selisih suhu dalam batas toleransi (<= ${tol.toFixed(1)} °C).`;
    cardSelisihNote.className = "text-xs fc-text-secondary mt-2";
    cardSelisihNote.removeAttribute("style");
  }

  const aiFermLevel = document.getElementById("aiFermentationLevel");
  aiFermLevel.textContent = d.level_anomali_suhu || d.level_fermentasi || "Normal";
  aiFermLevel.className =
    d.anomali_suhu || d.anomali_fermentasi ? "fc-tag fc-tag-kritis" : "fc-tag fc-tag-segar";

  document.getElementById("aiEstimasiSimpan").textContent = d.estimasi_simpan || "-";
  document.getElementById("aiAnalisisKondisi").textContent =
    d.analisis_kondisi || d.rekomendasi || "-";

  if (d.disclaimer) {
    const discEl = document.getElementById("aiDisclaimerText");
    if (discEl) discEl.textContent = d.disclaimer;
  }

  const saranList = document.getElementById("aiSaranList");
  const actions =
    Array.isArray(d.saran_tindakan) && d.saran_tindakan.length > 0
      ? d.saran_tindakan
      : [d.rekomendasi];

  saranList.innerHTML = actions
    .map(
      (item) => `
      <li class="fc-inset flex items-start gap-2.5 px-3 py-2">
        <span class="mt-1.5 w-2 h-2 rounded-sm shrink-0" style="background-color: var(--brand);" aria-hidden="true"></span>
        <span class="fc-text-primary leading-snug">${escapeHtml(item)}</span>
      </li>`
    )
    .join("");
}

export function updateChartAndTable(historyRows, mode) {
  if (sensorChart) {
    const chronological = [...historyRows].reverse();
    sensorChart.data.labels = chronological.map((r) => formatTimeShort(r.timestamp));
    sensorChart.data.datasets[0].data = chronological.map((r) => r.suhu_udara);
    sensorChart.data.datasets[1].data = chronological.map((r) => r.suhu_buah);
    sensorChart.data.datasets[2].data = chronological.map((r) => r.kelembapan);
    sensorChart.update("none");
  }

  const tbody = document.getElementById("historyTableBody");
  if (!tbody) return;

  const tableRows = historyRows.slice(0, 15);
  if (tableRows.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" class="py-8 px-4 text-center fc-text-secondary">
          ${
            mode === "simulation"
              ? "Belum ada data simulasi. Tekan tombol Segar, Waspada, atau Tidak Segar."
              : "Belum ada riwayat pembacaan sensor LIVE dari ESP32."
          }
        </td>
      </tr>`;
    return;
  }

  tbody.innerHTML = tableRows
    .map((row) => {
      const badgeClass = statusBadgeClass(row.status);
      const selisihVal = Number(row.selisih_suhu);
      const selisihStr =
        selisihVal > 0 ? `+${selisihVal.toFixed(2)} °C` : `${selisihVal.toFixed(2)} °C`;
      const selisihStyle = selisihVal > 1.5 ? 'style="color: var(--kritis-ink); font-weight: 700;"' : "";

      return `
        <tr class="transition-colors">
          <td class="py-3 px-4 text-xs font-medium fc-text-secondary whitespace-nowrap">${formatDateTime(row.timestamp)}</td>
          <td class="py-3 px-4 font-semibold fc-text-primary whitespace-nowrap">${Number(row.suhu_udara).toFixed(1)} °C</td>
          <td class="py-3 px-4 font-semibold fc-text-primary whitespace-nowrap">${Number(row.kelembapan).toFixed(1)} %</td>
          <td class="py-3 px-4 font-semibold fc-text-primary whitespace-nowrap">${Number(row.suhu_buah).toFixed(1)} °C</td>
          <td class="py-3 px-4 whitespace-nowrap fc-text-primary" ${selisihStyle}>${selisihStr}</td>
          <td class="py-3 px-4 font-extrabold fc-text-primary whitespace-nowrap">${row.skor}%</td>
          <td class="py-3 px-4 whitespace-nowrap">
            <span class="${badgeClass}">
              ${escapeHtml(row.status)}
            </span>
          </td>
          <td class="py-3 px-4 text-xs fc-text-secondary">${escapeHtml(row.estimasi_simpan)}</td>
        </tr>`;
    })
    .join("");
}
