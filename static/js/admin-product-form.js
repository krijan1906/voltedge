/* ==========================================================================
   VoltEdge — admin-product-form.js
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, qsa, escapeHtml, toast, firstError } = VE;
  const root = qs("#productFormRoot");
  if (!root) return;
  let productId = root.dataset.productId ? Number(root.dataset.productId) : null;
  let product = null;

  function showError(message, type) {
    const box = qs("form#productForm > .form-alert") || qs("#productForm .form-alert");
    if (!box) { toast(message, type || "error"); return; }
    box.className = "form-alert " + (type || "");
    box.innerHTML = '<svg class="icon"><use href="#i-' + (type === "success" ? "check-circle" : "alert") + '"></use></svg><span>' + escapeHtml(message) + "</span>";
    box.hidden = false;
    box.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function addSpec(name, value) {
    const wrap = document.createElement("div");
    wrap.className = "spec-row";
    wrap.innerHTML = '<input type="text" data-spec-name placeholder="Specification (e.g. CPU)" maxlength="100" value="' + escapeHtml(name || "") + '">' +
      '<input type="text" data-spec-value placeholder="Value (e.g. Ryzen 9 8945HS)" maxlength="255" value="' + escapeHtml(value || "") + '">' +
      '<button type="button" class="btn-icon danger" data-remove-spec aria-label="Remove specification"><svg class="icon"><use href="#i-trash"></use></svg></button>';
    wrap.querySelector("[data-remove-spec]").addEventListener("click", () => { wrap.remove(); updateSpecEmpty(); });
    qs("#specRows").appendChild(wrap);
    updateSpecEmpty();
  }

  function updateSpecEmpty() {
    const empty = qs("#specEmpty");
    if (empty) empty.hidden = qsa(".spec-row").length > 0;
  }

  function renderCover(url) {
    const box = qs("#coverPreview");
    if (!box) return;
    if (!url) { box.innerHTML = "No image"; return; }
    box.innerHTML = '<img src="' + escapeHtml(url) + '" alt="Cover preview" style="width:100%;height:100%;object-fit:cover;border-radius:10px" data-fallback="' + VE.imgFallback + '">';
  }

  function renderGallery() {
    const panel = qs("#galleryPanel");
    if (!panel || !product) return;
    panel.hidden = false;
    const images = (product.images || []).filter((img) => img.id);
    const grid = qs("#galleryGrid");
    if (!images.length) {
      grid.innerHTML = '<p class="small muted" style="grid-column:1/-1">No gallery images yet. Upload one or more angles below.</p>';
      return;
    }
    grid.innerHTML = images.map((img) =>
      '<div class="gallery-item">' +
      (img.is_primary ? '<span class="primary-flag">Primary</span>' : "") +
      '<img src="' + escapeHtml(img.image_url || VE.imgFallback) + '" alt="' + escapeHtml(img.alt_text || product.name) + '" data-fallback="' + VE.imgFallback + '">' +
      '<div class="gallery-actions"><button type="button" data-image-primary="' + img.id + '">Primary</button>' +
      '<button type="button" data-image-delete="' + img.id + '">Delete</button></div></div>'
    ).join("");
    qsa("[data-image-primary]", grid).forEach((btn) => btn.addEventListener("click", async () => {
      try {
        await VE.post("/api/admin/products/" + productId + "/images/" + btn.dataset.imagePrimary + "/primary/");
        toast("Primary image updated.", "success");
        await loadProduct();
      } catch (err) { toast(err.message, "error"); }
    }));
    qsa("[data-image-delete]", grid).forEach((btn) => btn.addEventListener("click", async () => {
      const ok = await VE.confirm({ title: "Delete this image?", text: "It will be removed from the product gallery.", confirm: "Delete image", danger: true });
      if (!ok) return;
      try {
        await VE.del("/api/admin/products/" + productId + "/images/" + btn.dataset.imageDelete + "/");
        toast("Image deleted.", "success");
        await loadProduct();
      } catch (err) { toast(err.message, "error"); }
    }));
  }

  function fill(productData) {
    product = productData;
    productId = product.id;
    root.dataset.productId = String(product.id);
    qs("#formHeading").textContent = "Edit product";
    qs("#formSubheading").textContent = product.name + " · SKU " + product.sku;
    const link = qs("#viewProductLink");
    if (link) { link.href = "/products/" + encodeURIComponent(product.slug) + "/"; link.hidden = false; }
    qs("#pName").value = product.name || "";
    qs("#pSku").value = product.sku || "";
    qs("#pCategory").value = product.category ? product.category.id : "";
    qs("#pBrand").value = product.brand ? product.brand.id : "";
    qs("#pColor").value = product.color || "";
    qs("#pShort").value = product.short_description || "";
    qs("#pDescription").value = product.description || "";
    qs("#pPrice").value = product.price != null ? product.price : "";
    qs("#pDiscount").value = product.discount_price != null ? product.discount_price : "";
    qs("#pStock").value = product.stock != null ? product.stock : 0;
    qs("#pThreshold").value = product.low_stock_threshold != null ? product.low_stock_threshold : 5;
    qs("#pWarranty").value = product.warranty || "";
    qs("#pActive").checked = Boolean(product.is_active);
    qs("#pFeatured").checked = Boolean(product.is_featured);
    renderCover(product.image_url);
    qs("#specRows").innerHTML = "";
    (product.specifications || []).forEach((s) => addSpec(s.name, s.value));
    updateSpecEmpty();
    renderGallery();
    if (window.history.replaceState) window.history.replaceState({}, "", "/admin-panel/products/" + product.id + "/edit/");
  }

  async function loadProduct() {
    try {
      const data = await VE.get("/api/admin/products/" + productId + "/");
      fill(data);
    } catch (err) {
      showError("Could not load this product: " + err.message);
    }
  }

  async function loadMeta() {
    try {
      const [cats, brands] = await Promise.all([VE.get("/api/admin/categories/"), VE.get("/api/admin/brands/")]);
      const categories = Array.isArray(cats) ? cats : (cats.results || []);
      const brandList = Array.isArray(brands) ? brands : (brands.results || []);
      qs("#pCategory").innerHTML = '<option value="">Select category…</option>' + categories.map((c) =>
        '<option value="' + c.id + '">' + escapeHtml(c.name) + "</option>").join("");
      qs("#pBrand").innerHTML = '<option value="">No brand</option>' + brandList.map((b) =>
        '<option value="' + b.id + '">' + escapeHtml(b.name) + "</option>").join("");
      if (product) {
        qs("#pCategory").value = product.category ? product.category.id : "";
        qs("#pBrand").value = product.brand ? product.brand.id : "";
      }
    } catch (err) {
      showError("Could not load categories or brands. " + err.message);
    }
  }

  function payload() {
    const name = qs("#pName").value.trim();
    const sku = qs("#pSku").value.trim();
    const category = qs("#pCategory").value;
    const price = qs("#pPrice").value;
    if (!name || !sku || !category || price === "") {
      showError("Product name, SKU, category and regular price are required.");
      return null;
    }
    const specs = qsa(".spec-row").map((row) => ({
      name: row.querySelector("[data-spec-name]").value.trim(),
      value: row.querySelector("[data-spec-value]").value.trim(),
    })).filter((s) => s.name && s.value);
    return {
      name: name,
      sku: sku,
      category: Number(category),
      brand: qs("#pBrand").value ? Number(qs("#pBrand").value) : null,
      color: qs("#pColor").value.trim(),
      short_description: qs("#pShort").value.trim(),
      description: qs("#pDescription").value.trim(),
      price: Number(price),
      discount_price: qs("#pDiscount").value ? Number(qs("#pDiscount").value) : null,
      stock: Number(qs("#pStock").value || 0),
      low_stock_threshold: Number(qs("#pThreshold").value || 5),
      warranty: qs("#pWarranty").value.trim(),
      is_active: qs("#pActive").checked,
      is_featured: qs("#pFeatured").checked,
      specifications: specs,
    };
  }

  async function save(event) {
    event.preventDefault();
    const box = qs("#productForm .form-alert");
    box.hidden = true;
    const data = payload();
    if (!data) return;
    const button = qs('#productForm button[type="submit"]');
    VE.setLoading(button, true, "Saving…");
    try {
      let saved;
      if (productId) saved = await VE.patch("/api/admin/products/" + productId + "/", data);
      else saved = await VE.post("/api/admin/products/", data);
      const id = saved.id || productId;
      const imageInput = qs("#pImage");
      if (imageInput && imageInput.files && imageInput.files[0]) {
        const formData = new FormData();
        formData.append("image", imageInput.files[0]);
        await VE.request("/api/admin/products/" + id + "/", { method: "PATCH", body: formData });
      }
      toast("Product saved.", "success");
      if (!productId) {
        window.location.href = "/admin-panel/products/" + id + "/edit/";
        return;
      }
      productId = id;
      await loadProduct();
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      showError(firstError(err.data) || err.message);
    } finally {
      VE.setLoading(button, false);
    }
  }

  function wire() {
    qs("#addSpec").addEventListener("click", () => { addSpec("", ""); const rows = qsa(".spec-row"); if (rows.length) rows[rows.length - 1].querySelector("input").focus(); });
    qs("#productForm").addEventListener("submit", save);
    qs("#pImage").addEventListener("change", () => {
      const file = qs("#pImage").files[0];
      if (file) renderCover(URL.createObjectURL(file));
    });
    qs("#galleryInput").addEventListener("change", async () => {
      const file = qs("#galleryInput").files[0];
      if (!file || !productId) return;
      const formData = new FormData();
      formData.append("image", file);
      formData.append("alt_text", qs("#pName").value.trim() || "Product image");
      if (qs("#galleryPrimary").checked) formData.append("is_primary", "1");
      if (qs("#galleryCover").checked) formData.append("set_as_cover", "1");
      try {
        await VE.request("/api/admin/products/" + productId + "/images/", { method: "POST", body: formData });
        toast("Gallery image uploaded.", "success");
        qs("#galleryInput").value = "";
        qs("#galleryPrimary").checked = false;
        qs("#galleryCover").checked = false;
        await loadProduct();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  }

  wire();
  loadMeta().then(() => { if (productId) loadProduct(); });
})();
