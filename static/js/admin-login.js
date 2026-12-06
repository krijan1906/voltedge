/* VoltEdge — admin-login.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs } = VE;
  const form = qs("#adminLoginForm");
  if (!form) return;

  qs(".pw-toggle").addEventListener("click", () => {
    const input = qs("#adminPassword");
    const reveal = input.type === "password";
    input.type = reveal ? "text" : "password";
    qs(".pw-toggle").innerHTML = '<svg class="icon"><use href="#i-' + (reveal ? "eye-off" : "eye") + '"></use></svg>';
  });

  function alertBox(message, type) {
    const box = form.querySelector(".form-alert");
    box.className = "form-alert " + (type || "");
    box.innerHTML = '<svg class="icon"><use href="#i-alert"></use></svg><span>' + VE.escapeHtml(message) + "</span>";
    box.hidden = false;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const box = form.querySelector(".form-alert");
    box.hidden = true;
    VE.setLoading(button, true, "Signing in…");
    try {
      const data = await VE.post("/api/auth/login/", {
        email: form.email.value.trim(),
        password: form.password.value,
        remember: true,
      });
      if (!data.user || !data.user.is_staff) {
        try { await VE.post("/api/auth/logout/", {}); } catch (e) { /* ignore */ }
        alertBox("This account does not have admin access. Use the customer sign-in instead.");
        VE.setLoading(button, false);
        return;
      }
      window.location.href = "/admin-panel/";
    } catch (err) {
      alertBox(err.message, "error");
      VE.setLoading(button, false);
    }
  });
})();
