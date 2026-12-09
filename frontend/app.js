import { api } from "./js/api.js";
import { initAlertsView, loadAlerts, updateAlertNavBadge } from "./js/alerts.js";
import {
  applyAnalyticsChartTheme,
  initAnalyticsView,
  loadAnalytics,
} from "./js/analytics.js";
import {
  applyDashboardChartTheme,
  initRealtimeChart,
  updateChartAndTable,
  updateDeviceHealthUI,
  updateMainBannerAndCards,
  updateModeBanner,
} from "./js/dashboard.js";
import { initProfilesView, loadProfiles } from "./js/profiles.js";
import {
  applyReportChartTheme,
  initReportsView,
  loadReportPreview,
} from "./js/reports.js";
import {
  initConfirmModal,
  initThemeToggle,
  openConfirmModal,
  showToast,
} from "./js/ui.js";

const SSE_HEARTBEAT_MS = 2500;
const FALLBACK_POLL_MS = 1000;
const TAB_ORDER = ["dashboard", "analytics", "profiles", "alerts", "reports"];
const VALID_TABS = new Set(TAB_ORDER);

let currentTab = "dashboard";
let currentMode = "live"; // 'live' | 'simulation'
let activeFruitId = "umum";
let isFetching = false;
let pendingFetch = false;
let hasLoadedOnce = false;
let sseConnected = false;
let backgroundTimer = null;

function setDashboardError(message) {
  const errBanner = document.getElementById("dashboardErrorBanner");
  const errText = document.getElementById("dashboardErrorText");
  if (!errBanner || !errText) return;
  if (message) {
    errText.textContent = message;
    errBanner.classList.remove("hidden");
  } else {
    errBanner.classList.add("hidden");
  }
}

async function fetchDashboardData() {
  if (isFetching) {
    pendingFetch = true;
    return;
  }
  isFetching = true;

  const loadingBanner = document.getElementById("dashboardLoadingBanner");
  if (!hasLoadedOnce && loadingBanner) {
    loadingBanner.classList.remove("hidden");
  }

  try {
    const [latestPayload, historyPayload] = await Promise.all([
      api.getLatest(activeFruitId, currentMode),
      api.getHistory(30, currentMode),
    ]);

    if (latestPayload.active_fruit_id) {
      activeFruitId = latestPayload.active_fruit_id;
    }

    hasLoadedOnce = true;
    setDashboardError(null);
    updateModeBanner(currentMode);
    updateDeviceHealthUI(latestPayload.device_health);
    updateAlertNavBadge(latestPayload.alert_counts);
    updateMainBannerAndCards(latestPayload, currentMode);
    updateChartAndTable(historyPayload.data || [], currentMode);
  } catch (err) {
    console.error("Kesalahan polling dashboard:", err);
    setDashboardError(
      err.message || "Gagal mengambil data terbaru dari server FastAPI."
    );
  } finally {
    if (loadingBanner) loadingBanner.classList.add("hidden");
    isFetching = false;
    if (pendingFetch) {
      pendingFetch = false;
      fetchDashboardData();
    }
  }
}

function setRealtimeBadge(connected) {
  sseConnected = connected;
  const badge = document.getElementById("realtimeModeBadge");
  const textEl = document.getElementById("realtimeModeBadgeText");
  if (!badge || !textEl) return;

  if (connected) {
    badge.className = "fc-tag fc-tag-segar self-start sm:self-center";
    textEl.textContent = "Real-Time Push";
  } else {
    badge.className = "fc-tag fc-tag-waspada self-start sm:self-center";
    textEl.textContent = "Polling 1s";
  }
  scheduleBackgroundSync();
}

function scheduleBackgroundSync() {
  if (backgroundTimer) clearInterval(backgroundTimer);
  const interval = sseConnected ? SSE_HEARTBEAT_MS : FALLBACK_POLL_MS;
  backgroundTimer = setInterval(() => {
    if (currentTab === "dashboard") {
      fetchDashboardData();
    } else {
      api
        .getLatest(activeFruitId, currentMode)
        .then((res) => {
          setDashboardError(null);
          updateDeviceHealthUI(res.device_health);
          updateAlertNavBadge(res.alert_counts);
        })
        .catch(() => {});
    }
  }, interval);
}

function notifyNewAlerts(newAlerts) {
  if (!Array.isArray(newAlerts) || newAlerts.length === 0) return;
  const rank = { CRITICAL: 4, HIGH: 3, MEDIUM: 2, LOW: 1 };
  const top = [...newAlerts].sort(
    (a, b) => (rank[b.priority] || 0) - (rank[a.priority] || 0)
  )[0];
  if (!top) return;

  const toastType =
    top.priority === "CRITICAL" ? "error" : top.priority === "LOW" ? "info" : "warning";
  showToast(`Peringatan Baru (${top.priority}): ${top.description}`, toastType);
}

function initRealtimeStream() {
  if (typeof EventSource === "undefined") {
    setRealtimeBadge(false);
    return;
  }

  const stream = new EventSource("/api/stream");

  stream.onopen = () => {
    setRealtimeBadge(true);
  };

  stream.onerror = () => {
    setRealtimeBadge(false);
  };

  stream.addEventListener("sensor_update", (e) => {
    setRealtimeBadge(true);
    let data = null;
    try {
      data = JSON.parse(e.data);
    } catch {
      data = null;
    }

    if (data?.new_alerts?.length) {
      notifyNewAlerts(data.new_alerts);
    }

    if (currentTab === "dashboard" && currentMode === "live") {
      fetchDashboardData();
    } else if (currentTab === "alerts") {
      loadAlerts();
      api.getDeviceStatus().then(updateDeviceHealthUI).catch(() => {});
    } else {
      api
        .getLatest(activeFruitId, currentMode)
        .then((res) => {
          updateDeviceHealthUI(res.device_health);
          updateAlertNavBadge(res.alert_counts);
        })
        .catch(() => {});
    }
  });

  stream.addEventListener("device_update", () => {
    if (currentTab === "dashboard") {
      fetchDashboardData();
    } else if (currentTab === "alerts") {
      loadAlerts();
      api.getDeviceStatus().then(updateDeviceHealthUI).catch(() => {});
    } else {
      api.getDeviceStatus().then(updateDeviceHealthUI).catch(() => {});
    }
  });

  stream.addEventListener("alerts_update", () => {
    if (currentTab === "alerts") {
      loadAlerts();
    } else {
      api
        .getLatest(activeFruitId, currentMode)
        .then((res) => updateAlertNavBadge(res.alert_counts))
        .catch(() => {});
    }
  });

  stream.addEventListener("profile_update", async () => {
    const state = await loadProfiles();
    if (state?.activeFruitId) activeFruitId = state.activeFruitId;
    if (currentTab === "dashboard") fetchDashboardData();
  });

  stream.addEventListener("simulation_update", () => {
    if (currentTab === "dashboard" && currentMode === "simulation") {
      fetchDashboardData();
    }
  });
}

function switchTab(tabName, updateHash = true) {
  const target = VALID_TABS.has(tabName) ? tabName : "dashboard";
  currentTab = target;

  if (updateHash && window.location.hash !== `#${target}`) {
    window.history.replaceState(null, "", `#${target}`);
  }

  document.querySelectorAll("[data-tab-panel]").forEach((panel) => {
    if (panel.getAttribute("data-tab-panel") === target) {
      panel.classList.remove("hidden");
    } else {
      panel.classList.add("hidden");
    }
  });

  document.querySelectorAll("[data-tab-btn]").forEach((btn) => {
    const isCurrent = btn.getAttribute("data-tab-btn") === target;
    btn.setAttribute("aria-selected", isCurrent ? "true" : "false");
    btn.setAttribute("tabindex", isCurrent ? "0" : "-1");
  });

  if (target === "dashboard") {
    fetchDashboardData();
  } else if (target === "analytics") {
    loadAnalytics();
  } else if (target === "profiles") {
    loadProfiles();
  } else if (target === "alerts") {
    loadAlerts();
  } else if (target === "reports") {
    loadReportPreview();
  }
}

async function simulateData(kondisi) {
  try {
    currentMode = "simulation";
    const payload = await api.simulate(kondisi, activeFruitId);
    await fetchDashboardData();
    const statusLabel = payload.data?.status || kondisi.toUpperCase();
    showToast(
      `Mode Simulasi: Data ${statusLabel} ditambahkan (Skor ${payload.data?.skor}%). Data LIVE tetap aman.`,
      "info"
    );
  } catch (err) {
    showToast(err.message || "Gagal membuat data simulasi.", "error");
  }
}

async function switchToLiveMode() {
  currentMode = "live";
  await fetchDashboardData();
  showToast("Kembali ke Mode LIVE (menampilkan data aktual ESP32).", "success");
}

function resetHistory() {
  const isSim = currentMode === "simulation";
  openConfirmModal({
    title: isSim ? "Reset Data Simulasi?" : "Reset Riwayat Data LIVE?",
    message: isSim
      ? "Seluruh data pada Mode Simulasi akan dihapus. Data sensor LIVE tetap aman."
      : "Seluruh riwayat pembacaan sensor LIVE pada SQLite akan dihapus permanen.",
    confirmText: isSim ? "Hapus Data Simulasi" : "Hapus Data LIVE",
    variant: "danger",
    onConfirm: async () => {
      try {
        await api.resetHistory(currentMode);
        await fetchDashboardData();
        showToast(
          isSim
            ? "Data simulasi berhasil direset."
            : "Seluruh riwayat data LIVE berhasil direset.",
          "warning"
        );
      } catch (err) {
        showToast(err.message || "Gagal mereset data.", "error");
      }
    },
  });
}

window.simulateData = simulateData;
window.resetHistory = resetHistory;
window.switchToLiveMode = switchToLiveMode;

document.addEventListener("DOMContentLoaded", async () => {
  initThemeToggle();
  initConfirmModal();
  initRealtimeChart();
  initAnalyticsView({ onGoDashboard: () => switchTab("dashboard") });
  initAlertsView();
  initReportsView();
  initProfilesView(async (newActiveId) => {
    if (newActiveId) activeFruitId = newActiveId;
    await fetchDashboardData();
    if (currentTab === "reports") {
      await loadReportPreview();
    }
  });

  window.addEventListener("freshcheck:themechange", () => {
    applyDashboardChartTheme();
    applyAnalyticsChartTheme();
    applyReportChartTheme();
  });

  const retryDashBtn = document.getElementById("dashboardRetryBtn");
  if (retryDashBtn) {
    retryDashBtn.addEventListener("click", fetchDashboardData);
  }

  const profileState = await loadProfiles();
  if (profileState?.activeFruitId) {
    activeFruitId = profileState.activeFruitId;
  }

  const fruitSelect = document.getElementById("fruitSelect");
  if (fruitSelect) {
    fruitSelect.addEventListener("change", async (e) => {
      const nextId = e.target.value;
      try {
        await api.activateFruit(nextId);
        activeFruitId = nextId;
        await loadProfiles();
        await fetchDashboardData();
        showToast(
          `Profil buah aktif diubah ke ${
            fruitSelect.options[fruitSelect.selectedIndex]?.text || nextId
          }.`,
          "success"
        );
      } catch (err) {
        showToast(err.message || "Gagal mengubah profil aktif.", "error");
      }
    });
  }

  const tabButtons = [...document.querySelectorAll("[data-tab-btn]")];
  tabButtons.forEach((btn, idx) => {
    btn.addEventListener("click", () => {
      switchTab(btn.getAttribute("data-tab-btn"));
    });
    btn.addEventListener("keydown", (e) => {
      let nextIdx = null;
      if (e.key === "ArrowRight") nextIdx = (idx + 1) % tabButtons.length;
      else if (e.key === "ArrowLeft")
        nextIdx = (idx - 1 + tabButtons.length) % tabButtons.length;
      else if (e.key === "Home") nextIdx = 0;
      else if (e.key === "End") nextIdx = tabButtons.length - 1;

      if (nextIdx !== null) {
        e.preventDefault();
        const targetBtn = tabButtons[nextIdx];
        switchTab(targetBtn.getAttribute("data-tab-btn"));
        targetBtn.focus();
      }
    });
  });

  const backToLiveBtn = document.getElementById("backToLiveBtn");
  if (backToLiveBtn) {
    backToLiveBtn.addEventListener("click", switchToLiveMode);
  }

  const resetBtn = document.getElementById("resetDataBtn");
  if (resetBtn) {
    resetBtn.addEventListener("click", resetHistory);
  }

  const hashTab = (window.location.hash || "").replace("#", "");
  switchTab(VALID_TABS.has(hashTab) ? hashTab : "dashboard", false);

  initRealtimeStream();
  scheduleBackgroundSync();
});
