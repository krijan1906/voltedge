/* VoltEdge — admin-categories.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, toast, debounce } = VE;

  function row(c) {
    return '<tr><td><div class="cell-main"><img class="a-thumb" src="' + escapeHtml(c.image_url || VE.imgFallback) + '" alt="" data-fallback="' + VE.imgFallback + '">' +
      '<div><strong>' + escapeHtml(c.name) + "</strong><span>/" + escapeHtml(c.slug) + "</span></div></div></td>" +
      '<td class="small muted">' + escapeHtml(c.description || "—") + "</td>" +
      '<td><span class="badge badge-info">' + Number(c.product_count || 0) + " products</span></td>" +
      "<td>" + (c.is_active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-danger">Hidden</span>') + "</td>" +
      '<td class="num">' + Number(c.display_order || 0) + "</td>" +
      '<td><div class="actions"><button type="button" class="btn-icon" data-edit="' + c.id + '" title="Edit"><svg class="icon"><use href="#i-edit"></use></svg></button>' +
      '<button type="button" class="btn-icon danger" data-delete="' + c.id + '" data-name="' + escapeHtml(c.name) + '" title="Delete"><svg class="icon"><use href="#i-trash"></use></svg></button></div></td></tr>';
  }

  async function load() {
    const box = qs("#categoriesTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading categories…</div>';
    try {
      const search = qs("#categorySearch").value.trim();
      const data = await VE.get("/api/admin/categories/" + (search ? "?search=" + encodeURIComponent(search) : ""));
      const rows = Array.isArray(data) ? data : (data.results || []);
      qs("#categoryCount").textContent = rows.length + " categor" + (rows.length === 1 ? "y" : "ies");
      if (!rows.length) { box.innerHTML = VE.admin.empty("No categories", "Create your first category to start organising products."); return; }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Category</th><th>Description</th><th>Products</th><th>Status</th><th>Order</th><th></th></tr></thead><tbody>' +
        rows.map(row).join("") + "</tbody></table></div>";
      qsa("[data-edit]").forEach((btn) => btn.addEventListener("click", () => {
        const category = rows.find((c) => c.id === Number(btn.dataset.edit));
        if (category) openModal(category);
      }));
      qsa("[data-delete]").forEach((btn) => btn.addEventListener("click", async () => {
        const ok = await VE.confirm({ title: "Delete this category?", text: "“" + btn.dataset.name + "” can only be deleted when no products use it.", confirm: "Delete", danger: true });
        if (!ok) return;
        try {
          await VE.del("/api/admin/categories/" + btn.dataset.delete + "/");
          toast("Category deleted.", "success");
          load();
        } catch (err) { toast(err.message, "error"); }
      }));
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryCats");
      const retry = qs("#retryCats");
      if (retry) retry.addEventListener("click", load);
    }
  }

  function openModal(category) {
    const c = category || {};
    const card = VE.openModal('<div class="modal-head"><div><h3>' + (category ? "Edit category" : "New category") + "</h3><p>Shown on the homepage and catalog filters.</p></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<form id="categoryForm"><div class="form-alert" hidden></div><div class="form-grid">' +
      '<div class="field span-2"><label for="catName">Name</label><input type="text" id="catName" name="name" required maxlength="120" value="' + escapeHtml(c.name || "") + '"></div>' +
      '<div class="field"><label for="catIcon">Icon key</label><input type="text" id="catIcon" name="icon" maxlength="40" placeholder="tag" value="' + escapeHtml(c.icon || "tag") + '"><span class="hint">tag, layers, box, chart, shield, bolt, grid, headset</span></div>' +
      '<div class="field"><label for="catOrder">Display order</label><input type="number" id="catOrder" name="display_order" min="0" value="' + Number(c.display_order || 0) + '"></div>' +
      '<div class="field span-2"><label for="catDescription">Description</label><textarea class="textarea" id="catDescription" name="description" rows="3" maxlength="1000">' + escapeHtml(c.description || "") + "</textarea></div>" +
      '<div class="field span-2"><label for="catImage">Category image</label><input type="file" id="catImage" name="image" accept="image/png,image/jpeg,image/webp">' +
      '<span class="hint">JPG, PNG or WebP · max 5 MB</span></div>' +
      '<div class="field span-2"><label class="checkline"><input type="checkbox" id="catActive" name="is_active"' + (c.is_active === false ? "" : " checked") + "> Visible in the storefront</label></div>" +
      "</div><div class=\"modal-actions\"><button type=\"button\" class=\"btn btn-outline\" data-modal-close>Cancel</button>" +
      '<button type="submit" class="btn btn-primary">' + (category ? "Save changes" : "Create category") + "</button></div></form>");
    const form = card.querySelector("#categoryForm");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const name = form.name.value.trim();
      if (!name) { toast("Category name is required.", "warning"); return; }
      const data = new FormData();
      data.append("name", name);
      data.append("icon", form.icon.value.trim());
      data.append("description", form.description.value.trim());
      data.append("display_order", form.display_order.value || "0");
      data.append("is_active", form.is_active ? (form.is_active.checked ? "true" : "false") : "true");
      const file = qs("#catImage").files[0];
      if (file) data.append("image", file);
      VE.setLoading(button, true, "Saving…");
      try {
        if (category) await VE.request("/api/admin/categories/" + category.id + "/", { method: "PATCH", body: data });
        else await VE.request("/api/admin/categories/", { method: "POST", body: data });
        VE.closeModal();
        toast(category ? "Category updated." : "Category created.", "success");
        load();
      } catch (err) {
        toast(VE.firstError(err.data) || err.message, "error");
      } finally {
        VE.setLoading(button, false);
      }
    });
  }

  qs("#addCategory").addEventListener("click", () => openModal(null));
  qs("#categorySearch").addEventListener("input", debounce(load, 350));
  load();
})();
