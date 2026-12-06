/* VoltEdge — admin-users.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, money, formatDate, toast, debounce } = VE;

  function query(page) {
    const params = new URLSearchParams();
    const search = qs("#userSearch").value.trim();
    const state = qs("#filterUserState").value;
    if (search) params.set("search", search);
    if (state === "active") params.set("is_active", "1");
    if (state === "inactive") params.set("is_active", "0");
    if (state === "blocked") params.set("is_blocked", "1");
    if (state === "staff") params.set("is_staff", "1");
    params.set("page", String(page || 1));
    return params.toString();
  }

  function statusBadges(u) {
    const parts = [];
    parts.push(u.is_active ? '<span class="badge badge-success">Active</span>' : '<span class="badge badge-danger">Inactive</span>');
    if (u.is_blocked) parts.push('<span class="badge badge-danger" title="' + escapeHtml(u.blocked_reason || "") + '">Blocked</span>');
    if (u.is_staff) parts.push('<span class="badge badge-violet">' + (u.is_superuser ? "Superuser" : "Staff") + "</span>");
    if (!u.is_email_verified) parts.push('<span class="badge badge-warning">Unverified</span>');
    return parts.join(" ");
  }

  function row(u) {
    return '<tr><td><div class="avatar-cell">' +
      (u.avatar_url ? '<span class="avatar"><img src="' + escapeHtml(u.avatar_url) + '" alt=""></span>' : '<span class="avatar">' + escapeHtml(VE.initials(u.first_name || u.email, u.last_name)) + "</span>") +
      "<div><strong>" + escapeHtml(u.full_name || (u.first_name + " " + u.last_name).trim() || "Customer") + "</strong><span>" + escapeHtml(u.email) + "</span></div></div></td>" +
      '<td class="small">' + escapeHtml(u.phone || "—") + "<br><span class=\"small muted\">" + escapeHtml([u.city, u.country].filter(Boolean).join(", ") || "No location") + "</span></td>" +
      '<td class="num">' + Number(u.order_count || 0) + "<br><span class=\"small muted\">" + money(u.total_spent || 0) + " spent</span></td>" +
      "<td>" + statusBadges(u) + "</td>" +
      '<td class="small muted">' + (u.last_login ? formatDate(u.last_login) : "Never") + "<br>" + formatDate(u.date_joined) + "</td>" +
      '<td><div class="actions">' +
      '<button type="button" class="btn-icon" data-activate="' + u.id + '" data-value="' + (u.is_active ? "0" : "1") + '" title="' + (u.is_active ? "Deactivate" : "Activate") + '"><svg class="icon"><use href="#i-' + (u.is_active ? "eye-off" : "check-circle") + '"></use></svg></button>' +
      (u.is_blocked
        ? '<button type="button" class="btn-icon" data-unblock="' + u.id + '" title="Unblock"><svg class="icon"><use href="#i-unlock"></use></svg></button>'
        : '<button type="button" class="btn-icon" data-block="' + u.id + '" data-name="' + escapeHtml(u.email) + '" title="Block"><svg class="icon"><use href="#i-lock"></use></svg></button>') +
      '<button type="button" class="btn-icon danger" data-delete-user="' + u.id + '" data-name="' + escapeHtml(u.email) + '" title="Delete account"><svg class="icon"><use href="#i-trash"></use></svg></button>' +
      "</div></td></tr>";
  }

  async function load(page) {
    const box = qs("#usersTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading customers…</div>';
    try {
      const data = await VE.get("/api/admin/users/?" + query(page));
      const rows = data.results || [];
      qs("#userCount").textContent = (data.count || 0) + " account" + (Number(data.count) === 1 ? "" : "s");
      if (!rows.length) {
        box.innerHTML = VE.admin.empty("No accounts found", "Try a different search or filter.");
        qs("#usersPagination").innerHTML = "";
        return;
      }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Customer</th><th>Contact</th><th>Orders</th><th>Status</th><th>Joined / last login</th><th></th></tr></thead><tbody>' +
        rows.map(row).join("") + "</tbody></table></div>";
      qs("#usersPagination").innerHTML = VE.admin.pagination(data, load, page, 12);
      wireRows(rows, page);
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryUsers");
      const retry = qs("#retryUsers");
      if (retry) retry.addEventListener("click", () => load(page));
    }
  }

  async function action(id, path, message, confirmOptions) {
    if (confirmOptions) {
      const ok = await VE.confirm(confirmOptions);
      if (!ok) return false;
    }
    try {
      const data = await VE.post("/api/admin/users/" + id + "/" + path + "/", {});
      toast(data.detail || message, "success");
      load(1);
      return true;
    } catch (err) {
      toast(err.message, "error");
      return false;
    }
  }

  function blockModal(userId, email) {
    const card = VE.openModal('<div class="modal-head"><div><h3>Block this account?</h3><p>' + escapeHtml(email) + " will be signed out and unable to log in.</p></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<form id="blockForm"><div class="field"><label for="blockReason">Reason</label><input type="text" id="blockReason" maxlength="255" value="Policy violation" required>' +
      '<span class="hint">Stored with the customer profile for staff reference.</span></div>' +
      '<div class="modal-actions"><button type="button" class="btn btn-outline" data-modal-close>Cancel</button>' +
      '<button type="submit" class="btn btn-danger">Block account</button></div></form>');
    card.querySelector("#blockForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = event.target.querySelector('button[type="submit"]');
      VE.setLoading(button, true, "Blocking…");
      try {
        const data = await VE.post("/api/admin/users/" + userId + "/block/", { reason: qs("#blockReason").value.trim() });
        VE.closeModal();
        toast(data.detail || "Account blocked.", "success");
        load(1);
      } catch (err) {
        toast(err.message, "error");
      } finally { VE.setLoading(button, false); }
    });
  }

  function wireRows(rows, page) {
    qsa("[data-activate]").forEach((btn) => btn.addEventListener("click", () => {
      const activate = btn.dataset.value === "1";
      action(btn.dataset.activate, activate ? "activate" : "deactivate",
        activate ? "Account activated." : "Account deactivated.",
        activate ? null : { title: "Deactivate this account?", text: "The customer will not be able to sign in until reactivated.", confirm: "Deactivate", danger: true });
    }));
    qsa("[data-block]").forEach((btn) => btn.addEventListener("click", () => blockModal(btn.dataset.block, btn.dataset.name)));
    qsa("[data-unblock]").forEach((btn) => btn.addEventListener("click", () => action(btn.dataset.unblock, "unblock", "Account unblocked.")));
    qsa("[data-delete-user]").forEach((btn) => btn.addEventListener("click", async () => {
      const ok = await VE.confirm({ title: "Delete this account?", text: "“" + btn.dataset.name + "” will be permanently deleted. Only superusers can do this, and accounts with protected order history may fail.", confirm: "Delete account", danger: true });
      if (!ok) return;
      try {
        await VE.del("/api/admin/users/" + btn.dataset.deleteUser + "/");
        toast("Account deleted.", "success");
        load(1);
      } catch (err) { toast(err.message, "error"); }
    }));
  }

  qs("#userSearch").addEventListener("input", debounce(() => load(1), 350));
  qs("#filterUserState").addEventListener("change", () => load(1));
  qs("#resetUserFilters").addEventListener("click", () => {
    qs("#userSearch").value = "";
    qs("#filterUserState").value = "";
    load(1);
  });
  load(1);
})();
