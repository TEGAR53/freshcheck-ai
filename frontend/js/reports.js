import { api } from "./api.js";
import {
  escapeHtml,
  formatDateTime,
  getChartThemeColors,
  showToast,
  statusBadgeClass,
} from "./ui.js";

let reportChart = null;

function getReportQueryParams() {
  const rangeVal = document.getElementById("reportRangeSelect")?.value || "24h";
  const fruitId = document.getElementById("reportFruitSelect")?.value || "";
  const params = { fruit_id: fruitId };

  if (rangeVal === "custom") {
    params.range = "24h";
    params.start_date = document.getElementById("reportStartDate")?.value || "";
    params.end_date = document.getElementById("reportEndDate")?.value || "";
  } else {
    params.range = rangeVal;
  }
  return params;
}

export function applyReportChartTheme() {
  if (!reportChart) return;
  const c = getChartThemeColors();
  reportChart.data.datasets[0].borderColor = c.score;
  reportChart.data.datasets[0].backgroundColor = `${c.score}1A`;
  reportChart.data.datasets[1].borderColor = c.air;
  reportChart.data.datasets[2].borderColor = c.fruit;
  reportChart.options.plugins.legend.labels.color = c.inkPrimary;
  reportChart.options.scales.x.ticks.color = c.inkSecondary;
  reportChart.options.scales.y.title.color = c.inkSecondary;
  reportChart.options.scales.y.ticks.color = c.inkSecondary;
  reportChart.options.scales.y.grid.color = `${c.gridColor}55`;
  reportChart.options.scales.y1.title.color = c.inkSecondary;
  reportChart.options.scales.y1.ticks.color = c.inkSecondary;
  reportChart.update("none");
}

function updateReportChart(series) {
  const ctx = document.getElementById("reportTrendChart");
  if (!ctx || typeof Chart === "undefined") return;

  if (!reportChart) {
    const c = getChartThemeColors();
    reportChart = new Chart(ctx, {
      type: "line",
      data: {
        labels: [],
        datasets: [
          {
            label: "Skor Kondisi (%)",
            data: [],
            borderColor: c.score,
            backgroundColor: `${c.score}1A`,
            borderWidth: 2.2,
            tension: 0.25,
            yAxisID: "y1",
          },
          {
            label: "Suhu Udara (°C)",
            data: [],
            borderColor: c.air,
            borderWidth: 2,
            tension: 0.25,
            yAxisID: "y",
          },
          {
            label: "Suhu Buah (°C)",
            data: [],
            borderColor: c.fruit,
            borderWidth: 2,
            tension: 0.25,
            yAxisID: "y",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: {
            labels: { color: c.inkPrimary, font: { size: 12, weight: "600" } },
          },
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
            title: { display: true, text: "Suhu (°C)", color: c.inkSecondary, font: { size: 11 } },
            ticks: { color: c.inkSecondary },
            grid: { color: `${c.gridColor}55` },
          },
          y1: {
            type: "linear",
            position: "right",
            min: 0,
            max: 100,
            title: { display: true, text: "Skor (%)", color: c.inkSecondary, font: { size: 11 } },
            ticks: { color: c.inkSecondary },
            grid: { drawOnChartArea: false },
          },
        },
      },
    });
  }

  reportChart.data.labels = (series || []).map((r) => formatDateTime(r.timestamp));
  reportChart.data.datasets[0].data = (series || []).map((r) => r.skor);
  reportChart.data.datasets[1].data = (series || []).map((r) => r.suhu_udara);
  reportChart.data.datasets[2].data = (series || []).map((r) => r.suhu_buah);
  reportChart.update();
}

export async function loadReportPreview() {
  const params = getReportQueryParams();
  const csvBtn = document.getElementById("reportExportCsvBtn");
  const pdfBtn = document.getElementById("reportExportPdfBtn");
  if (csvBtn) csvBtn.setAttribute("href", api.getReportExportUrl("csv", params));
  if (pdfBtn) pdfBtn.setAttribute("href", api.getReportExportUrl("pdf", params));

  const loadingEl = document.getElementById("reportsLoadingState");
  const errorEl = document.getElementById("reportsErrorState");
  const errorTextEl = document.getElementById("reportsErrorText");

  if (loadingEl) loadingEl.classList.remove("hidden");
  if (errorEl) errorEl.classList.add("hidden");

  try {
    const summary = await api.getReportSummary(params);
    const p = summary.fruit_profile;
    const period = summary.period;
    const stats = summary.statistics;
    const alertsSum = summary.alerts_summary;

    const setTxt = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };

    setTxt("repFruitName", `${p.nama} (${p.kategori})`);
    setTxt("repFruitParams", `Suhu Ideal: ${p.suhu_ideal} • RH Ideal: ${p.kelembapan_ideal} • Maks Aman: ${p.suhu_maks_aman} °C`);
    setTxt("repPeriodLabel", period.label);
    setTxt("repGeneratedAt", `Dibuat: ${formatDateTime(summary.generated_at)}`);

    const compBanner = document.getElementById("repCompletenessBanner");
    const compText = document.getElementById("repCompletenessText");
    if (compBanner && compText) {
      compText.textContent = period.completeness_note;
      compBanner.setAttribute(
        "style",
        period.is_incomplete
          ? "background-color: var(--waspada-bg); border: 1px solid var(--waspada-ink); color: var(--waspada-ink);"
          : "background-color: var(--segar-bg); border: 1px solid var(--segar-border); color: var(--segar-ink);"
      );
    }

    setTxt("repAvgTemp", stats.avg_temp !== null ? `${stats.avg_temp.toFixed(1)} °C` : "--");
    setTxt(
      "repMinMaxTemp",
      stats.min_temp !== null ? `${stats.min_temp.toFixed(1)} / ${stats.max_temp.toFixed(1)} °C` : "--"
    );
    setTxt("repAvgHumidity", stats.avg_humidity !== null ? `${stats.avg_humidity.toFixed(1)} %` : "--");
    setTxt("repAvgScore", stats.avg_score !== null ? `${stats.avg_score.toFixed(1)} %` : "--");
    setTxt("repAlertCount", `${alertsSum.total} (${alertsSum.active} aktif)`);
    setTxt("repSampleCount", `${stats.total_records} sampel LIVE`);

    updateReportChart(summary.chart_series || []);

    const transBody = document.getElementById("repTransitionsBody");
    const transitions = summary.status_transitions || [];
    if (transBody) {
      if (!transitions.length) {
        transBody.innerHTML = `<tr><td colspan="4" class="py-6 px-4 text-center fc-text-secondary">Belum ada riwayat perubahan status pada periode ini.</td></tr>`;
      } else {
        transBody.innerHTML = transitions
          .map(
            (t) => `
            <tr class="transition-colors">
              <td class="py-2.5 px-4 text-xs fc-text-secondary whitespace-nowrap">${formatDateTime(t.timestamp)}</td>
              <td class="py-2.5 px-4 text-xs whitespace-nowrap">
                <span class="font-semibold fc-text-secondary">${escapeHtml(t.from_status)}</span>
                <span class="mx-1 fc-text-secondary">&rarr;</span>
                <span class="${statusBadgeClass(t.to_status)}">${escapeHtml(t.to_status)}</span>
              </td>
              <td class="py-2.5 px-4 text-xs font-bold fc-text-primary whitespace-nowrap">${t.skor}%</td>
              <td class="py-2.5 px-4 text-xs fc-text-secondary whitespace-nowrap">Udara ${Number(t.suhu_udara).toFixed(1)} °C • Buah ${Number(t.suhu_buah).toFixed(1)} °C • RH ${Number(t.kelembapan).toFixed(0)}%</td>
            </tr>`
          )
          .join("");
      }
    }

    setTxt("repConclusion", summary.conclusion);
    setTxt("repDisclaimer", summary.disclaimer);
  } catch (err) {
    const msg = err.message || "Gagal memuat preview laporan.";
    if (errorEl && errorTextEl) {
      errorTextEl.textContent = msg;
      errorEl.classList.remove("hidden");
    }
    showToast(msg, "error");
  } finally {
    if (loadingEl) loadingEl.classList.add("hidden");
  }
}

export function initReportsView() {
  const rangeSel = document.getElementById("reportRangeSelect");
  const customWrap = document.getElementById("reportCustomDateWrap");
  if (rangeSel && customWrap) {
    rangeSel.addEventListener("change", () => {
      if (rangeSel.value === "custom") {
        customWrap.classList.remove("hidden");
      } else {
        customWrap.classList.add("hidden");
        loadReportPreview();
      }
    });
  }

  const previewBtn = document.getElementById("reportPreviewBtn");
  if (previewBtn) previewBtn.addEventListener("click", loadReportPreview);

  const retryBtn = document.getElementById("reportsRetryBtn");
  if (retryBtn) retryBtn.addEventListener("click", loadReportPreview);

  const fruitSel = document.getElementById("reportFruitSelect");
  if (fruitSel) fruitSel.addEventListener("change", loadReportPreview);
}
