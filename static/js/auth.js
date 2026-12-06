/* ==========================================================================
   VoltEdge — auth.js
   Login, registration, password toggles and the 4-digit OTP flow.
   ========================================================================== */
(function () {
  "use strict";
  const VE = window.VE;
  if (!VE) return;
  const { qs, qsa, toast, escapeHtml } = VE;
  const page = document.body.dataset.page || "";

  /* ---------------------------------------------------------------------
     Shared helpers
     --------------------------------------------------------------------- */
  function showAlert(form, message, type) {
    if (!form) return;
    let alert = form.querySelector(".form-alert");
    if (!alert) {
      alert = document.createElement("div");
      alert.className = "form-alert";
      form.insertBefore(alert, form.firstChild);
    }
    alert.className = "form-alert " + (type || "");
    alert.innerHTML = '<svg class="icon"><use href="#i-' + (type === "success" ? "check-circle" : type === "info" ? "bolt" : "alert") +
      '"></use></svg><span>' + escapeHtml(message) + "</span>";
    alert.hidden = false;
  }

  function clearAlert(form) {
    const alert = form && form.querySelector(".form-alert");
    if (alert) alert.hidden = true;
    if (form) VE.showFieldErrors(form, {});
  }

  function clearFieldErrors(form) {
    qsa(".field.has-error", form).forEach((f) => f.classList.remove("has-error"));
    qsa(".form-error[data-injected]", form).forEach((n) => n.remove());
  }

  function fillFieldErrors(form, data) {
    clearFieldErrors(form);
    const errors = data && data.errors ? data.errors : data;
    if (!errors || typeof errors !== "object" || Array.isArray(errors)) { showAlert(form, VE.firstError(data), "error"); return; }
    let focusTarget = null;
    Object.keys(errors).forEach((name) => {
      const input = form.querySelector('[name="' + name + '"]');
      if (!input) return;
      const field = input.closest(".field") || input.parentElement;
      field.classList.add("has-error");
      const msg = document.createElement("div");
      msg.className = "form-error";
      msg.dataset.injected = "1";
      msg.textContent = VE.firstError(errors[name]);
      field.appendChild(msg);
      if (!focusTarget) focusTarget = input;
    });
    if (focusTarget) focusTarget.focus();
  }

  /* Password reveal ------------------------------------------------------ */
  qsa(".pw-toggle").forEach((button) => {
    button.addEventListener("click", () => {
      const input = button.parentElement.querySelector("input");
      if (!input) return;
      const reveal = input.type === "password";
      input.type = reveal ? "text" : "password";
      button.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
      button.innerHTML = '<svg class="icon"><use href="#i-' + (reveal ? "eye-off" : "eye") + '"></use></svg>';
    });
  });

  /* Password strength + rules ------------------------------------------- */
  const pwInput = qs("#regPassword");
  if (pwInput) {
    const meter = qs("#pwMeter");
    const label = qs("#pwStrength");
    const rules = qsa("[data-rule]");
    const check = () => {
      const value = pwInput.value;
      const tests = {
        length: value.length >= 8,
        upper: /[A-Z]/.test(value),
        number: /\d/.test(value),
        symbol: /[^A-Za-z0-9]/.test(value),
      };
      let score = 0;
      Object.keys(tests).forEach((key) => { if (tests[key]) score += 1; });
      if (value.length >= 12) score = Math.min(4, score + 1);
      if (!value) score = 0;
      if (meter) meter.dataset.score = String(score);
      if (label) label.textContent = !value ? "Use 8+ characters with a mix of letters, numbers and symbols." :
        ["Too weak", "Weak", "Fair", "Good", "Strong"][score] || "";
      rules.forEach((rule) => rule.classList.toggle("ok", Boolean(tests[rule.dataset.rule])));
    };
    pwInput.addEventListener("input", check);
    check();
  }

  /* ---------------------------------------------------------------------
     Login
     --------------------------------------------------------------------- */
  const loginForm = qs("#loginForm");
  if (loginForm) {
    loginForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearAlert(loginForm);
      const submit = loginForm.querySelector('button[type="submit"]');
      const payload = {
        email: loginForm.email.value.trim(),
        password: loginForm.password.value,
        remember: Boolean(loginForm.remember && loginForm.remember.checked),
      };
      if (!payload.email || !payload.password) {
        showAlert(loginForm, "Enter your email address and password.", "error");
        return;
      }
      VE.setLoading(submit, true, "Signing in…");
      try {
        const data = await VE.post("/api/auth/login/", payload);
        showAlert(loginForm, data.detail || "Signed in.", "success");
        const next = loginForm.dataset.next;
        window.location.href = next || data.redirect || "/dashboard/";
      } catch (err) {
        const code = err.code || (err.data && err.data.code);
        if (code === "email_not_verified" || code === "account_inactive" || err.status === 403) {
          showAlert(loginForm, err.message, "info");
          if (code === "email_not_verified") {
            setTimeout(() => { window.location.href = "/verify-otp/"; }, 1400);
          }
        } else {
          fillFieldErrors(loginForm, err.data);
          if (!loginForm.querySelector(".field.has-error")) showAlert(loginForm, err.message, "error");
        }
      } finally {
        VE.setLoading(submit, false);
      }
    });
  }

  /* ---------------------------------------------------------------------
     Registration
     --------------------------------------------------------------------- */
  const registerForm = qs("#registerForm");
  if (registerForm) {
    registerForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearAlert(registerForm);
      const submit = registerForm.querySelector('button[type="submit"]');
      const terms = qs("#terms");
      const payload = {
        first_name: registerForm.first_name.value.trim(),
        last_name: registerForm.last_name.value.trim(),
        email: registerForm.email.value.trim(),
        phone: registerForm.phone.value.trim(),
        password: registerForm.password.value,
        confirm_password: registerForm.confirm_password.value,
      };
      if (terms && !terms.checked) {
        showAlert(registerForm, "Please accept the terms and privacy policy to continue.", "error");
        return;
      }
      if (payload.password !== payload.confirm_password) {
        showAlert(registerForm, "Passwords do not match.", "error");
        return;
      }
      VE.setLoading(submit, true, "Creating account…");
      try {
        const data = await VE.post("/api/auth/register/", payload);
        showAlert(registerForm, data.detail || "Account created. Check your inbox for the code.", "success");
        setTimeout(() => { window.location.href = (data.redirect || "/verify-otp/") + "?email=" + encodeURIComponent(data.email || payload.email); }, 900);
      } catch (err) {
        fillFieldErrors(registerForm, err.data);
        if (!registerForm.querySelector(".field.has-error")) showAlert(registerForm, err.message, "error");
      } finally {
        VE.setLoading(submit, false);
      }
    });
  }

  /* ---------------------------------------------------------------------
     OTP verification
     --------------------------------------------------------------------- */
  const otpForm = qs("#otpForm");
  if (otpForm) {
    const boxes = qsa(".otp-box", otpForm);
    const emailInput = qs("#otpEmail");
    const resendBtn = qs("#resendOtp");
    const timerEl = qs("#resendTimer");
    const cooldown = Number(otpForm.dataset.cooldown || 60);
    let remaining = cooldown;
    let tick = null;

    function startCooldown(seconds) {
      remaining = Math.max(1, Math.floor(seconds || cooldown));
      if (resendBtn) resendBtn.disabled = true;
      if (timerEl) timerEl.textContent = remaining + "s";
      clearInterval(tick);
      tick = setInterval(() => {
        remaining -= 1;
        if (timerEl) timerEl.textContent = remaining > 0 ? remaining + "s" : "now";
        if (remaining <= 0) {
          clearInterval(tick);
          if (resendBtn) resendBtn.disabled = false;
        }
      }, 1000);
    }

    function code() { return boxes.map((b) => b.value.replace(/\D/g, "")).join(""); }

    function markError() {
      boxes.forEach((b) => {
        b.classList.add("errored");
        b.value = "";
      });
      setTimeout(() => boxes.forEach((b) => b.classList.remove("errored")), 600);
      boxes[0].focus();
    }

    boxes.forEach((box, index) => {
      box.addEventListener("input", () => {
        box.value = box.value.replace(/\D/g, "").slice(-1);
        box.classList.toggle("filled", Boolean(box.value));
        if (box.value && index < boxes.length - 1) boxes[index + 1].focus();
        if (code().length === boxes.length) {
          window.setTimeout(() => otpForm.requestSubmit(), 120);
        }
      });
      box.addEventListener("keydown", (event) => {
        if (event.key === "Backspace" && !box.value && index > 0) {
          boxes[index - 1].focus();
          boxes[index - 1].value = "";
          boxes[index - 1].classList.remove("filled");
          event.preventDefault();
        }
        if (event.key === "ArrowLeft" && index > 0) boxes[index - 1].focus();
        if (event.key === "ArrowRight" && index < boxes.length - 1) boxes[index + 1].focus();
      });
      box.addEventListener("paste", (event) => {
        const text = (event.clipboardData || window.clipboardData).getData("text").replace(/\D/g, "").slice(0, boxes.length);
        if (!text) return;
        event.preventDefault();
        boxes.forEach((b, i) => {
          b.value = text[i] || "";
          b.classList.toggle("filled", Boolean(b.value));
        });
        const next = boxes.find((b) => !b.value) || boxes[boxes.length - 1];
        next.focus();
        if (code().length === boxes.length) window.setTimeout(() => otpForm.requestSubmit(), 120);
      });
    });

    otpForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      clearAlert(otpForm);
      const submit = otpForm.querySelector('button[type="submit"]');
      const value = code();
      if (value.length !== boxes.length) {
        showAlert(otpForm, "Enter all " + boxes.length + " digits from your email.", "error");
        markError();
        return;
      }
      VE.setLoading(submit, true, "Verifying…");
      try {
        const data = await VE.post("/api/auth/verify-otp/", {
          email: emailInput ? emailInput.value.trim() : undefined,
          otp: value,
        });
        showAlert(otpForm, data.detail || "Email verified.", "success");
        setTimeout(() => { window.location.href = data.redirect || "/dashboard/"; }, 850);
      } catch (err) {
        const errCode = err.code || (err.data && err.data.code);
        showAlert(otpForm, err.message, "error");
        markError();
        if (errCode === "otp_locked" || errCode === "otp_expired") {
          if (resendBtn) resendBtn.disabled = false;
          remaining = 0;
        }
      } finally {
        VE.setLoading(submit, false);
      }
    });

    if (resendBtn) {
      resendBtn.addEventListener("click", async () => {
        clearAlert(otpForm);
        resendBtn.disabled = true;
        resendBtn.textContent = "Sending…";
        try {
          const data = await VE.post("/api/auth/resend-otp/", {
            email: emailInput ? emailInput.value.trim() : undefined,
          });
          showAlert(otpForm, data.detail || "A new code has been sent.", "success");
          boxes.forEach((b) => { b.value = ""; b.classList.remove("filled"); });
          boxes[0].focus();
          startCooldown(Number(data.resend_in || 60));
        } catch (err) {
          showAlert(otpForm, err.message, "error");
          const retry = Number((err.data && err.data.retry_after) || 0);
          if (retry > 0) startCooldown(retry);
          else startCooldown(60);
        } finally {
          resendBtn.textContent = "Resend code";
        }
      });
      startCooldown(cooldown);
    }

    if (boxes.length) boxes[0].focus();

    /* Five-minute expiry countdown */
    const expiryEl = qs("#otpExpiry");
    if (expiryEl) {
      let seconds = Number(otpForm.dataset.expiry || 300);
      const paint = () => {
        const safe = Math.max(0, seconds);
        expiryEl.textContent = Math.floor(safe / 60) + ":" + String(safe % 60).padStart(2, "0");
        if (safe <= 0) {
          clearInterval(expiryTick);
          expiryEl.textContent = "expired";
          showAlert(otpForm, "This code has expired. Request a new one using the resend link.", "info");
          if (resendBtn) resendBtn.disabled = false;
        }
        seconds -= 1;
      };
      const expiryTick = setInterval(paint, 1000);
      paint();
    }
  }
})();
