/**
 * Forgot Password, Verify Reset Token, Reset Password, and Success flows.
 */

document.addEventListener("DOMContentLoaded", () => {
  initForgotPasswordPage();
  initVerifyTokenPage();
  initResetPasswordPage();
  initPasswordSuccessPage();
});

function initForgotPasswordPage() {
  const form = document.getElementById("forgot-password-form");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("forgot-submit-btn");
    btn.disabled = true;
    try {
      const email = document.getElementById("reset-email").value;
      const data = await apiFetch("/api/password/forgot", {
        method: "POST",
        body: { email },
      });
      showAlert("password-alert", data.message, data.email_sent ? "success" : "warning");

      const previewBox = document.getElementById("dev-reset-preview");
      if (previewBox && data.dev_reset_link) {
        previewBox.innerHTML = `
          <div class="alert alert-info">
            <strong>Development Mode Preview:</strong> SMTP is not configured in <code>.env</code>.
            <div style="margin-top:8px;">
              <a href="${escapeHtml(data.dev_reset_link)}" class="btn btn-primary btn-sm">Open Reset Verification Link →</a>
            </div>
          </div>
        `;
      }
    } catch (err) {
      showAlert("password-alert", err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}

async function initVerifyTokenPage() {
  const form = document.getElementById("verify-token-form");
  if (!form) return;

  const params = new URLSearchParams(window.location.search);
  const urlToken = params.get("token");
  const input = document.getElementById("reset-token-input");

  if (urlToken) {
    input.value = urlToken;
    await verifyAndProceed(urlToken);
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    await verifyAndProceed(input.value);
  });
}

async function verifyAndProceed(token) {
  try {
    const data = await apiFetch("/api/password/verify-token", {
      method: "POST",
      body: { token },
    });
    showAlert("password-alert", `Token verified for ${data.email} (${data.role}). Redirecting...`, "success");
    setTimeout(() => {
      window.location.href = `/pages/auth/reset-password.html?token=${encodeURIComponent(token)}`;
    }, 900);
  } catch (err) {
    showAlert("password-alert", err.message, "error");
  }
}

async function initResetPasswordPage() {
  const form = document.getElementById("reset-password-form");
  if (!form) return;

  const params = new URLSearchParams(window.location.search);
  const token = params.get("token") || "";
  document.getElementById("reset-token-hidden").value = token;

  // Bind strength meter on reset page too
  const pwInput = document.getElementById("new-password");
  const fill = document.getElementById("pw-strength-fill");
  if (pwInput && fill) {
    pwInput.addEventListener("input", () => {
      const val = pwInput.value;
      let score = 0;
      if (val.length >= 8) score += 25;
      if (/[A-Z]/.test(val)) score += 25;
      if (/[a-z]/.test(val) && /\d/.test(val)) score += 25;
      if (/[!@#$%^&*()_+\-=[\]{}|;:',.<>?/`~]/.test(val)) score += 25;
      fill.style.width = `${score}%`;
      fill.style.background = score < 50 ? "#c62828" : score < 100 ? "#ef6c00" : "#2e7d32";
    });
  }

  if (!token) {
    showAlert("password-alert", "Missing reset token. Please request a new password reset link.", "error");
    return;
  }

  try {
    const check = await apiFetch("/api/password/verify-token", { method: "POST", body: { token } });
    document.getElementById("reset-account-info").textContent = `Resetting password for ${check.email} (${check.role})`;
  } catch (err) {
    showAlert("password-alert", err.message, "error");
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const data = await apiFetch("/api/password/reset", {
        method: "POST",
        body: {
          token: document.getElementById("reset-token-hidden").value,
          new_password: document.getElementById("new-password").value,
          confirm_password: document.getElementById("confirm-password").value,
        },
      });
      const loginUrl = encodeURIComponent(data.login_url || "/pages/auth/customer-login.html");
      window.location.href = `/pages/auth/password-success.html?login_url=${loginUrl}`;
    } catch (err) {
      showAlert("password-alert", err.message, "error");
    }
  });
}

function initPasswordSuccessPage() {
  const link = document.getElementById("success-login-link");
  if (!link) return;
  const params = new URLSearchParams(window.location.search);
  const loginUrl = params.get("login_url");
  if (loginUrl && loginUrl.startsWith("/")) {
    link.href = loginUrl;
  }
}
