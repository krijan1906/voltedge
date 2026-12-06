/* VoltEdge — admin-brands.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, toast, debounce } = VE;

  function row(b) {
    return '<tr><td><div class="cell-main">' +
      (b.logo_url ? '<img class="a-thumb" src="' + escapeHtml(b.logo_url) + '" alt="" data-fallback="' + VE.imgFallback + '">' : '<span class="avatar">' + escapeHtml((b.name || "B").charAt(0)) + "</span>") +
      '<div><strong>' + escapeHtml(b.name) + "</strong><span>/" + escapeHtml(b.slug) + "</span></div></div></td>" +
      '<td class="small muted">' + escapeHtml(b.description || "—") + "</td>" +
      '<td><span class="badge badge-info">' + Number(b.product_count || 0) + " products</span></td>" +
      "<td>" + (b.is_active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-danger">Hidden</span>') + "</td>" +
      '<td><div class="actions"><button type="button" class="btn-icon" data-edit="' + b.id + '" title="Edit"><svg class="icon"><use href="#i-edit"></use></svg></button>' +
      '<button type="button" class="btn-icon danger" data-delete="' + b.id + '" data-name="' + escapeHtml(b.name) + '" title="Delete"><svg class="icon"><use href="#i-trash"></use></svg></button></div></td></tr>';
  }

  async function load() {
    const box = qs("#brandsTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading brands…</div>';
    try {
      const search = qs("#brandSearch").value.trim();
      const data = await VE.get("/api/admin/brands/" + (search ? "?search=" + encodeURIComponent(search) : ""));
      const rows = Array.isArray(data) ? data : (data.results || []);
      qs("#brandCount").textContent = rows.length + " brand" + (rows.length === 1 ? "" : "s");
      if (!rows.length) { box.innerHTML = VE.admin.empty("No brands", "Add the manufacturers whose products you sell."); return; }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Brand</th><th>Description</th><th>Products</th><th>Status</th><th></th></tr></thead><tbody>' +
        rows.map(row).join("") + "</tbody></table></div>";
      qsa("[data-edit]").forEach((btn) => btn.addEventListener("click", () => {
        const brand = rows.find((b) => b.id === Number(btn.dataset.edit));
        if (brand) openModal(brand);
      }));
      qsa("[data-delete]").forEach((btn) => btn.addEventListener("click", async () => {
        const ok = await VE.confirm({ title: "Delete this brand?", text: "“" + btn.dataset.name + "” can only be deleted when no products use it.", confirm: "Delete", danger: true });
        if (!ok) return;
        try {
          await VE.del("/api/admin/brands/" + btn.dataset.delete + "/");
          toast("Brand deleted.", "success");
          load();
        } catch (err) { toast(err.message, "error"); }
      }));
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryBrands");
      const retry = qs("#retryBrands");
      if (retry) retry.addEventListener("click", load);
    }
  }

  function openModal(brand) {
    const b = brand || {};
    const card = VE.openModal('<div class="modal-head"><div><h3>' + (brand ? "Edit brand" : "New brand") + "</h3><p>Brand identity used across catalog pages.</p></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<form id="brandForm"><div class="form-alert" hidden></div><div class="form-grid">' +
      '<div class="field span-2"><label for="brandName">Name</label><input type="text" id="brandName" name="name" required maxlength="120" value="' + escapeHtml(b.name || "") + '"></div>' +
      '<div class="field span-2"><label for="brandWebsite">Website</label><input type="url" id="brandWebsite" name="website" placeholder="https://example.com" value="' + escapeHtml(b.website || "") + '"></div>' +
      '<div class="field span-2"><label for="brandDescription">Description</label><textarea class="textarea" id="brandDescription" name="description" rows="3" maxlength="1000">' + escapeHtml(b.description || "") + "</textarea></div>" +
      '<div class="field span-2"><label for="brandLogo">Brand logo</label><input type="file" id="brandLogo" name="logo" accept="image/png,image/jpeg,image/webp">' +
      '<span class="hint">JPG, PNG or WebP · max 5 MB</span></div>' +
      '<div class="field span-2"><label class="checkline"><input type="checkbox" id="brandActive" name="is_active"' + (b.is_active === false ? "" : " checked") + "> Visible in the storefront</label></div>" +
      "</div><div class=\"modal-actions\"><button type=\"button\" class=\"btn btn-outline\" data-modal-close>Cancel</button>" +
      '<button type="submit" class="btn btn-primary">' + (brand ? "Save changes" : "Create brand") + "</button></div></form>");
    const form = card.querySelector("#brandForm");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const name = form.name.value.trim();
      if (!name) { toast("Brand name is required.", "warning"); return; }
      const data = new FormData();
      data.append("name", name);
      data.append("website", form.website.value.trim());
      data.append("description", form.description.value.trim());
      data.append("is_active", form.is_active ? (form.is_active.checked ? "true" : "false") : "true");
      const file = qs("#brandLogo").files[0];
      if (file) data.append("logo", file);
      VE.setLoading(button, true, "Saving…");
      try {
        if (brand) await VE.request("/api/admin/brands/" + brand.id + "/", { method: "PATCH", body: data });
        else await VE.request("/api/admin/brands/", { method: "POST", body: data });
        VE.closeModal();
        toast(brand ? "Brand updated." : "Brand created.", "success");
        load();
      } catch (err) {
        toast(VE.firstError(err.data) || err.message, "error");
      } finally {
        VE.setLoading(button, false);
      }
    });
  }

  qs("#addBrand").addEventListener("click", () => openModal(null));
  qs("#brandSearch").addEventListener("input", debounce(load, 350));
  load();
})();
