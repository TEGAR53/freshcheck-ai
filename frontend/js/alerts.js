import { api } from "./api.js";
import {
  closeAccessibleModal,
  escapeHtml,
  formatDateTime,
  openAccessibleModal,
  openConfirmModal,
  priorityBadgeClass,
  showToast,
} from "./ui.js";

const ALERT_TYPE_LABELS = {
  TEMPERATURE_TOO_HIGH: "Suhu Terlalu Tinggi",
  TEMPERATURE_TOO_LOW: "Suhu Terlalu Rendah",
  HUMIDITY_TOO_HIGH: "Kelembapan Terlalu Tinggi",
  HUMIDITY_TOO_LOW: "Kelembapan Terlalu Rendah",
  TEMPERATURE_ANOMALY: "Anomali Selisih Suhu",
  DEVICE_OFFLINE: "Perangkat Offline",
  SENSOR_NO_DATA: "Sensor Tidak Mengirim Data",
  STATUS_WASPADA: "Status WASPADA",
  STATUS_TIDAK_SEGAR: "Status TIDAK SEGAR",
};

let cachedAlerts = [];

export function updateAlertNavBadge(counts) {
  const badge = document.getElementById("navAlertBadge");
  if (!badge || !counts) return;
  const unread = Number(counts.unread || 0);
  if (unread > 0) {
    badge.textContent = unread > 99 ? "99+" : String(unread);
    badge.classList.remove("hidden");
  } else {
    badge.classList.add("hidden");
  }
}

function getAlertFilters() {
  return {
    alert_type: document.getElementById("alertFilterType")?.value || "",
    priority: document.getElementById("alertFilterPriority")?.value || "",
    status: document.getElementById("alertFilterStatus")?.value || "",
    date_from: document.getElementById("alertFilterDateFrom")?.value || "",
    date_to: document.getElementById("alertFilterDateTo")?.value || "",
    is_read: document.getElementById("alertFilterRead")?.value || "",
  };
}

function renderAlertsTable(rows, counts) {
  const tbody = document.getElementById("alertsTableBody");
  const summaryEl = document.getElementById("alertsSummaryText");
  if (summaryEl && counts) {
    summaryEl.textContent = `Total: ${counts.total} • Aktif: ${counts.active} • Belum Dibaca: ${counts.unread}`;
  }
  if (!tbody) return;

  if (!rows.length) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="py-10 px-4 text-center fc-text-secondary">
          Tidak ada riwayat peringatan yang sesuai filter (hanya data LIVE yang memicu peringatan).
        </td>
      </tr>`;
    return;
  }

  tbody.innerHTML = rows
    .map((a) => {
      const label = ALERT_TYPE_LABELS[a.alert_type] || a.alert_type;
      const prioCls = priorityBadgeClass(a.priority);
      const isUnread = Number(a.is_read) === 0;
      const statusCls =
        a.status === "ACTIVE" ? "fc-tag fc-tag-kritis" : "fc-tag fc-tag-segar";

      return `
        <tr class="transition-colors" ${
          isUnread ? 'style="background-color: var(--waspada-bg);"' : ""
        }>
          <td class="py-3 px-4 text-xs font-mono fc-text-secondary whitespace-nowrap">#${a.id}</td>
          <td class="py-3 px-4 whitespace-nowrap">
            <div class="flex items-center gap-2">
              <span class="w-2 h-2 rounded-sm shrink-0" style="background-color: ${
                isUnread ? "var(--kritis-btn-bg)" : "var(--border-control)"
              };" aria-hidden="true"></span>
              <span class="font-bold fc-text-primary text-xs sm:text-sm">${escapeHtml(label)}</span>
              ${isUnread ? `<span class="sr-only">(Belum dibaca)</span>` : ""}
            </div>
          </td>
          <td class="py-3 px-4 whitespace-nowrap">
            <span class="${prioCls}">
              ${escapeHtml(a.priority)}
            </span>
          </td>
          <td class="py-3 px-4 text-xs fc-text-secondary whitespace-nowrap">${formatDateTime(
            a.created_at
          )}</td>
          <td class="py-3 px-4 text-xs fc-text-primary max-w-xs truncate" title="${escapeHtml(
            a.sensor_summary
          )}">${escapeHtml(a.sensor_summary)}</td>
          <td class="py-3 px-4 whitespace-nowrap">
            <span class="${statusCls}">
              ${escapeHtml(a.status)}
            </span>
          </td>
          <td class="py-3 px-4 whitespace-nowrap text-right">
            <div class="inline-flex items-center gap-2">
              <button type="button" data-alert-action="detail" data-id="${a.id}" class="fc-btn fc-btn-secondary">Detail</button>
              ${
                isUnread
                  ? `<button type="button" data-alert-action="read" data-id="${a.id}" class="fc-btn fc-btn-primary">Tandai Dibaca</button>`
                  : `<span class="text-xs fc-text-secondary px-2">Dibaca</span>`
              }
            </div>
          </td>
        </tr>`;
    })
    .join("");
}

export async function loadAlerts() {
  const loadingEl = document.getElementById("alertsLoadingState");
  const errorEl = document.getElementById("alertsErrorState");
  const errorTextEl = document.getElementById("alertsErrorText");

  if (loadingEl) loadingEl.classList.remove("hidden");
  if (errorEl) errorEl.classList.add("hidden");

  try {
    const res = await api.listAlerts(getAlertFilters());
    cachedAlerts = res.data || [];
    updateAlertNavBadge(res.counts);
    renderAlertsTable(cachedAlerts, res.counts);
  } catch (err) {
    const msg = err.message || "Gagal memuat riwayat peringatan.";
    if (errorEl && errorTextEl) {
      errorTextEl.textContent = msg;
      errorEl.classList.remove("hidden");
    }
    showToast(msg, "error");
  } finally {
    if (loadingEl) loadingEl.classList.add("hidden");
  }
}

function openAlertDetailModal(alert) {
  const modal = document.getElementById("alertDetailModal");
  const body = document.getElementById("alertDetailBody");
  const markBtn = document.getElementById("alertDetailMarkReadBtn");
  if (!modal || !body || !alert) return;

  const label = ALERT_TYPE_LABELS[alert.alert_type] || alert.alert_type;
  body.innerHTML = `
    <div class="space-y-3 text-xs sm:text-sm">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-xs font-mono fc-text-secondary">Alert #${alert.id}</span>
          <h4 class="text-base font-extrabold fc-text-primary">${escapeHtml(label)}</h4>
        </div>
        <div class="flex items-center gap-2">
          <span class="${priorityBadgeClass(alert.priority)}">${escapeHtml(alert.priority)}</span>
          <span class="fc-tag ${
            alert.status === "ACTIVE" ? "fc-tag-kritis" : "fc-tag-segar"
          }">${escapeHtml(alert.status)}</span>
        </div>
      </div>

      <div class="grid grid-cols-2 gap-2.5 text-xs fc-tabular">
        <div class="fc-inset p-3">
          <span class="fc-text-secondary block">Waktu Kejadian</span>
          <strong class="fc-text-primary">${formatDateTime(alert.created_at)}</strong>
        </div>
        <div class="fc-inset p-3">
          <span class="fc-text-secondary block">Waktu Terselesaikan</span>
          <strong class="fc-text-primary">${
            alert.resolved_at ? formatDateTime(alert.resolved_at) : "Masih Aktif"
          }</strong>
        </div>
      </div>

      <div class="fc-inset p-3 text-xs">
        <strong class="block fc-text-primary mb-1">Nilai Sensor Saat Kejadian:</strong>
        <p class="fc-text-primary font-medium">${escapeHtml(alert.sensor_summary)}</p>
      </div>

      <div class="fc-inset p-3 text-xs">
        <strong class="block fc-text-primary mb-1">Deskripsi:</strong>
        <p class="fc-text-secondary leading-relaxed">${escapeHtml(alert.description)}</p>
      </div>

      <div class="p-3 rounded-lg text-xs" style="background-color: var(--segar-bg); border: 1px solid var(--segar-border); color: var(--segar-ink);">
        <strong class="block mb-1">Rekomendasi Tindakan:</strong>
        <p class="leading-relaxed">${escapeHtml(alert.recommendation)}</p>
      </div>
    </div>
  `;

  if (markBtn) {
    markBtn.dataset.id = String(alert.id);
    if (Number(alert.is_read) === 0) {
      markBtn.classList.remove("hidden");
    } else {
      markBtn.classList.add("hidden");
    }
  }
  openAccessibleModal(modal, () => closeAccessibleModal(modal));
}

export function initAlertsView() {
  const filterIds = [
    "alertFilterType",
    "alertFilterPriority",
    "alertFilterStatus",
    "alertFilterDateFrom",
    "alertFilterDateTo",
    "alertFilterRead",
  ];
  filterIds.forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("change", loadAlerts);
  });

  const retryBtn = document.getElementById("alertsRetryBtn");
  if (retryBtn) retryBtn.addEventListener("click", loadAlerts);

  const resetFilterBtn = document.getElementById("alertResetFilterBtn");
  if (resetFilterBtn) {
    resetFilterBtn.addEventListener("click", () => {
      filterIds.forEach((id) => {
        const el = document.getElementById(id);
        if (el) el.value = "";
      });
      loadAlerts();
    });
  }

  const readAllBtn = document.getElementById("alertMarkAllReadBtn");
  if (readAllBtn) {
    readAllBtn.addEventListener("click", async () => {
      try {
        await api.markAllAlertsRead();
        await loadAlerts();
        showToast("Semua peringatan ditandai sudah dibaca.", "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  const clearBtn = document.getElementById("alertClearBtn");
  if (clearBtn) {
    clearBtn.addEventListener("click", () => {
      openConfirmModal({
        title: "Hapus Riwayat Peringatan?",
        message: "Seluruh riwayat peringatan di SQLite akan dihapus permanen.",
        confirmText: "Hapus Riwayat",
        variant: "danger",
        onConfirm: async () => {
          try {
            await api.clearAlerts();
            await loadAlerts();
            showToast("Riwayat peringatan berhasil dihapus.", "warning");
          } catch (err) {
            showToast(err.message, "error");
          }
        },
      });
    });
  }

  const tbody = document.getElementById("alertsTableBody");
  if (tbody) {
    tbody.addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-alert-action]");
      if (!btn) return;
      const action = btn.getAttribute("data-alert-action");
      const id = Number(btn.getAttribute("data-id"));
      const alertObj = cachedAlerts.find((item) => item.id === id);

      if (action === "detail" && alertObj) {
        openAlertDetailModal(alertObj);
      } else if (action === "read") {
        try {
          await api.markAlertRead(id);
          await loadAlerts();
          showToast(`Peringatan #${id} ditandai sudah dibaca.`, "info");
        } catch (err) {
          showToast(err.message, "error");
        }
      }
    });
  }

  const detailModal = document.getElementById("alertDetailModal");
  const detailClose = document.getElementById("alertDetailClose");
  const detailMarkBtn = document.getElementById("alertDetailMarkReadBtn");
  if (detailModal && detailClose) {
    detailClose.addEventListener("click", () => closeAccessibleModal(detailModal));
    detailModal.addEventListener("click", (e) => {
      if (e.target === detailModal) closeAccessibleModal(detailModal);
    });
  }
  if (detailMarkBtn) {
    detailMarkBtn.addEventListener("click", async () => {
      const id = Number(detailMarkBtn.dataset.id);
      if (!id) return;
      try {
        await api.markAlertRead(id);
        closeAccessibleModal(detailModal);
        await loadAlerts();
        showToast(`Peringatan #${id} ditandai sudah dibaca.`, "info");
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }
}
