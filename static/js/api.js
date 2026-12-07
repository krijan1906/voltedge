/* ==========================================================================
   VoltEdge — api.js
   Shared HTTP client, formatting helpers, product cards, toasts and modals.
   Loaded on every storefront, auth and admin page.
   ========================================================================== */
(function () {
  "use strict";

  const VE = (window.VE = window.VE || {});
  const body = document.body;
  const CURRENCY = (body && body.dataset.currency) || "$";
  const AUTHD = body && body.dataset.auth === "1";
  const PAGE = (body && body.dataset.page) || "";

  /* ----------------------------------------------------------------------
     CSRF + fetch wrapper
     ---------------------------------------------------------------------- */
  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^|;\\s*)" + name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : "";
  }

  class ApiError extends Error {
    constructor(status, data, message) {
      super(message);
      this.name = "ApiError";
      this.status = status;
      this.data = data || {};
      this.code = this.data.code || "";
    }
  }

  function firstError(value) {
    if (!value) return "";
    if (typeof value === "string") return value;
    if (Array.isArray(value)) return firstError(value[0]);
    if (typeof value === "object") {
      if (value.detail) return firstError(value.detail);
      const key = Object.keys(value)[0];
      if (!key) return "";
      const label = key.replace(/_/g, " ");
      const text = firstError(value[key]);
      return text ? label.charAt(0).toUpperCase() + label.slice(1) + ": " + text : "";
    }
    return String(value);
  }

  async function request(path, options) {
    const opts = Object.assign({ method: "GET", headers: {}, credentials: "same-origin" }, options || {});
    const headers = new Headers(opts.headers || {});
    headers.set("Accept", "application/json");
    if (!["GET", "HEAD", "OPTIONS"].includes(opts.method.toUpperCase())) {
      headers.set("X-CSRFToken", getCookie("csrftoken"));
      if (opts.body && !(opts.body instanceof FormData) && typeof opts.body !== "string") {
        headers.set("Content-Type", "application/json");
        opts.body = JSON.stringify(opts.body);
      }
    }
    let response;
    try {
      response = await fetch(path, Object.assign({}, opts, { headers }));
    } catch (err) {
      throw new ApiError(0, { code: "network" }, "Network error. Check your connection and try again.");
    }
    let data = null;
    const type = response.headers.get("content-type") || "";
    if (response.status !== 204) {
      if (type.includes("application/json")) {
        try { data = await response.json(); } catch (e) { data = null; }
      } else {
        try { data = await response.text(); } catch (e) { data = null; }
      }
    }
    if (!response.ok) {
      const detail = firstError(data) || "Something went wrong. Please try again.";
      throw new ApiError(response.status, typeof data === "object" ? data : { detail: data }, detail);
    }
    return data;
  }

  VE.ApiError = ApiError;
  VE.request = request;
  VE.get = (path) => request(path);
  VE.post = (path, body) => request(path, { method: "POST", body: body || {} });
  VE.patch = (path, body) => request(path, { method: "PATCH", body: body || {} });
  VE.put = (path, body) => request(path, { method: "PUT", body: body || {} });
  VE.del = (path) => request(path, { method: "DELETE" });
  VE.firstError = firstError;

  function submitForm(action, fields) {
    if (!action) throw new Error("Payment gateway action is missing.");
    const form = document.createElement("form");
    form.method = "POST";
    form.action = action;
    form.style.display = "none";
    Object.keys(fields || {}).forEach((name) => {
      const input = document.createElement("input");
      input.type = "hidden";
      input.name = name;
      input.value = String(fields[name]);
      form.appendChild(input);
    });
    document.body.appendChild(form);
    form.submit();
  }

  async function startEsewaPayment(orderNumber, button) {
    if (button) setLoading(button, true, "Opening eSewa...");
    try {
      const data = await request(
        "/api/payments/order/" + encodeURIComponent(orderNumber) + "/esewa/",
        { method: "POST", body: {} }
      );
      if (!data.payment_gateway) throw new Error("eSewa did not return a payment form.");
      submitForm(data.payment_gateway.action, data.payment_gateway.fields);
    } catch (err) {
      if (button) setLoading(button, false);
      toast(err.message || "Could not start the eSewa payment.", "error");
      throw err;
    }
  }

  VE.submitForm = submitForm;
  VE.startEsewaPayment = startEsewaPayment;
  VE.getCookie = getCookie;
  VE.getCsrfToken = () => getCookie("csrftoken");

  /* ----------------------------------------------------------------------
     Formatting helpers
     ---------------------------------------------------------------------- */
  function money(value) {
    const n = Number(value || 0);
    return CURRENCY + n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function compactMoney(value) {
    const n = Number(value || 0);
    if (Math.abs(n) >= 1000) return CURRENCY + (n / 1000).toFixed(n % 1000 === 0 ? 0 : 1) + "k";
    return money(n);
  }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function truncate(value, length) {
    const text = String(value || "");
    return text.length > length ? text.slice(0, length - 1).trimEnd() + "…" : text;
  }

  function safeHref(value, fallback) {
    const url = String(value || "").trim();
    if (!url) return fallback || "#";
    if (/^(\/|#|\?)/.test(url)) return url;
    if (/^https?:\/\//i.test(url)) return url;
    if (/^mailto:|^tel:/i.test(url)) return url;
    return fallback || "#";
  }

  function stars(rating) {
    const value = Math.round(Number(rating || 0));
    let html = '<span class="stars" aria-label="' + value + ' out of 5 stars">';
    for (let i = 1; i <= 5; i++) {
      html += '<svg class="icon ' + (i > value ? "off" : "") + '"><use href="#i-star"></use></svg>';
    }
    return html + "</span>";
  }

  function formatDate(value, withTime) {
    if (!value) return "—";
    const date = new Date(value);
    if (isNaN(date.getTime())) return String(value);
    const opts = { year: "numeric", month: "short", day: "numeric" };
    if (withTime) { opts.hour = "2-digit"; opts.minute = "2-digit"; }
    return date.toLocaleDateString(undefined, opts);
  }

  function initials(first, last) {
    return ((first || "").trim().charAt(0) + (last || "").trim().charAt(0)).toUpperCase() || "V";
  }

  function statusBadge(status) {
    const map = {
      pending: "badge-warning", confirmed: "badge-info", processing: "badge-info",
      shipped: "badge-violet", delivered: "badge-success", cancelled: "badge-danger",
      paid: "badge-success", failed: "badge-danger", refunded: "badge-violet",
      new: "badge-warning", read: "badge-info", replied: "badge-success",
    };
    const label = String(status || "").replace(/_/g, " ");
    return '<span class="badge ' + (map[status] || "") + '">' + escapeHtml(label) + "</span>";
  }

  function stockLabel(product) {
    if (product.stock_status === "out_of_stock" || Number(product.stock) === 0) {
      return '<span class="stock-row out"><span class="dot"></span>Out of stock</span>';
    }
    if (product.stock_status === "low_stock") {
      return '<span class="stock-row low"><span class="dot"></span>Only ' + Number(product.stock) + " left</span>";
    }
    return '<span class="stock-row"><span class="dot"></span>In stock</span>';
  }

  const IMG_FALLBACK = "/static/img/placeholder.svg";

  function productCard(product, options) {
    const opts = options || {};
    const url = "/products/" + encodeURIComponent(product.slug) + "/";
    const image = product.image_url || IMG_FALLBACK;
    const price = Number(product.effective_price != null ? product.effective_price : product.price || 0);
    const hasDiscount = product.discount_price != null && Number(product.discount_price) < Number(product.price);
    const sale = hasDiscount ? Math.round(((Number(product.price) - Number(product.discount_price)) / Number(product.price)) * 100) : 0;
    const isNew = product.created_at && (Date.now() - new Date(product.created_at).getTime()) < 1000 * 60 * 60 * 24 * 30;
    const canBuy = Number(product.stock) > 0;
    const wished = (VE.wishlistIds || []).includes(Number(product.id));
    return [
      '<article class="product-card" data-product-id="', product.id, '">',
      '<div class="product-media">',
      '<a href="', url, '" aria-label="', escapeHtml(product.name), '">',
      '<img src="', escapeHtml(image), '" alt="', escapeHtml(product.name), '" loading="lazy" data-fallback="', IMG_FALLBACK, '">',
      "</a>",
      '<div class="product-flags">',
      hasDiscount ? '<span class="product-flag sale">-' + sale + "%</span>" : "",
      isNew ? '<span class="product-flag new">New</span>' : "",
      product.stock_status === "low_stock" ? '<span class="product-flag low">Low stock</span>' : "",
      "</div>",
      '<button type="button" class="wish-btn', wished ? " is-active" : "", '" data-wishlist="', product.id, '" aria-label="Toggle wishlist" aria-pressed="', wished ? "true" : "false", '">',
      '<svg class="icon"><use href="#i-heart"></use></svg></button>',
      "</div>",
      '<div class="product-body">',
      '<div class="product-brand"><span>', escapeHtml((product.brand && product.brand.name) || "VoltEdge"), "</span>",
      '<span class="badge">', escapeHtml((product.category && product.category.name) || "Tech"), "</span></div>",
      '<h3 class="product-name"><a href="', url, '">', escapeHtml(product.name), "</a></h3>",
      '<div class="rating-row">', stars(product.rating), "<span>(", Number(product.review_count || 0), ")</span></div>",
      '<div class="price-row"><span class="price">', money(price), "</span>",
      hasDiscount ? '<span class="price-old">' + money(product.price) + "</span>" : "",
      hasDiscount ? '<span class="price-off">Save ' + sale + "%</span>" : "",
      "</div>",
      stockLabel(product),
      '<div class="product-actions">',
      canBuy
        ? '<button type="button" class="btn btn-primary btn-sm" data-add-to-cart="' + product.id + '" data-quantity="1"><svg class="icon"><use href="#i-cart"></use></svg> Add to cart</button>'
        : '<button type="button" class="btn btn-outline btn-sm" disabled>Sold out</button>',
      '<a class="btn btn-outline btn-sm quick-view" href="' + url + '">View</a>',
      "</div></div></article>",
    ].join("");
  }

  function skeletonCards(count) {
    let html = "";
    for (let i = 0; i < (count || 4); i++) {
      html += '<div class="skeleton-card"><div class="skeleton sk-img"></div><div class="sk-body">' +
        '<div class="skeleton" style="height:10px;width:40%"></div>' +
        '<div class="skeleton" style="height:15px;width:88%"></div>' +
        '<div class="skeleton" style="height:15px;width:64%"></div>' +
        '<div class="skeleton" style="height:20px;width:48%"></div>' +
        '<div class="skeleton" style="height:34px"></div></div></div>';
    }
    return html;
  }

  /* ----------------------------------------------------------------------
     DOM helpers
     ---------------------------------------------------------------------- */
  const qs = (sel, root) => (root || document).querySelector(sel);
  const qsa = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  function debounce(fn, wait) {
    let timer;
    return function () {
      const args = arguments;
      clearTimeout(timer);
      timer = setTimeout(() => fn.apply(this, args), wait || 250);
    };
  }

  function setLoading(button, loading, label) {
    if (!button) return;
    if (loading) {
      if (!button.dataset.originalHtml) button.dataset.originalHtml = button.innerHTML;
      button.disabled = true;
      button.innerHTML = '<span class="spinner"></span> ' + (label || "Please wait…");
    } else {
      button.disabled = false;
      if (button.dataset.originalHtml) {
        button.innerHTML = button.dataset.originalHtml;
        delete button.dataset.originalHtml;
      }
    }
  }

  function emptyState(icon, title, text, actionHtml) {
    return '<div class="empty-state"><div class="empty-icon"><svg class="icon" style="width:26px;height:26px"><use href="#i-' +
      (icon || "box") + '"></use></svg></div><h3>' + escapeHtml(title) + "</h3><p>" + escapeHtml(text) + "</p>" +
      (actionHtml || "") + "</div>";
  }

  function showFieldErrors(form, data) {
    qsa(".field.has-error", form).forEach((f) => f.classList.remove("has-error"));
    qsa(".form-error[data-injected]", form).forEach((n) => n.remove());
    const errors = data && data.errors ? data.errors : data;
    if (!errors || typeof errors !== "object" || Array.isArray(errors)) return;
    let focused = false;
    Object.keys(errors).forEach((name) => {
      const input = form.querySelector('[name="' + name + '"]');
      if (!input) return;
      const field = input.closest(".field") || input.parentElement;
      if (field) field.classList.add("has-error");
      const msg = document.createElement("div");
      msg.className = "form-error";
      msg.dataset.injected = "1";
      msg.textContent = firstError(errors[name]);
      (field || input.parentElement).appendChild(msg);
      if (!focused) { focused = true; try { input.focus(); } catch (e) { /* noop */ } }
    });
  }

  /* ----------------------------------------------------------------------
     Toast
     ---------------------------------------------------------------------- */
  const TOAST_ICONS = { success: "check-circle", error: "x-circle", warning: "alert", info: "bolt" };

  function toast(message, type, title) {
    const root = qs("#toastRoot");
    if (!root) return;
    const kind = type || "info";
    const el = document.createElement("div");
    el.className = "toast " + kind;
    el.setAttribute("role", "status");
    el.innerHTML = '<svg class="icon toast-icon"><use href="#i-' + (TOAST_ICONS[kind] || "bolt") + '"></use></svg>' +
      "<div><strong>" + escapeHtml(title || ({ success: "Done", error: "Something went wrong", warning: "Heads up", info: "Notice" }[kind])) + "</strong>" +
      "<p>" + escapeHtml(message) + "</p></div>" +
      '<button type="button" class="toast-close" aria-label="Dismiss"><svg class="icon"><use href="#i-close"></use></svg></button>';
    const dismiss = () => {
      el.style.opacity = "0";
      el.style.transform = "translateY(6px)";
      setTimeout(() => el.remove(), 180);
    };
    el.querySelector(".toast-close").addEventListener("click", dismiss);
    root.appendChild(el);
    setTimeout(dismiss, kind === "error" ? 7000 : 4200);
  }

  VE.toast = toast;

  /* ----------------------------------------------------------------------
     Modal / confirm
     ---------------------------------------------------------------------- */
  function closeModal() {
    const root = qs("#modalRoot");
    if (!root) return;
    root.classList.remove("is-open");
    root.innerHTML = "";
    document.body.style.overflow = "";
  }

  function openModal(html, opts) {
    const root = qs("#modalRoot");
    if (!root) return;
    const options = opts || {};
    root.innerHTML = '<div class="modal-card ' + (options.wide ? "wide" : "") + '" role="dialog" aria-modal="true">' + html + "</div>";
    root.classList.add("is-open");
    document.body.style.overflow = "hidden";
    root.querySelectorAll("[data-modal-close]").forEach((btn) => btn.addEventListener("click", closeModal));
    root.addEventListener("click", (event) => { if (event.target === root) closeModal(); }, { once: true });
    const focusTarget = root.querySelector("input, select, textarea, button.btn-primary");
    if (focusTarget) setTimeout(() => focusTarget.focus(), 40);
    return root.querySelector(".modal-card");
  }

  function confirmDialog(opts) {
    const options = opts || {};
    return new Promise((resolve) => {
      const card = openModal(
        '<div class="modal-head"><div><h3>' + escapeHtml(options.title || "Are you sure?") + "</h3>" +
        (options.text ? "<p>" + escapeHtml(options.text) + "</p>" : "") + "</div>" +
        '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
        '<div class="modal-actions"><button type="button" class="btn btn-outline" data-modal-close>Cancel</button>' +
        '<button type="button" class="btn ' + (options.danger ? "btn-danger" : "btn-primary") + '" data-confirm>' +
        escapeHtml(options.confirm || "Confirm") + "</button></div>"
      );
      if (!card) { resolve(false); return; }
      let settled = false;
      const finish = (value) => { if (settled) return; settled = true; closeModal(); resolve(value); };
      card.querySelector("[data-confirm]").addEventListener("click", () => finish(true));
      qsa("[data-modal-close]", card).forEach((b) => b.addEventListener("click", () => finish(false)));
      const root = qs("#modalRoot");
      const observer = new MutationObserver(() => {
        if (!root.classList.contains("is-open")) { observer.disconnect(); finish(false); }
      });
      observer.observe(root, { attributes: true, attributeFilter: ["class"] });
    });
  }

  VE.openModal = openModal;
  VE.closeModal = closeModal;
  VE.confirm = confirmDialog;

  /* ----------------------------------------------------------------------
     Session-aware commerce helpers
     ---------------------------------------------------------------------- */
  VE.auth = { known: AUTHD, user: null };
  VE.wishlistIds = [];

  function isAuthed() {
    return body.dataset.auth === "1";
  }

  function loginRedirect(next) {
    const target = next || window.location.pathname + window.location.search;
    window.location.href = "/login/?next=" + encodeURIComponent(target);
  }

  async function loadSession() {
    try {
      const data = await request("/api/auth/session/");
      VE.auth.known = true;
      VE.auth.user = data.authenticated ? data.user : null;
      if (body) body.dataset.auth = data.authenticated ? "1" : "0";
      return data;
    } catch (err) {
      VE.auth.known = false;
      return null;
    }
  }

  async function updateCartBadge() {
    const badge = qs("#cartBadge");
    if (!badge || !isAuthed()) return;
    try {
      const cart = await request("/api/cart/");
      const count = Number(cart.total_items || 0);
      badge.textContent = count > 99 ? "99+" : String(count);
      badge.hidden = count === 0;
    } catch (err) { /* silent */ }
  }

  async function loadWishlistIds() {
    if (!isAuthed()) { VE.wishlistIds = []; return []; }
    try {
      const data = await request("/api/wishlist/ids/");
      VE.wishlistIds = (data.product_ids || []).map(Number);
    } catch (err) { VE.wishlistIds = []; }
    return VE.wishlistIds;
  }

  async function addToCart(productId, quantity, button) {
    if (!isAuthed()) { loginRedirect(); return; }
    setLoading(button, true, "Adding…");
    try {
      const data = await request("/api/cart/add/", { method: "POST", body: { product_id: productId, quantity: quantity || 1 } });
      toast(data.detail || "Added to cart.", "success");
      const count = data.cart ? Number(data.cart.total_items || 0) : 0;
      const badge = qs("#cartBadge");
      if (badge) { badge.textContent = count > 99 ? "99+" : String(count); badge.hidden = count === 0; }
      window.dispatchEvent(new CustomEvent("ve:cart-updated", { detail: data.cart }));
      return data;
    } catch (err) {
      toast(err.message, "error");
      throw err;
    } finally {
      setLoading(button, false);
    }
  }

  async function toggleWishlist(productId, button) {
    if (!isAuthed()) { loginRedirect(); return; }
    try {
      const data = await request("/api/wishlist/toggle/", { method: "POST", body: { product_id: productId } });
      const id = Number(productId);
      const active = Boolean(data.wishlisted);
      const ids = new Set(VE.wishlistIds.map(Number));
      if (active) ids.add(id); else ids.delete(id);
      VE.wishlistIds = Array.from(ids);
      qsa('[data-wishlist="' + id + '"]').forEach((btn) => {
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-pressed", active ? "true" : "false");
      });
      toast(data.detail, active ? "success" : "info");
      window.dispatchEvent(new CustomEvent("ve:wishlist-updated", { detail: { productId: id, wishlisted: active } }));
      return data;
    } catch (err) {
      toast(err.message, "error");
      throw err;
    }
  }

  async function logout() {
    try {
      await request("/api/auth/logout/", { method: "POST" });
    } catch (err) { /* cookie may already be expired */ }
    window.location.href = "/";
  }

  VE.isAuthed = isAuthed;
  VE.loginRedirect = loginRedirect;
  VE.loadSession = loadSession;
  VE.updateCartBadge = updateCartBadge;
  VE.loadWishlistIds = loadWishlistIds;
  VE.addToCart = addToCart;
  VE.toggleWishlist = toggleWishlist;
  VE.logout = logout;

  /* ----------------------------------------------------------------------
     Global delegated actions
     ---------------------------------------------------------------------- */
  document.addEventListener("error", (event) => {
    const img = event.target;
    if (img && img.tagName === "IMG" && img.dataset.fallback && img.src.indexOf(img.dataset.fallback) === -1) {
      img.src = img.dataset.fallback;
    }
  }, true);

  document.addEventListener("click", (event) => {
    const addBtn = event.target.closest("[data-add-to-cart]");
    if (addBtn) {
      event.preventDefault();
      addToCart(Number(addBtn.dataset.addToCart), Number(addBtn.dataset.quantity || 1), addBtn);
      return;
    }
    const wishBtn = event.target.closest("[data-wishlist]");
    if (wishBtn) {
      event.preventDefault();
      toggleWishlist(Number(wishBtn.dataset.wishlist), wishBtn);
      return;
    }
    const logoutBtn = event.target.closest("[data-logout]");
    if (logoutBtn) {
      event.preventDefault();
      logout();
    }
  });

  /* ----------------------------------------------------------------------
     Public helpers
     ---------------------------------------------------------------------- */
  VE.money = money;
  VE.compactMoney = compactMoney;
  VE.escapeHtml = escapeHtml;
  VE.escape = escapeHtml;
  VE.stars = stars;
  VE.formatDate = formatDate;
  VE.initials = initials;
  VE.statusBadge = statusBadge;
  VE.stockLabel = stockLabel;
  VE.productCard = productCard;
  VE.skeletonCards = skeletonCards;
  VE.imgFallback = IMG_FALLBACK;
  VE.qs = qs;
  VE.qsa = qsa;
  VE.debounce = debounce;
  VE.setLoading = setLoading;
  VE.setButtonLoading = setLoading;
  VE.emptyState = emptyState;
  VE.showFieldErrors = showFieldErrors;
  VE.truncate = truncate;
  VE.safeHref = safeHref;
  VE.page = PAGE;
  VE.cartCount = 0;
})();
