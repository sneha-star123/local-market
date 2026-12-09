/**
 * Home Page dynamic data loading: categories, featured products, farmers, and contact form.
 */

document.addEventListener("DOMContentLoaded", () => {
  loadHomeCategories();
  loadHomeFeaturedProducts();
  loadHomeFarmers();
  bindContactForm();
  if (typeof bindDirectFarmerModal === "function") {
    bindDirectFarmerModal();
  }
});

async function loadHomeCategories() {
  const grid = document.getElementById("home-categories-grid");
  if (!grid) return;
  try {
    const data = await apiFetch("/api/products/categories");
    if (!data.categories.length) {
      grid.innerHTML = `<div class="empty-state">No categories available yet.</div>`;
      return;
    }
    grid.innerHTML = data.categories
      .map(
        (cat) => `
      <a href="/pages/customer/marketplace.html?category_id=${cat.id}" class="category-card">
        <div class="category-icon">${escapeHtml(cat.icon || "🌱")}</div>
        <div>
          <h3 style="font-size:1.05rem;margin-bottom:4px;">${escapeHtml(cat.name)}</h3>
          <p class="text-muted" style="font-size:0.86rem;margin-bottom:6px;">${escapeHtml(cat.description)}</p>
          <span class="badge badge-success">${cat.product_count} Products</span>
        </div>
      </a>
    `
      )
      .join("");
  } catch (err) {
    grid.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

async function loadHomeFeaturedProducts() {
  const grid = document.getElementById("home-products-grid");
  if (!grid) return;
  try {
    let data = await apiFetch("/api/products?featured=true");
    let products = data.products || [];
    if (!products.length) {
      data = await apiFetch("/api/products");
      products = (data.products || []).slice(0, 8);
    }
    if (!products.length) {
      grid.innerHTML = `<div class="empty-state">No featured products listed yet.</div>`;
      return;
    }
    grid.innerHTML = products.slice(0, 8).map(renderProductCardHtml).join("");
  } catch (err) {
    grid.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

async function loadHomeFarmers() {
  const grid = document.getElementById("home-farmers-grid");
  if (!grid) return;
  try {
    const data = await apiFetch("/api/farmer/public");
    const farmers = data.farmers || [];
    if (!farmers.length) {
      grid.innerHTML = `<div class="empty-state">Verified local farmers will appear here soon.</div>`;
      return;
    }
    grid.innerHTML = farmers
      .slice(0, 6)
      .map(
        (f) => `
      <div class="farmer-card">
        <div style="display:flex;justify-content:space-between;align-items:start;margin-bottom:10px;">
          <div>
            <h3 style="font-size:1.1rem;">${escapeHtml(f.farm_name)}</h3>
            <p class="text-muted" style="font-size:0.86rem;">👨‍🌾 ${escapeHtml(f.full_name)} · 📍 ${escapeHtml(f.farm_location)}</p>
          </div>
          <span class="badge badge-success">${f.product_count} Items</span>
        </div>
        <p style="font-size:0.88rem;color:var(--text-muted);margin-bottom:10px;">${escapeHtml(f.bio || "Supplying fresh seasonal harvests directly to local customers.")}</p>
        <div style="font-size:0.82rem;color:var(--primary-dark);font-weight:600;margin-bottom:12px;">
          Practice: ${escapeHtml(f.farming_type || "Traditional")} ${f.farm_size ? `· ${escapeHtml(f.farm_size)}` : ""}
          ${f.phone ? `<br>📞 ${escapeHtml(f.phone)}` : ""}
        </div>
        <button type="button" class="btn btn-secondary btn-sm w-100" onclick='openDirectFarmerModal({ farmerId: ${f.id}, farmName: ${JSON.stringify(f.farm_name)}, farmerName: ${JSON.stringify(f.full_name)} })'>
          💬 Message Farmer Directly
        </button>
      </div>
    `
      )
      .join("");
  } catch (err) {
    grid.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

function bindContactForm() {
  const form = document.getElementById("contact-form");
  if (!form) return;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("contact-submit-btn");
    btn.disabled = true;
    try {
      const payload = {
        name: document.getElementById("contact-name").value,
        email: document.getElementById("contact-email").value,
        subject: document.getElementById("contact-subject").value,
        message: document.getElementById("contact-message").value,
      };
      const res = await apiFetch("/api/contact", { method: "POST", body: payload });
      showAlert("contact-alert", res.message, "success");
      showToast("Message submitted successfully!");
      form.reset();
    } catch (err) {
      showAlert("contact-alert", err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}
