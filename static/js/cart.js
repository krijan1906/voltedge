/* ==========================================================================
   VoltEdge — cart.js
   Cart line management and order summary.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml, money, toast } = VE;
  let cart = null;
  let busy = false;

  function badge(count) {
    const el = qs("#cartBadge");
    if (!el) return;
    el.textContent = count > 99 ? "99+" : String(count);
    el.hidden = !count;
  }

  function itemRow(item) {
    const p = item.product;
    const max = Math.max(1, Number(item.stock || p.stock || 1));
    return '<div class="cart-item" data-item-id="' + item.id + '">' +
      '<a class="cart-thumb" href="/products/' + encodeURIComponent(p.slug) + '/">' +
      '<img src="' + escapeHtml(p.image_url || VE.imgFallback) + '" alt="' + escapeHtml(p.name) + '" data-fallback="' + VE.imgFallback + '"></a>' +
      '<div class="cart-info"><span class="brand-mini">' + escapeHtml((p.brand && p.brand.name) || "VoltEdge") + "</span>" +
      "<h3><a href=\"/products/" + encodeURIComponent(p.slug) + "/\">" + escapeHtml(p.name) + "</a></h3>" +
      '<div class="cart-item-price">' + money(item.unit_price) + " each · " +
      (Number(item.stock) > 0 ? '<span class="badge badge-success">In stock</span>' : '<span class="badge badge-danger">Out of stock</span>') + "</div></div>" +
      '<div class="cart-controls">' +
      '<div class="qty-stepper"><button type="button" data-cart-minus aria-label="Decrease quantity"><svg class="icon"><use href="#i-minus"></use></svg></button>' +
      '<input type="number" value="' + Number(item.quantity) + '" min="1" max="' + max + '" data-cart-qty aria-label="Quantity">' +
      '<button type="button" data-cart-plus aria-label="Increase quantity"><svg class="icon"><use href="#i-plus"></use></svg></button></div>' +
      '<div class="cart-line-total">' + money(item.line_total) + "</div>" +
      '<button type="button" class="cart-remove" data-cart-remove><svg class="icon"><use href="#i-trash"></use></svg> Remove</button>' +
      "</div></div>";
  }

  function summaryHtml() {
    if (!cart || !cart.items || !cart.items.length) return "";
    const remaining = Number(cart.free_shipping_remaining || 0);
    const subtotal = Number(cart.subtotal || 0);
    const threshold = subtotal + remaining;
    const progress = threshold > 0 ? Math.min(100, Math.round((subtotal / threshold) * 100)) : 100;
    return '<div class="summary-card"><h3>Order summary</h3>' +
      (remaining > 0
        ? '<div class="ship-progress">Add <strong>' + money(remaining) + "</strong> more for free shipping" +
          '<div class="progress-track"><div class="progress-fill" style="width:' + progress + '%"></div></div></div>'
        : '<div class="ship-progress"><strong>Free shipping unlocked.</strong> Nice pick.' +
          '<div class="progress-track"><div class="progress-fill" style="width:100%"></div></div></div>') +
      '<div class="summary-row"><span>Subtotal (' + cart.total_items + " item" + (cart.total_items === 1 ? "" : "s") + ")</span><strong>" + money(cart.subtotal) + "</strong></div>" +
      (Number(cart.discount_total) > 0 ? '<div class="summary-row discount"><span>Product savings</span><strong>−' + money(cart.discount_total) + "</strong></div>" : "") +
      '<div class="summary-row"><span>Shipping</span><strong>' + (Number(cart.shipping_fee) === 0 ? "Free" : money(cart.shipping_fee)) + "</strong></div>" +
      '<div class="summary-divider"></div>' +
      '<div class="summary-total"><span>Total</span><strong>' + money(cart.total) + "</strong></div>" +
      '<a class="btn btn-primary btn-lg btn-block" href="/checkout/">Proceed to checkout <svg class="icon"><use href="#i-arrow-right"></use></svg></a>' +
      '<p class="secure-note" style="margin-top:12px"><svg class="icon"><use href="#i-lock"></use></svg> Secure session checkout. Pay by cash on delivery or bank transfer.</p>' +
      '<p class="continue-link" style="margin-top:14px"><a href="/products/">← Continue shopping</a></p>' +
      '<button type="button" class="btn btn-outline btn-sm btn-block" id="clearCart" style="margin-top:8px">Empty cart</button></div>' +
      '<div class="summary-card"><h3>Need a hand?</h3><p class="small muted" style="line-height:1.6">Questions about compatibility, delivery or warranty? Our team replies within one business day.</p>' +
      '<a class="btn btn-outline btn-sm btn-block" href="/contact/" style="margin-top:10px">Contact support</a></div>';
  }

  function render() {
    const itemsBox = qs("#cartItems");
    const summary = qs("#cartSummary");
    if (!itemsBox || !summary) return;
    const items = (cart && cart.items) || [];
    if (!items.length) {
      itemsBox.innerHTML = VE.emptyState("cart", "Your cart is empty", "You haven't added anything yet. Browse the catalog and find your next upgrade.",
        '<a class="btn btn-primary" href="/products/">Start shopping</a>');
      summary.innerHTML = "";
      badge(0);
      return;
    }
    itemsBox.innerHTML = items.map(itemRow).join("");
    summary.innerHTML = summaryHtml();
    badge(Number(cart.total_items || 0));
    const clear = qs("#clearCart");
    if (clear) clear.addEventListener("click", clearCart);
    wireRows();
  }

  function wireRows() {
    VE.qsa(".cart-item").forEach((row) => {
      const id = Number(row.dataset.itemId);
      const input = row.querySelector("[data-cart-qty]");
      const minus = row.querySelector("[data-cart-minus]");
      const plus = row.querySelector("[data-cart-plus]");
      const remove = row.querySelector("[data-cart-remove]");
      if (minus) minus.addEventListener("click", () => {
        const next = Math.max(1, Number(input.value) - 1);
        if (next !== Number(input.value)) changeQty(id, next, row);
      });
      if (plus) plus.addEventListener("click", () => {
        const max = Number(input.max || 999);
        const next = Math.min(max, Number(input.value) + 1);
        if (next !== Number(input.value)) changeQty(id, next, row);
        else toast("You've reached the available stock for this item.", "warning");
      });
      if (input) input.addEventListener("change", () => {
        const next = Math.max(1, Math.min(Number(input.max || 999), Number(input.value) || 1));
        input.value = next;
        changeQty(id, next, row);
      });
      if (remove) remove.addEventListener("click", () => removeItem(id, row));
    });
  }

  async function changeQty(id, quantity, row) {
    if (busy) return;
    busy = true;
    row.style.opacity = ".6";
    try {
      const data = await VE.patch("/api/cart/update/" + id + "/", { quantity: quantity });
      cart = data.cart;
      render();
    } catch (err) {
      toast(err.message, "error");
      row.style.opacity = "";
      load();
    } finally {
      busy = false;
    }
  }

  async function removeItem(id, row) {
    if (busy) return;
    busy = true;
    row.style.opacity = ".5";
    try {
      const data = await VE.del("/api/cart/remove/" + id + "/");
      cart = data.cart;
      render();
      toast(data.detail || "Item removed.", "info");
    } catch (err) {
      toast(err.message, "error");
      row.style.opacity = "";
    } finally {
      busy = false;
    }
  }

  async function clearCart() {
    const ok = await VE.confirm({ title: "Empty your cart?", text: "All items will be removed. This cannot be undone.", confirm: "Empty cart", danger: true });
    if (!ok) return;
    try {
      cart = await VE.del("/api/cart/");
      render();
      toast("Cart emptied.", "info");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function load() {
    const itemsBox = qs("#cartItems");
    if (itemsBox) itemsBox.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading your cart…</div>';
    try {
      cart = await VE.get("/api/cart/");
      render();
    } catch (err) {
      if (err.status === 401 || err.status === 403) { VE.loginRedirect("/cart/"); return; }
      if (itemsBox) itemsBox.innerHTML = VE.emptyState("alert", "Cart unavailable", err.message, '<button type="button" class="btn btn-primary" id="retryCart">Try again</button>');
      const retry = qs("#retryCart");
      if (retry) retry.addEventListener("click", load);
    }
  }

  load();
})();
