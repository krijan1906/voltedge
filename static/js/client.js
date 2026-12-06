/* ==========================================================================
   VoltEdge — client.js
   Storefront chrome: header session state, navigation, announcements,
   cart badge, newsletter and small shared interactions.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  if (!VE) return;
  const { qs, qsa, escapeHtml, toast } = VE;

  /* ------------------------------------------------------------------ */
  /* Header scroll shadow                                               */
  /* ------------------------------------------------------------------ */
  const header = qs("#siteHeader");
  if (header) {
    const onScroll = () => header.classList.toggle("is-scrolled", window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ------------------------------------------------------------------ */
  /* Mobile drawer                                                       */
  /* ------------------------------------------------------------------ */
  const drawer = qs("#mobileDrawer");
  const overlay = qs("#mobileOverlay");
  const menuBtn = qs("#mobileMenuBtn");
  const closeBtn = qs("#mobileCloseBtn");

  function openDrawer() {
    if (!drawer) return;
    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
    if (overlay) overlay.hidden = false;
    if (menuBtn) menuBtn.setAttribute("aria-expanded", "true");
    document.body.style.overflow = "hidden";
  }
  function closeDrawer() {
    if (!drawer) return;
    drawer.classList.remove("open");
    drawer.setAttribute("aria-hidden", "true");
    if (overlay) overlay.hidden = true;
    if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
    document.body.style.overflow = "";
  }
  if (menuBtn) menuBtn.addEventListener("click", openDrawer);
  if (closeBtn) closeBtn.addEventListener("click", closeDrawer);
  if (overlay) overlay.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDrawer(); });

  /* ------------------------------------------------------------------ */
  /* Categories dropdown + mobile chrome                                */
  /* ------------------------------------------------------------------ */
  const dropdown = qs(".nav-dropdown");
  const dropdownToggle = dropdown && dropdown.querySelector(".nav-dropdown-toggle");
  if (dropdownToggle) {
    dropdownToggle.addEventListener("click", (event) => {
      event.stopPropagation();
      const open = dropdown.classList.toggle("open");
      dropdownToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", (event) => {
      if (!dropdown.contains(event.target)) {
        dropdown.classList.remove("open");
        dropdownToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  async function loadChrome() {
    try {
      const data = await VE.get("/api/chrome/");
      const menu = qs("#categoryNavMenu");
      if (menu) {
        const cats = data.categories || [];
        menu.innerHTML = cats.length
          ? cats.map((cat) =>
              '<a href="/products/?category=' + encodeURIComponent(cat.slug) + '">' +
              '<span class="nav-cat-icon"><svg class="icon"><use href="#i-' + (cat.icon || "tag") + '"></use></svg></span>' +
              "<span>" + escapeHtml(cat.name) + "<small>" + Number(cat.product_count || 0) + " products</small></span></a>"
            ).join("")
          : '<div class="nav-dropdown-loading">No categories yet.</div>';
      }
      renderAnnouncements(data.announcements || []);
    } catch (err) {
      const menu = qs("#categoryNavMenu");
      if (menu) menu.innerHTML = '<div class="nav-dropdown-loading">Categories are temporarily unavailable.</div>';
    }
  }

  /* ------------------------------------------------------------------ */
  /* Announcement bar                                                    */
  /* ------------------------------------------------------------------ */
  let announcementTimer = null;
  function renderAnnouncements(items) {
    const bar = qs("#announcementBar");
    const copy = qs("#announcementCopy");
    const close = qs("#announcementClose");
    if (!bar || !copy || !items.length) return;
    if (sessionStorage.getItem("ve_announcement_dismissed") === "1") return;

    let index = 0;
    const paint = () => {
      const item = items[index % items.length];
      const link = item.link_url
        ? ' <a href="' + escapeHtml(item.link_url) + '">' + escapeHtml(item.link_text || "Learn more") + "</a>"
        : "";
      copy.innerHTML = escapeHtml(item.message) + link;
      bar.hidden = false;
    };
    paint();
    if (items.length > 1) {
      clearInterval(announcementTimer);
      announcementTimer = setInterval(() => { index += 1; paint(); }, 5200);
    }
    if (close) {
      close.addEventListener("click", () => {
        bar.hidden = true;
        clearInterval(announcementTimer);
        sessionStorage.setItem("ve_announcement_dismissed", "1");
      });
    }
  }

  /* ------------------------------------------------------------------ */
  /* Session-aware header                                               */
  /* ------------------------------------------------------------------ */
  function paintAccount(user) {
    const label = qs("#accountLabel");
    const menuHead = qs("#accountMenuHead");
    const adminLink = qs("#adminLink");
    const trigger = qs("#accountTrigger");
    const drawerAccount = qs("#drawerAccount");
    const loggedIn = Boolean(user);

    if (label) label.textContent = loggedIn ? (user.first_name || "Account") : "Sign in";
    if (trigger) trigger.href = loggedIn ? "/dashboard/" : "/login/";
    if (loggedIn && menuHead) {
      menuHead.innerHTML = "<strong>" + escapeHtml(user.full_name || user.email) + "</strong><span>" + escapeHtml(user.email) + "</span>";
    }
    if (adminLink) adminLink.hidden = !(loggedIn && user.is_staff);
    if (drawerAccount) {
      drawerAccount.innerHTML = loggedIn
        ? '<a class="btn btn-primary btn-block" href="/dashboard/">My dashboard</a>' +
          '<a class="btn btn-ghost btn-block" href="/cart/">View cart</a>' +
          '<button type="button" class="btn btn-ghost btn-block" data-logout>Sign out</button>'
        : '<a class="btn btn-primary btn-block" href="/login/">Sign in</a>' +
          '<a class="btn btn-ghost btn-block" href="/register/">Create account</a>';
    }
  }

  const accountTrigger = qs("#accountTrigger");
  const accountMenu = qs("#accountMenu");
  if (accountTrigger && accountMenu) {
    const isLoggedIn = () => document.body.dataset.auth === "1";
    accountTrigger.addEventListener("click", (event) => {
      if (!isLoggedIn()) return; // follow link to /login/
      event.preventDefault();
      const open = accountMenu.hidden;
      accountMenu.hidden = !open;
      accountTrigger.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", (event) => {
      if (!accountMenu.hidden && !event.target.closest("#accountWrap")) {
        accountMenu.hidden = true;
        accountTrigger.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Nav active state                                                    */
  /* ------------------------------------------------------------------ */
  const active = document.body.dataset.page;
  qsa("[data-nav]").forEach((link) => {
    if (link.dataset.nav === active) link.classList.add("is-active");
  });

  /* ------------------------------------------------------------------ */
  /* Newsletter (stored as a contact message for the team)              */
  /* ------------------------------------------------------------------ */
  const newsletter = qs("#newsletterForm");
  if (newsletter) {
    newsletter.addEventListener("submit", async (event) => {
      event.preventDefault();
      const input = newsletter.querySelector('input[type="email"]');
      const button = newsletter.querySelector("button");
      const email = input ? input.value.trim() : "";
      if (!email) return;
      VE.setLoading(button, true);
      try {
        await VE.post("/api/contact/", {
          name: "Newsletter subscriber",
          email: email,
          subject: "Newsletter subscription",
          message: "Please add this address to the VoltEdge product drop newsletter.",
        });
        newsletter.reset();
        toast("You're on the list. Watch your inbox for the next drop.", "success");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        VE.setLoading(button, false);
      }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Boot                                                               */
  /* ------------------------------------------------------------------ */
  loadChrome();
  VE.loadSession().then((data) => {
    paintAccount(data && data.authenticated ? data.user : null);
    if (data && data.authenticated) {
      VE.updateCartBadge();
      VE.loadWishlistIds().then(() => {
        window.dispatchEvent(new CustomEvent("ve:wishlist-ready"));
      });
    }
  });
})();
