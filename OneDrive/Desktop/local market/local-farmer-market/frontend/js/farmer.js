/**
 * Farmer Portal JavaScript across all 7 Farmer pages.
 */

document.addEventListener("DOMContentLoaded", async () => {
  const user = await requireRole("farmer", "/pages/auth/farmer-login.html");
  if (!user) return;

  renderApprovalBanner(user);

  const page = document.body.dataset.page;
  if (page === "farmer-dashboard") {
    await initFarmerDashboard();
  } else if (page === "farmer-add-product") {
    await initAddProductPage(user);
  } else if (page === "farmer-products") {
    await initMyProductsPage();
  } else if (page === "farmer-edit-product") {
    await initEditProductPage();
  } else if (page === "farmer-orders") {
    await initFarmerOrdersPage();
  } else if (page === "farmer-sales") {
    await initFarmerSalesPage();
  } else if (page === "farmer-profile") {
    await initFarmerProfilePage();
  }
});

function renderApprovalBanner(user) {
  const banner = document.getElementById("farmer-approval-banner");
  if (!banner) return;
  if (user.approval_status === "pending") {
    banner.innerHTML = `<div class="alert alert-warning">⏳ Your farm registration is currently <strong>Pending Admin Approval</strong>. You can update your profile now; product publishing unlocks once approved.</div>`;
  } else if (user.approval_status === "rejected") {
    banner.innerHTML = `<div class="alert alert-error">❌ Your farm application was rejected. Please contact support or update your profile.</div>`;
  }
}

async function initFarmerDashboard() {
  try {
    const data = await apiFetch("/api/farmer/dashboard");
    document.getElementById("f-kpi-products").textContent = data.stats.total_products;
    document.getElementById("f-kpi-active").textContent = data.stats.active_products;
    document.getElementById("f-kpi-orders").textContent = data.stats.total_orders;
    document.getElementById("f-kpi-revenue").textContent = formatCurrency(data.stats.total_revenue);

    const ordersTbody = document.getElementById("farmer-recent-orders");
    ordersTbody.innerHTML = data.recent_orders.length
      ? data.recent_orders
          .map(
            (o) => `<tr>
            <td><strong>${escapeHtml(o.order_number)}</strong></td>
            <td>${escapeHtml(o.customer_name)}</td>
            <td>${formatCurrency(o.farmer_subtotal)}</td>
            <td>${statusBadgeHtml(o.status)}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="4" class="empty-state">No customer orders yet.</td></tr>`;

    const prodTbody = document.getElementById("farmer-recent-products");
    prodTbody.innerHTML = data.products.length
      ? data.products
          .map(
            (p) => `<tr>
            <td><strong>${escapeHtml(p.name)}</strong></td>
            <td>${formatCurrency(p.price)} / ${escapeHtml(p.unit)}</td>
            <td>${p.quantity}</td>
            <td>${statusBadgeHtml(p.availability_status)}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="4" class="empty-state">No products listed yet.</td></tr>`;
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function populateCategoryDropdown(selectId, selectedId = null) {
  const sel = document.getElementById(selectId);
  if (!sel) return;
  const data = await apiFetch("/api/products/categories");
  sel.innerHTML = data.categories
    .map((c) => `<option value="${c.id}" ${Number(selectedId) === c.id ? "selected" : ""}>${escapeHtml(c.name)}</option>`)
    .join("");
}

function applyPredictedPrice(price) {
  const input = document.getElementById("p-price");
  if (input) {
    input.value = Number(price).toFixed(2);
    showToast(`Applied AI recommended price $${Number(price).toFixed(2)}`);
  }
}

async function initAddProductPage(user) {
  await populateCategoryDropdown("p-category");

  // Image preview on file selection
  const fileInput = document.getElementById("p-image-file");
  const preview = document.getElementById("p-image-preview");
  fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];
    if (file) {
      preview.src = URL.createObjectURL(file);
    }
  });

  // AI Price Prediction button
  document.getElementById("btn-ai-price").addEventListener("click", async () => {
    const name = document.getElementById("p-name").value.trim();
    if (!name) return showToast("Enter a product name first.", "warning");
    const catSelect = document.getElementById("p-category");
    const catName = catSelect.options[catSelect.selectedIndex]?.text || "Fresh Vegetables";
    const out = document.getElementById("ai-price-output");
    out.style.display = "block";
    out.innerHTML = "Analyzing market prices with Gemini AI...";
    try {
      const pred = await requestPricePrediction({
        product_name: name,
        category: catName,
        quantity: parseFloat(document.getElementById("p-quantity").value) || 50,
        unit: document.getElementById("p-unit").value,
        quality_grade: document.getElementById("ai-quality").value,
        location: user.farm_location || "Local Market",
      });
      out.innerHTML = renderPricePredictionHtml(pred);
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
    }
  });

  // AI Demand Prediction button
  document.getElementById("btn-ai-demand").addEventListener("click", async () => {
    const name = document.getElementById("p-name").value.trim();
    if (!name) return showToast("Enter a product name first.", "warning");
    const catSelect = document.getElementById("p-category");
    const catName = catSelect.options[catSelect.selectedIndex]?.text || "Fresh Vegetables";
    const out = document.getElementById("ai-demand-output");
    out.style.display = "block";
    out.innerHTML = "Forecasting demand with Gemini AI...";
    try {
      const pred = await requestDemandPrediction({
        product_name: name,
        category: catName,
        season: "Current Season",
      });
      out.innerHTML = renderDemandPredictionHtml(pred);
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
    }
  });

  // Submit new product (supports multipart image upload)
  document.getElementById("add-product-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const formData = new FormData();
      formData.append("name", document.getElementById("p-name").value);
      formData.append("category_id", document.getElementById("p-category").value);
      formData.append("unit", document.getElementById("p-unit").value);
      formData.append("price", document.getElementById("p-price").value);
      formData.append("quantity", document.getElementById("p-quantity").value);
      formData.append("description", document.getElementById("p-description").value);
      formData.append("image_url", document.getElementById("p-image-url").value);
      if (fileInput.files[0]) {
        formData.append("image", fileInput.files[0]);
      }

      const data = await apiFetch("/api/products", { method: "POST", body: formData });
      showToast(data.message);
      window.location.href = "/pages/farmer/my-products.html";
    } catch (err) {
      showAlert("product-form-alert", err.message, "error");
    }
  });
}

async function initMyProductsPage() {
  await loadFarmerProducts();
  document.getElementById("my-product-search-btn").addEventListener("click", loadFarmerProducts);
}

async function loadFarmerProducts() {
  const search = document.getElementById("my-product-search").value.trim();
  const tbody = document.getElementById("farmer-products-tbody");
  try {
    const data = await apiFetch(`/api/farmer/products${search ? `?search=${encodeURIComponent(search)}` : ""}`);
    if (!data.products.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state">No products found.</td></tr>`;
      return;
    }
    tbody.innerHTML = data.products
      .map(
        (p) => `
      <tr>
        <td><img src="${escapeHtml(p.image_url)}" alt="" style="width:44px;height:44px;border-radius:8px;object-fit:cover;"></td>
        <td><strong>${escapeHtml(p.name)}</strong></td>
        <td>${escapeHtml(p.category_name)}</td>
        <td>${formatCurrency(p.price)} / ${escapeHtml(p.unit)}</td>
        <td>${p.quantity} ${escapeHtml(p.unit)}</td>
        <td>${statusBadgeHtml(p.availability_status)}</td>
        <td>
          <div class="action-btn-group">
            <a href="/pages/farmer/edit-product.html?id=${p.id}" class="btn btn-secondary btn-sm">Edit</a>
            <button type="button" class="btn btn-outline-danger btn-sm" onclick="deleteFarmerProduct(${p.id})">Delete</button>
          </div>
        </td>
      </tr>
    `
      )
      .join("");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function deleteFarmerProduct(productId) {
  if (!confirm("Are you sure you want to delete this product?")) return;
  try {
    const res = await apiFetch(`/api/products/${productId}`, { method: "DELETE" });
    showToast(res.message);
    await loadFarmerProducts();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initEditProductPage() {
  const params = new URLSearchParams(window.location.search);
  const productId = params.get("id");
  if (!productId) {
    showAlert("edit-product-alert", "Missing product ID.", "error");
    return;
  }

  try {
    const data = await apiFetch(`/api/products/${productId}`);
    const p = data.product;
    await populateCategoryDropdown("ep-category", p.category_id);
    document.getElementById("ep-id").value = p.id;
    document.getElementById("ep-name").value = p.name;
    document.getElementById("ep-unit").value = p.unit;
    document.getElementById("ep-price").value = p.price;
    document.getElementById("ep-quantity").value = p.quantity;
    document.getElementById("ep-status").value = p.availability_status;
    document.getElementById("ep-description").value = p.description;
    document.getElementById("ep-image-url").value = p.image_url;
  } catch (err) {
    showAlert("edit-product-alert", err.message, "error");
  }

  document.getElementById("edit-product-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const formData = new FormData();
      formData.append("name", document.getElementById("ep-name").value);
      formData.append("category_id", document.getElementById("ep-category").value);
      formData.append("unit", document.getElementById("ep-unit").value);
      formData.append("price", document.getElementById("ep-price").value);
      formData.append("quantity", document.getElementById("ep-quantity").value);
      formData.append("availability_status", document.getElementById("ep-status").value);
      formData.append("description", document.getElementById("ep-description").value);
      formData.append("image_url", document.getElementById("ep-image-url").value);
      const fileInput = document.getElementById("ep-image-file");
      if (fileInput.files[0]) formData.append("image", fileInput.files[0]);

      const res = await apiFetch(`/api/products/${productId}`, { method: "PUT", body: formData });
      showToast(res.message);
      window.location.href = "/pages/farmer/my-products.html";
    } catch (err) {
      showAlert("edit-product-alert", err.message, "error");
    }
  });
}

async function initFarmerOrdersPage() {
  await loadFarmerOrders();
  document.getElementById("farmer-order-filter-btn").addEventListener("click", loadFarmerOrders);
}

async function loadFarmerOrders() {
  const status = document.getElementById("farmer-order-filter").value;
  const tbody = document.getElementById("farmer-orders-tbody");
  try {
    const data = await apiFetch(`/api/farmer/orders${status ? `?status=${encodeURIComponent(status)}` : ""}`);
    if (!data.orders.length) {
      tbody.innerHTML = `<tr><td colspan="6" class="empty-state">No orders found.</td></tr>`;
      return;
    }

    const statuses = ["Pending", "Confirmed", "Processing", "Shipped", "Out for Delivery", "Delivered", "Cancelled"];
    tbody.innerHTML = data.orders
      .map(
        (o) => `
      <tr>
        <td><strong>${escapeHtml(o.order_number)}</strong><br><small class="text-muted">${escapeHtml(o.created_at)}</small></td>
        <td><strong>${escapeHtml(o.customer_name)}</strong><br><small class="text-muted">${escapeHtml(o.shipping_address)}</small></td>
        <td>${(o.items || []).map((i) => `${escapeHtml(i.product_name)} (${i.quantity} ${escapeHtml(i.unit)})`).join("<br>")}</td>
        <td><strong>${formatCurrency(o.farmer_subtotal)}</strong></td>
        <td>${statusBadgeHtml(o.status)}</td>
        <td>
          <div style="display:flex;gap:6px;align-items:center;">
            <select class="form-control" style="padding:6px 8px;width:155px;" id="fo-status-${o.id}">
              ${statuses.map((s) => `<option ${o.status === s ? "selected" : ""}>${s}</option>`).join("")}
            </select>
            <button type="button" class="btn btn-primary btn-sm" onclick="updateFarmerOrderStatus(${o.id})">Update</button>
          </div>
        </td>
      </tr>
    `
      )
      .join("");
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function updateFarmerOrderStatus(orderId) {
  const status = document.getElementById(`fo-status-${orderId}`).value;
  try {
    const res = await apiFetch(`/api/orders/${orderId}/status`, { method: "PUT", body: { status } });
    showToast(res.message);
    await loadFarmerOrders();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initFarmerSalesPage() {
  try {
    const data = await apiFetch("/api/farmer/sales");
    document.getElementById("sales-total-revenue").textContent = formatCurrency(data.summary.total_revenue);
    document.getElementById("sales-total-units").textContent = data.summary.total_units_sold;
    document.getElementById("sales-total-orders").textContent = data.summary.total_orders;

    const tbody = document.getElementById("sales-by-product-tbody");
    tbody.innerHTML = data.by_product.length
      ? data.by_product
          .map(
            (r) => `<tr>
            <td><strong>${escapeHtml(r.product_name)}</strong></td>
            <td>${r.units_sold}</td>
            <td>${r.order_count}</td>
            <td><strong>${formatCurrency(r.revenue)}</strong></td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="4" class="empty-state">No completed sales recorded yet.</td></tr>`;

    const exportBtn = document.getElementById("export-farmer-sales-csv");
    if (exportBtn) {
      exportBtn.addEventListener("click", () => {
        const rows = [["Product", "Units Sold", "Orders", "Revenue"]];
        (data.by_product || []).forEach((r) => rows.push([r.product_name, r.units_sold, r.order_count, r.revenue]));
        const csv = rows.map((row) => row.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\n");
        const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = "farmer-sales-report.csv";
        link.click();
      });
    }

    const compBody = document.getElementById("farmer-price-comparison-tbody");
    if (compBody) {
      const compRes = await apiFetch("/api/ai/price-comparison");
      const items = compRes.comparison.items || [];
      compBody.innerHTML = items.length
        ? items
            .map((i) => {
              const sign = i.diff_amount >= 0 ? "+" : "";
              return `<tr>
                <td><strong>${escapeHtml(i.product_name)}</strong></td>
                <td>${formatCurrency(i.current_price)} / ${escapeHtml(i.unit)}</td>
                <td><strong>${formatCurrency(i.predicted_price)}</strong> / ${escapeHtml(i.unit)}</td>
                <td>${sign}${formatCurrency(i.diff_amount)} (${sign}${i.diff_percent}%)</td>
                <td><span class="badge ${i.diff_percent >= 6 ? "badge-warning" : "badge-success"}">${escapeHtml(i.market_status)}</span></td>
              </tr>`;
            })
            .join("")
        : `<tr><td colspan="5" class="empty-state">No price comparison data yet.</td></tr>`;
    }
  } catch (err) {
    showToast(err.message, "error");
  }

  const out = document.getElementById("sai-output");
  document.getElementById("sales-ai-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    out.style.display = "block";
    out.innerHTML = "Running Gemini AI demand forecast...";
    try {
      const pred = await requestDemandPrediction({
        product_name: document.getElementById("sai-product").value,
        category: document.getElementById("sai-category").value,
        season: document.getElementById("sai-season").value,
      });
      out.innerHTML = renderDemandPredictionHtml(pred);
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
    }
  });

  document.getElementById("sai-price-btn").addEventListener("click", async () => {
    const name = document.getElementById("sai-product").value.trim();
    if (!name) return showToast("Enter a product name first.", "warning");
    out.style.display = "block";
    out.innerHTML = "Running Gemini AI price prediction...";
    try {
      const pred = await requestPricePrediction({
        product_name: name,
        category: document.getElementById("sai-category").value,
        quantity: 50,
        unit: "kg",
      });
      out.innerHTML = renderPricePredictionHtml(pred);
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
    }
  });
}

async function initFarmerProfilePage() {
  try {
    const data = await apiFetch("/api/farmer/profile");
    const p = data.profile;
    document.getElementById("fp-name").value = p.full_name || "";
    document.getElementById("fp-email").value = p.email || "";
    document.getElementById("fp-phone").value = p.phone || "";
    document.getElementById("fp-farm-name").value = p.farm_name || "";
    document.getElementById("fp-location").value = p.farm_location || "";
    document.getElementById("fp-size").value = p.farm_size || "";
    document.getElementById("fp-type").value = p.farming_type || "";
    document.getElementById("fp-address").value = p.address || "";
    document.getElementById("fp-bio").value = p.bio || "";
  } catch (err) {
    showToast(err.message, "error");
  }

  document.getElementById("farmer-profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/api/farmer/profile", {
        method: "PUT",
        body: {
          full_name: document.getElementById("fp-name").value,
          phone: document.getElementById("fp-phone").value,
          farm_name: document.getElementById("fp-farm-name").value,
          farm_location: document.getElementById("fp-location").value,
          farm_size: document.getElementById("fp-size").value,
          farming_type: document.getElementById("fp-type").value,
          address: document.getElementById("fp-address").value,
          bio: document.getElementById("fp-bio").value,
        },
      });
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
