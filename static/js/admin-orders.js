/* VoltEdge — admin-orders.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml, money, formatDate, statusBadge, toast, debounce } = VE;
  const PAY = { cod: "COD", bank_transfer: "Bank", card: "eSewa" };

  function query(page) {
    const params = new URLSearchParams();
    const search = qs("#orderSearch").value.trim();
    const status = qs("#filterOrderStatus").value;
    const payment = qs("#filterPaymentStatus").value;
    const date = qs("#filterOrderDate").value;
    if (search) params.set("search", search);
    if (status) params.set("status", status);
    if (payment) params.set("payment_status", payment);
    if (date) params.set("date", date);
    params.set("page", String(page || 1));
    return params.toString();
  }

  function row(o) {
    return '<tr><td><div class="cell-main"><div><strong><a href="/admin-panel/orders/' + o.id + '/">' + escapeHtml(o.number) + "</a></strong><span>" + formatDate(o.created_at) + "</span></div></div></td>" +
      '<td><div class="cell-main"><div><strong>' + escapeHtml(o.customer || "—") + "</strong><span>" + escapeHtml(o.email) + " · " + escapeHtml(o.phone || "no phone") + "</span></div></div></td>" +
      "<td>" + statusBadge(o.status) + "</td>" +
      "<td>" + statusBadge(o.payment_status) + '<br><span class="small muted">' + escapeHtml(PAY[o.payment_method] || o.payment_method) + "</span></td>" +
      '<td class="num">' + money(o.total) + "<br><span class=\"small muted\">" + o.total_items + " item" + (o.total_items === 1 ? "" : "s") + "</span></td>" +
      '<td><div class="actions"><a class="btn-icon" href="/admin-panel/orders/' + o.id + '/" title="Open order"><svg class="icon"><use href="#i-arrow-right"></use></svg></a></div></td></tr>';
  }

  async function load(page) {
    const box = qs("#ordersTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading orders…</div>';
    try {
      const data = await VE.get("/api/admin/orders/?" + query(page));
      const rows = data.results || [];
      qs("#orderCount").textContent = (data.count || 0) + " order" + (Number(data.count) === 1 ? "" : "s");
      if (!rows.length) {
        box.innerHTML = VE.admin.empty("No matching orders", "Try a different filter or wait for the next order to arrive.");
        qs("#ordersPagination").innerHTML = "";
        return;
      }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Order</th><th>Customer</th><th>Status</th><th>Payment</th><th>Total</th><th></th></tr></thead><tbody>' +
        rows.map(row).join("") + "</tbody></table></div>";
      qs("#ordersPagination").innerHTML = VE.admin.pagination(data, load, page, 12);
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryOrders");
      const retry = qs("#retryOrders");
      if (retry) retry.addEventListener("click", () => load(page));
    }
  }

  qs("#orderSearch").addEventListener("input", debounce(() => load(1), 350));
  ["#filterOrderStatus", "#filterPaymentStatus", "#filterOrderDate"].forEach((sel) => qs(sel).addEventListener("change", () => load(1)));
  qs("#resetOrderFilters").addEventListener("click", () => {
    qs("#orderSearch").value = "";
    qs("#filterOrderStatus").value = "";
    qs("#filterPaymentStatus").value = "";
    qs("#filterOrderDate").value = "";
    load(1);
  });
  load(1);
})();
