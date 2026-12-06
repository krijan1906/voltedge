/* ==========================================================================
   VoltEdge — product-detail.js
   Product gallery, purchase actions, specifications and moderated reviews.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, money, stars, formatDate, toast } = VE;
  const root = qs("#pdpRoot");
  if (!root) return;
  const slug = root.dataset.slug;
  let product = null;

  function paragraphs(text) {
    return String(text || "").split(/\n{2,}/).filter(Boolean).map((p) => "<p>" + escapeHtml(p).replace(/\n/g, "<br>") + "</p>").join("") ||
      "<p>No description has been published for this product yet.</p>";
  }

  function stockMarkup(p) {
    if (Number(p.stock) <= 0) return '<div class="pdp-stock out"><span class="dot"></span>Out of stock — check back soon</div>';
    if (p.stock_status === "low_stock") return '<div class="pdp-stock low"><span class="dot"></span>Low stock — only ' + Number(p.stock) + " left</div>";
    return '<div class="pdp-stock"><span class="dot"></span>In stock — ready to ship</div>';
  }

  function renderGallery(p) {
    const main = qs("#pdpMainImage");
    const thumbs = qs("#pdpThumbs");
    const images = (p.images && p.images.length ? p.images : [{ image_url: p.image_url }]).filter((img) => img.image_url);
    if (!images.length) images.push({ image_url: VE.imgFallback });
    const flag = p.discount_price != null
      ? '<span class="product-flag sale">Save ' + Math.round(((Number(p.price) - Number(p.discount_price)) / Number(p.price)) * 100) + "%</span>"
      : (p.is_featured ? '<span class="product-flag new">Featured</span>' : "");
    main.innerHTML = '<img id="pdpMainImg" src="' + escapeHtml(images[0].image_url) + '" alt="' + escapeHtml(p.name) +
      '" data-fallback="' + VE.imgFallback + '">' + flag;
    if (thumbs) {
      thumbs.innerHTML = images.length > 1 ? images.map((img, i) =>
        '<button type="button" class="pdp-thumb' + (i === 0 ? " is-active" : "") + '" data-image="' + escapeHtml(img.image_url) + '" aria-label="View image ' + (i + 1) + '">' +
        '<img src="' + escapeHtml(img.image_url) + '" alt="' + escapeHtml(p.name) + " image " + (i + 1) + '" data-fallback="' + VE.imgFallback + '"></button>'
      ).join("") : "";
      qsa(".pdp-thumb", thumbs).forEach((btn) => {
        btn.addEventListener("click", () => {
          qsa(".pdp-thumb", thumbs).forEach((b) => b.classList.remove("is-active"));
          btn.classList.add("is-active");
          const img = qs("#pdpMainImg");
          if (img) img.src = btn.dataset.image;
        });
      });
    }
  }

  function renderInfo(p) {
    const info = qs("#pdpInfo");
    const oldPrice = p.discount_price != null
      ? '<span class="pdp-old">' + money(p.price) + '</span><span class="pdp-save">You save ' + money(Number(p.price) - Number(p.discount_price)) + "</span>"
      : "";
    const canBuy = Number(p.stock) > 0;
    info.innerHTML =
      '<div class="product-brand"><span>' + escapeHtml((p.brand && p.brand.name) || "VoltEdge") + "</span>" +
      '<span class="in-cat">in <a href="/products/?category=' + encodeURIComponent(p.category ? p.category.slug : "") + '">' +
      escapeHtml((p.category && p.category.name) || "Tech") + "</a></span></div>" +
      "<h1>" + escapeHtml(p.name) + "</h1>" +
      '<div class="pdp-rating">' + stars(p.rating) + "<span><strong>" + Number(p.rating || 0).toFixed(1) + "</strong> (" +
      Number(p.review_count || 0) + " reviews)</span><span>·</span><span>" + Number(p.sold_count || 0) + " sold</span>" +
      '<span>·</span><span>SKU ' + escapeHtml(p.sku) + "</span></div>" +
      '<div class="pdp-price-box"><span class="pdp-price">' + money(p.effective_price) + "</span>" + oldPrice + "</div>" +
      stockMarkup(p) +
      '<p class="pdp-short">' + escapeHtml(p.short_description || "A carefully selected piece of tech, backed by authorised warranty and local support.") + "</p>" +
      '<div class="pdp-buy-row">' +
      '<div class="qty-stepper"><button type="button" id="qtyMinus" aria-label="Decrease quantity"><svg class="icon"><use href="#i-minus"></use></svg></button>' +
      '<input type="number" id="qtyInput" value="1" min="1" max="' + Math.max(1, Number(p.stock)) + '" aria-label="Quantity">' +
      '<button type="button" id="qtyPlus" aria-label="Increase quantity"><svg class="icon"><use href="#i-plus"></use></svg></button></div>' +
      '<button type="button" class="btn btn-primary" id="pdpAdd"' + (canBuy ? "" : " disabled") + '>' +
      '<svg class="icon"><use href="#i-cart"></use></svg> ' + (canBuy ? "Add to cart" : "Sold out") + "</button>" +
      '<button type="button" class="btn btn-outline pdp-wish-btn' + ((VE.wishlistIds || []).includes(Number(p.id)) ? " is-active" : "") +
      '" data-wishlist="' + p.id + '" aria-label="Toggle wishlist"><svg class="icon"><use href="#i-heart"></use></svg></button>' +
      "</div>" +
      '<div class="pdp-meta">' +
      '<div><svg class="icon"><use href="#i-truck"></use></svg><span><strong>Fast delivery</strong>Free over ' + money(499) + "</span></div>" +
      '<div><svg class="icon"><use href="#i-shield"></use></svg><span><strong>Warranty</strong>' + escapeHtml(p.warranty || "24-month authorised cover") + "</span></div>" +
      '<div><svg class="icon"><use href="#i-refresh"></use></svg><span><strong>Returns</strong>14-day easy returns</span></div>' +
      '<div><svg class="icon"><use href="#i-lock"></use></svg><span><strong>Secure checkout</strong>Protected session</span></div>' +
      "</div>";

    const input = qs("#qtyInput");
    const clamp = (v) => Math.min(Math.max(1, Number(v) || 1), Math.max(1, Number(p.stock)));
    const minus = qs("#qtyMinus");
    const plus = qs("#qtyPlus");
    if (minus) minus.addEventListener("click", () => { input.value = clamp(Number(input.value) - 1); });
    if (plus) plus.addEventListener("click", () => { input.value = clamp(Number(input.value) + 1); });
    if (input) input.addEventListener("change", () => { input.value = clamp(input.value); });
    const add = qs("#pdpAdd");
    if (add) add.addEventListener("click", () => {
      VE.addToCart(p.id, clamp(input ? input.value : 1), add);
    });
  }

  function renderTabs(p) {
    const tabs = qs("#pdpTabs");
    if (!tabs) return;
    tabs.hidden = false;
    qs("#pdpDescription").innerHTML = '<div class="prose">' + paragraphs(p.description) + "</div>";
    const specs = p.specifications || [];
    qs("#pdpSpecs").innerHTML = specs.length
      ? '<table class="spec-table"><tbody>' + specs.map((s) =>
          "<tr><td>" + escapeHtml(s.name) + "</td><td>" + escapeHtml(s.value) + "</td></tr>").join("") + "</tbody></table>"
      : '<p class="muted">Detailed specifications are being prepared for this product.</p>';
    qsa(".tab-btn", tabs).forEach((btn) => {
      btn.addEventListener("click", () => {
        qsa(".tab-btn", tabs).forEach((b) => b.classList.remove("is-active"));
        qsa(".tab-panel", tabs).forEach((panel) => panel.classList.remove("is-active"));
        btn.classList.add("is-active");
        const target = qs('[data-panel="' + btn.dataset.tab + '"]', tabs);
        if (target) target.classList.add("is-active");
      });
    });
  }

  function reviewFormHtml() {
    if (document.body.dataset.auth !== "1") {
      return '<div class="review-form"><h4>Share your experience</h4><p class="muted small">Sign in to leave a verified review.</p>' +
        '<a class="btn btn-primary btn-sm" href="/login/?next=' + encodeURIComponent(window.location.pathname) + '" style="margin-top:10px">Sign in to review</a></div>';
    }
    return '<form class="review-form" id="reviewForm"><h4>Write a review</h4>' +
      '<div class="field"><label for="reviewRating">Rating</label><select class="select" id="reviewRating" name="rating">' +
      '<option value="5">5 — Excellent</option><option value="4">4 — Good</option><option value="3">3 — Average</option>' +
      '<option value="2">2 — Poor</option><option value="1">1 — Bad</option></select></div>' +
      '<div class="field"><label for="reviewTitle">Title (optional)</label><input type="text" id="reviewTitle" name="title" maxlength="150" placeholder="Sums up your experience"></div>' +
      '<div class="field"><label for="reviewComment">Your review</label><textarea class="textarea" id="reviewComment" name="comment" rows="4" minlength="5" maxlength="2000" required placeholder="What did you like or dislike?"></textarea></div>' +
      '<button type="submit" class="btn btn-primary">Submit review</button>' +
      '<p class="hint" style="margin-top:10px">Reviews are published after moderation.</p></form>';
  }

  function renderReviews(reviews, p) {
    const box = qs("#pdpReviews");
    if (!box) return;
    const average = reviews.length ? (reviews.reduce((sum, r) => sum + Number(r.rating || 0), 0) / reviews.length) : 0;
    const summary = '<div class="review-summary"><div><div class="review-score">' + average.toFixed(1) + "</div>" +
      stars(average) + '<div class="small muted" style="margin-top:5px">' + reviews.length + " published review" + (reviews.length === 1 ? "" : "s") + "</div></div>" +
      '<div class="small muted">Only verified customers can review. Every review is checked by our team before it appears here.</div></div>';
    const list = reviews.length
      ? '<div class="review-list">' + reviews.map((r) =>
          '<div class="review-item"><div class="review-item-head"><strong>' + escapeHtml(r.user_name || "Customer") + "</strong>" +
          "<span>" + formatDate(r.created_at) + "</span></div>" + stars(r.rating) +
          (r.title ? '<p style="margin-top:6px;color:var(--ink-2);font-weight:600">' + escapeHtml(r.title) + "</p>" : "") +
          "<p>" + escapeHtml(r.comment) + "</p></div>"
        ).join("") + "</div>"
      : '<p class="muted" style="margin-top:14px">No published reviews yet. Be the first to share your experience.</p>';
    box.innerHTML = summary + list + reviewFormHtml();

    const form = qs("#reviewForm");
    if (form) {
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const button = form.querySelector('button[type="submit"]');
        const comment = qs("#reviewComment").value.trim();
        if (comment.length < 5) { toast("Please write at least 5 characters.", "warning"); return; }
        VE.setLoading(button, true, "Submitting…");
        try {
          const data = await VE.post("/api/products/" + encodeURIComponent(slug) + "/reviews/", {
            rating: Number(qs("#reviewRating").value),
            title: qs("#reviewTitle").value.trim(),
            comment: comment,
          });
          toast(data.detail || "Review submitted for moderation.", "success");
          form.reset();
        } catch (err) {
          toast(err.message, "error");
        } finally {
          VE.setLoading(button, false);
        }
      });
    }
  }

  function renderRelated(related) {
    const section = qs("#relatedSection");
    const grid = qs("#relatedGrid");
    if (!section || !grid || !related || !related.length) return;
    grid.innerHTML = related.map((p) => VE.productCard(p)).join("");
    section.hidden = false;
  }

  function renderBreadcrumb(p) {
    const nav = qs("#pdpBreadcrumb");
    if (!nav) return;
    nav.innerHTML = '<a href="/">Home</a><svg class="icon"><use href="#i-chevron-right"></use></svg>' +
      '<a href="/products/">Shop</a><svg class="icon"><use href="#i-chevron-right"></use></svg>' +
      '<a href="/products/?category=' + encodeURIComponent(p.category ? p.category.slug : "") + '">' +
      escapeHtml((p.category && p.category.name) || "Products") + "</a>" +
      '<svg class="icon"><use href="#i-chevron-right"></use></svg><span>' + escapeHtml(VE.truncate(p.name, 40)) + "</span>";
  }

  async function boot() {
    try {
      product = await VE.get("/api/products/" + encodeURIComponent(slug) + "/");
      document.title = product.name + " · VoltEdge";
      renderBreadcrumb(product);
      renderGallery(product);
      renderInfo(product);
      renderTabs(product);
      renderRelated(product.related || []);
      window.dispatchEvent(new CustomEvent("ve:wishlist-ready"));
      try {
        const reviews = await VE.get("/api/products/" + encodeURIComponent(slug) + "/reviews/");
        renderReviews(Array.isArray(reviews) ? reviews : (reviews.results || []), product);
      } catch (err) {
        renderReviews([], product);
      }
    } catch (err) {
      root.innerHTML = VE.emptyState("alert", "Product not found", err.status === 404
        ? "This product may have been removed or is no longer available."
        : err.message, '<a class="btn btn-primary" href="/products/">Browse all products</a>');
    }
  }

  boot();
})();
