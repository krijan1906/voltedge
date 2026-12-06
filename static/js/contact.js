/* VoltEdge — contact.js */
(function () {
  "use strict";
  const VE = window.VE;
  const { qs, escapeHtml, toast } = VE;
  const form = qs("#contactForm");
  if (!form) return;

  function alertBox(message, type) {
    let box = form.querySelector(".form-alert");
    if (!box) {
      box = document.createElement("div");
      box.className = "form-alert";
      form.insertBefore(box, form.firstChild);
    }
    box.className = "form-alert " + (type || "");
    box.innerHTML = '<svg class="icon"><use href="#i-' + (type === "success" ? "check-circle" : "alert") + '"></use></svg><span>' + escapeHtml(message) + "</span>";
    box.hidden = false;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const payload = {
      name: form.name.value.trim(),
      email: form.email.value.trim(),
      phone: form.phone.value.trim(),
      subject: form.subject.value.trim(),
      message: form.message.value.trim(),
    };
    if (!payload.name || !payload.email || !payload.subject || !payload.message) {
      alertBox("Please fill in your name, email, subject and message.", "error");
      return;
    }
    if (payload.message.length < 10) {
      alertBox("Please add a little more detail (at least 10 characters).", "error");
      return;
    }
    VE.setLoading(button, true, "Sending…");
    try {
      await VE.post("/api/contact/", payload);
      form.reset();
      alertBox("Thanks — your message is with our team. We normally reply within one business day.", "success");
      toast("Message sent.", "success");
    } catch (err) {
      alertBox(err.message, "error");
    } finally {
      VE.setLoading(button, false);
    }
  });
})();
