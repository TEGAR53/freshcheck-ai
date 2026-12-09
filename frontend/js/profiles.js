import { api } from "./api.js";
import {
  closeAccessibleModal,
  escapeHtml,
  openAccessibleModal,
  openConfirmModal,
  showToast,
} from "./ui.js";

let cachedFruits = [];
let activeFruitId = "umum";
let onChangeCallback = null;

export function getCachedProfiles() {
  return { fruits: cachedFruits, activeFruitId };
}

export function syncFruitSelectors() {
  const headerSel = document.getElementById("fruitSelect");
  if (headerSel) {
    headerSel.innerHTML = cachedFruits
      .map(
        (f) =>
          `<option value="${escapeHtml(f.id)}">${escapeHtml(f.nama)}${
            f.is_active ? " (Aktif)" : ""
          }</option>`
      )
      .join("");
    headerSel.value = activeFruitId;
  }

  const reportSel = document.getElementById("reportFruitSelect");
  if (reportSel) {
    const prev = reportSel.value;
    reportSel.innerHTML = cachedFruits
      .map(
        (f) =>
          `<option value="${escapeHtml(f.id)}">${escapeHtml(f.nama)} (${escapeHtml(
            f.kategori
          )})</option>`
      )
      .join("");
    reportSel.value = cachedFruits.some((f) => f.id === prev) ? prev : activeFruitId;
  }
}

function renderProfilesGrid() {
  const grid = document.getElementById("profilesGrid");
  if (!grid) return;

  if (!cachedFruits.length) {
    grid.innerHTML = `<div class="col-span-full fc-panel p-8 text-center fc-text-secondary">Belum ada profil buah tersimpan. Klik "Tambah Profil Buah" untuk membuat profil baru.</div>`;
    return;
  }

  grid.innerHTML = cachedFruits
    .map((f) => {
      const isActive = Boolean(f.is_active);
      return `
        <article class="fc-panel p-5 flex flex-col justify-between gap-4" ${
          isActive ? 'style="border: 2px solid var(--brand);"' : ""
        }>
          <div class="space-y-3">
            <div class="flex items-start justify-between gap-2">
              <div>
                <div class="flex items-center gap-2 flex-wrap">
                  <h3 class="text-base font-extrabold fc-text-primary">${escapeHtml(f.nama)}</h3>
                  ${
                    isActive
                      ? `<span class="fc-tag fc-tag-segar">Profil Aktif</span>`
                      : ""
                  }
                </div>
                <p class="text-xs fc-text-secondary mt-0.5">ID: <code class="font-mono font-semibold fc-text-primary">${escapeHtml(
                  f.id
                )}</code> • ${escapeHtml(f.kategori)}</p>
              </div>
              <span class="fc-tag fc-tag-neutral">
                ${f.is_default ? "Default App" : "Kustom"}
              </span>
            </div>

            <div class="grid grid-cols-2 gap-2 text-xs fc-tabular">
              <div class="fc-inset p-2.5">
                <span class="fc-text-secondary block">Suhu Ideal</span>
                <strong class="fc-text-primary">${f.suhu_min} - ${f.suhu_max} °C</strong>
                <span class="block text-xs fc-text-secondary">Maks aman: ${f.suhu_maks_aman} °C</span>
              </div>
              <div class="fc-inset p-2.5">
                <span class="fc-text-secondary block">Kelembapan</span>
                <strong class="fc-text-primary">${f.rh_min} - ${f.rh_max} %</strong>
                <span class="block text-xs fc-text-secondary">Tol. ΔT: ${f.selisih_toleransi} °C</span>
              </div>
            </div>

            <p class="text-xs fc-text-secondary leading-relaxed">${escapeHtml(
              f.deskripsi
            )}</p>
            <div class="rounded-lg px-3 py-2 text-xs" style="background-color: var(--segar-bg); border: 1px solid var(--segar-border); color: var(--segar-ink);">
              <strong>Saran Simpan:</strong> ${escapeHtml(f.rekomendasi_simpan)}
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2 pt-3 border-t" style="border-color: var(--border-subtle);">
            ${
              isActive
                ? `<span class="fc-tag fc-tag-segar flex-1 justify-center min-h-[44px]">Sedang Digunakan</span>`
                : `<button type="button" data-action="activate" data-id="${escapeHtml(
                    f.id
                  )}" class="fc-btn fc-btn-primary flex-1">Aktifkan</button>`
            }
            <button type="button" data-action="detail" data-id="${escapeHtml(
              f.id
            )}" class="fc-btn fc-btn-secondary">Detail</button>
            <button type="button" data-action="edit" data-id="${escapeHtml(
              f.id
            )}" class="fc-btn fc-btn-secondary">Edit</button>
            <button type="button" data-action="delete" data-id="${escapeHtml(
              f.id
            )}" class="fc-btn fc-btn-danger-outline">Hapus</button>
          </div>
        </article>
      `;
    })
    .join("");
}

export async function loadProfiles() {
  const loadingEl = document.getElementById("profilesLoadingState");
  const errorEl = document.getElementById("profilesErrorState");
  const errorTextEl = document.getElementById("profilesErrorText");

  if (loadingEl) loadingEl.classList.remove("hidden");
  if (errorEl) errorEl.classList.add("hidden");

  try {
    const res = await api.listFruits();
    cachedFruits = res.fruits || [];
    activeFruitId = res.active_fruit_id || (cachedFruits[0]?.id ?? "umum");
    syncFruitSelectors();
    renderProfilesGrid();
    return { fruits: cachedFruits, activeFruitId };
  } catch (err) {
    const msg = err.message || "Gagal memuat daftar profil buah.";
    if (errorEl && errorTextEl) {
      errorTextEl.textContent = msg;
      errorEl.classList.remove("hidden");
    }
    showToast(msg, "error");
    return { fruits: cachedFruits, activeFruitId };
  } finally {
    if (loadingEl) loadingEl.classList.add("hidden");
  }
}

function openProfileDetailModal(fruit) {
  const modal = document.getElementById("profileDetailModal");
  const body = document.getElementById("profileDetailBody");
  if (!modal || !body || !fruit) return;

  body.innerHTML = `
    <div class="space-y-3 text-sm">
      <div class="flex items-center justify-between gap-2">
        <div>
          <h4 class="text-lg font-extrabold fc-text-primary">${escapeHtml(fruit.nama)}</h4>
          <p class="text-xs fc-text-secondary">ID: <code>${escapeHtml(fruit.id)}</code> • Kategori: ${escapeHtml(fruit.kategori)}</p>
        </div>
        ${
          fruit.is_active
            ? `<span class="fc-tag fc-tag-segar">Aktif</span>`
            : `<span class="fc-tag fc-tag-neutral">Tidak Aktif</span>`
        }
      </div>
      <div class="grid grid-cols-2 gap-3 text-xs fc-tabular">
        <div class="fc-inset p-3">
          <span class="fc-text-secondary block">Suhu Penyimpanan Ideal</span>
          <strong class="fc-text-primary">${fruit.suhu_min} - ${fruit.suhu_max} °C</strong>
        </div>
        <div class="fc-inset p-3">
          <span class="fc-text-secondary block">Suhu Maksimum Aman</span>
          <strong class="fc-text-primary">${fruit.suhu_maks_aman} °C</strong>
        </div>
        <div class="fc-inset p-3">
          <span class="fc-text-secondary block">Rentang Kelembapan (RH)</span>
          <strong class="fc-text-primary">${fruit.rh_min} - ${fruit.rh_max} %</strong>
        </div>
        <div class="fc-inset p-3">
          <span class="fc-text-secondary block">Toleransi ΔT / Chilling Min</span>
          <strong class="fc-text-primary">${fruit.selisih_toleransi} °C / ${
            fruit.chilling_min !== null && fruit.chilling_min !== undefined
              ? `${fruit.chilling_min} °C`
              : "Tidak diset"
          }</strong>
        </div>
      </div>
      <div class="fc-inset p-3 text-xs">
        <strong class="block fc-text-primary mb-1">Deskripsi:</strong>
        <p class="fc-text-secondary leading-relaxed">${escapeHtml(fruit.deskripsi)}</p>
      </div>
      <div class="p-3 rounded-lg text-xs" style="background-color: var(--segar-bg); border: 1px solid var(--segar-border); color: var(--segar-ink);">
        <strong class="block mb-1">Rekomendasi Penyimpanan:</strong>
        <p class="leading-relaxed">${escapeHtml(fruit.rekomendasi_simpan)}</p>
      </div>
      <p class="text-xs fc-text-secondary">${escapeHtml(fruit.parameter_note || "")}</p>
    </div>
  `;
  openAccessibleModal(modal, () => closeAccessibleModal(modal));
}

function openProfileFormModal(mode = "create", fruit = null) {
  const modal = document.getElementById("profileFormModal");
  const title = document.getElementById("profileFormTitle");
  const form = document.getElementById("profileForm");
  const errBox = document.getElementById("profileFormError");
  const idInput = document.getElementById("pfId");
  const activeWrap = document.getElementById("pfActiveWrap");
  if (!modal || !form || !title) return;

  errBox.classList.add("hidden");
  errBox.textContent = "";
  form.dataset.mode = mode;
  form.dataset.targetId = fruit ? fruit.id : "";

  if (mode === "edit" && fruit) {
    title.textContent = `Edit Profil: ${fruit.nama}`;
    idInput.value = fruit.id;
    idInput.disabled = true;
    activeWrap.classList.add("hidden");
    document.getElementById("pfNama").value = fruit.nama;
    document.getElementById("pfKategori").value = fruit.kategori;
    document.getElementById("pfSuhuMin").value = fruit.suhu_min;
    document.getElementById("pfSuhuMax").value = fruit.suhu_max;
    document.getElementById("pfSuhuMaksAman").value = fruit.suhu_maks_aman;
    document.getElementById("pfRhMin").value = fruit.rh_min;
    document.getElementById("pfRhMax").value = fruit.rh_max;
    document.getElementById("pfSelisihTol").value = fruit.selisih_toleransi;
    document.getElementById("pfChillingMin").value =
      fruit.chilling_min !== null && fruit.chilling_min !== undefined
        ? fruit.chilling_min
        : "";
    document.getElementById("pfSegarMin").value = fruit.base_hari_segar_min;
    document.getElementById("pfSegarMax").value = fruit.base_hari_segar_max;
    document.getElementById("pfWaspadaMin").value = fruit.base_hari_waspada_min;
    document.getElementById("pfWaspadaMax").value = fruit.base_hari_waspada_max;
    document.getElementById("pfDeskripsi").value = fruit.deskripsi;
    document.getElementById("pfRekomendasi").value = fruit.rekomendasi_simpan;
  } else {
    title.textContent = "Tambah Profil Buah Baru";
    form.reset();
    idInput.disabled = false;
    activeWrap.classList.remove("hidden");
    document.getElementById("pfSuhuMin").value = 8;
    document.getElementById("pfSuhuMax").value = 15;
    document.getElementById("pfSuhuMaksAman").value = 24;
    document.getElementById("pfRhMin").value = 70;
    document.getElementById("pfRhMax").value = 88;
    document.getElementById("pfSelisihTol").value = 1.5;
    document.getElementById("pfSegarMin").value = 4;
    document.getElementById("pfSegarMax").value = 7;
    document.getElementById("pfWaspadaMin").value = 1;
    document.getElementById("pfWaspadaMax").value = 2;
  }

  openAccessibleModal(modal, () => closeAccessibleModal(modal));
}

export function initProfilesView(onChange) {
  onChangeCallback = onChange;

  const addBtn = document.getElementById("addProfileBtn");
  if (addBtn) {
    addBtn.addEventListener("click", () => openProfileFormModal("create"));
  }

  const retryBtn = document.getElementById("profilesRetryBtn");
  if (retryBtn) {
    retryBtn.addEventListener("click", loadProfiles);
  }

  const grid = document.getElementById("profilesGrid");
  if (grid) {
    grid.addEventListener("click", async (e) => {
      const btn = e.target.closest("button[data-action]");
      if (!btn) return;
      const action = btn.getAttribute("data-action");
      const id = btn.getAttribute("data-id");
      const fruit = cachedFruits.find((f) => f.id === id);
      if (!fruit) return;

      if (action === "detail") {
        openProfileDetailModal(fruit);
      } else if (action === "edit") {
        openProfileFormModal("edit", fruit);
      } else if (action === "activate") {
        try {
          await api.activateFruit(id);
          await loadProfiles();
          if (onChangeCallback) await onChangeCallback(id);
          showToast(`Profil ${fruit.nama} sekarang aktif.`, "success");
        } catch (err) {
          showToast(err.message, "error");
        }
      } else if (action === "delete") {
        openConfirmModal({
          title: `Hapus Profil ${fruit.nama}?`,
          message: `Profil "${fruit.nama}" akan dihapus permanen dari database SQLite.`,
          confirmText: "Hapus Profil",
          variant: "danger",
          onConfirm: async () => {
            try {
              const res = await api.deleteFruit(id);
              await loadProfiles();
              if (onChangeCallback) await onChangeCallback(res.active_fruit_id);
              showToast(`Profil ${fruit.nama} berhasil dihapus.`, "warning");
            } catch (err) {
              showToast(err.message, "error");
            }
          },
        });
      }
    });
  }

  const detailModal = document.getElementById("profileDetailModal");
  const detailClose = document.getElementById("profileDetailClose");
  if (detailModal && detailClose) {
    detailClose.addEventListener("click", () => closeAccessibleModal(detailModal));
    detailModal.addEventListener("click", (e) => {
      if (e.target === detailModal) closeAccessibleModal(detailModal);
    });
  }

  const formModal = document.getElementById("profileFormModal");
  const formCancel = document.getElementById("profileFormCancel");
  const form = document.getElementById("profileForm");
  if (formModal && formCancel) {
    formCancel.addEventListener("click", () => closeAccessibleModal(formModal));
    formModal.addEventListener("click", (e) => {
      if (e.target === formModal) closeAccessibleModal(formModal);
    });
  }

  if (form) {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("profileFormError");
      errBox.classList.add("hidden");

      const chillingRaw = document.getElementById("pfChillingMin").value.trim();
      const payload = {
        nama: document.getElementById("pfNama").value.trim(),
        kategori: document.getElementById("pfKategori").value.trim(),
        suhu_min: Number(document.getElementById("pfSuhuMin").value),
        suhu_max: Number(document.getElementById("pfSuhuMax").value),
        suhu_maks_aman: Number(document.getElementById("pfSuhuMaksAman").value),
        rh_min: Number(document.getElementById("pfRhMin").value),
        rh_max: Number(document.getElementById("pfRhMax").value),
        selisih_toleransi: Number(document.getElementById("pfSelisihTol").value),
        chilling_min: chillingRaw === "" ? null : Number(chillingRaw),
        base_hari_segar_min: Number(document.getElementById("pfSegarMin").value),
        base_hari_segar_max: Number(document.getElementById("pfSegarMax").value),
        base_hari_waspada_min: Number(document.getElementById("pfWaspadaMin").value),
        base_hari_waspada_max: Number(document.getElementById("pfWaspadaMax").value),
        deskripsi: document.getElementById("pfDeskripsi").value.trim(),
        rekomendasi_simpan: document.getElementById("pfRekomendasi").value.trim(),
      };

      const mode = form.dataset.mode;
      try {
        if (mode === "edit") {
          const targetId = form.dataset.targetId;
          await api.updateFruit(targetId, payload);
          showToast(`Profil ${payload.nama} berhasil diperbarui.`, "success");
        } else {
          const customId = document.getElementById("pfId").value.trim();
          if (customId) payload.id = customId;
          payload.is_active = document.getElementById("pfIsActive").checked;
          await api.createFruit(payload);
          showToast(`Profil ${payload.nama} berhasil ditambahkan.`, "success");
        }
        closeAccessibleModal(formModal);
        const state = await loadProfiles();
        if (onChangeCallback) await onChangeCallback(state.activeFruitId);
      } catch (err) {
        errBox.textContent = err.message || "Gagal menyimpan profil.";
        errBox.classList.remove("hidden");
      }
    });
  }
}
