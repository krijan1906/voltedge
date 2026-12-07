/* ==========================================================================
   VoltEdge — checkout.js
   Delivery details, payment selection and order placement.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, money, toast } = VE;
  let cart = null;
  let addresses = [];
  let gateway = { enabled: false };
  let placing = false;

  function summaryHtml() {
    if (!cart) return "";
    const remaining = Number(cart.free_shipping_remaining || 0);
    return '<div class="summary-card"><h3>Your order</h3>' +
      '<div class="checkout-items">' + cart.items.map((item) =>
        '<div class="checkout-item"><div class="checkout-item-img"><img src="' + escapeHtml(item.product.image_url || VE.imgFallback) +
        '" alt="' + escapeHtml(item.product.name) + '" data-fallback="' + VE.imgFallback + '"><span class="checkout-item-qty">' + item.quantity + "</span></div>" +
        '<div class="checkout-item-info"><strong>' + escapeHtml(item.product.name) + "</strong><span>" + money(item.unit_price) + " each</span></div>" +
        '<span class="checkout-item-price">' + money(item.line_total) + "</span></div>"
      ).join("") + "</div>" +
      '<div class="summary-divider"></div>' +
      '<div class="summary-row"><span>Subtotal</span><strong>' + money(cart.subtotal) + "</strong></div>" +
      '<div class="summary-row"><span>Shipping</span><strong>' + (Number(cart.shipping_fee) === 0 ? "Free" : money(cart.shipping_fee)) + "</strong></div>" +
      (Number(cart.discount_total) > 0 ? '<div class="summary-row discount"><span>Savings</span><strong>−' + money(cart.discount_total) + "</strong></div>" : "") +
      '<div class="summary-divider"></div>' +
      '<div class="summary-total"><span>Total due</span><strong>' + money(cart.total) + "</strong></div>" +
      (remaining > 0 ? '<p class="small muted" style="margin-bottom:12px">Add ' + money(remaining) + " more for free shipping.</p>" : "") +
      '<button type="button" class="btn btn-primary btn-lg btn-block" id="placeOrder">Place order <svg class="icon"><use href="#i-lock"></use></svg></button>' +
      '<p class="secure-note" style="margin-top:12px"><svg class="icon"><use href="#i-shield"></use></svg> No card details are stored. eSewa handles online payments; COD and bank transfer are verified manually by our team.</p>' +
      '<a class="btn btn-outline btn-sm btn-block" href="/cart/" style="margin-top:12px">Back to cart</a></div>';
  }

  function addressOption(address) {
    return '<label class="payment-option address-option">' +
      '<input type="radio" name="deliveryAddress" value="' + address.id + '"' + (address.is_default ? " checked" : "") + ">" +
      '<div><strong>' + escapeHtml(address.label || "Delivery address") + " · " + escapeHtml(address.full_name) + "</strong>" +
      "<span>" + escapeHtml(address.address_line1) + (address.address_line2 ? ", " + escapeHtml(address.address_line2) : "") + ", " +
      escapeHtml(address.city) + (address.state ? ", " + escapeHtml(address.state) : "") + " " + escapeHtml(address.postal_code || "") + "</span>" +
      "<span>" + escapeHtml(address.phone) + (address.is_default ? " · Default" : "") + "</span></div></label>";
  }

  function mainHtml() {
    const hasAddresses = addresses.length > 0;
    const newChecked = hasAddresses ? "" : " checked";
    const online = !!(gateway && gateway.enabled);
    const gatewayBadge = gateway && gateway.mode === "sandbox" ? "Sandbox" : "Online";
    const rate = Number(gateway.usd_to_npr_rate || 0);
    const nprTotal = rate > 0 && cart ? Number(cart.total) * rate : 0;
    const gatewayNote = online && nprTotal > 0
      ? '<p class="small muted" style="margin:8px 0 0">eSewa charges in NPR. Estimated amount: <strong>NPR ' +
        nprTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) +
        "</strong> (1 USD = NPR " + rate.toFixed(2) + ").</p>"
      : "";
    return '<section class="checkout-card"><h2><span class="step-num">1</span> Delivery address</h2>' +
      '<div class="payment-options" id="addressOptions">' +
      addresses.map(addressOption).join("") +
      '<label class="payment-option address-option"><input type="radio" name="deliveryAddress" value="new"' + newChecked + ">" +
      '<div><strong>Deliver to a new address</strong><span>Enter a different delivery destination</span></div></label></div>' +
      '<div id="newAddressForm" style="margin-top:16px"' + (hasAddresses ? " hidden" : "") + ">" +
      '<div class="form-grid">' +
      '<div class="field"><label for="coName">Full name</label><input type="text" id="coName" name="full_name" autocomplete="name" placeholder="Recipient name"></div>' +
      '<div class="field"><label for="coPhone">Phone</label><input type="tel" id="coPhone" name="phone" autocomplete="tel" placeholder="+977 98XXXXXXXX"></div>' +
      '<div class="field span-2"><label for="coLine1">Address line 1</label><input type="text" id="coLine1" name="address_line1" autocomplete="address-line1" placeholder="Street, building, area"></div>' +
      '<div class="field span-2"><label for="coLine2">Address line 2 <span class="hint">(optional)</span></label><input type="text" id="coLine2" name="address_line2" autocomplete="address-line2" placeholder="Apartment, landmark"></div>' +
      '<div class="field"><label for="coCity">City</label><input type="text" id="coCity" name="city" autocomplete="address-level2" placeholder="Kathmandu"></div>' +
      '<div class="field"><label for="coState">Province / state</label><input type="text" id="coState" name="state" autocomplete="address-level1" placeholder="Bagmati"></div>' +
      '<div class="field"><label for="coPostal">Postal code</label><input type="text" id="coPostal" name="postal_code" autocomplete="postal-code" placeholder="44600"></div>' +
      '<div class="field"><label for="coCountry">Country</label><input type="text" id="coCountry" name="country" value="Nepal" autocomplete="country-name"></div>' +
      "</div>" +
      '<label class="checkline"><input type="checkbox" id="saveAddress"> Save this address to my account for next time</label></div></section>' +

      '<section class="checkout-card"><h2><span class="step-num">2</span> Payment method</h2>' +
      '<div class="payment-options">' +
      '<label class="payment-option"><input type="radio" name="paymentMethod" value="cod" checked>' +
      '<span class="pay-icon"><svg class="icon"><use href="#i-cash"></use></svg></span>' +
      "<div><strong>Cash on delivery</strong><span>Pay the courier when your order arrives. Available across Nepal.</span></div></label>" +
      '<label class="payment-option"><input type="radio" name="paymentMethod" value="bank_transfer">' +
      '<span class="pay-icon"><svg class="icon"><use href="#i-bank"></use></svg></span>' +
      "<div><strong>Bank transfer</strong><span>Transfer to our account. We verify the reference before dispatch.</span></div></label>" +
      (online
        ? '<label class="payment-option"><input type="radio" name="paymentMethod" value="card">' +
          '<span class="pay-icon"><svg class="icon"><use href="#i-credit-card"></use></svg></span>' +
          "<div><strong>eSewa <span class='badge badge-success'>" + gatewayBadge + "</span></strong><span>Pay securely in NPR through eSewa. You will be redirected to complete the payment.</span></div></label>"
        : '<label class="payment-option disabled" title="eSewa is not configured">' +
          '<input type="radio" name="paymentMethod" value="card" disabled>' +
          '<span class="pay-icon"><svg class="icon"><use href="#i-credit-card"></use></svg></span>' +
          "<div><strong>eSewa</strong><span>The online gateway is not available. Use COD or bank transfer.</span></div></label>") +
      "</div>" + gatewayNote + "</section>" +

      '<section class="checkout-card"><h2><span class="step-num">3</span> Order notes <span class="small muted" style="font-weight:400">(optional)</span></h2>' +
      '<div class="field"><label for="orderNotes">Delivery instructions</label>' +
      '<textarea class="textarea" id="orderNotes" rows="3" maxlength="1000" placeholder="Gate code, preferred delivery time, landmark…"></textarea></div></section>' +
      '<div id="checkoutError" class="form-alert" hidden></div>';
  }

  function render() {
    const main = qs("#checkoutMain");
    const summary = qs("#checkoutSummary");
    if (!main || !summary) return;
    if (!cart || !cart.items.length) {
      main.innerHTML = VE.emptyState("cart", "Nothing to check out", "Your cart is empty, so there is nothing to order yet.",
        '<a class="btn btn-primary" href="/products/">Browse products</a>');
      summary.innerHTML = "";
      return;
    }
    main.innerHTML = mainHtml();
    summary.innerHTML = summaryHtml();
    wire();
  }

  function selectedAddressMode() {
    const selected = qs('input[name="deliveryAddress"]:checked');
    return selected ? selected.value : "new";
  }

  function addressPayload() {
    const data = {
      full_name: qs("#coName").value.trim(),
      phone: qs("#coPhone").value.trim(),
      address_line1: qs("#coLine1").value.trim(),
      address_line2: qs("#coLine2").value.trim(),
      city: qs("#coCity").value.trim(),
      state: qs("#coState").value.trim(),
      postal_code: qs("#coPostal").value.trim(),
      country: qs("#coCountry").value.trim() || "Nepal",
    };
    if (!data.full_name || !data.phone || !data.address_line1 || !data.city) {
      toast("Fill in the recipient name, phone, street address and city.", "warning");
      return null;
    }
    return data;
  }

  function wire() {
    const radios = qsa('input[name="deliveryAddress"]');
    radios.forEach((radio) => {
      radio.addEventListener("change", () => {
        const form = qs("#newAddressForm");
        if (form) form.hidden = selectedAddressMode() !== "new";
      });
    });
    const place = qs("#placeOrder");
    if (place) place.addEventListener("click", placeOrder);
  }

  async function placeOrder() {
    if (placing) return;
    const button = qs("#placeOrder");
    const errorBox = qs("#checkoutError");
    if (errorBox) { errorBox.hidden = true; errorBox.innerHTML = ""; }
    const method = (qs('input[name="paymentMethod"]:checked') || {}).value || "cod";

    const mode = selectedAddressMode();
    let addressId = mode === "new" ? null : Number(mode);
    let addressData = null;
    if (mode === "new") {
      addressData = addressPayload();
      if (!addressData) return;
    }
    const notes = qs("#orderNotes") ? qs("#orderNotes").value.trim() : "";
    placing = true;
    VE.setLoading(button, true, "Placing order…");
    try {
      const save = qs("#saveAddress");
      if (mode === "new" && save && save.checked) {
        const saved = await VE.post("/api/auth/addresses/", Object.assign({ label: "Checkout address" }, addressData, { is_default: addresses.length === 0 }));
        addressId = saved.id;
        addressData = null;
      }
      const payload = { payment_method: method, notes: notes };
      if (addressId) payload.address_id = addressId;
      else Object.assign(payload, addressData);
      const data = await VE.post("/api/orders/create/", payload);
      if (data.payment_gateway) {
        toast(data.detail || "Opening eSewa...", "success");
        VE.submitForm(data.payment_gateway.action, data.payment_gateway.fields);
        return;
      }
      toast(data.detail || "Order placed.", "success");
      window.location.href = data.redirect || "/dashboard/?tab=orders";
    } catch (err) {
      placing = false;
      VE.setLoading(button, false);
      const message = err.message || "Could not place the order.";
      if (errorBox) {
        errorBox.className = "form-alert";
        errorBox.innerHTML = '<svg class="icon"><use href="#i-alert"></use></svg><span>' + escapeHtml(message) + "</span>";
        errorBox.hidden = false;
        errorBox.scrollIntoView({ behavior: "smooth", block: "center" });
      } else {
        toast(message, "error");
      }
    }
  }

  async function boot() {
    try {
      const results = await Promise.all([
        VE.get("/api/cart/"),
        VE.get("/api/auth/addresses/"),
        VE.get("/api/payments/gateway/").catch(() => null),
      ]);
      cart = results[0];
      addresses = Array.isArray(results[1]) ? results[1] : (results[1].results || []);
      gateway = results[2] || { enabled: false };
      render();
    } catch (err) {
      if (err.status === 401 || err.status === 403) { VE.loginRedirect("/checkout/"); return; }
      const main = qs("#checkoutMain");
      if (main) main.innerHTML = VE.emptyState("alert", "Checkout unavailable", err.message,
        '<button type="button" class="btn btn-primary" id="retryCheckout">Try again</button>');
      const retry = qs("#retryCheckout");
      if (retry) retry.addEventListener("click", boot);
    }
  }

  boot();
})();
