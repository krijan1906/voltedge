/* ==========================================================================
   VoltEdge — products.js
   Catalog search, filtering, sorting and pagination.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, productCard, skeletonCards, debounce } = VE;
  const PAGE_SIZE = 12;
  const AVAILABILITY = { in_stock: "In stock", low_stock: "Low stock", out_of_stock: "Out of stock" };
  const SORTS = { newest: "Newest first", oldest: "Oldest first", price_low: "Price: low to high", price_high: "Price: high to low", rating: "Top rated", popular: "Best selling", name: "Name A–Z", name_desc: "Name Z–A" };

  let params = new URLSearchParams(window.location.search);
  let meta = { categories: [], brands: [] };
  let requestToken = 0;
  let backdrop = null;

  function value(key) { return params.get(key) || ""; }
  function setParam(key, val) {
    if (val) params.set(key, val); else params.delete(key);
  }
  function page() { return Math.max(1, Number(params.get("page") || 1)); }
  function pushUrl() {
    const url = window.location.pathname + (params.toString() ? "?" + params.toString() : "");
    history.replaceState({}, "", url);
  }
  function buildQuery() {
    const query = new URLSearchParams();
    ["search", "category", "brand", "min_price", "max_price", "availability", "featured", "discounted", "ordering", "page"].forEach((key) => {
      if (params.get(key)) query.set(key, params.get(key));
    });
    query.set("page", String(page()));
    return query.toString();
  }

  /* ------------------------------------------------------------------ */
  /* Static filter chrome                                                */
  /* ------------------------------------------------------------------ */
  function renderCategories() {
    const box = qs("#categoryFilters");
    if (!box) return;
    const selected = value("category");
    box.innerHTML = meta.categories.length
      ? meta.categories.map((cat) =>
          '<label class="filter-option"><input type="checkbox" name="category" value="' + escapeHtml(cat.slug) + '"' +
          (selected === cat.slug ? " checked" : "") + "> " + escapeHtml(cat.name) +
          '<span class="count">' + Number(cat.product_count || 0) + "</span></label>"
        ).join("")
      : '<p class="small muted">No categories available.</p>';
    qsa('input[name="category"]', box).forEach((input) => {
      input.addEventListener("change", () => {
        if (input.checked) {
          qsa('input[name="category"]', box).forEach((other) => { if (other !== input) other.checked = false; });
          setParam("category", input.value);
        } else {
          setParam("category", "");
        }
        setParam("page", "1");
        syncFormFromParams();
        load();
      });
    });
  }

  function renderBrands() {
    const box = qs("#brandFilters");
    if (!box) return;
    const selected = value("brand");
    box.innerHTML = meta.brands.length
      ? meta.brands.map((brand) =>
          '<label class="filter-option"><input type="checkbox" name="brand" value="' + escapeHtml(brand.slug) + '"' +
          (selected === brand.slug ? " checked" : "") + "> " + escapeHtml(brand.name) +
          '<span class="count">' + Number(brand.product_count || 0) + "</span></label>"
        ).join("")
      : '<p class="small muted">No brands available.</p>';
    qsa('input[name="brand"]', box).forEach((input) => {
      input.addEventListener("change", () => {
        if (input.checked) {
          qsa('input[name="brand"]', box).forEach((other) => { if (other !== input) other.checked = false; });
          setParam("brand", input.value);
        } else {
          setParam("brand", "");
        }
        setParam("page", "1");
        syncFormFromParams();
        load();
      });
    });
  }

  function syncFormFromParams() {
    const search = qs("#filterSearch");
    if (search) search.value = value("search");
    const min = qs("#minPrice");
    const max = qs("#maxPrice");
    if (min) min.value = value("min_price");
    if (max) max.value = value("max_price");
    qsa('input[name="availability"]').forEach((r) => { r.checked = r.value === value("availability"); });
    const featured = qs('input[name="featured"]');
    const discounted = qs('input[name="discounted"]');
    if (featured) featured.checked = value("featured") === "1";
    if (discounted) discounted.checked = value("discounted") === "1";
    const sort = qs("#sortSelect");
    if (sort) sort.value = value("ordering") || "newest";
    qsa('input[name="category"]').forEach((i) => { i.checked = i.value === value("category"); });
    qsa('input[name="brand"]').forEach((i) => { i.checked = i.value === value("brand"); });
  }

  function renderActiveFilters() {
    const box = qs("#activeFilters");
    if (!box) return;
    const chips = [];
    if (value("search")) chips.push(["search", "Search: " + value("search")]);
    const cat = meta.categories.find((c) => c.slug === value("category"));
    if (cat) chips.push(["category", cat.name]);
    const brand = meta.brands.find((b) => b.slug === value("brand"));
    if (brand) chips.push(["brand", brand.name]);
    if (value("min_price") || value("max_price")) {
      const low = value("min_price") ? VE.money(value("min_price")).replace(/\.00$/, "") : "Any";
      const high = value("max_price") ? VE.money(value("max_price")).replace(/\.00$/, "") : "Any";
      chips.push(["price", low + " – " + high]);
    }
    if (value("availability")) chips.push(["availability", AVAILABILITY[value("availability")] || value("availability")]);
    if (value("featured") === "1") chips.push(["featured", "Featured"]);
    if (value("discounted") === "1") chips.push(["discounted", "On sale"]);
    box.innerHTML = chips.map(([key, label]) =>
      '<span class="filter-chip">' + escapeHtml(label) +
      '<button type="button" data-remove-filter="' + key + '" aria-label="Remove ' + escapeHtml(label) + '"><svg class="icon"><use href="#i-close"></use></svg></button></span>'
    ).join("");
    qsa("[data-remove-filter]", box).forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.dataset.removeFilter;
        if (key === "price") { setParam("min_price", ""); setParam("max_price", ""); }
        else setParam(key, "");
        setParam("page", "1");
        syncFormFromParams();
        load();
      });
    });
  }

  function updateHeading(data) {
    let title = "All products";
    let subtitle = "Every device, component and accessory in the VoltEdge catalog.";
    if (value("search")) {
      title = 'Results for “' + value("search") + '”';
      subtitle = "Search across every product name, brand, category and SKU.";
    }
    const cat = meta.categories.find((c) => c.slug === value("category"));
    if (cat) { title = cat.name; subtitle = cat.description || ("Shop our " + cat.name.toLowerCase() + " collection."); }
    const brand = meta.brands.find((b) => b.slug === value("brand"));
    if (brand) { title = brand.name; subtitle = "Genuine " + brand.name + " products with authorised warranty."; }
    if (value("featured") === "1") { title = "Featured tech"; subtitle = "The gear our team recommends right now."; }
    if (value("discounted") === "1") { title = "Deals & price drops"; subtitle = "Limited-time savings across the catalog."; }
    const titleEl = qs("#catalogTitle");
    const subtitleEl = qs("#catalogSubtitle");
    if (titleEl) titleEl.textContent = title;
    if (subtitleEl) subtitleEl.textContent = subtitle;
    document.title = title + " · VoltEdge";
    const count = data && Number(data.count || 0);
    const hero = qs("#heroCount");
    if (hero) hero.innerHTML = "<strong>" + count + "</strong> product" + (count === 1 ? "" : "s") + " found";
  }

  /* ------------------------------------------------------------------ */
  /* Results                                                             */
  /* ------------------------------------------------------------------ */
  function renderPagination(data) {
    const box = qs("#catalogPagination");
    if (!box) return;
    const count = Number(data.count || 0);
    const pages = Math.max(1, Math.ceil(count / PAGE_SIZE));
    const current = page();
    if (pages <= 1) { box.innerHTML = ""; return; }
    const buttons = [];
    buttons.push('<button type="button" class="page-btn" data-page="' + (current - 1) + '"' + (current <= 1 ? " disabled" : "") + ' aria-label="Previous page">‹</button>');
    const visible = [];
    for (let i = 1; i <= pages; i++) {
      if (i === 1 || i === pages || Math.abs(i - current) <= 1) visible.push(i);
      else if (visible[visible.length - 1] !== "…") visible.push("…");
    }
    visible.forEach((item) => {
      if (item === "…") { buttons.push('<span class="page-btn" aria-hidden="true">…</span>'); return; }
      buttons.push('<button type="button" class="page-btn' + (item === current ? " is-active" : "") + '" data-page="' + item + '">' + item + "</button>");
    });
    buttons.push('<button type="button" class="page-btn" data-page="' + (current + 1) + '"' + (current >= pages ? " disabled" : "") + ' aria-label="Next page">›</button>');
    box.innerHTML = buttons.join("");
    qsa("[data-page]", box).forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.disabled) return;
        setParam("page", btn.dataset.page);
        load();
        window.scrollTo({ top: qs(".catalog-layout").offsetTop - 110, behavior: "smooth" });
      });
    });
  }

  async function load() {
    const grid = qs("#catalogGrid");
    const countEl = qs("#resultCount");
    if (!grid) return;
    const token = ++requestToken;
    grid.innerHTML = skeletonCards(8);
    if (countEl) countEl.textContent = "Loading…";
    pushUrl();
    try {
      const data = await VE.get("/api/products/?" + buildQuery());
      if (token !== requestToken) return;
      const results = data.results || [];
      grid.innerHTML = results.length
        ? results.map((p) => productCard(p)).join("")
        : VE.emptyState("search", "No products matched", "Try removing a filter, widening your price range or searching a different term.",
            '<button type="button" class="btn btn-primary" id="emptyClear">Clear filters</button>');
      if (!results.length) {
        const clear = qs("#emptyClear");
        if (clear) clear.addEventListener("click", clearAll);
      }
      const total = Number(data.count || 0);
      if (countEl) countEl.innerHTML = "Showing <strong>" + results.length + "</strong> of <strong>" + total + "</strong> products";
      const sort = qs("#sortSelect");
      if (sort) sort.value = value("ordering") || "newest";
      updateHeading(data);
      renderActiveFilters();
      renderPagination(data);
      window.dispatchEvent(new CustomEvent("ve:wishlist-ready"));
    } catch (err) {
      if (token !== requestToken) return;
      grid.innerHTML = VE.emptyState("alert", "Catalog unavailable", err.message,
        '<button type="button" class="btn btn-primary" id="retryCatalog">Try again</button>');
      const retry = qs("#retryCatalog");
      if (retry) retry.addEventListener("click", load);
    }
  }

  function clearAll() {
    params = new URLSearchParams();
    syncFormFromParams();
    load();
  }

  /* ------------------------------------------------------------------ */
  /* Filter drawer                                                       */
  /* ------------------------------------------------------------------ */
  function openFilters() {
    const card = qs("#filterCard");
    if (!card) return;
    card.classList.add("open");
    const close = qs("#closeFilters");
    if (close) close.style.display = "inline-flex";
    backdrop = document.createElement("div");
    backdrop.className = "filter-backdrop";
    backdrop.addEventListener("click", closeFilters);
    document.body.appendChild(backdrop);
    document.body.style.overflow = "hidden";
  }
  function closeFilters() {
    const card = qs("#filterCard");
    if (card) card.classList.remove("open");
    Qclose();
  }
  function Qclose() {
    if (backdrop) { backdrop.remove(); backdrop = null; }
    document.body.style.overflow = "";
    const close = qs("#closeFilters");
    if (close) close.style.display = "none";
  }

  /* ------------------------------------------------------------------ */
  /* Wiring                                                              */
  /* ------------------------------------------------------------------ */
  function wire() {
    const form = qs("#filterForm");
    if (form) {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        setParam("min_price", qs("#minPrice") ? qs("#minPrice").value.trim() : "");
        setParam("max_price", qs("#maxPrice") ? qs("#maxPrice").value.trim() : "");
        setParam("page", "1");
        load();
      });
    }
    const search = qs("#filterSearch");
    if (search) {
      search.value = value("search");
      search.addEventListener("input", debounce(() => {
        setParam("search", search.value.trim());
        setParam("page", "1");
        load();
      }, 420));
    }
    qsa('input[name="availability"]').forEach((radio) => {
      radio.addEventListener("change", () => {
        setParam("availability", radio.value);
        setParam("page", "1");
        load();
      });
    });
    qsa('input[name="featured"], input[name="discounted"]').forEach((box) => {
      box.addEventListener("change", () => {
        setParam(box.name, box.checked ? "1" : "");
        setParam("page", "1");
        load();
      });
    });
    const sort = qs("#sortSelect");
    if (sort) {
      sort.value = value("ordering") || "newest";
      sort.addEventListener("change", () => {
        setParam("ordering", sort.value === "newest" ? "" : sort.value);
        setParam("page", "1");
        load();
      });
    }
    const clear = qs("#clearFilters");
    if (clear) clear.addEventListener("click", clearAll);
    const open = qs("#openFilters");
    if (open) open.addEventListener("click", openFilters);
    const close = qs("#closeFilters");
    if (close) close.addEventListener("click", closeFilters);
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeFilters(); });
    window.addEventListener("popstate", () => {
      params = new URLSearchParams(window.location.search);
      syncFormFromParams();
      load();
    });
  }

  async function boot() {
    syncFormFromParams();
    wire();
    qs("#catalogGrid").innerHTML = skeletonCards(8);
    try {
      const [cats, brands] = await Promise.all([VE.get("/api/categories/"), VE.get("/api/brands/")]);
      meta.categories = Array.isArray(cats) ? cats : (cats.results || []);
      meta.brands = Array.isArray(brands) ? brands : (brands.results || []);
      renderCategories();
      renderBrands();
    } catch (err) {
      meta = { categories: [], brands: [] };
      renderCategories();
      renderBrands();
    }
    syncFormFromParams();
    load();
  }

  boot();
})();
