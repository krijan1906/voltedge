/* VoltEdge — admin-dashboard.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml, money, formatDate, statusBadge, toast } = VE;

  function statCard(icon, tone, value, label, change) {
    return '<div class="stat-card"><div class="stat-top"><span class="stat-icon ' + (tone || "") + '"><svg class="icon"><use href="#i-' + icon + '"></use></svg></span>' +
      (change ? '<span class="stat-change">' + escapeHtml(change) + "</span>" : "") + "</div>" +
      "<strong>" + escapeHtml(value) + "</strong><span>" + escapeHtml(label) + "</span></div>";
  }

  function renderStats(cards) {
    qs("#statGrid").innerHTML = [
      statCard("dollar", "green", money(cards.total_revenue), "Paid revenue", "Verified payments"),
      statCard("box", "", Number(cards.total_orders).toLocaleString(), "Total orders", cards.pending_orders + " pending"),
      statCard("users", "violet", Number(cards.total_users).toLocaleString(), "Customers", "Registered accounts"),
      statCard("package", "", Number(cards.total_products).toLocaleString(), "Active products", cards.total_categories + " categories"),
      statCard("alert", "orange", Number(cards.low_stock), "Low stock", "Needs attention"),
      statCard("x-circle", "red", Number(cards.out_of_stock), "Out of stock", "Unavailable"),
      statCard("truck", "", Number(cards.completed_orders).toLocaleString(), "Delivered orders", cards.cancelled_orders + " cancelled"),
      statCard("chart", "", money(cards.gross_order_value), "Gross order value", "All non-cancelled"),
    ].join("");
  }

  function renderChart(points) {
    const box = qs("#salesChart");
    const total = points.reduce((sum, p) => sum + Number(p.revenue || 0), 0);
    const chartTotal = qs("#chartTotal");
    if (chartTotal) chartTotal.textContent = money(total) + " total";
    const max = Math.max(1, ...points.map((p) => Number(p.revenue || 0)));
    box.innerHTML = '<div class="bar-chart">' + points.map((p) => {
      const height = Math.max(2, Math.round((Number(p.revenue || 0) / max) * 88));
      return '<div class="bar-col" title="' + escapeHtml(p.date) + ": " + money(p.revenue) + ", " + p.orders + ' orders">' +
        '<span class="bar-value">' + (Number(p.revenue) > 0 ? VE.compactMoney(p.revenue) : "") + "</span>" +
        '<div class="bar" style="height:' + height + '%"></div><span class="bar-label">' + escapeHtml(p.label) + "</span></div>";
    }).join("") + "</div>";
  }

  function renderOrderStatus(rows) {
    const total = rows.reduce((sum, r) => sum + Number(r.value || 0), 0) || 1;
    qs("#orderStatus").innerHTML = rows.map((r) => {
      const pct = Math.round((Number(r.value || 0) / total) * 100);
      return '<div style="margin-bottom:12px"><div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:4px">' +
        "<span>" + escapeHtml(r.label) + "</span><strong>" + r.value + "</strong></div>" +
        '<div class="progress"><span style="width:' + pct + '%"></span></div></div>';
    }).join("");
  }

  function renderRecentOrders(orders) {
    const box = qs("#recentOrders");
    if (!orders.length) { box.innerHTML = VE.admin.empty("No orders yet", "New orders will appear here in real time."); return; }
    box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Order</th><th>Customer</th><th>Status</th><th>Total</th><th></th></tr></thead><tbody>' +
      orders.map((o) =>
        '<tr><td><div class="cell-main"><div><strong>' + escapeHtml(o.number) + "</strong><span>" + formatDate(o.created_at) + "</span></div></div></td>" +
        "<td>" + escapeHtml(o.customer || "—") + "<br><span class=\"small muted\">" + escapeHtml(o.email) + "</span></td>" +
        "<td>" + statusBadge(o.status) + "</td><td class=\"num\">" + money(o.total) + "</td>" +
        '<td class="actions"><a class="btn-icon" href="/admin-panel/orders/' + o.id + '/" aria-label="View order"><svg class="icon"><use href="#i-arrow-right"></use></svg></a></td></tr>'
      ).join("") + "</tbody></table></div>";
  }

  function renderStock(data) {
    const low = data.low_stock_products || [];
    const out = data.out_of_stock_products || [];
    const rows = [];
    out.forEach((p) => rows.push({ name: p.name, sku: p.sku, stock: 0, tone: "badge-danger" }));
    low.forEach((p) => rows.push({ name: p.name, sku: p.sku, stock: p.stock, tone: "badge-warning" }));
    const box = qs("#stockAlerts");
    if (!rows.length) { box.innerHTML = VE.admin.empty("Stock looks healthy", "No low or out-of-stock products right now."); return; }
    box.innerHTML = '<div class="table-wrap"><table class="a-table"><tbody>' + rows.slice(0, 8).map((r) =>
      '<tr><td><div class="cell-main"><div><strong>' + escapeHtml(r.name) + '</strong><span>' + escapeHtml(r.sku) + "</span></div></div></td>" +
      '<td style="text-align:right"><span class="badge ' + r.tone + '">' + (r.stock === 0 ? "Out" : r.stock + " left") + "</span></td></tr>"
    ).join("") + "</tbody></table></div>";
    const health = qs("#storeHealth");
    if (health) health.textContent = out.length ? out.length + " products are out of stock. Restock soon to avoid lost sales." :
      (low.length ? low.length + " products are running low. Review the inventory page." : "All products are comfortably stocked.");
  }

  function renderTop(products) {
    const box = qs("#topProducts");
    if (!products.length) { box.innerHTML = VE.admin.empty("No sales data yet", "Top sellers appear after the first delivered orders."); return; }
    box.innerHTML = '<div class="table-wrap"><table class="a-table"><tbody>' + products.map((p, i) =>
      '<tr><td style="width:26px;color:var(--a-muted-2);font-weight:700">' + (i + 1) + "</td>" +
      '<td><div class="cell-main"><div><strong>' + escapeHtml(p.name) + "</strong><span>" + p.sold + " sold · " + p.stock + " in stock</span></div></div></td>" +
      '<td class="num">' + money(p.price) + "</td></tr>"
    ).join("") + "</tbody></table></div>";
  }

  function renderUsers(users) {
    const box = qs("#recentUsers");
    if (!users.length) { box.innerHTML = VE.admin.empty("No customers yet", "New registrations will show up here."); return; }
    box.innerHTML = '<div class="table-wrap"><table class="a-table"><tbody>' + users.map((u) =>
      '<tr><td><div class="avatar-cell"><span class="avatar">' + escapeHtml(VE.initials(u.first_name || u.email, u.last_name)) + "</span>" +
      "<div><strong>" + escapeHtml(u.full_name || u.email) + "</strong><span>" + escapeHtml(u.email) + "</span></div></div></td>" +
      '<td style="text-align:right"><span class="badge ' + (u.is_active ? "badge-success" : "badge-danger") + '">' + (u.is_active ? "Active" : "Inactive") + "</span></td></tr>"
    ).join("") + "</tbody></table></div>";
  }

  async function boot() {
    try {
      const data = await VE.get("/api/admin/dashboard/");
      renderStats(data.cards);
      renderChart(data.sales_chart || []);
      renderOrderStatus(data.order_status || []);
      renderRecentOrders(data.recent_orders || []);
      renderStock(data);
      renderTop(data.top_products || []);
      renderUsers(data.recent_users || []);
      VE.admin.refreshPending();
    } catch (err) {
      qs("#statGrid").innerHTML = '<div class="panel" style="grid-column:1/-1">' + VE.admin.errorPanel(err, "retryDash") + "</div>";
      const retry = qs("#retryDash");
      if (retry) retry.addEventListener("click", boot);
      toast("Dashboard data could not load.", "error");
    }
  }
  boot();
})();
