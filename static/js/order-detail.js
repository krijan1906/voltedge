/* ==========================================================================
   VoltEdge — order-detail.js
   Customer-facing order tracking, timeline and cancellation.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml, money, formatDate, statusBadge, toast } = VE;
  const root = qs("#orderDetailRoot");
  if (!root) return;
  const number = root.dataset.number;
  const STEPS = [
    ["pending", "Order placed", "We received your order."],
    ["confirmed", "Confirmed", "Payment or COD confirmed by our team."],
    ["processing", "Processing", "Your items are being packed."],
    ["shipped", "Shipped", "Your parcel is on the way."],
    ["delivered", "Delivered", "Enjoy your new gear."],
  ];
  const ORDER = { pending: 0, confirmed: 1, processing: 2, shipped: 3, delivered: 4 };

  function timeline(order) {
    if (order.status === "cancelled") {
      return '<div class="form-alert" style="margin-bottom:18px"><svg class="icon"><use href="#i-x-circle"></use></svg><span>This order was cancelled. ' +
        (order.cancelled_at ? "Cancelled " + formatDate(order.cancelled_at, true) + "." : "") + " Stock has been returned to inventory.</span></div>";
    }
    const current = ORDER[order.status] != null ? ORDER[order.status] : 0;
    return '<div class="timeline">' + STEPS.map(([key, title, text], i) => {
      const dates = { pending: order.created_at, confirmed: order.confirmed_at, shipped: order.shipped_at, delivered: order.delivered_at };
      const stamp = dates[key];
      return '<div class="timeline-item ' + (i < current ? "done" : i === current ? "current" : "") + '">' +
        '<span class="timeline-dot"></span><strong>' + title + "</strong>" +
        "<span>" + (stamp ? formatDate(stamp, true) + " · " : "") + text + "</span></div>";
    }).join("") + "</div>";
  }

  function render(order) {
    const canCancel = order.can_cancel;
    const payment = order.payments && order.payments[0];
    const instructions = payment && payment.instructions;
    const online = order.payment_method === "card";
    const onlinePending = online && order.payment_status !== "paid" &&
      ["pending", "confirmed"].includes(order.status);
    root.innerHTML =
      '<div class="page-title-row"><div><nav class="breadcrumb"><a href="/">Home</a><svg class="icon"><use href="#i-chevron-right"></use></svg>' +
      '<a href="/dashboard/?tab=orders">My orders</a><svg class="icon"><use href="#i-chevron-right"></use></svg><span>' + escapeHtml(order.number) + "</span></nav>" +
      "<h1>Order " + escapeHtml(order.number) + "</h1><p>Placed " + formatDate(order.created_at, true) + " · " + order.total_items +
      " item" + (order.total_items === 1 ? "" : "s") + "</p></div>" +
      '<div class="section-actions">' + statusBadge(order.status) + statusBadge(order.payment_status) +
      '<button type="button" class="btn btn-outline btn-sm" id="printOrder"><svg class="icon"><use href="#i-printer"></use></svg> Print</button></div></div>' +
      '<div class="cart-layout"><div class="checkout-main">' +
      '<section class="checkout-card"><h2><span class="step-num">1</span> Tracking</h2>' + timeline(order) +
      (order.tracking_number ? '<div class="review-block" style="margin-top:16px"><strong>Tracking number</strong>' + escapeHtml(order.tracking_number) + "</div>" : "") +
      "</section>" +
      '<section class="checkout-card"><h2><span class="step-num">2</span> Items</h2><div class="order-track-list">' +
      order.items.map((item) =>
        '<div class="order-track"><div class="order-track-img"><img src="' + escapeHtml(item.image_url || VE.imgFallback) +
        '" alt="' + escapeHtml(item.product_name) + '" data-fallback="' + VE.imgFallback + '"></div>' +
        '<div class="order-track-info"><strong><a href="/products/' + encodeURIComponent(item.product_slug) + '/">' + escapeHtml(item.product_name) + "</a></strong>" +
        "<span>SKU " + escapeHtml(item.sku) + " · Qty " + item.quantity + " · " + money(item.unit_price) + " each</span></div>" +
        "<strong>" + money(item.line_total) + "</strong></div>"
      ).join("") + "</div></section>" +
      '<section class="checkout-card"><h2><span class="step-num">3</span> Delivery details</h2>' +
      '<div class="success-meta" style="margin:0">' +
      "<div><span>Recipient</span><strong>" + escapeHtml(order.full_name) + "</strong></div>" +
      "<div><span>Phone</span><strong>" + escapeHtml(order.phone) + "</strong></div>" +
      "<div><span>Email</span><strong>" + escapeHtml(order.email) + "</strong></div></div>" +
      '<div class="review-block" style="margin-top:12px"><strong>Address</strong>' + escapeHtml(order.address_line1) +
      (order.address_line2 ? ", " + escapeHtml(order.address_line2) : "") + "<br>" + escapeHtml(order.city) +
      (order.state ? ", " + escapeHtml(order.state) : "") + " " + escapeHtml(order.postal_code || "") + "<br>" + escapeHtml(order.country) + "</div>" +
      (order.notes ? '<div class="review-block" style="margin-top:10px"><strong>Your note</strong>' + escapeHtml(order.notes) + "</div>" : "") +
      "</section></div>" +
      '<aside class="cart-summary"><div class="summary-card"><h3>Payment</h3>' +
      '<div class="summary-row"><span>Method</span><strong>' + escapeHtml(payment ? payment.method_label : order.payment_method) + "</strong></div>" +
      '<div class="summary-row"><span>Status</span><strong>' + statusBadge(order.payment_status) + "</strong></div>" +
      (order.payment_method === "bank_transfer" && order.payment_status === "pending" && instructions
        ? '<div class="form-alert info" style="margin-top:10px"><svg class="icon"><use href="#i-bank"></use></svg><span>' + escapeHtml(instructions) +
          "<br>Reference: <strong>" + escapeHtml(order.number) + "</strong></span></div>"
        : "") +
      (onlinePending
        ? '<div class="form-alert info" style="margin-top:10px"><svg class="icon"><use href="#i-credit-card"></use></svg><span>' +
          escapeHtml(instructions || "Complete your eSewa payment to confirm this order.") +
          '<br><button type="button" class="btn btn-primary btn-sm" id="payEsewa" style="margin-top:10px">Pay with eSewa</button></span></div>'
        : "") +
      '<div class="summary-divider"></div>' +
      '<div class="summary-row"><span>Subtotal</span><strong>' + money(order.subtotal) + "</strong></div>" +
      '<div class="summary-row"><span>Shipping</span><strong>' + (Number(order.shipping_fee) === 0 ? "Free" : money(order.shipping_fee)) + "</strong></div>" +
      (Number(order.discount_total) > 0 ? '<div class="summary-row discount"><span>Savings</span><strong>−' + money(order.discount_total) + "</strong></div>" : "") +
      '<div class="summary-divider"></div><div class="summary-total"><span>Total</span><strong>' + money(order.total) + "</strong></div>" +
      (canCancel ? '<button type="button" class="btn btn-outline btn-block" id="cancelOrder">Cancel order</button>' : "") +
      '<a class="btn btn-primary btn-block" href="/contact/" style="margin-top:9px">Need help?</a></div></aside></div>';

    const print = qs("#printOrder");
    if (print) print.addEventListener("click", () => window.print());
    const pay = qs("#payEsewa");
    if (pay) pay.addEventListener("click", async () => {
      try { await VE.startEsewaPayment(order.number, pay); } catch (_) { /* toast already shown */ }
    });
    const cancel = qs("#cancelOrder");
    if (cancel) cancel.addEventListener("click", async () => {
      const ok = await VE.confirm({ title: "Cancel this order?", text: "Stock will be returned and any pending payment will be voided.", confirm: "Cancel order", danger: true });
      if (!ok) return;
      VE.setLoading(cancel, true, "Cancelling…");
      try {
        const data = await VE.post("/api/orders/" + encodeURIComponent(order.number) + "/cancel/");
        toast(data.detail || "Order cancelled.", "success");
        load();
      } catch (err) {
        toast(err.message, "error");
        VE.setLoading(cancel, false);
      }
    });
  }

  async function load() {
    try {
      const order = await VE.get("/api/orders/" + encodeURIComponent(number) + "/");
      render(order);
    } catch (err) {
      if (err.status === 401 || err.status === 403) { VE.loginRedirect("/dashboard/?tab=orders"); return; }
      root.innerHTML = VE.emptyState("alert", "Order not found", err.status === 404
        ? "This order is not available on your account."
        : err.message, '<a class="btn btn-primary" href="/dashboard/?tab=orders">Back to my orders</a>');
    }
  }

  load();
})();
