/* VoltEdge — admin-reviews.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, formatDate, toast, debounce } = VE;

  function stars(n) {
    return '<span style="color:#f59e0b;letter-spacing:1px">' + "★".repeat(Number(n)) + '<span style="color:var(--a-line-2)">' + "★".repeat(5 - Number(n)) + "</span></span>";
  }

  function row(r) {
    return '<tr><td><div class="cell-main"><div><strong><a href="/products/' + encodeURIComponent(r.product_slug) + '/" target="_blank" rel="noopener">' + escapeHtml(r.product_name) + "</a></strong><span>by " + escapeHtml(r.user_name || "Customer") + "</span></div></div></td>" +
      "<td>" + stars(r.rating) + "</td>" +
      '<td style="max-width:330px"><strong>' + escapeHtml(r.title || "No title") + "</strong><p class=\"small muted\" style=\"margin-top:3px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden\">" + escapeHtml(r.comment) + "</p></td>" +
      '<td class="small muted">' + formatDate(r.created_at) + "</td>" +
      "<td>" + (r.is_approved ? '<span class="badge badge-success">Published</span>' : '<span class="badge badge-warning">Pending</span>') + "</td>" +
      '<td><div class="actions">' +
      (r.is_approved
        ? '<button type="button" class="btn-icon" data-approve="' + r.id + '" data-value="0" title="Unpublish"><svg class="icon"><use href="#i-eye-off"></use></svg></button>'
        : '<button type="button" class="btn-icon" data-approve="' + r.id + '" data-value="1" title="Publish"><svg class="icon"><use href="#i-check"></use></svg></button>') +
      '<button type="button" class="btn-icon danger" data-delete-review="' + r.id + '" title="Delete review"><svg class="icon"><use href="#i-trash"></use></svg></button>' +
      "</div></td></tr>";
  }

  async function load(page) {
    const box = qs("#reviewsTable");
    box.innerHTML = '<div class="loading-row"><span class="spinner"></span> Loading reviews…</div>';
    try {
      const params = new URLSearchParams();
      const search = qs("#reviewSearch").value.trim();
      const status = qs("#filterReviewStatus").value;
      if (search) params.set("search", search);
      if (status) params.set("is_approved", status);
      params.set("page", String(page || 1));
      const data = await VE.get("/api/admin/reviews/?" + params.toString());
      const rows = data.results || [];
      qs("#reviewCount").textContent = (data.count || 0) + " review" + (Number(data.count) === 1 ? "" : "s");
      if (!rows.length) {
        box.innerHTML = VE.admin.empty("No reviews found", "Customer reviews will appear here as they are submitted.");
        qs("#reviewsPagination").innerHTML = "";
        return;
      }
      box.innerHTML = '<div class="table-wrap"><table class="a-table"><thead><tr><th>Product</th><th>Rating</th><th>Review</th><th>Date</th><th>Status</th><th></th></tr></thead><tbody>' +
        rows.map(row).join("") + "</tbody></table></div>";
      qs("#reviewsPagination").innerHTML = VE.admin.pagination(data, load, page, 12);
      qsa("[data-approve]").forEach((btn) => btn.addEventListener("click", async () => {
        const approve = btn.dataset.value === "1";
        try {
          await VE.patch("/api/admin/reviews/" + btn.dataset.approve + "/", { is_approved: approve });
          toast(approve ? "Review published." : "Review unpublished.", "success");
          load(page);
        } catch (err) { toast(err.message, "error"); }
      }));
      qsa("[data-delete-review]").forEach((btn) => btn.addEventListener("click", async () => {
        const ok = await VE.confirm({ title: "Delete this review?", text: "It will be permanently removed and the product rating recalculated.", confirm: "Delete review", danger: true });
        if (!ok) return;
        try {
          await VE.del("/api/admin/reviews/" + btn.dataset.deleteReview + "/");
          toast("Review deleted.", "success");
          load(1);
        } catch (err) { toast(err.message, "error"); }
      }));
    } catch (err) {
      box.innerHTML = VE.admin.errorPanel(err, "retryReviews");
      const retry = qs("#retryReviews");
      if (retry) retry.addEventListener("click", () => load(page));
    }
  }

  qs("#reviewSearch").addEventListener("input", debounce(() => load(1), 350));
  qs("#filterReviewStatus").addEventListener("change", () => load(1));
  qs("#resetReviews").addEventListener("click", () => {
    qs("#reviewSearch").value = "";
    qs("#filterReviewStatus").value = "";
    load(1);
  });
  load(1);
})();
