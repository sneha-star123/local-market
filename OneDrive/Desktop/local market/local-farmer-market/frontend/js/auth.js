/**
 * Authentication flows for Admin, Farmer, and Customer login & registration.
 */

document.addEventListener("DOMContentLoaded", () => {
  bindLoginForm();
  bindFarmerRegister();
  bindCustomerRegister();
  bindPasswordStrengthMeter();
});

function bindLoginForm() {
  const form = document.getElementById("login-form");
  if (!form) return;

  const role = form.dataset.role;
  const endpointMap = {
    admin: "/api/auth/admin/login",
    farmer: "/api/auth/farmer/login",
    customer: "/api/auth/customer/login",
  };
  const redirectMap = {
    admin: "/pages/admin/dashboard.html",
    farmer: "/pages/farmer/dashboard.html",
    customer: "/pages/customer/dashboard.html",
  };

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        email: document.getElementById("email").value,
        password: document.getElementById("password").value,
      };
      const data = await apiFetch(endpointMap[role], { method: "POST", body: payload });
      showToast(data.message || "Signed in!");
      window.location.href = redirectMap[role];
    } catch (err) {
      showAlert("auth-alert", err.message, "error");
    }
  });
}

function bindFarmerRegister() {
  const form = document.getElementById("farmer-register-form");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        full_name: document.getElementById("full_name").value,
        email: document.getElementById("email").value,
        phone: document.getElementById("phone").value,
        farm_name: document.getElementById("farm_name").value,
        farm_location: document.getElementById("farm_location").value,
        farm_size: document.getElementById("farm_size").value,
        farming_type: document.getElementById("farming_type").value,
        address: document.getElementById("address").value,
        bio: document.getElementById("bio").value,
        password: document.getElementById("password").value,
        confirm_password: document.getElementById("confirm_password").value,
      };
      const data = await apiFetch("/api/auth/farmer/register", { method: "POST", body: payload });
      showAlert("auth-alert", data.message, "success");
      showToast("Farmer account created!");
      form.reset();
      setTimeout(() => {
        window.location.href = "/pages/auth/farmer-login.html";
      }, 1800);
    } catch (err) {
      showAlert("auth-alert", err.message, "error");
    }
  });
}

function bindCustomerRegister() {
  const form = document.getElementById("customer-register-form");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        full_name: document.getElementById("full_name").value,
        email: document.getElementById("email").value,
        phone: document.getElementById("phone").value,
        preferred_categories: document.getElementById("preferred_categories").value,
        address: document.getElementById("address").value,
        city: document.getElementById("city").value,
        state: document.getElementById("state").value,
        postal_code: document.getElementById("postal_code").value,
        password: document.getElementById("password").value,
        confirm_password: document.getElementById("confirm_password").value,
      };
      const data = await apiFetch("/api/auth/customer/register", { method: "POST", body: payload });
      showAlert("auth-alert", data.message, "success");
      showToast("Customer account created!");
      form.reset();
      setTimeout(() => {
        window.location.href = "/pages/auth/customer-login.html";
      }, 1500);
    } catch (err) {
      showAlert("auth-alert", err.message, "error");
    }
  });
}

function bindPasswordStrengthMeter() {
  const pwInput = document.getElementById("password") || document.getElementById("new-password");
  const fill = document.getElementById("pw-strength-fill");
  if (!pwInput || !fill) return;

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
