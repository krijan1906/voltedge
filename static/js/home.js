/* ==========================================================================
   VoltEdge — home.js
   Renders the aggregate homepage payload.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, safeHref, money, productCard, skeletonCards, stars, formatDate } = VE;

  const CATEGORY_ICONS = ["tag", "layers", "box", "chart", "shield", "bolt", "grid", "headset", "cpu", "image"];

  function fallbackBanner() {
    return [{
      eyebrow: "VoltEdge flagship store",
      title: "Tech that keeps up with <em>your ambition.</em>",
      subtitle: "Flagship laptops, GPUs, audio and everyday carry — authorised warranty, honest pricing and real support.",
      cta_text: "Shop all products",
      cta_url: "/products/",
      image_url: "/media/banners/hero-main.jpg",
    }];
  }

  function heroSlide(banner, index, stats) {
    const image = banner.image_url || "/media/banners/hero-main.jpg";
    const eyebrow = banner.eyebrow || "Featured collection";
    const title = banner.title || "Power up your world.";
    const subtitle = banner.subtitle || "Premium electronics with authorised warranty and fast delivery.";
    const cta = banner.cta_text || "Shop now";
    const href = safeHref(banner.cta_url, "/products/");
    const meta = index === 0 && stats
      ? '<div class="hero-meta">' +
          '<div><strong>' + Number(stats.products || 0) + '+</strong><span>Products in stock</span></div>' +
          '<div><strong>' + Number(stats.customers || 0) + '+</strong><span>Happy customers</span></div>' +
          '<div><strong>' + (Number(stats.avg_rating || 0).toFixed ? Number(stats.avg_rating || 0).toFixed(1) : "4.9") + '/5</strong><span>Average rating</span></div>' +
        "</div>"
      : "";
    return '<div class="hero-slide' + (index === 0 ? " is-active" : "") + '" role="group" aria-label="Slide ' + (index + 1) + '">' +
      '<div class="hero-slide-bg" style="background-image:url(\'' + escapeHtml(image).replace(/'/g, "%27") + '\')"></div>' +
      '<div class="hero-slide-inner">' +
      '<span class="hero-eyebrow">' + escapeHtml(eyebrow) + "</span>" +
      "<h1>" + escapeHtml(title).replace(/&lt;(\/?)em&gt;/g, "<$1em>") + "</h1>" +
      "<p>" + escapeHtml(subtitle) + "</p>" +
      '<div class="hero-actions"><a class="btn btn-primary btn-lg" href="' + escapeHtml(href) + '">' + escapeHtml(cta) +
      ' <svg class="icon"><use href="#i-arrow-right"></use></svg></a>' +
      '<a class="btn btn-ghost btn-lg" href="/categories/">Explore categories</a></div>' +
      meta + "</div></div>";
  }

  function renderHero(data) {
    const slider = qs("#heroSlider");
    if (!slider) return;
    const banners = (data.banners && data.banners.length ? data.banners : fallbackBanner());
    const slides = banners.map((b, i) => heroSlide(b, i, data.stats)).join("");
    const controls = banners.length > 1
      ? '<div class="hero-controls">' +
          '<div class="hero-dots" role="tablist">' + banners.map((b, i) =>
            '<button type="button" class="hero-dot' + (i === 0 ? " is-active" : "") + '" data-slide="' + i + '" aria-label="Go to slide ' + (i + 1) + '"></button>').join("") +
          "</div>" +
          '<button type="button" class="hero-arrow" data-hero-prev aria-label="Previous slide"><svg class="icon"><use href="#i-chevron-left"></use></svg></button>' +
          '<button type="button" class="hero-arrow" data-hero-next aria-label="Next slide"><svg class="icon"><use href="#i-chevron-right"></use></svg></button>' +
        "</div>"
      : "";
    slider.innerHTML = slides + controls;
    if (banners.length < 2) return;

    let active = 0;
    const all = qsa(".hero-slide", slider);
    const dots = qsa(".hero-dot", slider);
    let timer;

    function go(next) {
      active = (next + all.length) % all.length;
      all.forEach((slide, i) => slide.classList.toggle("is-active", i === active));
      dots.forEach((dot, i) => dot.classList.toggle("is-active", i === active));
    }
    function auto() {
      clearInterval(timer);
      timer = setInterval(() => go(active + 1), 6500);
    }
    qsa("[data-hero-prev]", slider).forEach((b) => b.addEventListener("click", () => { go(active - 1); auto(); }));
    qsa("[data-hero-next]", slider).forEach((b) => b.addEventListener("click", () => { go(active + 1); auto(); }));
    dots.forEach((dot) => dot.addEventListener("click", () => { go(Number(dot.dataset.slide)); auto(); }));
    slider.addEventListener("mouseenter", () => clearInterval(timer));
    slider.addEventListener("mouseleave", auto);
    auto();
  }

  function iconFor(cat) {
    const key = String(cat.icon || "").toLowerCase();
    return CATEGORY_ICONS.includes(key) ? key : "tag";
  }

  function renderCategories(categories) {
    const grid = qs("#homeCategories");
    if (!grid) return;
    if (!categories || !categories.length) {
      grid.innerHTML = VE.emptyState("layers", "No categories yet", "The catalog is being prepared. Check back shortly.");
      return;
    }
    grid.innerHTML = categories.slice(0, 10).map((cat) =>
      '<a class="category-card" href="/products/?category=' + encodeURIComponent(cat.slug) + '">' +
      '<span class="category-icon"><svg class="icon"><use href="#i-' + iconFor(cat) + '"></use></svg></span>' +
      "<strong>" + escapeHtml(cat.name) + "</strong>" +
      "<span>" + Number(cat.product_count || 0) + " products</span>" +
      '<svg class="icon cat-arrow"><use href="#i-arrow-right"></use></svg></a>'
    ).join("");
  }

  function renderPromos(promos) {
    const section = qs("#promoSection");
    const grid = qs("#promoGrid");
    if (!section || !grid) return;
    const items = (promos || []).filter((p) => p.image_url).slice(0, 2);
    if (!items.length) { section.hidden = true; return; }
    grid.innerHTML = items.map((promo) =>
      '<a class="promo-card" href="' + escapeHtml(safeHref(promo.cta_url, "/products/")) + '">' +
      '<img src="' + escapeHtml(promo.image_url) + '" alt="' + escapeHtml(promo.title) + '" loading="lazy" data-fallback="' + VE.imgFallback + '">' +
      '<div class="promo-content">' +
      (promo.eyebrow ? '<span class="eyebrow">' + escapeHtml(promo.eyebrow) + "</span>" : "") +
      "<h3>" + escapeHtml(promo.title) + "</h3>" +
      (promo.subtitle ? "<p>" + escapeHtml(promo.subtitle) + "</p>" : "") +
      '<span class="link-arrow" style="color:#7dd3fc">' + escapeHtml(promo.cta_text || "Shop the edit") +
      ' <svg class="icon"><use href="#i-arrow-right"></use></svg></span></div></a>'
    ).join("");
    section.hidden = false;
  }

  function renderGrid(id, items, count) {
    const grid = qs(id);
    if (!grid) return;
    if (!items || !items.length) {
      grid.innerHTML = VE.emptyState("box", "Nothing here yet", "New stock is on the way. Browse the full catalog in the meantime.",
        '<a class="btn btn-primary" href="/products/">Shop all products</a>');
      return;
    }
    grid.innerHTML = items.slice(0, count || items.length).map((p) => productCard(p)).join("");
  }

  function renderRail(id, items) {
    const rail = qs(id);
    if (!rail) return;
    rail.innerHTML = (items && items.length ? items : []).map((p) => productCard(p)).join("") ||
      '<p class="muted small">Best sellers will appear after the first orders.</p>';
  }

  function renderBrands(brands) {
    const strip = qs("#brandStrip");
    if (!strip) return;
    if (!brands || !brands.length) { strip.hidden = true; return; }
    strip.innerHTML = brands.slice(0, 7).map((brand) =>
      '<a class="brand-chip" href="/products/?brand=' + encodeURIComponent(brand.slug) + '">' +
      '<span class="brand-monogram">' + escapeHtml((brand.name || "V").charAt(0).toUpperCase()) + "</span>" +
      "<span>" + escapeHtml(VE.truncate(brand.name, 12)) + "</span></a>"
    ).join("");
  }

  function renderReviews(reviews) {
    const grid = qs("#homeReviews");
    if (!grid) return;
    if (!reviews || !reviews.length) {
      grid.innerHTML = VE.emptyState("star", "No reviews published yet", "Our first customer reviews are being moderated right now.");
      return;
    }
    grid.innerHTML = reviews.slice(0, 3).map((review) =>
      '<article class="review-card">' +
      '<span class="quote-mark"><svg class="icon"><use href="#i-quote"></use></svg></span>' +
      stars(review.rating) +
      '<p class="review-text">' + escapeHtml(review.comment) + "</p>" +
      '<div class="review-author"><span class="review-avatar">' + escapeHtml(VE.initials(review.user_name)) + "</span>" +
      "<div><strong>" + escapeHtml(review.user_name) + "</strong><span>" +
      (review.product_slug
        ? '<a href="/products/' + encodeURIComponent(review.product_slug) + '/">' + escapeHtml(review.product_name) + "</a>"
        : escapeHtml(review.product_name || "Verified purchase")) +
      " · " + formatDate(review.created_at) + "</span></div></div></article>"
    ).join("");
  }

  function wireRail() {
    const rail = qs("#bestRail");
    const prev = qs("#bestPrev");
    const next = qs("#bestNext");
    if (!rail || !prev || !next) return;
    const step = () => Math.max(280, rail.clientWidth * 0.7);
    prev.addEventListener("click", () => rail.scrollBy({ left: -step(), behavior: "smooth" }));
    next.addEventListener("click", () => rail.scrollBy({ left: step(), behavior: "smooth" }));
  }

  async function boot() {
    const featured = qs("#featuredGrid");
    const latest = qs("#latestGrid");
    if (featured) featured.innerHTML = skeletonCards(4);
    if (latest) latest.innerHTML = skeletonCards(4);
    try {
      const data = await VE.get("/api/home/");
      renderHero(data);
      renderCategories(data.categories || []);
      renderGrid("#featuredGrid", data.featured, 8);
      renderGrid("#latestGrid", data.latest, 8);
      renderGrid("#dealGrid", data.discounted, 8);
      renderRail("#bestRail", data.best_sellers);
      renderPromos(data.promos);
      renderBrands(data.brands);
      renderReviews(data.reviews);
      const deals = qs("#dealsSection");
      if (deals) deals.hidden = !(data.discounted && data.discounted.length);
      wireRail();
      window.dispatchEvent(new CustomEvent("ve:wishlist-ready"));
    } catch (err) {
      renderHero({ banners: [] });
      renderGrid("#featuredGrid", []);
      renderGrid("#latestGrid", []);
      VE.toast("The homepage could not load products. Please refresh.", "error");
    }
  }

  boot();
})();
