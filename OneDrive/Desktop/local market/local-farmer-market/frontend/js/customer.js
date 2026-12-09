/**
 * Customer Dashboard and Customer Profile page logic.
 */

document.addEventListener("DOMContentLoaded", async () => {
  const user = await requireRole("customer", "/pages/auth/customer-login.html");
  if (!user) return;

  const page = document.body.dataset.page;
  if (page === "customer-dashboard") {
    await loadCustomerDashboard();
  } else if (page === "customer-profile") {
    await initCustomerProfile();
  }
});

async function loadCustomerDashboard() {
  try {
    const data = await apiFetch("/api/customer/dashboard");
    document.getElementById("c-kpi-orders").textContent = data.stats.total_orders;
    document.getElementById("c-kpi-active").textContent = data.stats.active_orders;
    document.getElementById("c-kpi-cart").textContent = data.stats.cart_items;
    document.getElementById("c-kpi-spent").textContent = formatCurrency(data.stats.total_spent);

    const tbody = document.getElementById("customer-recent-orders");
    if (!data.recent_orders.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">No orders yet. Visit the Marketplace to place your first order!</td></tr>`;
    } else {
      tbody.innerHTML = data.recent_orders
        .map(
          (o) => `
        <tr>
          <td><strong>${escapeHtml(o.order_number)}</strong></td>
          <td>${escapeHtml(o.created_at)}</td>
          <td>${formatCurrency(o.total_amount)}</td>
          <td>${statusBadgeHtml(o.status)}</td>
          <td><a href="/pages/customer/tracking.html?q=${encodeURIComponent(o.order_number)}" class="btn btn-secondary btn-sm">Track</a></td>
        </tr>
      `
        )
        .join("");
    }

    await loadAiRecommendations("customer-recommendations-grid", "rec-reason-text", null, 4);
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initCustomerProfile() {
  try {
    const data = await apiFetch("/api/customer/profile");
    const p = data.profile;
    document.getElementById("cp-name").value = p.full_name || "";
    document.getElementById("cp-email").value = p.email || "";
    document.getElementById("cp-phone").value = p.phone || "";
    document.getElementById("cp-preferred").value = p.preferred_categories || "";
    document.getElementById("cp-address").value = p.address || "";
    document.getElementById("cp-city").value = p.city || "";
    document.getElementById("cp-state").value = p.state || "";
    document.getElementById("cp-postal").value = p.postal_code || "";
  } catch (err) {
    showToast(err.message, "error");
  }

  document.getElementById("customer-profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        full_name: document.getElementById("cp-name").value,
        phone: document.getElementById("cp-phone").value,
        preferred_categories: document.getElementById("cp-preferred").value,
        address: document.getElementById("cp-address").value,
        city: document.getElementById("cp-city").value,
        state: document.getElementById("cp-state").value,
        postal_code: document.getElementById("cp-postal").value,
      };
      const res = await apiFetch("/api/customer/profile", { method: "PUT", body: payload });
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
