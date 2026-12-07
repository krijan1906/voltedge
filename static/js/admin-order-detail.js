/* VoltEdge — admin-order-detail.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, money, formatDate, statusBadge, toast } = VE;
  const root = qs("#orderDetailRoot");
  if (!root) return;
  const orderId = root.dataset.orderId;
  const TRANSITIONS = {
    pending: ["confirmed", "cancelled"],
    confirmed: ["processing", "cancelled"],
    processing: ["shipped", "cancelled"],
    shipped: ["delivered"],
    delivered: [],
    cancelled: [],
  };
  const STATUS_LABELS = { pending: "Pending", confirmed: "Confirmed", processing: "Processing", shipped: "Shipped", delivered: "Delivered", cancelled: "Cancelled" };
  const PAY_LABELS = { pending: "Pending", paid: "Paid", failed: "Failed", refunded: "Refunded", cancelled: "Cancelled" };
  let order = null;

  function timelineMarkup(o) {
    const steps = [
      ["pending", "Order placed", o.created_at],
      ["confirmed", "Confirmed", o.confirmed_at],
      ["processing", "Processing", null],
      ["shipped", "Shipped", o.shipped_at],
      ["delivered", "Delivered", o.delivered_at],
    ];
    const idx = { pending: 0, confirmed: 1, processing: 2, shipped: 3, delivered: 4 }[o.status];
    if (o.status === "cancelled") {
      return '<div class="form-alert"><svg class="icon"><use href="#i-x-circle"></use></svg><span>Order cancelled' +
        (o.cancelled_at ? " on " + formatDate(o.cancelled_at, true) : "") + ". Stock was restored automatically.</span></div>";
    }
    return '<div class="timeline">' + steps.map(([key, label, stamp], i) =>
      '<div class="timeline-item ' + (i < idx ? "done" : i === idx ? "current" : "") + '"><span class="timeline-dot"></span>' +
      "<strong>" + label + "</strong><span>" + (stamp ? formatDate(stamp, true) + " · " : "") +
      (i < idx ? "Completed" : i === idx ? "Current stage" : "Pending") + "</span></div>"
    ).join("") + "</div>";
  }

  function render(o) {
    order = o;
    document.title = "Order " + o.number + " · VoltEdge Admin";
    const payment = o.payments && o.payments.length ? o.payments[0] : null;
    const allowed = TRANSITIONS[o.status] || [];
    root.innerHTML =
      '<div class="admin-page-head"><div><a class="small muted" href="/admin-panel/orders/" style="font-weight:600">← All orders</a>' +
      '<h2 style="margin-top:6px">Order ' + escapeHtml(o.number) + " " + statusBadge(o.status) + " " + statusBadge(o.payment_status) + "</h2>" +
      "<p>Placed " + formatDate(o.created_at, true) + " by " + escapeHtml(o.full_name) + " · " + o.total_items + " item" + (o.total_items === 1 ? "" : "s") + "</p></div>" +
      '<div class="admin-actions"><button type="button" class="btn btn-outline btn-sm" id="copyOrder"><svg class="icon"><use href="#i-copy"></use></svg> Copy number</button>' +
      '<button type="button" class="btn btn-outline btn-sm" id="printOrder"><svg class="icon"><use href="#i-printer"></use></svg> Print</button></div></div>' +
      '<div class="detail-grid"><div>' +
      '<section class="panel"><div class="panel-head"><div><h3>Items</h3><p>' + o.total_items + " units in this order</p></div></div><div class=\"panel-body tight\">" +
      '<div class="table-wrap"><table class="a-table"><thead><tr><th>Product</th><th>SKU</th><th>Qty</th><th>Unit</th><th>Total</th></tr></thead><tbody>' +
      o.items.map((item) =>
        '<tr><td><div class="cell-main"><img class="a-thumb" src="' + escapeHtml(item.image_url || VE.imgFallback) + '" alt="" data-fallback="' + VE.imgFallback + '">' +
        "<div><strong>" + escapeHtml(item.product_name) + "</strong></div></div></td>" +
        "<td class=\"small muted\">" + escapeHtml(item.sku) + "</td><td>" + item.quantity + "</td>" +
        '<td class="num">' + money(item.unit_price) + '</td><td class="num">' + money(item.line_total) + "</td></tr>"
      ).join("") + "</tbody></table></div></div></section>" +

      '<section class="panel"><div class="panel-head"><h3>Customer & delivery</h3></div><div class="panel-body"><div class="detail-list">' +
      "<div><span>Recipient</span><strong>" + escapeHtml(o.full_name) + "</strong></div>" +
      "<div><span>Email</span><strong><a href=\"mailto:" + escapeHtml(o.email) + "\">" + escapeHtml(o.email) + "</a></strong></div>" +
      "<div><span>Phone</span><strong>" + escapeHtml(o.phone) + "</strong></div>" +
      "<div><span>Placed</span><strong>" + formatDate(o.created_at, true) + "</strong></div></div>" +
      '<div class="info-block" style="margin-top:14px"><strong>Shipping address</strong>' + escapeHtml(o.address_line1) +
      (o.address_line2 ? ", " + escapeHtml(o.address_line2) : "") + "<br>" + escapeHtml(o.city) +
      (o.state ? ", " + escapeHtml(o.state) : "") + " " + escapeHtml(o.postal_code || "") + "<br>" + escapeHtml(o.country) + "</div>" +
      (o.notes ? '<div class="info-block"><strong>Customer note</strong>' + escapeHtml(o.notes) + "</div>" : "") +
      (o.admin_note ? '<div class="info-block"><strong>Internal note</strong>' + escapeHtml(o.admin_note) + "</div>" : "") +
      "</div></section>" +

      '<section class="panel"><div class="panel-head"><h3>Fulfilment timeline</h3></div><div class="panel-body">' + timelineMarkup(o) + "</div></section>" +
      "</div><div>" +

      '<section class="panel"><div class="panel-head"><div><h3>Update order</h3><p>Status changes are logged and stock is adjusted automatically</p></div></div><div class="panel-body">' +
      '<form id="orderUpdateForm"><div class="form-alert" hidden></div>' +
      '<div class="field"><label for="orderStatus">Order status</label><select class="select" id="orderStatus" ' + (allowed.length ? "" : "disabled") + ">" +
      '<option value="' + o.status + '">' + STATUS_LABELS[o.status] + " (current)</option>" +
      allowed.map((s) => '<option value="' + s + '">' + STATUS_LABELS[s] + "</option>").join("") + "</select>" +
      (allowed.length ? '<span class="hint">Only valid next steps are shown.</span>' : '<span class="hint">This order is at a final state.</span>') + "</div>" +
      '<div class="field"><label for="trackingNumber">Tracking number</label><input type="text" id="trackingNumber" maxlength="80" value="' + escapeHtml(o.tracking_number || "") + '" placeholder="Courier tracking ID"></div>' +
      '<div class="field"><label for="adminNote">Internal note</label><textarea class="textarea" id="adminNote" rows="3" maxlength="2000" placeholder="Visible to staff only">' + escapeHtml(o.admin_note || "") + "</textarea></div>" +
      '<button type="submit" class="btn btn-primary" style="width:100%" ' + (allowed.length ? "" : "disabled") + '>Update order</button></form></div></section>' +

      '<section class="panel"><div class="panel-head"><div><h3>Payment</h3><p>eSewa is verified automatically; COD and bank transfers are manual</p></div></div><div class="panel-body">' +
      '<div class="summary-lines" style="margin-bottom:14px">' +
      "<div><span>Method</span><strong>" + escapeHtml(payment ? payment.method_label : o.payment_method) + "</strong></div>" +
      "<div><span>Status</span><strong>" + statusBadge(o.payment_status) + "</strong></div>" +
      "<div><span>Amount</span><strong>" + money(o.total) + "</strong></div>" +
      (payment && payment.paid_at ? "<div><span>Paid at</span><strong>" + formatDate(payment.paid_at, true) + "</strong></div>" : "") + "</div>" +
      (payment && payment.instructions ? '<div class="info-block"><strong>Customer instructions</strong>' + escapeHtml(payment.instructions) + "</div>" : "") +
      '<form id="paymentForm" style="margin-top:14px"><div class="form-alert" hidden></div>' +
      '<div class="field"><label for="paymentStatus">Payment status</label><select class="select" id="paymentStatus">' +
      Object.keys(PAY_LABELS).map((key) => '<option value="' + key + '"' + (key === o.payment_status ? " selected" : "") + ">" + PAY_LABELS[key] + "</option>").join("") +
      "</select></div>" +
      '<div class="field"><label for="paymentReference">Reference / transaction ID</label><input type="text" id="paymentReference" maxlength="120" value="' + escapeHtml(payment ? payment.reference || "" : "") + '" placeholder="Bank ref or receipt ID"></div>' +
      '<button type="submit" class="btn btn-success" style="width:100%">Save payment status</button></form></div></section>' +

      '<section class="panel"><div class="panel-head"><h3>Totals</h3></div><div class="panel-body"><div class="summary-lines">' +
      "<div><span>Subtotal</span><strong>" + money(o.subtotal) + "</strong></div>" +
      "<div><span>Discount</span><strong>−" + money(o.discount_total) + "</strong></div>" +
      "<div><span>Shipping</span><strong>" + money(o.shipping_fee) + "</strong></div></div>" +
      '<div class="summary-total"><span>Total</span><strong>' + money(o.total) + "</strong></div></div></section>" +
      "</div></div>";

    const copy = qs("#copyOrder");
    if (copy) copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(o.number); toast("Order number copied.", "success"); }
      catch (err) { toast(o.number, "info"); }
    });
    const print = qs("#printOrder");
    if (print) print.addEventListener("click", () => window.print());
    wire(o);
  }

  function wire(o) {
    const orderForm = qs("#orderUpdateForm");
    if (orderForm) orderForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = orderForm.querySelector('button[type="submit"]');
      const newStatus = qs("#orderStatus").value;
      const payload = {
        tracking_number: qs("#trackingNumber").value.trim(),
        admin_note: qs("#adminNote").value.trim(),
      };
      if (newStatus && newStatus !== o.status) payload.status = newStatus;
      if (payload.status === "cancelled") {
        const ok = await VE.confirm({ title: "Cancel this order?", text: "Stock will be returned to inventory. This cannot be undone.", confirm: "Cancel order", danger: true });
        if (!ok) return;
      }
      VE.setLoading(button, true, "Updating…");
      try {
        await VE.patch("/api/admin/orders/" + orderId + "/", payload);
        toast("Order updated.", "success");
        await load();
        VE.admin.refreshPending();
      } catch (err) {
        toast(VE.firstError(err.data) || err.message, "error");
      } finally { VE.setLoading(button, false); }
    });

    const paymentForm = qs("#paymentForm");
    if (paymentForm) paymentForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = paymentForm.querySelector('button[type="submit"]');
      const status = qs("#paymentStatus").value;
      if (status === "paid") {
        const ok = await VE.confirm({ title: "Mark as paid?", text: "Only confirm this after you have verified the payment in your bank or cash ledger.", confirm: "Confirm payment", danger: false });
        if (!ok) return;
      }
      VE.setLoading(button, true, "Saving…");
      try {
        await VE.patch("/api/admin/orders/" + orderId + "/", {
          payment_status: status,
          reference: qs("#paymentReference").value.trim(),
        });
        toast("Payment status saved.", "success");
        await load();
      } catch (err) {
        toast(VE.firstError(err.data) || err.message, "error");
      } finally { VE.setLoading(button, false); }
    });
  }

  async function load() {
    try {
      const data = await VE.get("/api/admin/orders/" + orderId + "/");
      render(data);
    } catch (err) {
      root.innerHTML = VE.admin.errorPanel(err, "retryOrderDetail");
      const retry = qs("#retryOrderDetail");
      if (retry) retry.addEventListener("click", load);
    }
  }
  load();
})();
