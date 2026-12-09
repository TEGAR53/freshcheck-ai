export async function apiFetch(url, options = {}) {
  const response = await fetch(url, options);
  const contentType = response.headers.get("content-type") || "";
  let data = null;
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    let message = `Permintaan gagal (HTTP ${response.status}).`;
    if (data && typeof data.detail === "string") {
      message = data.detail;
    } else if (data && Array.isArray(data.detail)) {
      message = data.detail.map((item) => item.msg || String(item)).join("; ");
    } else if (data && data.message) {
      message = data.message;
    }
    throw new Error(message);
  }
  return data;
}

export const api = {
  getLatest(fruitId, mode = "live") {
    const params = new URLSearchParams({ mode });
    if (fruitId) params.set("fruit", fruitId);
    return apiFetch(`/api/latest?${params.toString()}`);
  },
  getHistory(limit = 30, mode = "live") {
    const params = new URLSearchParams({ limit: String(limit), mode });
    return apiFetch(`/api/history?${params.toString()}`);
  },
  simulate(kondisi, fruitId) {
    return apiFetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kondisi, fruit_id: fruitId }),
    });
  },
  resetHistory(mode = "live") {
    return apiFetch(`/api/history?mode=${encodeURIComponent(mode)}`, {
      method: "DELETE",
    });
  },
  getDeviceStatus() {
    return apiFetch("/api/device/status");
  },
  getAnalytics(range = "24h") {
    return apiFetch(`/api/analytics?range=${encodeURIComponent(range)}&max_points=120`);
  },
  listFruits() {
    return apiFetch("/api/fruits");
  },
  createFruit(payload) {
    return apiFetch("/api/fruits", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },
  updateFruit(fruitId, payload) {
    return apiFetch(`/api/fruits/${encodeURIComponent(fruitId)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },
  activateFruit(fruitId) {
    return apiFetch(`/api/fruits/${encodeURIComponent(fruitId)}/activate`, {
      method: "POST",
    });
  },
  deleteFruit(fruitId) {
    return apiFetch(`/api/fruits/${encodeURIComponent(fruitId)}`, {
      method: "DELETE",
    });
  },
  listAlerts(filters = {}) {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, val]) => {
      if (val !== undefined && val !== null && val !== "") {
        params.set(key, String(val));
      }
    });
    const qs = params.toString();
    return apiFetch(`/api/alerts${qs ? `?${qs}` : ""}`);
  },
  getAlertDetail(alertId) {
    return apiFetch(`/api/alerts/${encodeURIComponent(alertId)}`);
  },
  markAlertRead(alertId) {
    return apiFetch(`/api/alerts/${encodeURIComponent(alertId)}/read`, {
      method: "PATCH",
    });
  },
  markAllAlertsRead() {
    return apiFetch("/api/alerts/read-all", { method: "PATCH" });
  },
  clearAlerts() {
    return apiFetch("/api/alerts", { method: "DELETE" });
  },
  getReportSummary(paramsObj = {}) {
    const params = new URLSearchParams();
    Object.entries(paramsObj).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
    });
    return apiFetch(`/api/reports/summary?${params.toString()}`);
  },
  getReportExportUrl(format, paramsObj = {}) {
    const params = new URLSearchParams({ format });
    Object.entries(paramsObj).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") params.set(k, String(v));
    });
    return `/api/reports/export?${params.toString()}`;
  },
};
