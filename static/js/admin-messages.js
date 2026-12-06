/* VoltEdge — admin-messages.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, formatDate, toast, debounce } = VE;

  function statusBadge(status) {
    if (status === "new") return '<span class="badge badge-info">New</span>';
    if (status === "read") return '<span class="badge badge-warning">Read</span>';
    if (status === "replied") return '<span class="badge badge-success">Replied</span>';
    return '<span class="badge">' + escapeHtml(status) + "</span>";
  }

  function row(m) {
    return '<tr class="' + (m.status === "new" ? "row-warn" : "") + '"><td><div class="cell-main"><div><strong>' + escapeHtml(m.name) + "</strong><span>" + escapeHtml(m.email) + "</span></div></div></td>" +
      "<td><strong>" + escapeHtml(m.subject) + '</strong><p class="small muted" style="margin-top:2px;display:-webkit-box;-webkit-line-clamp:1;-webkit-box-orient:vertical;overflow:hidden">' + escapeHtml(m.message) + "</p></td>" +
      '<td class="small muted">' + formatDate(m.created_at, true) + "</td>" +
      "<td>" + statusBadge(m.status) + "</td>" +
      '<td><div class="actions"><button type="button" class="btn-icon" data-view="' + m.id + '" title="Open message"><svg class="icon"><use href="#i-arrow-right"></use></svg></button>' +
      '<button type="button" class="btn-icon danger" data-delete-message="' + m.id + '" title="Delete"><svg class="icon"><use href="#i-trash"></use></svg></button></div></td></tr>';
  }

  async function load(page) {
    const box = qs("#messagesTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading messages…</div>';
    try {
      const params = new URLSearchParams();
      const search = qs("#messageSearch").value.trim();
      const status = qs("#filterMessageStatus").value;
      if (search) params.set("search", search);
      if (status) params.set("status", status);
      params.set("page", String(page || 1));
      const data = await VE.get("/api/admin/contact-messages/?" + params.toString());
      const rows = data.results || [];
      qs("#messageCount").textContent = (data.count || 0) + " message" + (Number(data.count) === 1 ? "" : "s");
      if (!rows.length) {
        box.innerHTML = VE.admin.empty("No messages found", "Support enquiries and newsletter signups will appear here.");
        qs("#messagesPagination").innerHTML = "";
        return;
      }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>From</th><th>Subject & preview</th><th>Received</th><th>Status</th><th></th></tr></thead><tbody>' +
        rows.map(row).join("") + "</tbody></table></div>";
      qs("#messagesPagination").innerHTML = VE.admin.pagination(data, load, page, 12);
      qsa("[data-view]").forEach((btn) => btn.addEventListener("click", () => {
        const message = rows.find((m) => m.id === Number(btn.dataset.view));
        if (message) openMessage(message);
      }));
      qsa("[data-delete-message]").forEach((btn) => btn.addEventListener("click", async () => {
        const ok = await VE.confirm({ title: "Delete this message?", text: "The message and its reply will be permanently removed.", confirm: "Delete", danger: true });
        if (!ok) return;
        try {
          await VE.del("/api/admin/contact-messages/" + btn.dataset.deleteMessage + "/");
          toast("Message deleted.", "success");
          load(page);
        } catch (err) { toast(err.message, "error"); }
      }));
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryMessages");
      const retry = qs("#retryMessages");
      if (retry) retry.addEventListener("click", () => load(page));
    }
  }

  function openMessage(m) {
    const card = VE.openModal('<div class="modal-head"><div><h3>' + escapeHtml(m.subject) + "</h3><p>From " + escapeHtml(m.name) +
      " · " + formatDate(m.created_at, true) + "</p></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<div class="detail-list" style="margin-bottom:14px">' +
      "<div><span>Name</span><strong>" + escapeHtml(m.name) + "</strong></div>" +
      "<div><span>Email</span><strong><a href=\"mailto:" + escapeHtml(m.email) + "\">" + escapeHtml(m.email) + "</a></strong></div>" +
      "<div><span>Phone</span><strong>" + escapeHtml(m.phone || "Not provided") + "</strong></div>" +
      "<div><span>Status</span><strong>" + statusBadge(m.status) + "</strong></div></div>" +
      '<div class="info-block" style="white-space:pre-wrap;max-height:240px;overflow:auto">' + escapeHtml(m.message) + "</div>" +
      '<form id="messageForm" style="margin-top:16px"><div class="form-alert" hidden></div>' +
      '<div class="field"><label for="messageStatus">Status</label><select class="select" id="messageStatus">' +
      '<option value="new"' + (m.status === "new" ? " selected" : "") + ">New</option>" +
      '<option value="read"' + (m.status === "read" ? " selected" : "") + ">Read</option>" +
      '<option value="replied"' + (m.status === "replied" ? " selected" : "") + ">Replied</option></select></div>" +
      '<div class="field"><label for="messageReply">Internal reply / notes</label><textarea class="textarea" id="messageReply" rows="4" maxlength="4000" placeholder="Record what you replied, for the team">' + escapeHtml(m.admin_reply || "") + "</textarea>" +
      '<span class="hint">This is stored in the dashboard. Send the actual email from your mail client.</span></div>' +
      '<div class="modal-actions"><button type="button" class="btn btn-outline" data-modal-close>Close</button>' +
      '<button type="submit" class="btn btn-primary">Save message</button></div></form>', { wide: true });
    card.querySelector("#messageForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = event.target.querySelector('button[type="submit"]');
      VE.setLoading(button, true, "Saving…");
      try {
        await VE.patch("/api/admin/contact-messages/" + m.id + "/", {
          status: qs("#messageStatus").value,
          admin_reply: qs("#messageReply").value.trim(),
        });
        VE.closeModal();
        toast("Message updated.", "success");
        load(1);
      } catch (err) {
        toast(err.message, "error");
      } finally { VE.setLoading(button, false); }
    });
  }

  qs("#messageSearch").addEventListener("input", debounce(() => load(1), 350));
  qs("#filterMessageStatus").addEventListener("change", () => load(1));
  qs("#resetMessages").addEventListener("click", () => {
    qs("#messageSearch").value = "";
    qs("#filterMessageStatus").value = "";
    load(1);
  });
  load(1);
})();
