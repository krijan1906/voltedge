/* VoltEdge — admin-content.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, formatDate, toast } = VE;
  let banners = [];
  let announcements = [];

  /* Banners -------------------------------------------------------------- */
  function bannerRow(b) {
    return '<tr><td><div class="cell-main">' +
      (b.image_url ? '<img class="a-thumb" style="width:64px;height:44px" src="' + escapeHtml(b.image_url) + '" alt="" data-fallback="' + VE.imgFallback + '">' : '<span class="a-thumb" style="display:grid;place-items:center;font-size:9px">No image</span>') +
      '<div><strong>' + escapeHtml(b.title) + "</strong><span>" + escapeHtml(b.eyebrow || b.placement) + " · " + escapeHtml(b.cta_text || "No CTA") + "</span></div></div></td>" +
      "<td>" + (b.placement === "hero" ? '<span class="badge badge-info">Hero</span>' : '<span class="badge badge-violet">Promo</span>') +
      (b.is_active ? ' <span class="badge badge-success">Live</span>' : ' <span class="badge badge-danger">Hidden</span>') + "</td>" +
      '<td class="num">' + Number(b.display_order || 0) + "</td>" +
      '<td><div class="actions">' +
      '<button type="button" class="btn-icon" data-edit-banner="' + b.id + '" title="Edit"><svg class="icon"><use href="#i-edit"></use></svg></button>' +
      '<button type="button" class="btn-icon danger" data-delete-banner="' + b.id + '" title="Delete"><svg class="icon"><use href="#i-trash"></use></svg></button>' +
      "</div></td></tr>";
  }

  async function loadBanners() {
    const box = qs("#bannersTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading banners…</div>';
    try {
      const data = await VE.get("/api/admin/banners/");
      banners = Array.isArray(data) ? data : (data.results || []);
      if (!banners.length) { box.innerHTML = VE.admin.empty("No banners", "Add a hero slide or promotional card to showcase featured collections."); return; }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Banner</th><th>Placement</th><th>Order</th><th></th></tr></thead><tbody>' +
        banners.map(bannerRow).join("") + "</tbody></table></div>";
      qsa("[data-edit-banner]").forEach((btn) => btn.addEventListener("click", () => {
        const banner = banners.find((b) => b.id === Number(btn.dataset.editBanner));
        if (banner) bannerModal(banner);
      }));
      qsa("[data-delete-banner]").forEach((btn) => btn.addEventListener("click", async () => {
        const ok = await VE.confirm({ title: "Delete this banner?", text: "It will disappear from the storefront immediately.", confirm: "Delete banner", danger: true });
        if (!ok) return;
        try {
          await VE.del("/api/admin/banners/" + btn.dataset.deleteBanner + "/");
          toast("Banner deleted.", "success");
          loadBanners();
        } catch (err) { toast(err.message, "error"); }
      }));
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryBanners");
      const retry = qs("#retryBanners");
      if (retry) retry.addEventListener("click", loadBanners);
    }
  }

  function bannerModal(banner) {
    const b = banner || {};
    const card = VE.openModal('<div class="modal-head"><div><h3>' + (banner ? "Edit banner" : "New banner") + "</h3><p>Hero slides need wide images. Promo cards work best around 4:3.</p></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<form id="bannerForm"><div class="form-alert" hidden></div><div class="form-grid">' +
      '<div class="field span-2"><label for="bTitle">Title</label><input type="text" id="bTitle" name="title" required maxlength="150" value="' + escapeHtml(b.title || "") + '"></div>' +
      '<div class="field"><label for="bEyebrow">Eyebrow</label><input type="text" id="bEyebrow" name="eyebrow" maxlength="80" value="' + escapeHtml(b.eyebrow || "") + '" placeholder="New arrivals"></div>' +
      '<div class="field"><label for="bPlacement">Placement</label><select class="select" id="bPlacement" name="placement">' +
      '<option value="hero"' + (b.placement === "hero" || !b.placement ? " selected" : "") + ">Homepage hero</option>" +
      '<option value="promo"' + (b.placement === "promo" ? " selected" : "") + ">Promotional card</option></select></div>" +
      '<div class="field span-2"><label for="bSubtitle">Subtitle</label><textarea class="textarea" id="bSubtitle" name="subtitle" rows="2" maxlength="255">' + escapeHtml(b.subtitle || "") + "</textarea></div>" +
      '<div class="field"><label for="bCtaText">Button text</label><input type="text" id="bCtaText" name="cta_text" maxlength="60" value="' + escapeHtml(b.cta_text || "") + '" placeholder="Shop now"></div>' +
      '<div class="field"><label for="bCtaUrl">Button URL</label><input type="text" id="bCtaUrl" name="cta_url" maxlength="255" value="' + escapeHtml(b.cta_url || "/products/") + '"></div>' +
      '<div class="field"><label for="bAccent">Accent colour</label><input type="color" id="bAccent" name="accent" value="' + escapeHtml(b.accent || "#2563eb") + '" style="height:38px;padding:3px"></div>' +
      '<div class="field"><label for="bOrder">Display order</label><input type="number" id="bOrder" name="display_order" min="0" value="' + Number(b.display_order || 0) + '"></div>' +
      '<div class="field span-2"><label for="bImage">Banner image</label><input type="file" id="bImage" name="image" accept="image/png,image/jpeg,image/webp">' +
      '<span class="hint">JPG, PNG or WebP · max 5 MB. Leave empty to keep the current image.</span></div>' +
      '<div class="field span-2"><label class="checkline"><input type="checkbox" id="bActive" name="is_active"' + (b.is_active === false ? "" : " checked") + "> Show this banner on the storefront</label></div>" +
      "</div><div class=\"modal-actions\"><button type=\"button\" class=\"btn btn-outline\" data-modal-close>Cancel</button>" +
      '<button type="submit" class="btn btn-primary">' + (banner ? "Save banner" : "Create banner") + "</button></div></form>", { wide: true });
    const form = card.querySelector("#bannerForm");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const data = new FormData();
      ["title", "eyebrow", "subtitle", "cta_text", "cta_url", "accent", "placement", "display_order"].forEach((name) => data.append(name, form[name].value));
      data.set("is_active", form.is_active.checked ? "true" : "false");
      const file = qs("#bImage").files[0];
      if (file) data.append("image", file);
      VE.setLoading(button, true, "Saving…");
      try {
        if (banner) await VE.request("/api/admin/banners/" + banner.id + "/", { method: "PATCH", body: data });
        else await VE.request("/api/admin/banners/", { method: "POST", body: data });
        VE.closeModal();
        toast(banner ? "Banner updated." : "Banner created.", "success");
        loadBanners();
      } catch (err) {
        toast(VE.firstError(err.data) || err.message, "error");
      } finally { VE.setLoading(button, false); }
    });
  }

  /* Announcements -------------------------------------------------------- */
  function announcementRow(a) {
    const schedule = a.starts_at || a.ends_at
      ? (a.starts_at ? formatDate(a.starts_at) : "Now") + " → " + (a.ends_at ? formatDate(a.ends_at) : "No end")
      : "Always active";
    return '<tr><td><div class="cell-main"><div><strong>' + escapeHtml(a.message) + "</strong><span>" + escapeHtml(schedule) + "</span></div></div></td>" +
      "<td>" + (a.is_active ? '<span class="badge badge-success">Enabled</span>' : '<span class="badge badge-danger">Off</span>') + "</td>" +
      '<td><div class="actions"><button type="button" class="btn-icon" data-edit-announcement="' + a.id + '" title="Edit"><svg class="icon"><use href="#i-edit"></use></svg></button>' +
      '<button type="button" class="btn-icon danger" data-delete-announcement="' + a.id + '" title="Delete"><svg class="icon"><use href="#i-trash"></use></svg></button></div></td></tr>';
  }

  async function loadAnnouncements() {
    const box = qs("#announcementsTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading announcements…</div>';
    try {
      const data = await VE.get("/api/admin/announcements/");
      announcements = Array.isArray(data) ? data : (data.results || []);
      if (!announcements.length) { box.innerHTML = VE.admin.empty("No announcements", "Add a message to the rotating bar above the store header."); return; }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Message</th><th>Status</th><th></th></tr></thead><tbody>' +
        announcements.map(announcementRow).join("") + "</tbody></table></div>";
      qsa("[data-edit-announcement]").forEach((btn) => btn.addEventListener("click", () => {
        const item = announcements.find((a) => a.id === Number(btn.dataset.editAnnouncement));
        if (item) announcementModal(item);
      }));
      qsa("[data-delete-announcement]").forEach((btn) => btn.addEventListener("click", async () => {
        const ok = await VE.confirm({ title: "Delete this announcement?", text: "It will be removed from the storefront bar.", confirm: "Delete", danger: true });
        if (!ok) return;
        try {
          await VE.del("/api/admin/announcements/" + btn.dataset.deleteAnnouncement + "/");
          toast("Announcement deleted.", "success");
          loadAnnouncements();
        } catch (err) { toast(err.message, "error"); }
      }));
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryAnnouncements");
      const retry = qs("#retryAnnouncements");
      if (retry) retry.addEventListener("click", loadAnnouncements);
    }
  }

  function announcementModal(item) {
    const a = item || {};
    const toLocal = (value) => value ? String(value).slice(0, 16) : "";
    const card = VE.openModal('<div class="modal-head"><div><h3>' + (item ? "Edit announcement" : "New announcement") + "</h3><p>Rotates above the store header on every page.</p></div>" +
      '<button type="button" class="modal-close" data-modal-close aria-label="Close"><svg class="icon"><use href="#i-close"></use></svg></button></div>' +
      '<form id="announcementForm"><div class="form-alert" hidden></div>' +
      '<div class="field"><label for="aMessage">Message</label><input type="text" id="aMessage" name="message" required maxlength="255" value="' + escapeHtml(a.message || "") + '" placeholder="Free delivery on orders over Rs 5,000"></div>' +
      '<div class="form-grid"><div class="field"><label for="aLinkText">Link text</label><input type="text" id="aLinkText" name="link_text" maxlength="60" value="' + escapeHtml(a.link_text || "") + '" placeholder="Shop now"></div>' +
      '<div class="field"><label for="aLinkUrl">Link URL</label><input type="text" id="aLinkUrl" name="link_url" maxlength="255" value="' + escapeHtml(a.link_url || "") + '" placeholder="/products/"></div>' +
      '<div class="field"><label for="aStarts">Starts at</label><input type="datetime-local" id="aStarts" name="starts_at" value="' + escapeHtml(toLocal(a.starts_at)) + '"></div>' +
      '<div class="field"><label for="aEnds">Ends at</label><input type="datetime-local" id="aEnds" name="ends_at" value="' + escapeHtml(toLocal(a.ends_at)) + '"></div></div>' +
      '<label class="checkline"><input type="checkbox" id="aActive" name="is_active"' + (a.is_active === false ? "" : " checked") + "> Enable this announcement</label>" +
      '<div class="modal-actions"><button type="button" class="btn btn-outline" data-modal-close>Cancel</button>' +
      '<button type="submit" class="btn btn-primary">' + (item ? "Save announcement" : "Create announcement") + "</button></div></form>");
    const form = card.querySelector("#announcementForm");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const starts = qs("#aStarts").value;
      const ends = qs("#aEnds").value;
      const payload = {
        message: form.message.value.trim(),
        link_text: form.link_text.value.trim(),
        link_url: form.link_url.value.trim(),
        is_active: form.is_active.checked,
        starts_at: starts ? new Date(starts).toISOString() : null,
        ends_at: ends ? new Date(ends).toISOString() : null,
      };
      if (!payload.message) { toast("Message is required.", "warning"); return; }
      VE.setLoading(button, true, "Saving…");
      try {
        if (item) await VE.patch("/api/admin/announcements/" + item.id + "/", payload);
        else await VE.post("/api/admin/announcements/", payload);
        VE.closeModal();
        toast(item ? "Announcement updated." : "Announcement created.", "success");
        loadAnnouncements();
      } catch (err) {
        toast(VE.firstError(err.data) || err.message, "error");
      } finally { VE.setLoading(button, false); }
    });
  }

  qs("#addBanner").addEventListener("click", () => bannerModal(null));
  qs("#addAnnouncement").addEventListener("click", () => announcementModal(null));
  loadBanners();
  loadAnnouncements();
})();
