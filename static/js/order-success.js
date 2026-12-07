/* ==========================================================================
   VoltEdge — order-success.js
   Post-checkout confirmation with payment and delivery details.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml, money, formatDate, statusBadge, toast } = VE;
  const root = qs("#orderSuccessRoot");
  if (!root) return;
  const number = root.dataset.number;
  const METHOD_LABELS = { cod: "Cash on delivery", bank_transfer: "Bank transfer", card: "eSewa" };

  function render(order) {
    const paid = order.payments && order.payments.find((p) => p.status === "paid");
    const bank = order.payment_method === "bank_transfer";
    const online = order.payment_method === "card";
    const paymentState = new URLSearchParams(window.location.search).get("payment");
    const instructions = order.payments && order.payments[0] && order.payments[0].instructions;
    root.innerHTML = '<div class="success-card">' +
      '<div class="success-head"><div class="success-icon"><svg class="icon"><use href="#i-check"></use></svg></div>' +
      "<h1>Order confirmed</h1>" +
      "<p>Thank you, " + escapeHtml((order.full_name || "customer").split(" ")[0]) + ". We've received your order. We'll contact you at <strong>" + escapeHtml(order.email) + "</strong> if we need anything else.</p>" +
      '<div class="order-number-pill">Order number <strong>' + escapeHtml(order.number) + "</strong></div></div>" +
      '<div class="success-body">' +
      '<div class="success-meta">' +
      "<div><span>Status</span><strong>" + statusBadge(order.status) + "</strong></div>" +
      "<div><span>Payment</span><strong>" + statusBadge(order.payment_status) + "</strong></div>" +
      "<div><span>Total</span><strong>" + money(order.total) + "</strong></div>" +
      "<div><span>Placed</span><strong>" + formatDate(order.created_at, true) + "</strong></div>" +
      "<div><span>Method</span><strong>" + escapeHtml(METHOD_LABELS[order.payment_method] || order.payment_method) + "</strong></div>" +
      "<div><span>Items</span><strong>" + order.total_items + "</strong></div></div>" +

      (bank && !paid
        ? '<div class="form-alert info" style="margin-bottom:20px"><svg class="icon"><use href="#i-bank"></use></svg><span><strong>Complete your bank transfer.</strong><br>' +
          escapeHtml(paid ? "" : instructions || "Our team will email transfer details shortly.") +
          "<br>Use your order number <strong>" + escapeHtml(order.number) + "</strong> as the payment reference.</span></div>"
        : "") +

      (online && !paid
        ? '<div class="form-alert info" style="margin-bottom:20px"><svg class="icon"><use href="#i-credit-card"></use></svg><span><strong>' +
          (paymentState === "failed" ? "eSewa payment was not completed." : "Complete your eSewa payment.") +
          "</strong><br>" + escapeHtml(instructions || "Pay securely through eSewa to confirm this order.") +
          '<br><button type="button" class="btn btn-primary btn-sm" id="payEsewa" style="margin-top:10px">Pay with eSewa</button></span></div>'
        : "") +

      (paymentState === "success" && paid
        ? '<div class="form-alert" style="margin-bottom:20px"><svg class="icon"><use href="#i-check"></use></svg><span><strong>Payment received.</strong><br>eSewa confirmed this payment automatically.</span></div>'
        : "") +

      '<h3 style="font-size:15px;margin-bottom:12px">Items in this order</h3>' +
      '<div class="order-track-list" style="margin-bottom:22px">' +
      order.items.map((item) =>
        '<div class="order-track"><div class="order-track-img"><img src="' + escapeHtml(item.image_url || VE.imgFallback) +
        '" alt="' + escapeHtml(item.product_name) + '" data-fallback="' + VE.imgFallback + '"></div>' +
        '<div class="order-track-info"><strong>' + escapeHtml(item.product_name) + "</strong><span>SKU " + escapeHtml(item.sku) +
        " · Qty " + item.quantity + " · " + money(item.unit_price) + " each</span></div>" +
        '<strong class="small">' + money(item.line_total) + "</strong></div>"
      ).join("") + "</div>" +

      '<div class="success-meta" style="grid-template-columns:1fr 1fr">' +
      "<div><span>Delivery address</span><strong>" + escapeHtml(order.full_name) + "</strong><br><span style=\"text-transform:none;letter-spacing:0;font-size:12px;color:var(--muted)\">" +
      escapeHtml(order.address_line1) + (order.address_line2 ? ", " + escapeHtml(order.address_line2) : "") + "<br>" +
      escapeHtml(order.city) + (order.state ? ", " + escapeHtml(order.state) : "") + " " + escapeHtml(order.postal_code || "") + "<br>" +
      escapeHtml(order.country) + " · " + escapeHtml(order.phone) + "</span></div>" +
      "<div><span>Payment summary</span><strong>" + money(order.total) + "</strong><br><span style=\"text-transform:none;letter-spacing:0;font-size:12px;color:var(--muted)\">Subtotal " + money(order.subtotal) +
      " · Shipping " + (Number(order.shipping_fee) === 0 ? "Free" : money(order.shipping_fee)) + "</span></div></div>" +

      '<div class="success-actions"><a class="btn btn-primary" href="/dashboard/?tab=orders">Track this order</a>' +
      '<a class="btn btn-outline" href="/products/">Continue shopping</a>' +
      '<button type="button" class="btn btn-outline" id="printOrder"><svg class="icon"><use href="#i-printer"></use></svg> Print</button></div>' +
      "</div></div>";
    const print = qs("#printOrder");
    if (print) print.addEventListener("click", () => window.print());
    const pay = qs("#payEsewa");
    if (pay) pay.addEventListener("click", async () => {
      try { await VE.startEsewaPayment(order.number, pay); } catch (_) { /* toast already shown */ }
    });
    VE.updateCartBadge();
  }

  async function boot() {
    try {
      const order = await VE.get("/api/orders/" + encodeURIComponent(number) + "/");
      render(order);
    } catch (err) {
      root.innerHTML = VE.emptyState("alert", "Order not found", err.status === 404
        ? "We couldn't find this order on your account. Check your order history."
        : err.message, '<a class="btn btn-primary" href="/dashboard/?tab=orders">Go to my orders</a>');
    }
  }

  boot();
})();
