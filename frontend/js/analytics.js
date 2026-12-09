import { api } from "./api.js";
import { formatDateTime, getChartThemeColors, showToast } from "./ui.js";

let currentRange = "24h";
const charts = {
  temp: null,
  humidity: null,
  fruitTemp: null,
  score: null,
};

function createSingleLineChart(canvasId, label, color, yTitle, minOpt, maxOpt) {
  const ctx = document.getElementById(canvasId);
  if (!ctx || typeof Chart === "undefined") return null;
  const c = getChartThemeColors();
  return new Chart(ctx, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label,
          data: [],
          borderColor: color,
          backgroundColor: `${color}1A`,
          fill: true,
          borderWidth: 2.2,
          tension: 0.25,
          pointRadius: 2.5,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: false },
        tooltip: { padding: 10, cornerRadius: 8 },
      },
      scales: {
        x: {
          grid: { display: false },
          ticks: {
            color: c.inkSecondary,
            maxRotation: 0,
            autoSkip: true,
            maxTicksLimit: 7,
            font: { size: 11 },
          },
        },
        y: {
          title: {
            display: true,
            text: yTitle,
            color: c.inkSecondary,
            font: { size: 11, weight: "600" },
          },
          ticks: { color: c.inkSecondary },
          suggestedMin: minOpt,
          suggestedMax: maxOpt,
          grid: { color: `${c.gridColor}55` },
        },
      },
    },
  });
}

function ensureCharts() {
  const c = getChartThemeColors();
  if (!charts.temp) {
    charts.temp = createSingleLineChart(
      "analyticsTempChart",
      "Suhu Udara (°C)",
      c.air,
      "Suhu (°C)",
      10,
      40
    );
  }
  if (!charts.humidity) {
    charts.humidity = createSingleLineChart(
      "analyticsHumidityChart",
      "Kelembapan (%)",
      c.rh,
      "RH (%)",
      0,
      100
    );
  }
  if (!charts.fruitTemp) {
    charts.fruitTemp = createSingleLineChart(
      "analyticsFruitTempChart",
      "Suhu Permukaan Buah (°C)",
      c.fruit,
      "Suhu Buah (°C)",
      10,
      40
    );
  }
  if (!charts.score) {
    charts.score = createSingleLineChart(
      "analyticsScoreChart",
      "Skor Kondisi (%)",
      c.score,
      "Skor (%)",
      0,
      100
    );
  }
}

export function applyAnalyticsChartTheme() {
  const c = getChartThemeColors();
  const pairs = [
    [charts.temp, c.air],
    [charts.humidity, c.rh],
    [charts.fruitTemp, c.fruit],
    [charts.score, c.score],
  ];
  pairs.forEach(([chart, lineColor]) => {
    if (!chart) return;
    chart.data.datasets[0].borderColor = lineColor;
    chart.data.datasets[0].backgroundColor = `${lineColor}1A`;
    chart.options.scales.x.ticks.color = c.inkSecondary;
    chart.options.scales.y.title.color = c.inkSecondary;
    chart.options.scales.y.ticks.color = c.inkSecondary;
    chart.options.scales.y.grid.color = `${c.gridColor}55`;
    chart.update("none");
  });
}

export async function loadAnalytics(range = currentRange) {
  currentRange = range;
  ensureCharts();

  document.querySelectorAll("[data-analytics-range]").forEach((btn) => {
    const active = btn.getAttribute("data-analytics-range") === currentRange;
    btn.className = active ? "fc-btn fc-btn-primary" : "fc-btn fc-btn-secondary";
    btn.setAttribute("aria-pressed", active ? "true" : "false");
  });

  const loadingEl = document.getElementById("analyticsLoadingState");
  const errorEl = document.getElementById("analyticsErrorState");
  const errorTextEl = document.getElementById("analyticsErrorText");

  if (loadingEl) loadingEl.classList.remove("hidden");
  if (errorEl) errorEl.classList.add("hidden");

  try {
    const payload = await api.getAnalytics(currentRange);
    const stats = payload.stats || {};

    const setTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };

    setTxt(
      "statAvgTemp",
      stats.avg_temp !== null && stats.avg_temp !== undefined
        ? `${Number(stats.avg_temp).toFixed(1)} °C`
        : "--"
    );
    setTxt(
      "statMaxTemp",
      stats.max_temp !== null && stats.max_temp !== undefined
        ? `${Number(stats.max_temp).toFixed(1)} °C`
        : "--"
    );
    setTxt(
      "statMinTemp",
      stats.min_temp !== null && stats.min_temp !== undefined
        ? `${Number(stats.min_temp).toFixed(1)} °C`
        : "--"
    );
    setTxt(
      "statAvgHum",
      stats.avg_humidity !== null && stats.avg_humidity !== undefined
        ? `${Number(stats.avg_humidity).toFixed(1)} %`
        : "--"
    );
    setTxt(
      "statMaxHum",
      stats.max_humidity !== null && stats.max_humidity !== undefined
        ? `${Number(stats.max_humidity).toFixed(1)} %`
        : "--"
    );
    setTxt(
      "statMinHum",
      stats.min_humidity !== null && stats.min_humidity !== undefined
        ? `${Number(stats.min_humidity).toFixed(1)} %`
        : "--"
    );
    setTxt(
      "statAvgScore",
      stats.avg_score !== null && stats.avg_score !== undefined
        ? `${Number(stats.avg_score).toFixed(1)} %`
        : "--"
    );
    setTxt("statCountWaspada", String(stats.count_waspada ?? 0));
    setTxt("statCountTidakSegar", String(stats.count_tidak_segar ?? 0));

    const metaBadge = document.getElementById("analyticsMetaBadge");
    if (metaBadge) {
      if (!payload.has_data) {
        metaBadge.textContent = "0 sampel LIVE";
      } else if (payload.is_downsampled) {
        metaBadge.textContent = `${payload.total_records} sampel (diagregasi ke ${payload.sampled_records} titik)`;
      } else {
        metaBadge.textContent = `${payload.total_records} sampel aktual`;
      }
    }

    const emptyBanner = document.getElementById("analyticsEmptyState");
    const chartsGrid = document.getElementById("analyticsChartsGrid");
    if (!payload.has_data) {
      if (emptyBanner) emptyBanner.classList.remove("hidden");
      if (chartsGrid) chartsGrid.classList.add("opacity-40");
    } else {
      if (emptyBanner) emptyBanner.classList.add("hidden");
      if (chartsGrid) chartsGrid.classList.remove("opacity-40");
    }

    const series = payload.series || [];
    const labels = series.map((r) => formatDateTime(r.timestamp));

    const updateOne = (chart, values) => {
      if (!chart) return;
      chart.data.labels = labels;
      chart.data.datasets[0].data = values;
      chart.update();
    };

    updateOne(
      charts.temp,
      series.map((r) => r.suhu_udara)
    );
    updateOne(
      charts.humidity,
      series.map((r) => r.kelembapan)
    );
    updateOne(
      charts.fruitTemp,
      series.map((r) => r.suhu_buah)
    );
    updateOne(
      charts.score,
      series.map((r) => r.skor)
    );
  } catch (err) {
    const msg = err.message || "Gagal memuat data analitik.";
    if (errorEl && errorTextEl) {
      errorTextEl.textContent = msg;
      errorEl.classList.remove("hidden");
    }
    showToast(msg, "error");
  } finally {
    if (loadingEl) loadingEl.classList.add("hidden");
  }
}

export function initAnalyticsView({ onGoDashboard } = {}) {
  document.querySelectorAll("[data-analytics-range]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const r = btn.getAttribute("data-analytics-range") || "24h";
      loadAnalytics(r);
    });
  });

  const refreshBtn = document.getElementById("analyticsRefreshBtn");
  if (refreshBtn) {
    refreshBtn.addEventListener("click", () => loadAnalytics(currentRange));
  }

  const retryBtn = document.getElementById("analyticsRetryBtn");
  if (retryBtn) {
    retryBtn.addEventListener("click", () => loadAnalytics(currentRange));
  }

  const goDashBtn = document.getElementById("analyticsGoDashboardBtn");
  if (goDashBtn && typeof onGoDashboard === "function") {
    goDashBtn.addEventListener("click", onGoDashboard);
  }
}
