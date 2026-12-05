const REFRESH_INTERVAL_MS = 2000;
const ONLINE_THRESHOLD_SEC = 10;

let selectedFruit = localStorage.getItem("freshcheck_fruit") || "umum";
let sensorChart = null;
let isFetching = false;

const fruitSelect = document.getElementById("fruitSelect");
if (fruitSelect) {
  fruitSelect.value = selectedFruit;
  fruitSelect.addEventListener("change", async (e) => {
    selectedFruit = e.target.value;
    localStorage.setItem("freshcheck_fruit", selectedFruit);
    await fetchDashboardData();
    showToast(`Profil buah diubah ke ${fruitSelect.options[fruitSelect.selectedIndex].text}.`, "info");
  });
}

function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  if (!container) return;

  const colors = {
    success: "bg-emerald-600 text-white border-emerald-500",
    warning: "bg-amber-500 text-white border-amber-400",
    error: "bg-red-600 text-white border-red-500",
    info: "bg-slate-900 text-white border-slate-700",
  };

  const toast = document.createElement("div");
  toast.className = `px-4 py-3 rounded-xl shadow-lg border text-xs sm:text-sm font-semibold transition-all duration-300 ${colors[type] || colors.info}`;
  toast.textContent = message;
  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add("opacity-0", "translate-y-2");
    setTimeout(() => toast.remove(), 300);
  }, 3000);
}

function formatTimeShort(isoStr) {
  if (!isoStr) return "-";
  const date = new Date(isoStr);
  if (Number.isNaN(date.getTime())) return isoStr;
  return date.toLocaleTimeString("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function formatDateTime(isoStr) {
  if (!isoStr) return "-";
  const date = new Date(isoStr);
  if (Number.isNaN(date.getTime())) return isoStr;
  return date.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

function initChart() {
  const ctx = document.getElementById("sensorChart");
  if (!ctx) return;

  sensorChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "Suhu Udara (°C)",
          data: [],
          borderColor: "#f97316",
          backgroundColor: "rgba(249, 115, 22, 0.10)",
          borderWidth: 2.5,
          tension: 0.32,
          pointRadius: 3,
          yAxisID: "y",
        },
        {
          label: "Suhu Buah (°C)",
          data: [],
          borderColor: "#ef4444",
          backgroundColor: "rgba(239, 68, 68, 0.10)",
          borderWidth: 2.5,
          tension: 0.32,
          pointRadius: 3,
          yAxisID: "y",
        },
        {
          label: "Kelembapan (%)",
          data: [],
          borderColor: "#0ea5e9",
          backgroundColor: "rgba(14, 165, 233, 0.10)",
          borderWidth: 2,
          borderDash: [5, 4],
          tension: 0.32,
          pointRadius: 2.5,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: {
        mode: "index",
        intersect: false,
      },
      plugins: {
        legend: {
          position: "top",
          labels: {
            usePointStyle: true,
            boxWidth: 8,
            font: { size: 12, weight: "600" },
          },
        },
        tooltip: {
          padding: 10,
          cornerRadius: 10,
        },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 8, font: { size: 11 } },
        },
        y: {
          type: "linear",
          position: "left",
          title: { display: true, text: "Suhu (°C)", font: { size: 11, weight: "600" } },
          suggestedMin: 15,
          suggestedMax: 40,
          grid: { color: "rgba(148, 163, 184, 0.15)" },
        },
        y1: {
          type: "linear",
          position: "right",
          title: { display: true, text: "Kelembapan (%)", font: { size: 11, weight: "600" } },
          min: 0,
          max: 100,
          grid: { drawOnChartArea: false },
        },
      },
    },
  });
}

function updateDeviceConnectionBadge(hasData, latestTimestamp, serverTime) {
  const badgeDesktop = document.getElementById("deviceStatusBadge");
  const dotDesktop = document.getElementById("deviceStatusDot");
  const textDesktop = document.getElementById("deviceStatusText");
  const lastUpdateText = document.getElementById("lastUpdateText");
  const badgeMobile = document.getElementById("deviceStatusBadgeMobile");

  let isOnline = false;
  if (hasData && latestTimestamp && serverTime) {
    const diffSec = (new Date(serverTime).getTime() - new Date(latestTimestamp).getTime()) / 1000;
    isOnline = diffSec <= ONLINE_THRESHOLD_SEC;
  }

  if (isOnline) {
    badgeDesktop.className = "hidden md:inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200";
    dotDesktop.className = "w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse";
    textDesktop.textContent = "Alat Online";
    lastUpdateText.textContent = `Update ${formatTimeShort(latestTimestamp)}`;

    badgeMobile.className = "md:hidden inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200";
    badgeMobile.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span><span>Online</span>`;
  } else {
    badgeDesktop.className = "hidden md:inline-flex items-center gap-2 px-3 py-1.5 rounded-xl text-xs font-semibold bg-slate-100 text-slate-600 border border-slate-200";
    dotDesktop.className = "w-2.5 h-2.5 rounded-full bg-slate-400";
    textDesktop.textContent = "Alat Offline";
    lastUpdateText.textContent = hasData ? `Terakhir ${formatTimeShort(latestTimestamp)}` : "Belum ada data";

    badgeMobile.className = "md:hidden inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-600 border border-slate-200";
    badgeMobile.innerHTML = `<span class="w-2 h-2 rounded-full bg-slate-400"></span><span>Offline</span>`;
  }
}

function updateMainBannerAndCards(latestPayload) {
  const criticalAlert = document.getElementById("criticalAlertBanner");
  const banner = document.getElementById("mainStatusBanner");
  const iconBox = document.getElementById("statusIconBox");
  const statusText = document.getElementById("mainStatusText");
  const statusSubtext = document.getElementById("mainStatusSubtext");
  const scoreValue = document.getElementById("scoreValue");
  const scoreBar = document.getElementById("scoreProgressBar");
  const fruitPill = document.getElementById("fruitPill");

  const profile = latestPayload.data?.profil_buah || latestPayload.profil_buah;
  if (profile) {
    fruitPill.textContent = profile.nama;
    document.getElementById("profileNameLabel").textContent = profile.nama;
    document.getElementById("profileTempIdeal").textContent = profile.suhu_ideal;
    document.getElementById("profileRhIdeal").textContent = profile.kelembapan_ideal;
  }

  if (!latestPayload.has_data || !latestPayload.data) {
    criticalAlert.classList.add("hidden");
    banner.className = "rounded-2xl bg-white border border-slate-200 shadow-sm p-5 sm:p-6 transition-colors duration-300";
    iconBox.className = "w-16 h-16 rounded-2xl bg-slate-100 text-slate-500 flex items-center justify-center shrink-0";
    statusText.textContent = "MENUNGGU DATA";
    statusText.className = "text-3xl sm:text-4xl font-extrabold tracking-tight text-slate-800 mt-1";
    statusSubtext.textContent = "Hubungkan ESP32 ke server atau tekan tombol Simulasi Data untuk memulai monitoring.";
    scoreValue.textContent = "--";
    scoreBar.style.width = "0%";
    scoreBar.className = "h-full rounded-full bg-slate-400 transition-all duration-500";

    document.getElementById("cardSuhuUdara").textContent = "--";
    document.getElementById("cardKelembapan").textContent = "--";
    document.getElementById("cardSuhuBuah").textContent = "--";
    document.getElementById("cardSelisihSuhu").textContent = "--";
    document.getElementById("fermentationBadge").textContent = "Menunggu";
    document.getElementById("fermentationBadge").className = "px-2 py-0.5 rounded-md text-[11px] font-semibold bg-slate-100 text-slate-600 border border-slate-200";
    document.getElementById("aiFermentationLevel").textContent = "Menunggu";
    document.getElementById("aiEstimasiSimpan").textContent = "--";
    document.getElementById("aiAnalisisKondisi").textContent = "Belum ada pembacaan sensor untuk dianalisis.";
    document.getElementById("aiSaranList").innerHTML = `<li class="flex items-start gap-2 text-slate-500"><span class="mt-1.5 w-1.5 h-1.5 rounded-full bg-slate-400 shrink-0"></span><span>Kirim data dari ESP32 atau jalankan simulasi untuk melihat rekomendasi tindakan.</span></li>`;
    return;
  }

  const d = latestPayload.data;
  const status = d.status;

  if (status === "SEGAR") {
    criticalAlert.classList.add("hidden");
    banner.className = "rounded-2xl bg-emerald-50/70 border border-emerald-200 shadow-sm p-5 sm:p-6 transition-colors duration-300";
    iconBox.className = "w-16 h-16 rounded-2xl bg-emerald-600 text-white flex items-center justify-center shrink-0 shadow-sm";
    iconBox.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="w-9 h-9" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2"><path stroke-linecap="round" stroke-linejoin="round" d="M5 13l4 4L19 7" /></svg>`;
    statusText.textContent = "SEGAR";
    statusText.className = "text-3xl sm:text-4xl font-extrabold tracking-tight text-emerald-700 mt-1";
    statusSubtext.textContent = `Kualitas buah baik (LED Hijau aktif). Pembacaan terakhir pada ${formatDateTime(d.timestamp)}.`;
    scoreBar.className = "h-full rounded-full bg-emerald-500 transition-all duration-500";
  } else if (status === "WASPADA") {
    criticalAlert.classList.add("hidden");
    banner.className = "rounded-2xl bg-amber-50/80 border border-amber-300 shadow-sm p-5 sm:p-6 transition-colors duration-300";
    iconBox.className = "w-16 h-16 rounded-2xl bg-amber-500 text-white flex items-center justify-center shrink-0 shadow-sm";
    iconBox.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="w-9 h-9" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>`;
    statusText.textContent = "WASPADA";
    statusText.className = "text-3xl sm:text-4xl font-extrabold tracking-tight text-amber-700 mt-1";
    statusSubtext.textContent = `Kesegaran mulai menurun (LED Kuning aktif). Perlu penyesuaian suhu atau segera konsumsi.`;
    scoreBar.className = "h-full rounded-full bg-amber-500 transition-all duration-500";
  } else {
    criticalAlert.classList.remove("hidden");
    banner.className = "rounded-2xl bg-red-50/85 border border-red-300 shadow-sm p-5 sm:p-6 transition-colors duration-300";
    iconBox.className = "w-16 h-16 rounded-2xl bg-red-600 text-white flex items-center justify-center shrink-0 shadow-sm";
    iconBox.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="w-9 h-9" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.2"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" /></svg>`;
    statusText.textContent = "TIDAK SEGAR";
    statusText.className = "text-3xl sm:text-4xl font-extrabold tracking-tight text-red-700 mt-1";
    statusSubtext.textContent = `Kondisi kritis terdeteksi (LED Merah & Buzzer 4000 Hz aktif). Segera pisahkan buah!`;
    scoreBar.className = "h-full rounded-full bg-red-600 transition-all duration-500";
  }

  scoreValue.textContent = d.skor;
  scoreBar.style.width = `${Math.max(0, Math.min(100, d.skor))}%`;

  document.getElementById("cardSuhuUdara").textContent = Number(d.suhu_udara).toFixed(1);
  document.getElementById("cardKelembapan").textContent = Number(d.kelembapan).toFixed(1);
  document.getElementById("cardSuhuBuah").textContent = Number(d.suhu_buah).toFixed(1);

  const selisih = Number(d.selisih_suhu);
  const selisihSign = selisih > 0 ? `+${selisih.toFixed(2)}` : selisih.toFixed(2);
  document.getElementById("cardSelisihSuhu").textContent = selisihSign;

  const cardSelisihBox = document.getElementById("cardSelisihBox");
  const fermBadge = document.getElementById("fermentationBadge");
  const cardSelisihNote = document.getElementById("cardSelisihNote");

  if (d.anomali_fermentasi) {
    cardSelisihBox.className = "rounded-2xl bg-red-50/70 border border-red-300 p-5 shadow-sm transition-shadow";
    fermBadge.textContent = "Anomali > 1.5 °C";
    fermBadge.className = "px-2 py-0.5 rounded-md text-[11px] font-bold bg-red-600 text-white";
    cardSelisihNote.textContent = "Panas fermentasi/respirasi berlebih terdeteksi!";
    cardSelisihNote.className = "text-xs font-semibold text-red-700 mt-2";
  } else if (selisih > 0.8) {
    cardSelisihBox.className = "rounded-2xl bg-amber-50/60 border border-amber-200 p-5 shadow-sm transition-shadow";
    fermBadge.textContent = "Pemanasan Ringan";
    fermBadge.className = "px-2 py-0.5 rounded-md text-[11px] font-semibold bg-amber-100 text-amber-800 border border-amber-200";
    cardSelisihNote.textContent = "Selisih mulai meningkat, tetap pantau berkala.";
    cardSelisihNote.className = "text-xs text-amber-700 mt-2";
  } else {
    cardSelisihBox.className = "rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:shadow-md transition-shadow";
    fermBadge.textContent = "Normal";
    fermBadge.className = "px-2 py-0.5 rounded-md text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200";
    cardSelisihNote.textContent = "Tidak ada indikasi panas fermentasi (> 1.5 °C).";
    cardSelisihNote.className = "text-xs text-slate-500 mt-2";
  }

  const aiFermLevel = document.getElementById("aiFermentationLevel");
  aiFermLevel.textContent = d.level_fermentasi || "Normal";
  aiFermLevel.className = d.anomali_fermentasi
    ? "px-2.5 py-1 rounded-lg text-xs font-bold bg-red-100 text-red-700 border border-red-200"
    : "px-2.5 py-1 rounded-lg text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200";

  document.getElementById("aiEstimasiSimpan").textContent = d.estimasi_simpan || "-";
  document.getElementById("aiAnalisisKondisi").textContent = d.analisis_kondisi || d.rekomendasi || "-";

  const saranList = document.getElementById("aiSaranList");
  const actions = Array.isArray(d.saran_tindakan) && d.saran_tindakan.length > 0
    ? d.saran_tindakan
    : [d.rekomendasi];

  saranList.innerHTML = actions
    .map(
      (item) => `
      <li class="flex items-start gap-2.5 bg-slate-50/80 border border-slate-200/70 rounded-xl px-3 py-2">
        <span class="mt-1.5 w-2 h-2 rounded-full bg-indigo-500 shrink-0"></span>
        <span class="text-slate-700 leading-snug">${escapeHtml(item)}</span>
      </li>`
    )
    .join("");
}

function updateChartAndTable(historyRows) {
  if (sensorChart) {
    const chronological = [...historyRows].reverse();
    sensorChart.data.labels = chronological.map((r) => formatTimeShort(r.timestamp));
    sensorChart.data.datasets[0].data = chronological.map((r) => r.suhu_udara);
    sensorChart.data.datasets[1].data = chronological.map((r) => r.suhu_buah);
    sensorChart.data.datasets[2].data = chronological.map((r) => r.kelembapan);
    sensorChart.update("none");
  }

  const tbody = document.getElementById("historyTableBody");
  const tableRows = historyRows.slice(0, 15);
  if (tableRows.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" class="py-8 px-4 text-center text-slate-400">
          Belum ada riwayat pembacaan sensor.
        </td>
      </tr>`;
    return;
  }

  tbody.innerHTML = tableRows
    .map((row) => {
      const badgeClass =
        row.status === "SEGAR"
          ? "bg-emerald-50 text-emerald-700 border-emerald-200"
          : row.status === "WASPADA"
          ? "bg-amber-50 text-amber-700 border-amber-200"
          : "bg-red-50 text-red-700 border-red-200";

      const selisihVal = Number(row.selisih_suhu);
      const selisihStr = selisihVal > 0 ? `+${selisihVal.toFixed(2)} °C` : `${selisihVal.toFixed(2)} °C`;
      const selisihClass = selisihVal > 1.5 ? "text-red-600 font-bold" : "text-slate-700";

      return `
        <tr class="hover:bg-slate-50/90 transition-colors">
          <td class="py-3 px-4 text-xs font-medium text-slate-600 whitespace-nowrap">${formatDateTime(row.timestamp)}</td>
          <td class="py-3 px-4 font-semibold text-slate-800 whitespace-nowrap">${Number(row.suhu_udara).toFixed(1)} °C</td>
          <td class="py-3 px-4 font-semibold text-slate-800 whitespace-nowrap">${Number(row.kelembapan).toFixed(1)} %</td>
          <td class="py-3 px-4 font-semibold text-slate-800 whitespace-nowrap">${Number(row.suhu_buah).toFixed(1)} °C</td>
          <td class="py-3 px-4 whitespace-nowrap ${selisihClass}">${selisihStr}</td>
          <td class="py-3 px-4 font-extrabold text-slate-900 whitespace-nowrap">${row.skor}%</td>
          <td class="py-3 px-4 whitespace-nowrap">
            <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold border ${badgeClass}">
              ${escapeHtml(row.status)}
            </span>
          </td>
          <td class="py-3 px-4 text-xs text-slate-600">${escapeHtml(row.estimasi_simpan)}</td>
        </tr>`;
    })
    .join("");
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

async function fetchDashboardData() {
  if (isFetching) return;
  isFetching = true;
  try {
    const [latestRes, historyRes] = await Promise.all([
      fetch(`/api/latest?fruit=${encodeURIComponent(selectedFruit)}`),
      fetch("/api/history?limit=30"),
    ]);

    if (!latestRes.ok || !historyRes.ok) {
      throw new Error("Gagal mengambil data dari server.");
    }

    const latestPayload = await latestRes.json();
    const historyPayload = await historyRes.json();

    updateDeviceConnectionBadge(
      latestPayload.has_data,
      latestPayload.data?.timestamp,
      latestPayload.server_time
    );
    updateMainBannerAndCards(latestPayload);
    updateChartAndTable(historyPayload.data || []);
  } catch (err) {
    console.error("Kesalahan polling dashboard:", err);
  } finally {
    isFetching = false;
  }
}

async function simulateData(kondisi) {
  try {
    const res = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kondisi,
        jenis_buah: selectedFruit,
      }),
    });
    if (!res.ok) throw new Error("Gagal mengirim simulasi.");
    const payload = await res.json();
    await fetchDashboardData();
    const statusLabel = payload.data?.status || kondisi.toUpperCase();
    showToast(`Simulasi ${statusLabel} berhasil ditambahkan (Skor ${payload.data?.skor}%).`, "success");
  } catch (err) {
    showToast("Gagal membuat data simulasi.", "error");
  }
}

async function resetHistory() {
  if (!confirm("Yakin ingin menghapus seluruh riwayat data sensor? Tindakan ini tidak dapat dibatalkan.")) {
    return;
  }
  try {
    const res = await fetch("/api/history", { method: "DELETE" });
    if (!res.ok) throw new Error("Gagal mereset data.");
    await fetchDashboardData();
    showToast("Seluruh riwayat data sensor berhasil direset.", "warning");
  } catch (err) {
    showToast("Terjadi kesalahan saat mereset data.", "error");
  }
}

document.addEventListener("DOMContentLoaded", () => {
  initChart();
  fetchDashboardData();
  setInterval(fetchDashboardData, REFRESH_INTERVAL_MS);
});
