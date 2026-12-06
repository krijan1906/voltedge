/* VoltEdge — brands.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml } = VE;
  async function boot() {
    const grid = qs("#brandPageGrid");
    if (!grid) return;
    try {
      const data = await VE.get("/api/brands/");
      const brands = Array.isArray(data) ? data : (data.results || []);
      grid.innerHTML = brands.length ? brands.map((brand) =>
        '<a class="brand-page-card" href="/products/?brand=' + encodeURIComponent(brand.slug) + '">' +
        (brand.logo_url
          ? '<img class="brand-monogram" style="object-fit:contain;background:#fff;border:1px solid var(--line)" src="' + escapeHtml(brand.logo_url) + '" alt="' + escapeHtml(brand.name) + '" data-fallback="' + VE.imgFallback + '">'
          : '<span class="brand-monogram">' + escapeHtml((brand.name || "V").charAt(0).toUpperCase()) + "</span>") +
        "<strong>" + escapeHtml(brand.name) + "</strong><span>" + Number(brand.product_count || 0) + " products</span></a>"
      ).join("") : VE.emptyState("shield", "No brands yet", "Our partner brands will appear here soon.");
    } catch (err) {
      grid.innerHTML = VE.emptyState("alert", "Brands unavailable", err.message,
        '<a class="btn btn-primary" href="/products/">Browse all products</a>');
    }
  }
  boot();
})();
