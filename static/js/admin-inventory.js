/* VoltEdge — admin-inventory.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, money, formatDate, toast, debounce } = VE;
  let tab = "stock";
  let productsCache = null;

  function renderStats(s) {
    qs("#inventoryStats").innerHTML =
      '<div class="stat-card"><div class="stat-top"><span class="stat-icon"><svg class="icon"><use href="#i-package"></use></svg></span></div><strong>' + Number(s.total_units).toLocaleString() + "</strong><span>Units on hand</span></div>" +
      '<div class="stat-card"><div class="stat-top"><span class="stat-icon green"><svg class="icon"><use href="#i-dollar"></use></svg></span></div><strong>' + money(s.stock_value) + "</strong><span>Stock value at retail</span></div>" +
      '<div class="stat-card"><div class="stat-top"><span class="stat-icon orange"><svg class="icon"><use href="#i-alert"></use></svg></span></div><strong>' + s.low_stock + "</strong><span>Low stock products</span></div>" +
      '<div class="stat-card"><div class="stat-top"><span class="stat-icon red"><svg class="icon"><use href="#i-x-circle"></use></svg></span></div><strong>' + s.out_of_stock + "</strong><span>Out of stock</span></div>";
  }

  async function loadSummary() {
    try { renderStats(await VE.get("/api/admin/inventory/summary/")); }
    catch (err) { /* table still loads */ }
  }

  function stockBadge(p) {
    if (p.stock_status === "out_of_stock" || p.stock === 0) return '<span class="badge badge-danger">Out of stock</span>';
    if (p.stock_status === "low_stock") return '<span class="badge badge-warning">Low · ' + p.stock + "</span>";
    return '<span class="badge badge-success">' + p.stock + " in stock</span>";
  }

  async function loadStock(page) {
    const box = qs("#inventoryContent");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading stock…</div>';
    try {
      const params = new URLSearchParams();
      const search = qs("#inventorySearch").value.trim();
      const status = qs("#inventoryStatus").value;
      if (search) params.set("search", search);
      if (status) params.set("status", status);
      params.set("page", String(page || 1));
      const data = await VE.get("/api/admin/inventory/?" + params.toString());
      const rows = data.results || [];
      qs("#inventoryCount").textContent = (data.count || 0) + " product" + (Number(data.count) === 1 ? "" : "s");
      if (!rows.length) {
        box.innerHTML = VE.admin.empty("No products match", "Try another search or stock filter.");
        qs("#inventoryPagination").innerHTML = "";
        return;
      }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Product</th><th>Category</th><th>Unit price</th><th>Stock</th><th>Threshold</th><th>Stock value</th><th></th></tr></thead><tbody>' +
        rows.map((p) =>
          '<tr><td><div class="cell-main"><div><strong>' + escapeHtml(p.name) + "</strong><span>SKU " + escapeHtml(p.sku) + "</span></div></div></td>" +
          "<td>" + escapeHtml(p.category || "—") + "<br><span class=\"small muted\">" + escapeHtml(p.brand || "—") + "</span></td>" +
          '<td class="num">' + money(p.price) + "</td><td>" + stockBadge(p) + "</td>" +
          '<td class="num">' + p.low_stock_threshold + "</td>" +
          '<td class="num">' + money(p.stock_value) + "</td>" +
          '<td><div class="actions"><button type="button" class="btn-icon" data-adjust="' + p.id + '" title="Adjust stock"><svg class="icon"><use href="#i-edit"></use></svg></button></div></td></tr>'
        ).join("") + "</tbody></table></div>";
      qsa("[data-adjust]").forEach((btn) => btn.addEventListener("click", () => {
        const product = rows.find((p) => p.id === Number(btn.dataset.adjust));
        openAdjust(product);
      }));
      qs("#inventoryPagination").innerHTML = VE.admin.pagination(data, loadStock, page, 12);
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryInventory");
      const retry = qs("#retryInventory");
      if (retry) retry.addEventListener("click", () => loadStock(page));
    }
  }

  async function loadHistory(page) {
    const box = qs("#inventoryContent");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading movement history…</div>';
    try {
      const params = new URLSearchParams();
      const search = qs("#inventorySearch").value.trim();
      if (search) params.set("search", search);
      params.set("page", String(page || 1));
      const data = await VE.get("/api/admin/inventory/history/?" + params.toString());
      const rows = data.results || [];
      qs("#inventoryCount").textContent = (data.count || 0) + " movement" + (Number(data.count) === 1 ? "" : "s");
      if (!rows.length) {
        box.innerHTML = VE.admin.empty("No stock movements yet", "Adjustments, sales and cancellations will be recorded here.");
        qs("#inventoryPagination").innerHTML = "";
        return;
      }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Product</th><th>Change</th><th>Before → after</th><th>Reason</th><th>By</th><th>When</th></tr></thead><tbody>' +
        rows.map((h) => {
          const change = Number(h.quantity_change);
          return '<tr class="' + (change < 0 ? "row-warn" : "") + '"><td><div class="cell-main"><div><strong>' + escapeHtml(h.product_name) + "</strong><span>SKU " + escapeHtml(h.sku) + "</span></div></div></td>" +
            '<td><span class="badge ' + (change > 0 ? "badge-success" : "badge-danger") + '">' + (change > 0 ? "+" : "") + change + "</span></td>" +
            '<td class="num">' + h.previous_stock + " → " + h.new_stock + "</td>" +
            "<td>" + escapeHtml(h.reason) + (h.order_number ? "<br><span class=\"small muted\">" + escapeHtml(h.order_number) + "</span>" : "") + "</td>" +
            '<td class="small muted">' + escapeHtml(h.created_by_email || "System") + "</td>" +
            '<td class="small muted">' + formatDate(h.created_at, true) + "</td></tr>";
        }).join("") + "</tbody></table></div>";
      qs("#inventoryPagination").innerHTML = VE.admin.pagination(data, loadHistory, page, 12);
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryHistory");
      const retry = qs("#retryHistory");
      if (retry) retry.addEventListener("click", () => loadHistory(page));
    }
  }

  function load(page) { return tab === "history" ? loadHistory(page) : loadStock(page); }

  async function openAdjust(preset) {
    if (!productsCache) {
      try {
        const data = await VE.get("/api/admin/products/");
        productsCache = Array.isArray(data) ? data : (data.results || []);
      } catch (err) { toast("Could not load product list.", "error"); return; }
    }
    const card = VE.openModal('<div class="modal-head"><div><h3>Adjust stock</h3><p>Every change is written to the audit history.</p></div>' +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<form id="adjustForm"><div class="form-alert" hidden></div>' +
      '<div class="field"><label for="adjustProduct">Product</label><select class="select" id="adjustProduct" required>' +
      '<option value="">Choose a product…</option>' + productsCache.map((p) =>
        '<option value="' + p.id + '"' + (preset && preset.id === p.id ? " selected" : "") + ">" + escapeHtml(p.name) + " · " + escapeHtml(p.sku) + " (" + p.stock + " in stock)</option>").join("") +
      "</select></div>" +
      '<div class="field"><label for="adjustQty">Quantity change</label><input type="number" id="adjustQty" step="1" required placeholder="e.g. 10 to add, -3 to remove">' +
      '<span class="hint" id="adjustHint">Positive numbers add stock, negative numbers remove it.</span></div>' +
      '<div class="field"><label for="adjustReason">Reason</label><input type="text" id="adjustReason" maxlength="180" required value="Manual adjustment" placeholder="New shipment, damage, stock count…"></div>' +
      '<div class="modal-actions"><button type="button" class="btn btn-outline" data-modal-close>Cancel</button>' +
      '<button type="submit" class="btn btn-primary">Save adjustment</button></div></form>');
    const form = card.querySelector("#adjustForm");
    if (preset) qs("#adjustHint").textContent = "Current stock: " + preset.stock + ". This product is selected.";
    qs("#adjustProduct").addEventListener("change", () => {
      const product = productsCache.find((p) => p.id === Number(qs("#adjustProduct").value));
      if (product) qs("#adjustHint").textContent = "Current stock: " + product.stock + ". Enter the change amount above.";
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const productId = Number(qs("#adjustProduct").value);
      const change = Number(qs("#adjustQty").value);
      if (!productId) { toast("Choose a product.", "warning"); return; }
      if (!change) { toast("Enter a non-zero quantity change.", "warning"); return; }
      VE.setLoading(button, true, "Saving…");
      try {
        const data = await VE.post("/api/admin/inventory/adjust/", {
          product_id: productId,
          quantity_change: change,
          reason: qs("#adjustReason").value.trim() || "Manual adjustment",
        });
        VE.closeModal();
        toast(data.detail || "Stock adjusted.", "success");
        productsCache = null;
        loadSummary();
        load(tab === "history" ? 1 : undefined);
      } catch (err) {
        toast(VE.firstError(err.data) || err.message, "error");
      } finally { VE.setLoading(button, false); }
    });
  }

  qsa("[data-inv-tab]").forEach((btn) => btn.addEventListener("click", () => {
    tab = btn.dataset.invTab;
    qsa("[data-inv-tab]").forEach((b) => b.classList.toggle("is-active", b === btn));
    qs("#inventoryStatus").style.display = tab === "stock" ? "" : "none";
    qs("#inventorySearch").value = "";
    load(1);
  }));
  qs("#inventorySearch").addEventListener("input", debounce(() => load(1), 350));
  qs("#inventoryStatus").addEventListener("change", () => load(1));
  qs("#resetInventory").addEventListener("click", () => {
    qs("#inventorySearch").value = "";
    qs("#inventoryStatus").value = "";
    load(1);
  });
  qs("#openAdjust").addEventListener("click", () => openAdjust(null));
  loadSummary();
  load(1);
})();
