/**
 * Marketplace browsing, filtering, and Product Details page logic.
 */

document.addEventListener("DOMContentLoaded", () => {
  const page = document.body.dataset.page;
  if (page === "marketplace") {
    initMarketplacePage();
  } else if (page === "product-details") {
    initProductDetailsPage();
    if (typeof bindDirectFarmerModal === "function") {
      bindDirectFarmerModal();
    }
  }
});

async function initMarketplacePage() {
  const user = await getCurrentUser();
  const authLink = document.getElementById("market-auth-link");
  if (authLink && user) {
    authLink.textContent = user.role === "customer" ? "My Profile" : `${user.role.toUpperCase()} Panel`;
    authLink.href =
      user.role === "admin"
        ? "/pages/admin/dashboard.html"
        : user.role === "farmer"
        ? "/pages/farmer/dashboard.html"
        : "/pages/customer/profile.html";
  }

  // Load categories into dropdown
  const catSelect = document.getElementById("mkt-category");
  try {
    const catData = await apiFetch("/api/products/categories");
    catData.categories.forEach((c) => {
      const opt = document.createElement("option");
      opt.value = c.id;
      opt.textContent = `${c.icon || "🌱"} ${c.name}`;
      catSelect.appendChild(opt);
    });
  } catch (err) {
    showToast(err.message, "error");
  }

  const params = new URLSearchParams(window.location.search);
  if (params.get("category_id")) catSelect.value = params.get("category_id");
  if (params.get("search")) document.getElementById("mkt-search").value = params.get("search");

  const form = document.getElementById("marketplace-filter-form");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    loadMarketplaceProducts();
  });

  await loadMarketplaceProducts();
  await loadAiRecommendations("marketplace-rec-grid", "mkt-rec-reason", null, 4);
}

async function loadMarketplaceProducts() {
  const grid = document.getElementById("marketplace-products-grid");
  const qs = new URLSearchParams();
  const search = document.getElementById("mkt-search").value.trim();
  const categoryId = document.getElementById("mkt-category").value;
  const minPrice = document.getElementById("mkt-min-price").value;
  const maxPrice = document.getElementById("mkt-max-price").value;
  const sort = document.getElementById("mkt-sort").value;

  if (search) qs.set("search", search);
  if (categoryId) qs.set("category_id", categoryId);
  if (minPrice) qs.set("min_price", minPrice);
  if (maxPrice) qs.set("max_price", maxPrice);
  if (sort) qs.set("sort", sort);

  try {
    const data = await apiFetch(`/api/products?${qs.toString()}`);
    if (!data.products.length) {
      grid.innerHTML = `<div class="card" style="grid-column:1/-1;"><div class="empty-state">No products matched your filters. Try broadening your search!</div></div>`;
      return;
    }
    grid.innerHTML = data.products.map(renderProductCardHtml).join("");
  } catch (err) {
    grid.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

async function initProductDetailsPage() {
  const container = document.getElementById("product-detail-container");
  const params = new URLSearchParams(window.location.search);
  const productId = params.get("id");

  if (!productId) {
    container.innerHTML = `<div class="alert alert-error">Product ID not specified.</div>`;
    return;
  }

  try {
    const data = await apiFetch(`/api/products/${productId}`);
    const p = data.product;
    const isOut = p.availability_status !== "available" || Number(p.quantity) <= 0;

    container.innerHTML = `
      <div class="product-detail-img">
        <img src="${escapeHtml(p.image_url || "/images/products/default-product.svg")}" alt="${escapeHtml(p.name)}" onerror="this.src='/images/products/default-product.svg'">
      </div>
      <div>
        <span class="badge badge-success" style="margin-bottom:10px;">${escapeHtml(p.category_name)}</span>
        <h1 style="font-size:2rem;margin-bottom:8px;">${escapeHtml(p.name)}</h1>
        <p style="font-size:1.55rem;font-weight:800;color:var(--primary-dark);margin-bottom:14px;">
          ${formatCurrency(p.price)} <span style="font-size:0.95rem;font-weight:500;color:var(--text-muted);">per ${escapeHtml(p.unit)}</span>
        </p>
        <p style="margin-bottom:18px;color:var(--text-dark);">${escapeHtml(p.description)}</p>

        <div class="card" style="background:var(--primary-soft);margin-bottom:20px;padding:16px;">
          <h4 style="margin-bottom:6px;">🌾 Direct Farmer Connection</h4>
          <p style="font-size:0.92rem;margin-bottom:4px;"><strong>Farm:</strong> ${escapeHtml(p.farm_name)} (${escapeHtml(p.farming_type || "Local Farm")})</p>
          <p style="font-size:0.92rem;margin-bottom:4px;"><strong>Grower:</strong> ${escapeHtml(p.farmer_name)} · 📍 ${escapeHtml(p.farm_location)}</p>
          ${p.farmer_phone ? `<p style="font-size:0.92rem;margin-bottom:4px;"><strong>Phone:</strong> 📞 ${escapeHtml(p.farmer_phone)}</p>` : ""}
          ${p.farm_bio ? `<p class="text-muted" style="font-size:0.86rem;margin-top:6px;margin-bottom:10px;">${escapeHtml(p.farm_bio)}</p>` : ""}
          <button type="button" class="btn btn-secondary btn-sm mt-1" onclick='openDirectFarmerModal({ farmerId: ${p.farmer_id}, farmName: ${JSON.stringify(p.farm_name)}, farmerName: ${JSON.stringify(p.farmer_name)}, productId: ${p.id}, productName: ${JSON.stringify(p.name)} })'>
            💬 Message Farmer Directly
          </button>
        </div>

        <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:14px;">
          <span class="badge ${isOut ? "badge-danger" : "badge-success"}">${isOut ? "Out of Stock" : `Available: ${p.quantity} ${escapeHtml(p.unit)}`}</span>
        </div>

        <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap;">
          <input type="number" id="detail-qty" class="form-control" style="width:110px;" value="1" min="0.5" step="0.5" max="${p.quantity}" ${isOut ? "disabled" : ""}>
          <button type="button" class="btn btn-primary btn-lg" id="detail-add-cart-btn" ${isOut ? "disabled" : ""}>
            🛒 Add to Cart
          </button>
        </div>
      </div>
    `;

    const addBtn = document.getElementById("detail-add-cart-btn");
    if (addBtn) {
      addBtn.addEventListener("click", () => {
        const qty = parseFloat(document.getElementById("detail-qty").value) || 1;
        addToCartAction(p.id, qty);
      });
    }

    await loadAiRecommendations("detail-rec-grid", "detail-rec-reason", p.id, 4);
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}
