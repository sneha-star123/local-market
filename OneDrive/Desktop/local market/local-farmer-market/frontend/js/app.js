/**
 * Core utilities: CSRF-protected Fetch wrapper, auth guards, toasts, and DOM helpers.
 */

let _csrfToken = null;

async function getCsrfToken(forceRefresh = false) {
  if (_csrfToken && !forceRefresh) return _csrfToken;
  const res = await fetch("/api/auth/csrf-token", { credentials: "same-origin" });
  const data = await res.json();
  _csrfToken = data.csrf_token;
  return _csrfToken;
}

async function apiFetch(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  const isFormData = options.body instanceof FormData;

  if (!isFormData && options.body && typeof options.body === "object" && !(options.body instanceof Blob)) {
    headers.set("Content-Type", "application/json");
    options.body = JSON.stringify(options.body);
  }

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const token = await getCsrfToken();
    headers.set("X-CSRF-Token", token);
  }

  const response = await fetch(url, {
    ...options,
    method,
    headers,
    credentials: "same-origin",
  });

  // Retry once if CSRF session rotated
  if (response.status === 403 && ["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
    const clone = response.clone();
    const errPayload = await clone.json().catch(() => ({}));
    if (errPayload.error && errPayload.error.toLowerCase().includes("csrf")) {
      const freshToken = await getCsrfToken(true);
      headers.set("X-CSRF-Token", freshToken);
      const retryRes = await fetch(url, { ...options, method, headers, credentials: "same-origin" });
      const retryData = await retryRes.json().catch(() => ({}));
      if (!retryRes.ok) throw new Error(retryData.error || "Request failed");
      return retryData;
    }
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`);
  }
  return data;
}

function escapeHtml(value) {
  const str = String(value ?? "");
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatCurrency(amount) {
  const num = Number(amount || 0);
  return `$${num.toFixed(2)}`;
}

function statusBadgeHtml(status) {
  const safe = escapeHtml(status || "Pending");
  const slug = String(status || "pending").toLowerCase().replace(/\s+/g, "-");
  return `<span class="badge status-${escapeHtml(slug)}">${safe}</span>`;
}

function showToast(message, type = "success") {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = `toast ${type === "error" ? "toast-error" : type === "warning" ? "toast-warning" : ""}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 4000);
}

function showAlert(containerId, message, type = "error") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `<div class="alert alert-${type}">${escapeHtml(message)}</div>`;
}

async function getCurrentUser() {
  try {
    const data = await apiFetch("/api/auth/me");
    return data.authenticated ? data.user : null;
  } catch {
    return null;
  }
}

async function requireRole(expectedRole, loginPath) {
  const user = await getCurrentUser();
  if (!user || user.role !== expectedRole) {
    window.location.href = loginPath;
    return null;
  }
  const chip = document.getElementById("topbar-user-name");
  if (chip) {
    chip.textContent = user.full_name;
  }
  return user;
}

async function updateNavCartBadge() {
  const badge = document.getElementById("nav-cart-count");
  if (!badge) return;
  const user = await getCurrentUser();
  if (!user || user.role !== "customer") {
    badge.textContent = "0";
    return;
  }
  try {
    const data = await apiFetch("/api/cart");
    badge.textContent = String(data.cart.item_count || 0);
  } catch {
    badge.textContent = "0";
  }
}

async function addToCartAction(productId, quantity = 1) {
  const user = await getCurrentUser();
  if (!user || user.role !== "customer") {
    showToast("Please log in as a Customer to add products to your cart.", "warning");
    setTimeout(() => {
      window.location.href = "/pages/auth/customer-login.html";
    }, 900);
    return;
  }
  try {
    const data = await apiFetch("/api/cart/items", {
      method: "POST",
      body: { product_id: productId, quantity },
    });
    showToast(data.message || "Added to cart!");
    const badge = document.getElementById("nav-cart-count");
    if (badge && data.cart) {
      badge.textContent = String(data.cart.item_count || 0);
    }
  } catch (err) {
    showToast(err.message, "error");
  }
}

function renderProductCardHtml(p) {
  const img = escapeHtml(p.image_url || "/images/products/default-product.svg");
  const isOut = p.availability_status !== "available" || Number(p.quantity) <= 0;
  return `
    <article class="product-card">
      <div class="product-card-img">
        <img src="${img}" alt="${escapeHtml(p.name)}" onerror="this.src='/images/products/default-product.svg'">
        <span class="product-category-pill">${escapeHtml(p.category_name || "Fresh")}</span>
      </div>
      <div class="product-card-body">
        <h3 class="product-card-title">${escapeHtml(p.name)}</h3>
        <p class="product-card-farmer">🌾 ${escapeHtml(p.farm_name || "Local Farm")} · ${escapeHtml(p.farm_location || "")}</p>
        <div class="product-card-price-row">
          <span class="product-price">${formatCurrency(p.price)} <small style="font-weight:500;font-size:0.78rem;color:var(--text-muted);">/ ${escapeHtml(p.unit)}</small></span>
          <span class="product-stock">${isOut ? "Out of stock" : `${p.quantity} ${escapeHtml(p.unit)} left`}</span>
        </div>
        <div class="product-card-actions">
          <a href="/pages/customer/product-details.html?id=${p.id}" class="btn btn-secondary btn-sm">View Details</a>
          <button type="button" class="btn btn-primary btn-sm" onclick="addToCartAction(${p.id}, 1)" ${isOut ? "disabled" : ""}>
            ${isOut ? "Unavailable" : "Add to Cart"}
          </button>
        </div>
      </div>
    </article>
  `;
}

function initCommonShell() {
  // Mobile sidebar toggle
  const sidebarToggle = document.getElementById("sidebar-toggle-btn");
  const sidebar = document.getElementById("dashboard-sidebar");
  if (sidebarToggle && sidebar) {
    sidebarToggle.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  // Mobile navbar toggle
  const navToggle = document.getElementById("nav-toggle-btn");
  const navLinks = document.getElementById("main-nav-links");
  if (navToggle && navLinks) {
    navToggle.addEventListener("click", () => {
      navLinks.classList.toggle("open");
    });
  }

  // Logout buttons
  document.querySelectorAll("[data-logout-btn]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const res = await apiFetch("/api/auth/logout", { method: "POST" });
        const role = res.role || "customer";
        const map = {
          admin: "/pages/auth/admin-login.html",
          farmer: "/pages/auth/farmer-login.html",
          customer: "/pages/auth/customer-login.html",
        };
        window.location.href = map[role] || "/index.html";
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initCommonShell();
  updateNavCartBadge();
});
