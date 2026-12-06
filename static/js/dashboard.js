/* ==========================================================================
   VoltEdge — dashboard.js
   Customer overview, orders, wishlist, addresses, profile and security.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, money, formatDate, statusBadge, toast, productCard } = VE;
  const main = qs("#dashMain");
  if (!main) return;
  const tab = new URLSearchParams(window.location.search).get("tab") || "overview";
  let summary = null;

  /* ------------------------------------------------------------------ */
  /* Sidebar                                                             */
  /* ------------------------------------------------------------------ */
  function initials(user) {
    return VE.initials(user.first_name || user.email, user.last_name || "");
  }
  function paintUser(user) {
    const box = qs("#dashUser");
    if (!box) return;
    const avatar = user.profile && user.profile.avatar_url
      ? '<img src="' + escapeHtml(user.profile.avatar_url) + '" alt="">'
      : escapeHtml(initials(user));
    box.innerHTML = '<span class="avatar">' + avatar + "</span><div><strong>" + escapeHtml(user.full_name || user.email) +
      "</strong><span>" + escapeHtml(user.email) + "</span></div>";
  }
  function markTab() {
    qsa("[data-dash-tab]").forEach((link) => link.classList.toggle("is-active", link.dataset.dashTab === tab));
  }

  /* ------------------------------------------------------------------ */
  /* Overview                                                            */
  /* ------------------------------------------------------------------ */
  function orderRow(order) {
    const preview = (order.item_preview || []).map((i) => escapeHtml(i.name) + " ×" + i.quantity).join(", ");
    return '<tr><td><div class="order-cell"><div><strong><a href="/dashboard/orders/' + encodeURIComponent(order.number) + '/">' +
      escapeHtml(order.number) + "</a></strong><span>" + formatDate(order.created_at) + "</span></div></div></td>" +
      "<td>" + statusBadge(order.status) + "</td><td>" + statusBadge(order.payment_status) + "</td>" +
      '<td class="small muted">' + (preview || "—") + "</td>" +
      '<td><strong>' + money(order.total) + "</strong></td>" +
      '<td><a class="link-arrow" href="/dashboard/orders/' + encodeURIComponent(order.number) + '/">View</a></td></tr>';
  }

  function renderOverview(data) {
    main.innerHTML = '<div class="dash-welcome"><h1>Welcome back, ' + escapeHtml(data.user.first_name || "friend") + ".</h1>" +
      "<p>Here's what's happening with your orders, saved gear and account.</p>" +
      '<div class="hero-actions"><a class="btn btn-primary" href="/products/">Shop new arrivals</a>' +
      '<a class="btn btn-ghost" href="/dashboard/?tab=orders">Track orders</a></div></div>' +
      '<div class="dash-stats">' +
      '<div class="stat-card"><span class="stat-icon"><svg class="icon"><use href="#i-box"></use></svg></span><strong>' + data.stats.total_orders + "</strong><span>Total orders</span></div>" +
      '<div class="stat-card"><span class="stat-icon"><svg class="icon"><use href="#i-truck"></use></svg></span><strong>' + data.stats.active_orders + "</strong><span>Active orders</span></div>" +
      '<div class="stat-card"><span class="stat-icon"><svg class="icon"><use href="#i-heart"></use></svg></span><strong>' + data.stats.wishlist_items + "</strong><span>Wishlist items</span></div>" +
      '<div class="stat-card"><span class="stat-icon"><svg class="icon"><use href="#i-map-pin"></use></svg></span><strong>' + data.stats.addresses + "</strong><span>Saved addresses</span></div></div>" +
      '<section class="dash-section"><div class="dash-section-head"><h2>Recent orders</h2><a href="/dashboard/?tab=orders">All orders →</a></div>' +
      (data.recent_orders && data.recent_orders.length
        ? '<div class="data-table-wrap"><table class="data-table"><thead><tr><th>Order</th><th>Status</th><th>Payment</th><th>Items</th><th>Total</th><th></th></tr></thead><tbody>' +
          data.recent_orders.map(orderRow).join("") + "</tbody></table></div>"
        : VE.emptyState("box", "No orders yet", "Your future upgrades will show up here with live tracking.",
          '<a class="btn btn-primary" href="/products/">Start shopping</a>')) + "</section>" +
      '<section class="dash-section"><div class="dash-section-head"><h2>Account snapshot</h2><a href="/dashboard/?tab=profile">Edit profile →</a></div>' +
      '<div class="success-meta" style="margin:0">' +
      "<div><span>Email</span><strong>" + escapeHtml(data.user.email) + "</strong></div>" +
      "<div><span>Phone</span><strong>" + escapeHtml((data.user.profile && data.user.profile.phone) || "Not set") + "</strong></div>" +
      "<div><span>Cart items</span><strong>" + data.stats.cart_items + "</strong></div></div></section>";
  }

  /* ------------------------------------------------------------------ */
  /* Orders                                                              */
  /* ------------------------------------------------------------------ */
  async function loadOrders() {
    main.innerHTML = '<div class="dash-section"><div class="loading-row"><span class="spinner"></span> Loading orders…</div></div>';
    try {
      const data = await VE.get("/api/orders/");
      const orders = Array.isArray(data) ? data : (data.results || []);
      main.innerHTML = '<div class="dash-section"><div class="dash-section-head"><h2>My orders</h2><span class="small muted">' +
        orders.length + " order" + (orders.length === 1 ? "" : "s") + "</span></div>" +
        (orders.length
          ? '<div class="data-table-wrap"><table class="data-table"><thead><tr><th>Order</th><th>Status</th><th>Payment</th><th>Items</th><th>Total</th><th></th></tr></thead><tbody>' +
            orders.map(orderRow).join("") + "</tbody></table></div>"
          : VE.emptyState("box", "No orders yet", "When you place an order it will appear here with tracking updates.",
              '<a class="btn btn-primary" href="/products/">Browse the store</a>')) + "</div>";
    } catch (err) {
      main.innerHTML = errorPanel("orders", err);
    }
  }

  /* ------------------------------------------------------------------ */
  /* Wishlist                                                            */
  /* ------------------------------------------------------------------ */
  async function loadWishlist() {
    main.innerHTML = '<div class="dash-section"><div class="loading-row"><span class="spinner"></span> Loading wishlist…</div></div>';
    try {
      const items = await VE.get("/api/wishlist/");
      const list = Array.isArray(items) ? items : (items.results || []);
      VE.wishlistIds = list.map((item) => Number(item.product.id));
      main.innerHTML = '<div class="dash-section"><div class="dash-section-head"><h2>My wishlist</h2><span class="small muted">' +
        list.length + " saved item" + (list.length === 1 ? "" : "s") + "</span></div>" +
        (list.length
          ? '<div class="product-grid cols-3">' + list.map((item) => productCard(item.product)).join("") + "</div>"
          : VE.emptyState("heart", "Your wishlist is empty", "Tap the heart on any product to save it for later.",
              '<a class="btn btn-primary" href="/products/">Find something you love</a>')) + "</div>";
    } catch (err) {
      main.innerHTML = errorPanel("wishlist", err);
    }
  }

  /* ------------------------------------------------------------------ */
  /* Addresses                                                           */
  /* ------------------------------------------------------------------ */
  function addressCard(address) {
    return '<div class="address-card' + (address.is_default ? " is-default" : "") + '">' +
      "<h4>" + escapeHtml(address.label || "Address") + (address.is_default ? '<span class="badge badge-info">Default</span>' : "") + "</h4>" +
      "<p>" + escapeHtml(address.full_name) + "<br>" + escapeHtml(address.address_line1) +
      (address.address_line2 ? ", " + escapeHtml(address.address_line2) : "") + "<br>" +
      escapeHtml(address.city) + (address.state ? ", " + escapeHtml(address.state) : "") + " " + escapeHtml(address.postal_code || "") + "<br>" +
      escapeHtml(address.country) + " · " + escapeHtml(address.phone) + "</p>" +
      '<div class="address-actions"><button type="button" data-edit-address="' + address.id + '"><svg class="icon"><use href="#i-edit"></use></svg> Edit</button>' +
      (address.is_default ? "" : '<button type="button" data-default-address="' + address.id + '"><svg class="icon"><use href="#i-check"></use></svg> Make default</button>') +
      '<button type="button" class="danger" data-delete-address="' + address.id + '"><svg class="icon"><use href="#i-trash"></use></svg> Remove</button></div></div>';
  }

  async function loadAddresses() {
    main.innerHTML = '<div class="dash-section"><div class="loading-row"><span class="spinner"></span> Loading addresses…</div></div>';
    try {
      const data = await VE.get("/api/auth/addresses/");
      const addresses = Array.isArray(data) ? data : (data.results || []);
      window.__addresses = addresses;
      main.innerHTML = '<div class="dash-section"><div class="dash-section-head"><h2>Delivery addresses</h2>' +
        '<button type="button" class="btn btn-primary btn-sm" id="addAddress"><svg class="icon"><use href="#i-plus"></use></svg> Add address</button></div>' +
        (addresses.length
          ? '<div class="address-grid">' + addresses.map(addressCard).join("") +
            '<button type="button" class="address-add" id="addAddressTile"><svg class="icon" style="width:22px;height:22px"><use href="#i-plus"></use></svg> Add another address</button></div>'
          : VE.emptyState("map-pin", "No saved addresses", "Add a delivery address now to make checkout quicker next time.",
              '<button type="button" class="btn btn-primary" id="addAddressEmpty">Add your first address</button>')) + "</div>";
      const open = () => addressModal(null);
      ["#addAddress", "#addAddressTile", "#addAddressEmpty"].forEach((sel) => {
        const btn = qs(sel);
        if (btn) btn.addEventListener("click", open);
      });
      qsa("[data-edit-address]").forEach((btn) => btn.addEventListener("click", () => {
        const address = addresses.find((a) => a.id === Number(btn.dataset.editAddress));
        if (address) addressModal(address);
      }));
      qsa("[data-default-address]").forEach((btn) => btn.addEventListener("click", async () => {
        try {
          await VE.post("/api/auth/addresses/" + btn.dataset.defaultAddress + "/default/");
          toast("Default address updated.", "success");
          loadAddresses();
        } catch (err) { toast(err.message, "error"); }
      }));
      qsa("[data-delete-address]").forEach((btn) => btn.addEventListener("click", async () => {
        const ok = await VE.confirm({ title: "Remove this address?", text: "You can add it again later if needed.", confirm: "Remove", danger: true });
        if (!ok) return;
        try {
          await VE.del("/api/auth/addresses/" + btn.dataset.deleteAddress + "/");
          toast("Address removed.", "info");
          loadAddresses();
        } catch (err) { toast(err.message, "error"); }
      }));
    } catch (err) {
      main.innerHTML = errorPanel("addresses", err);
    }
  }

  function addressModal(address) {
    const a = address || {};
    const fields = [
      ["label", "Label", "text", a.label || "Home"],
      ["full_name", "Full name", "text", a.full_name || ""],
      ["phone", "Phone", "tel", a.phone || ""],
      ["address_line1", "Address line 1", "text", a.address_line1 || ""],
      ["address_line2", "Address line 2 (optional)", "text", a.address_line2 || ""],
      ["city", "City", "text", a.city || ""],
      ["state", "Province / state", "text", a.state || ""],
      ["postal_code", "Postal code", "text", a.postal_code || ""],
      ["country", "Country", "text", a.country || "Nepal"],
    ];
    const card = VE.openModal('<div class="modal-head"><div><h3>' + (address ? "Edit address" : "Add delivery address") +
      "</h3><p>We'll use this for deliveries and order tracking.</p></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<form id="addressForm"><div class="form-grid">' +
      fields.map(([name, label, type, val], i) =>
        '<div class="field' + (i === 3 || i === 4 ? " span-2" : "") + '"><label for="addr_' + name + '">' + label + "</label>" +
        '<input type="' + type + '" id="addr_' + name + '" name="' + name + '" value="' + escapeHtml(val) + '"' + (["full_name", "phone", "address_line1", "city"].includes(name) ? " required" : "") + "></div>"
      ).join("") +
      '<div class="field span-2"><label class="checkline"><input type="checkbox" name="is_default"' + (a.is_default ? " checked" : "") + "> Use as my default delivery address</label></div></div>" +
      '<div class="modal-actions"><button type="button" class="btn btn-outline" data-modal-close>Cancel</button>' +
      '<button type="submit" class="btn btn-primary">' + (address ? "Save changes" : "Add address") + "</button></div></form>");
    const form = card.querySelector("#addressForm");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const payload = {};
      new FormData(form).forEach((value, key) => { payload[key] = value; });
      payload.is_default = Boolean(form.is_default && form.is_default.checked);
      VE.setLoading(button, true, "Saving…");
      try {
        if (address) await VE.patch("/api/auth/addresses/" + address.id + "/", payload);
        else await VE.post("/api/auth/addresses/", payload);
        VE.closeModal();
        toast(address ? "Address updated." : "Address added.", "success");
        loadAddresses();
      } catch (err) {
        toast(err.message, "error");
      } finally {
        VE.setLoading(button, false);
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Profile                                                             */
  /* ------------------------------------------------------------------ */
  function renderProfile(user) {
    const profile = user.profile || {};
    const avatar = profile.avatar_url
      ? '<img src="' + escapeHtml(profile.avatar_url) + '" alt="Your avatar">'
      : escapeHtml(initials(user));
    main.innerHTML = '<div class="dash-section"><div class="dash-section-head"><h2>My profile</h2><span class="badge badge-success">Email verified</span></div>' +
      '<form id="profileForm"><div class="profile-avatar-row"><span class="avatar" id="profileAvatar">' + avatar + "</span>" +
      '<div><label class="btn btn-outline btn-sm" for="avatarInput">Change photo</label>' +
      '<input type="file" id="avatarInput" name="avatar" accept="image/png,image/jpeg,image/webp" hidden>' +
      "<p>JPG, PNG or WebP · max 5 MB</p></div></div>" +
      '<div class="form-grid">' +
      '<div class="field"><label for="pfFirst">First name</label><input type="text" id="pfFirst" name="first_name" value="' + escapeHtml(user.first_name || "") + '" required></div>' +
      '<div class="field"><label for="pfLast">Last name</label><input type="text" id="pfLast" name="last_name" value="' + escapeHtml(user.last_name || "") + '"></div>' +
      '<div class="field"><label for="pfEmail">Email</label><input type="email" id="pfEmail" value="' + escapeHtml(user.email) + '" disabled></div>' +
      '<div class="field"><label for="pfPhone">Phone</label><input type="tel" id="pfPhone" name="phone" value="' + escapeHtml(profile.phone || "") + '"></div>' +
      '<div class="field"><label for="pfCity">City</label><input type="text" id="pfCity" name="city" value="' + escapeHtml(profile.city || "") + '"></div>' +
      '<div class="field"><label for="pfCountry">Country</label><input type="text" id="pfCountry" name="country" value="' + escapeHtml(profile.country || "") + '"></div>' +
      "</div><div class=\"form-alert\" hidden></div>" +
      '<button type="submit" class="btn btn-primary">Save profile</button>' +
      "<p class=\"hint\" style=\"margin-top:10px\">Your email is used for sign-in and order updates. Contact support to change it.</p></form></div>";

    const file = qs("#avatarInput");
    if (file) file.addEventListener("change", () => {
      const chosen = file.files && file.files[0];
      if (!chosen) return;
      const avatarBox = qs("#profileAvatar");
      const url = URL.createObjectURL(chosen);
      avatarBox.innerHTML = '<img src="' + url + '" alt="Preview">';
    });

    const form = qs("#profileForm");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const data = new FormData();
      ["first_name", "last_name", "phone", "city", "country"].forEach((name) => {
        const el = form.querySelector('[name="' + name + '"]');
        if (el) data.append(name, el.value.trim());
      });
      if (file && file.files && file.files[0]) data.append("avatar", file.files[0]);
      VE.setLoading(button, true, "Saving…");
      try {
        const result = await VE.request("/api/auth/profile/", { method: "PATCH", body: data });
        summary.user = result.user;
        paintUser(result.user);
        toast(result.detail || "Profile updated.", "success");
        renderProfile(result.user);
      } catch (err) {
        toast(err.message, "error");
      } finally {
        VE.setLoading(button, false);
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Security                                                            */
  /* ------------------------------------------------------------------ */
  function renderSecurity(user) {
    main.innerHTML = '<div class="dash-section"><div class="dash-section-head"><h2>Account security</h2></div>' +
      '<div class="success-meta" style="margin-bottom:22px"><div><span>Email</span><strong>' + escapeHtml(user.email) + "</strong></div>" +
      "<div><span>Status</span><strong>" + (user.is_email_verified ? "Verified" : "Not verified") + "</strong></div>" +
      "<div><span>Member since</span><strong>" + formatDate(user.date_joined) + "</strong></div></div>" +
      '<h3 style="font-size:15px;margin-bottom:12px">Change password</h3>' +
      '<form id="passwordForm" style="max-width:520px"><div class="form-alert" hidden></div>' +
      '<div class="field"><label for="currentPassword">Current password</label><input type="password" id="currentPassword" name="current_password" autocomplete="current-password" required></div>' +
      '<div class="field"><label for="newPassword">New password</label><input type="password" id="newPassword" name="new_password" autocomplete="new-password" minlength="8" required>' +
      '<span class="hint">At least 8 characters. Avoid common or numeric-only passwords.</span></div>' +
      '<div class="field"><label for="confirmNewPassword">Confirm new password</label><input type="password" id="confirmNewPassword" name="confirm_password" autocomplete="new-password" required></div>' +
      '<button type="submit" class="btn btn-primary">Update password</button></form></div>' +
      '<div class="dash-section"><div class="dash-section-head"><h2>Sessions</h2></div>' +
      '<p class="small muted" style="line-height:1.7;margin-bottom:14px">You are signed in with a secure server session. Signing out clears it on this device. If you used a shared computer, sign out when you are finished.</p>' +
      '<button type="button" class="btn btn-outline btn-sm" data-logout><svg class="icon"><use href="#i-logout"></use></svg> Sign out of this device</button></div>';

    const form = qs("#passwordForm");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const alertBox = form.querySelector(".form-alert");
      const payload = {
        current_password: form.current_password.value,
        new_password: form.new_password.value,
        confirm_password: form.confirm_password.value,
      };
      alertBox.hidden = true;
      if (payload.new_password !== payload.confirm_password) {
        alertBox.className = "form-alert";
        alertBox.textContent = "The new passwords do not match.";
        alertBox.hidden = false;
        return;
      }
      VE.setLoading(button, true, "Updating…");
      try {
        const data = await VE.post("/api/auth/change-password/", payload);
        form.reset();
        alertBox.className = "form-alert success";
        alertBox.innerHTML = '<svg class="icon"><use href="#i-check-circle"></use></svg><span>' + escapeHtml(data.detail || "Password changed.") + "</span>";
        alertBox.hidden = false;
        toast("Password updated.", "success");
      } catch (err) {
        alertBox.className = "form-alert";
        alertBox.innerHTML = '<svg class="icon"><use href="#i-alert"></use></svg><span>' + escapeHtml(err.message) + "</span>";
        alertBox.hidden = false;
      } finally {
        VE.setLoading(button, false);
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Errors + boot                                                       */
  /* ------------------------------------------------------------------ */
  function errorPanel(what, err) {
    if (err.status === 401 || err.status === 403) { VE.loginRedirect("/dashboard/?tab=" + what); return ""; }
    return '<div class="dash-section">' + VE.emptyState("alert", "Could not load " + what, err.message,
      '<a class="btn btn-primary" href="' + escapeHtml(window.location.pathname + window.location.search) + '">Reload page</a>') + "</div>";
  }

  async function boot() {
    markTab();
    document.title = "My account · VoltEdge";
    try {
      summary = await VE.get("/api/auth/dashboard/");
      paintUser(summary.user);
      if (tab === "orders") await loadOrders();
      else if (tab === "wishlist") await loadWishlist();
      else if (tab === "addresses") await loadAddresses();
      else if (tab === "profile") renderProfile(summary.user);
      else if (tab === "security") renderSecurity(summary.user);
      else renderOverview(summary);
    } catch (err) {
      if (err.status === 401 || err.status === 403) { VE.loginRedirect("/dashboard/"); return; }
      main.innerHTML = errorPanel("dashboard", err);
    }
  }

  document.addEventListener("ve:wishlist-updated", () => {
    if (tab === "wishlist") window.setTimeout(loadWishlist, 450);
  });

  boot();
})();
