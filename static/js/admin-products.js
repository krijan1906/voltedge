/* ==========================================================================
   VoltEdge — admin-products.js
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, money, toast, debounce } = VE;
  let metaReady = false;

  function query() {
    const params = new URLSearchParams();
    const search = qs("#productSearch").value.trim();
    const category = qs("#filterCategory").value;
    const brand = qs("#filterBrand").value;
    const status = qs("#filterStatus").value;
    const stock = qs("#filterStock").value;
    if (search) params.set("search", search);
    if (category) params.set("category", category);
    if (brand) params.set("brand", brand);
    if (status) params.set("is_active", status);
    if (stock) params.set("stock", stock);
    return params.toString();
  }

  function stockBadge(p) {
    const stock = Number(p.stock || 0);
    const threshold = Number(p.low_stock_threshold || 5);
    if (stock === 0) return '<span class="badge badge-danger">Out of stock</span>';
    if (stock <= threshold) return '<span class="badge badge-warning">' + stock + " left</span>";
    return '<span class="badge badge-success">' + stock + " in stock</span>";
  }

  function row(p) {
    return '<tr data-product="' + p.id + '">' +
      '<td><div class="cell-main"><img class="a-thumb" src="' + escapeHtml(p.image_url || VE.imgFallback) + '" alt="" data-fallback="' + VE.imgFallback + '">' +
      '<div><strong>' + escapeHtml(p.name) + "</strong><span>SKU " + escapeHtml(p.sku) + "</span></div></div></td>" +
      "<td>" + escapeHtml(p.category_name || "—") + "<br><span class=\"small muted\">" + escapeHtml(p.brand_name || "—") + "</span></td>" +
      '<td class="num">' + money(p.price) + (p.discount_price ? '<br><span class="small muted"><s>' + money(p.discount_price) + "</s></span>" : "") + "</td>" +
      "<td>" + stockBadge(p) + "</td>" +
      "<td>" + (p.is_active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-danger">Hidden</span>') +
      (p.is_featured ? ' <span class="badge badge-violet">Featured</span>' : "") + "</td>" +
      '<td><div class="actions">' +
      '<a class="btn-icon" href="/admin-panel/products/' + p.id + '/edit/" title="Edit"><svg class="icon"><use href="#i-edit"></use></svg></a>' +
      '<button type="button" class="btn-icon" data-toggle-feature="' + p.id + '" data-value="' + (p.is_featured ? "0" : "1") + '" title="Toggle featured"><svg class="icon"><use href="#i-star"></use></svg></button>' +
      '<button type="button" class="btn-icon" data-toggle-active="' + p.id + '" data-value="' + (p.is_active ? "0" : "1") + '" title="Toggle visibility"><svg class="icon"><use href="#i-' + (p.is_active ? "eye-off" : "eye") + '"></use></svg></button>' +
      '<button type="button" class="btn-icon danger" data-delete-product="' + p.id + '" data-name="' + escapeHtml(p.name) + '" title="Delete"><svg class="icon"><use href="#i-trash"></use></svg></button>' +
      "</div></td></tr>";
  }

  async function load() {
    const box = qs("#productsTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading products…</div>';
    try {
      const data = await VE.get("/api/admin/products/?" + query());
      const rows = Array.isArray(data) ? data : (data.results || []);
      qs("#productCount").textContent = rows.length + " product" + (rows.length === 1 ? "" : "s");
      if (!rows.length) {
        box.innerHTML = VE.admin.empty("No products found", "Adjust your filters or add a new product to get started.",
          '<a class="btn btn-primary btn-sm" href="/admin-panel/products/new/">Add product</a>');
        return;
      }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Product</th><th>Category / brand</th><th>Price</th><th>Stock</th><th>Status</th><th></th></tr></thead><tbody>' +
        rows.map(row).join("") + "</tbody></table></div>";
      wireRows();
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryProducts");
      const retry = qs("#retryProducts");
      if (retry) retry.addEventListener("click", load);
    }
  }

  async function patchProduct(id, payload, message) {
    try {
      await VE.patch("/api/admin/products/" + id + "/", payload);
      toast(message, "success");
      load();
    } catch (err) {
      toast(err.message, "error");
    }
  }

  function wireRows() {
    qsa("[data-toggle-active]").forEach((btn) => btn.addEventListener("click", () => {
      const active = btn.dataset.value === "1";
      patchProduct(btn.dataset.toggleActive, { is_active: active }, active ? "Product is now visible." : "Product hidden from store.");
    }));
    qsa("[data-toggle-feature]").forEach((btn) => btn.addEventListener("click", () => {
      const featured = btn.dataset.value === "1";
      patchProduct(btn.dataset.toggleFeature, { is_featured: featured }, featured ? "Product featured." : "Product removed from featured.");
    }));
    qsa("[data-delete-product]").forEach((btn) => btn.addEventListener("click", async () => {
      const ok = await VE.confirm({
        title: "Delete this product?",
        text: "“" + btn.dataset.name + "” will be permanently removed. Products in past orders are protected and cannot be deleted.",
        confirm: "Delete product", danger: true,
      });
      if (!ok) return;
      try {
        await VE.del("/api/admin/products/" + btn.dataset.deleteProduct + "/");
        toast("Product deleted.", "success");
        load();
      } catch (err) {
        toast(err.message, "error");
      }
    }));
  }

  async function loadMeta() {
    if (metaReady) return;
    try {
      const [cats, brands] = await Promise.all([VE.get("/api/admin/categories/"), VE.get("/api/admin/brands/")]);
      const categories = Array.isArray(cats) ? cats : (cats.results || []);
      const brandList = Array.isArray(brands) ? brands : (brands.results || []);
      qs("#filterCategory").innerHTML = '<option value="">All categories</option>' + categories.map((c) =>
        '<option value="' + c.id + '">' + escapeHtml(c.name) + "</option>").join("");
      qs("#filterBrand").innerHTML = '<option value="">All brands</option>' + brandList.map((b) =>
        '<option value="' + b.id + '">' + escapeHtml(b.name) + "</option>").join("");
      metaReady = true;
    } catch (err) { /* filters still work without options */ }
  }

  function wire() {
    qs("#productSearch").addEventListener("input", debounce(load, 350));
    ["#filterCategory", "#filterBrand", "#filterStatus", "#filterStock"].forEach((sel) => qs(sel).addEventListener("change", load));
    qs("#clearProductFilters").addEventListener("click", () => {
      qs("#productSearch").value = "";
      ["#filterCategory", "#filterBrand", "#filterStatus", "#filterStock"].forEach((sel) => { qs(sel).value = ""; });
      load();
    });
  }

  wire();
  loadMeta().then(load);
})();
