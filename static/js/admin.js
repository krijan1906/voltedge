/* ==========================================================================
   VoltEdge — admin.js
   Admin shell: session identity, navigation, pending-order badge and helpers.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  if (!VE) return;
  const { qs, qsa, escapeHtml, toast } = VE;

  /* Sidebar ------------------------------------------------------------- */
  const sidebar = qs("#adminSidebar");
  const overlay = qs("#adminOverlay");
  const menuBtn = qs("#adminMenuBtn");

  function openSidebar() {
    if (!sidebar) return;
    sidebar.classList.add("open");
    if (overlay) overlay.hidden = false;
    document.body.style.overflow = "hidden";
  }
  function closeSidebar() {
    if (!sidebar) return;
    sidebar.classList.remove("open");
    if (overlay) overlay.hidden = true;
    document.body.style.overflow = "";
  }
  if (menuBtn) menuBtn.addEventListener("click", () => sidebar.classList.contains("open") ? closeSidebar() : openSidebar());
  if (overlay) overlay.addEventListener("click", closeSidebar);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSidebar(); });
  window.addEventListener("resize", () => { if (window.innerWidth > 960) closeSidebar(); });

  /* Nav active ---------------------------------------------------------- */
  const active = document.body.dataset.page;
  qsa(".admin-nav a[data-nav]").forEach((link) => {
    if (link.dataset.nav === active) link.classList.add("is-active");
  });

  /* Session ------------------------------------------------------------- */
  function initials(user) {
    return ((user.first_name || user.email || "A").charAt(0) + (user.last_name || "").charAt(0)).toUpperCase();
  }
  function paintUser(user) {
    const name = user.full_name || user.email;
    const role = user.is_superuser ? "Superuser" : "Staff";
    const mark = initials(user);
    ["#adminAvatar", "#adminTopAvatar"].forEach((sel) => {
      const el = qs(sel);
      if (!el) return;
      if (user.profile && user.profile.avatar_url) el.innerHTML = '<img src="' + escapeHtml(user.profile.avatar_url) + '" alt="">';
      else el.textContent = mark;
    });
    ["#adminUserName", "#adminTopName"].forEach((sel) => {
      const el = qs(sel);
      if (el) el.textContent = name;
    });
    const email = qs("#adminUserEmail");
    if (email) email.textContent = user.email;
    const roleEl = qs("#adminTopRole");
    if (roleEl) roleEl.textContent = role;
    if (!user.is_staff) window.location.href = "/login/";
  }

  VE.loadSession().then((data) => {
    if (!data || !data.authenticated) { window.location.href = "/admin-panel/login/"; return; }
    paintUser(data.user);
    loadPendingCount();
  }).catch(() => { window.location.href = "/admin-panel/login/"; });

  async function loadPendingCount() {
    try {
      const data = await VE.get("/api/admin/orders/?status=pending&page_size=1");
      const count = Number(data.count || 0);
      const badge = qs("#navPendingOrders");
      if (badge) { badge.textContent = count; badge.hidden = count === 0; }
    } catch (err) { /* not critical */ }
  }

  /* Helpers ------------------------------------------------------------- */
  function empty(title, text, actionHtml) {
    return '<div class="a-empty"><div class="empty-icon"><svg class="icon" style="width:24px;height:24px"><use href="#i-box"></use></svg></div>' +
      "<h3>" + escapeHtml(title) + "</h3><p>" + escapeHtml(text) + "</p>" + (actionHtml || "") + "</div>";
  }

  function errorPanel(err, retryId) {
    return '<div class="a-empty"><div class="empty-icon" style="background:var(--a-danger-soft);color:var(--a-danger)">' +
      '<svg class="icon" style="width:24px;height:24px"><use href="#i-alert"></use></svg></div>' +
      "<h3>Could not load this view</h3><p>" + escapeHtml(err.message || "Unexpected error.") + "</p>" +
      (retryId ? '<button type="button" class="btn btn-primary btn-sm" id="' + retryId + '">Try again</button>' : "") + "</div>";
  }

  function pagination(data, handler, currentPage, pageSize) {
    const count = Number(data.count || 0);
    const size = Number(pageSize || data.page_size || 12);
    const pages = Math.max(1, Math.ceil(count / size));
    if (pages <= 1) return "";
    const current = Math.max(1, Math.min(pages, Number(currentPage || 1)));
    let html = '<div class="pagination">';
    html += '<button type="button" class="page-btn" data-page="' + (current - 1) + '"' + (current <= 1 ? " disabled" : "") + ">‹</button>";
    const nums = [];
    for (let i = 1; i <= pages; i++) {
      if (i === 1 || i === pages || Math.abs(i - current) <= 1) nums.push(i);
      else if (nums[nums.length - 1] !== "…") nums.push("…");
    }
    nums.forEach((n) => {
      if (n === "…") html += '<span class="page-btn" aria-hidden="true">…</span>';
      else html += '<button type="button" class="page-btn' + (n === current ? " is-active" : "") + '" data-page="' + n + '">' + n + "</button>";
    });
    html += '<button type="button" class="page-btn" data-page="' + (current + 1) + '"' + (current >= pages ? " disabled" : "") + ">›</button></div>";
    window.setTimeout(() => {
      qsa("[data-page]").forEach((btn) => btn.addEventListener("click", () => {
        if (!btn.disabled) handler(Number(btn.dataset.page));
      }));
    }, 0);
    return html;
  }

  function detailsModal(title, html) {
    const card = VE.openModal('<div class="modal-head"><div><h3>' + escapeHtml(title) + "</h3></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<div class="modal-body">' + html + "</div>" +
      '<div class="modal-actions"><button type="button" class="btn btn-outline" data-modal-close>Close</button></div>', { wide: true });
    return card;
  }

  VE.admin = {
    empty: empty,
    errorPanel: errorPanel,
    pagination: pagination,
    detailsModal: detailsModal,
    refreshPending: loadPendingCount,
    paintUser: paintUser,
  };

  /* Logout -------------------------------------------------------------- */
  qsa("[data-logout]").forEach((btn) => btn.addEventListener("click", (event) => {
    event.preventDefault();
    VE.logout();
  }));
})();
