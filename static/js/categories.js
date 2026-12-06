/* VoltEdge — categories.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml } = VE;
  async function boot() {
    const grid = qs("#categoryPageGrid");
    if (!grid) return;
    try {
      const data = await VE.get("/api/categories/");
      const categories = Array.isArray(data) ? data : (data.results || []);
      grid.innerHTML = categories.length ? categories.map((cat) =>
        '<a class="category-page-card" href="/products/?category=' + encodeURIComponent(cat.slug) + '">' +
        '<div class="category-page-img"><img src="' + escapeHtml(cat.image_url || VE.imgFallback) +
        '" alt="' + escapeHtml(cat.name) + '" loading="lazy" data-fallback="' + VE.imgFallback + '"></div>' +
        '<div class="category-page-body"><h3>' + escapeHtml(cat.name) + "</h3>" +
        "<p>" + escapeHtml(cat.description || "Explore our " + cat.name.toLowerCase() + " range.") + "</p>" +
        "<span>" + Number(cat.product_count || 0) + " products →</span></div></a>"
      ).join("") : VE.emptyState("layers", "No categories yet", "The catalog is being prepared. Check back shortly.");
    } catch (err) {
      grid.innerHTML = VE.emptyState("alert", "Categories unavailable", err.message,
        '<a class="btn btn-primary" href="/products/">Browse all products</a>');
    }
  }
  boot();
})();
