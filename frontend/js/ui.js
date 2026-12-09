export function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

export function formatTimeShort(isoStr) {
  if (!isoStr) return "-";
  const date = new Date(isoStr);
  if (Number.isNaN(date.getTime())) return isoStr;
  return date.toLocaleTimeString("id-ID", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatDateTime(isoStr) {
  if (!isoStr) return "-";
  const date = new Date(isoStr);
  if (Number.isNaN(date.getTime())) return isoStr;
  return date.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatElapsed(sec) {
  if (sec === null || sec === undefined || Number.isNaN(Number(sec))) {
    return "Belum ada data";
  }
  const s = Math.max(0, Math.round(Number(sec)));
  if (s < 60) return `${s} detik lalu`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} menit ${s % 60} detik lalu`;
  const h = Math.floor(m / 60);
  return `${h} jam ${m % 60} menit lalu`;
}

export function getChartThemeColors() {
  const styles = getComputedStyle(document.documentElement);
  const readVar = (name, fallback) => styles.getPropertyValue(name).trim() || fallback;
  return {
    inkPrimary: readVar("--ink-primary", "#111827"),
    inkSecondary: readVar("--ink-secondary", "#4B5563"),
    gridColor: readVar("--border-subtle", "#D1D5DB"),
    air: readVar("--chart-air", "#C2410C"),
    fruit: readVar("--chart-fruit", "#B91C1C"),
    rh: readVar("--chart-rh", "#0369A1"),
    score: readVar("--chart-score", "#046C4E"),
  };
}

export function initThemeToggle() {
  const btn = document.getElementById("themeToggleBtn");
  const label = document.getElementById("themeToggleLabel");
  if (!btn) return;

  const syncUi = (theme) => {
    const isDark = theme === "dark";
    document.documentElement.dataset.theme = theme;
    btn.setAttribute("aria-pressed", isDark ? "true" : "false");
    btn.setAttribute(
      "aria-label",
      isDark ? "Beralih ke mode terang" : "Beralih ke mode gelap"
    );
    if (label) {
      label.textContent = isDark ? "Mode Terang" : "Mode Gelap";
    }
  };

  const initial =
    document.documentElement.dataset.theme === "dark" ? "dark" : "light";
  syncUi(initial);

  btn.addEventListener("click", () => {
    const current =
      document.documentElement.dataset.theme === "dark" ? "dark" : "light";
    const next = current === "dark" ? "light" : "dark";
    try {
      localStorage.setItem("freshcheck_theme", next);
    } catch {
      // Abaikan jika penyimpanan lokal dibatasi browser
    }
    syncUi(next);
    window.dispatchEvent(
      new CustomEvent("freshcheck:themechange", { detail: { theme: next } })
    );
  });
}

export function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  if (!container) return;

  const styleMap = {
    success:
      "background-color: var(--brand); color: var(--brand-ink); border: 1px solid var(--brand);",
    warning:
      "background-color: var(--waspada-btn-bg); color: var(--waspada-btn-ink); border: 1px solid var(--waspada-btn-bg);",
    error:
      "background-color: var(--kritis-btn-bg); color: var(--kritis-btn-ink); border: 1px solid var(--kritis-btn-bg);",
    info:
      "background-color: var(--bg-surface); color: var(--ink-primary); border: 1.5px solid var(--border-control);",
  };

  const toast = document.createElement("div");
  toast.setAttribute("role", type === "error" ? "alert" : "status");
  toast.className = "fc-toast px-4 py-3 text-xs sm:text-sm font-semibold transition-opacity duration-150";
  toast.setAttribute("style", styleMap[type] || styleMap.info);
  toast.textContent = message;
  container.appendChild(toast);

  setTimeout(() => {
    toast.classList.add("opacity-0");
    setTimeout(() => toast.remove(), 200);
  }, 3200);
}

export function statusBadgeClass(status) {
  if (status === "SEGAR") return "fc-tag fc-tag-segar";
  if (status === "WASPADA") return "fc-tag fc-tag-waspada";
  return "fc-tag fc-tag-kritis";
}

export function priorityBadgeClass(priority) {
  switch (String(priority || "").toUpperCase()) {
    case "CRITICAL":
      return "fc-tag fc-tag-kritis-solid";
    case "HIGH":
      return "fc-tag fc-tag-kritis";
    case "MEDIUM":
      return "fc-tag fc-tag-waspada";
    default:
      return "fc-tag fc-tag-neutral";
  }
}

export function sensorStatusBadge(status) {
  switch (String(status || "NO DATA").toUpperCase()) {
    case "CONNECTED":
      return { label: "Terhubung", cls: "fc-tag fc-tag-segar" };
    case "ERROR":
      return { label: "Error", cls: "fc-tag fc-tag-kritis" };
    case "UNVERIFIED":
      return { label: "Belum Terverifikasi (Offline)", cls: "fc-tag fc-tag-waspada" };
    default:
      return { label: "Tidak Ada Data", cls: "fc-tag fc-tag-neutral" };
  }
}

// ====================================================================
// ACCESSIBLE MODAL FOCUS TRAP & ESCAPE HANDLER (R-32)
// ====================================================================

const modalCleanups = new WeakMap();

export function closeAccessibleModal(modalEl) {
  if (!modalEl) return;
  modalEl.classList.add("hidden");
  const state = modalCleanups.get(modalEl);
  if (state) {
    if (typeof state.release === "function") state.release();
    if (state.prevFocus && typeof state.prevFocus.focus === "function") {
      state.prevFocus.focus();
    }
    modalCleanups.delete(modalEl);
  }
}

export function openAccessibleModal(modalEl, onRequestClose) {
  if (!modalEl) return;
  if (modalCleanups.has(modalEl)) {
    const old = modalCleanups.get(modalEl);
    if (typeof old.release === "function") old.release();
  }

  const prevFocus = document.activeElement;
  modalEl.classList.remove("hidden");

  const getFocusable = () =>
    [
      ...modalEl.querySelectorAll(
        'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
      ),
    ].filter((el) => el.offsetParent !== null);

  const handleClose = () => {
    if (typeof onRequestClose === "function") {
      onRequestClose();
    } else {
      closeAccessibleModal(modalEl);
    }
  };

  function onKeydown(e) {
    if (e.key === "Escape") {
      e.preventDefault();
      handleClose();
      return;
    }
    if (e.key !== "Tab") return;

    const focusable = getFocusable();
    if (focusable.length === 0) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];

    if (e.shiftKey && document.activeElement === first) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  }

  document.addEventListener("keydown", onKeydown);
  const focusableNow = getFocusable();
  if (focusableNow.length > 0) {
    focusableNow[0].focus();
  }

  modalCleanups.set(modalEl, {
    prevFocus,
    release: () => document.removeEventListener("keydown", onKeydown),
  });
}

let activeConfirmHandler = null;

export function openConfirmModal({
  title = "Konfirmasi Tindakan",
  message = "Apakah Anda yakin ingin melanjutkan?",
  confirmText = "Ya, Lanjutkan",
  variant = "danger",
  onConfirm,
}) {
  const modal = document.getElementById("confirmModal");
  const titleEl = document.getElementById("confirmModalTitle");
  const msgEl = document.getElementById("confirmModalMessage");
  const btnEl = document.getElementById("confirmModalSubmit");
  if (!modal || !titleEl || !msgEl || !btnEl) return;

  titleEl.textContent = title;
  msgEl.textContent = message;
  btnEl.textContent = confirmText;
  btnEl.className =
    variant === "danger" ? "fc-btn fc-btn-danger" : "fc-btn fc-btn-primary";

  activeConfirmHandler = onConfirm || null;
  openAccessibleModal(modal, closeConfirmModal);
}

export function closeConfirmModal() {
  const modal = document.getElementById("confirmModal");
  closeAccessibleModal(modal);
  activeConfirmHandler = null;
}

export function initConfirmModal() {
  const modal = document.getElementById("confirmModal");
  const cancelBtn = document.getElementById("confirmModalCancel");
  const submitBtn = document.getElementById("confirmModalSubmit");
  if (!modal || !cancelBtn || !submitBtn) return;

  cancelBtn.addEventListener("click", closeConfirmModal);
  modal.addEventListener("click", (e) => {
    if (e.target === modal) closeConfirmModal();
  });
  submitBtn.addEventListener("click", async () => {
    const fn = activeConfirmHandler;
    closeConfirmModal();
    if (typeof fn === "function") {
      await fn();
    }
  });
}
