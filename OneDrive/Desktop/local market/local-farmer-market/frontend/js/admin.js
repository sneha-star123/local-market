/**
 * Admin Panel JavaScript across all 11 Admin Management pages.
 */

document.addEventListener("DOMContentLoaded", async () => {
  const user = await requireRole("admin", "/pages/auth/admin-login.html");
  if (!user) return;

  const page = document.body.dataset.page;
  if (page === "admin-dashboard") await initAdminDashboard();
  else if (page === "admin-farmers") await initAdminFarmers();
  else if (page === "admin-customers") await initAdminCustomers();
  else if (page === "admin-products") await initAdminProducts();
  else if (page === "admin-categories") await initAdminCategories();
  else if (page === "admin-orders") await initAdminOrders();
  else if (page === "admin-deliveries") await initAdminDeliveries();
  else if (page === "admin-approvals") await initAdminApprovals();
  else if (page === "admin-reports") await initAdminReports();
  else if (page === "admin-profile") await initAdminProfile();
  else if (page === "admin-settings") await initAdminSettings();
});

async function initAdminDashboard() {
  try {
    const data = await apiFetch("/api/admin/dashboard");
    const s = data.stats;
    document.getElementById("kpi-farmers").textContent = s.total_farmers;
    document.getElementById("kpi-customers").textContent = s.total_customers;
    document.getElementById("kpi-products").textContent = s.total_products;
    document.getElementById("kpi-orders").textContent = s.total_orders;
    document.getElementById("kpi-sales").textContent = formatCurrency(s.total_sales);
    document.getElementById("kpi-pending").textContent = s.pending_approvals;

    // Monthly Sales Chart
    const salesBox = document.getElementById("monthly-sales-chart");
    const maxSales = Math.max(1, ...data.monthly_sales.map((m) => Number(m.sales || 0)));
    salesBox.innerHTML = data.monthly_sales.length
      ? data.monthly_sales
          .map((m) => {
            const pct = Math.round((Number(m.sales) / maxSales) * 100);
            return `<div class="chart-bar-row">
              <span>${escapeHtml(m.month)}</span>
              <div class="chart-bar-track"><div class="chart-bar-fill" style="width:${pct}%"></div></div>
              <strong>${formatCurrency(m.sales)}</strong>
            </div>`;
          })
          .join("")
      : `<p class="text-muted">No monthly sales data yet.</p>`;

    // Product Category Chart
    const catBox = document.getElementById("category-chart");
    const maxCount = Math.max(1, ...data.category_chart.map((c) => Number(c.product_count || 0)));
    catBox.innerHTML = data.category_chart
      .map((c) => {
        const pct = Math.round((Number(c.product_count) / maxCount) * 100);
        return `<div class="chart-bar-row">
          <span>${escapeHtml(c.category)}</span>
          <div class="chart-bar-track"><div class="chart-bar-fill" style="width:${pct}%"></div></div>
          <strong>${c.product_count} items</strong>
        </div>`;
      })
      .join("");

    // Recent Orders
    document.getElementById("recent-orders-tbody").innerHTML = data.recent_orders.length
      ? data.recent_orders
          .map(
            (o) => `<tr>
            <td><strong>${escapeHtml(o.order_number)}</strong></td>
            <td>${escapeHtml(o.customer_name)}</td>
            <td>${formatCurrency(o.total_amount)}</td>
            <td>${statusBadgeHtml(o.status)}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="4" class="empty-state">No orders yet.</td></tr>`;

    // Recent Registrations
    document.getElementById("recent-regs-tbody").innerHTML = data.recent_registrations.length
      ? data.recent_registrations
          .map(
            (u) => `<tr>
            <td><strong>${escapeHtml(u.full_name)}</strong></td>
            <td style="text-transform:capitalize;">${escapeHtml(u.role)}</td>
            <td>${escapeHtml(u.email)}</td>
            <td>${statusBadgeHtml(u.is_active ? "active" : "inactive")}</td>
          </tr>`
          )
          .join("")
      : `<tr><td colspan="4" class="empty-state">No registrations yet.</td></tr>`;
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initAdminFarmers() {
  await loadAdminFarmers();
  document.getElementById("farmer-filter-btn").addEventListener("click", loadAdminFarmers);
}

async function loadAdminFarmers() {
  const search = document.getElementById("farmer-search").value.trim();
  const status = document.getElementById("farmer-approval-filter").value;
  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (status) qs.set("approval_status", status);

  const data = await apiFetch(`/api/admin/farmers?${qs.toString()}`);
  const tbody = document.getElementById("farmers-tbody");
  tbody.innerHTML = data.farmers.length
    ? data.farmers
        .map(
          (f) => `<tr>
          <td><strong>${escapeHtml(f.full_name)}</strong><br><small class="text-muted">${escapeHtml(f.email)}</small></td>
          <td>${escapeHtml(f.farm_name)}</td>
          <td>${escapeHtml(f.farm_location)}</td>
          <td>${f.product_count}</td>
          <td>${statusBadgeHtml(f.approval_status)}</td>
          <td>${statusBadgeHtml(f.is_active ? "active" : "inactive")}</td>
          <td>
            <div class="action-btn-group">
              <button type="button" class="btn btn-secondary btn-sm" onclick="toggleUserActive(${f.user_id}, ${!f.is_active}, loadAdminFarmers)">
                ${f.is_active ? "Deactivate" : "Activate"}
              </button>
            </div>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="empty-state">No farmers matched.</td></tr>`;
}

async function initAdminCustomers() {
  await loadAdminCustomers();
  document.getElementById("customer-search-btn").addEventListener("click", loadAdminCustomers);
}

async function loadAdminCustomers() {
  const search = document.getElementById("customer-search").value.trim();
  const data = await apiFetch(`/api/admin/customers${search ? `?search=${encodeURIComponent(search)}` : ""}`);
  const tbody = document.getElementById("customers-tbody");
  tbody.innerHTML = data.customers.length
    ? data.customers
        .map(
          (c) => `<tr>
          <td><strong>${escapeHtml(c.full_name)}</strong></td>
          <td>${escapeHtml(c.email)}</td>
          <td>${escapeHtml(c.city || "-")}</td>
          <td>${c.order_count}</td>
          <td>${formatCurrency(c.total_spent)}</td>
          <td>${statusBadgeHtml(c.is_active ? "active" : "inactive")}</td>
          <td>
            <button type="button" class="btn btn-secondary btn-sm" onclick="toggleUserActive(${c.user_id}, ${!c.is_active}, loadAdminCustomers)">
              ${c.is_active ? "Deactivate" : "Activate"}
            </button>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="empty-state">No customers matched.</td></tr>`;
}

async function toggleUserActive(userId, nextState, refreshFn) {
  try {
    const res = await apiFetch(`/api/admin/users/${userId}/status`, {
      method: "PUT",
      body: { is_active: nextState },
    });
    showToast(res.message);
    await refreshFn();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initAdminApprovals() {
  await loadApprovalsTable();
}

async function loadApprovalsTable() {
  const data = await apiFetch("/api/admin/farmers");
  const tbody = document.getElementById("approvals-tbody");
  tbody.innerHTML = data.farmers.length
    ? data.farmers
        .map(
          (f) => `<tr>
          <td><strong>${escapeHtml(f.full_name)}</strong></td>
          <td>${escapeHtml(f.email)}</td>
          <td>${escapeHtml(f.farm_name)}</td>
          <td>${escapeHtml(f.farm_location)}</td>
          <td>${escapeHtml(f.farming_type)}</td>
          <td>${statusBadgeHtml(f.approval_status)}</td>
          <td>
            <div class="action-btn-group">
              <button type="button" class="btn btn-primary btn-sm" onclick="decideFarmerApproval(${f.id}, 'approved')">Approve</button>
              <button type="button" class="btn btn-outline-danger btn-sm" onclick="decideFarmerApproval(${f.id}, 'rejected')">Reject</button>
            </div>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="empty-state">No farmer applications found.</td></tr>`;
}

async function decideFarmerApproval(farmerId, status) {
  try {
    const res = await apiFetch(`/api/admin/farmers/${farmerId}/approval`, {
      method: "PUT",
      body: { status },
    });
    showToast(res.message);
    await loadApprovalsTable();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initAdminProducts() {
  const modal = document.getElementById("product-modal");
  document.getElementById("open-add-product-modal").addEventListener("click", () => openAdminProductModal());
  document.getElementById("close-product-modal").addEventListener("click", () => modal.classList.remove("open"));
  document.getElementById("admin-product-search-btn").addEventListener("click", loadAdminProducts);

  // Load farmers and categories into modal selects
  const [fData, cData] = await Promise.all([apiFetch("/api/admin/farmers"), apiFetch("/api/admin/categories")]);
  document.getElementById("mp-farmer").innerHTML = fData.farmers
    .map((f) => `<option value="${f.id}">${escapeHtml(f.farm_name)} (${escapeHtml(f.full_name)})</option>`)
    .join("");
  document.getElementById("mp-category").innerHTML = cData.categories
    .map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`)
    .join("");

  document.getElementById("admin-product-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pid = document.getElementById("mp-id").value;
    const fd = new FormData();
    fd.append("farmer_id", document.getElementById("mp-farmer").value);
    fd.append("name", document.getElementById("mp-name").value);
    fd.append("category_id", document.getElementById("mp-category").value);
    fd.append("price", document.getElementById("mp-price").value);
    fd.append("quantity", document.getElementById("mp-quantity").value);
    fd.append("unit", document.getElementById("mp-unit").value);
    fd.append("availability_status", document.getElementById("mp-status").value);
    fd.append("image_url", document.getElementById("mp-image-url").value);
    fd.append("description", document.getElementById("mp-desc").value);
    fd.append("is_featured", document.getElementById("mp-featured").checked ? "1" : "0");
    const file = document.getElementById("mp-image-file").files[0];
    if (file) fd.append("image", file);

    try {
      const url = pid ? `/api/products/${pid}` : "/api/products";
      const method = pid ? "PUT" : "POST";
      const res = await apiFetch(url, { method, body: fd });
      showToast(res.message);
      modal.classList.remove("open");
      await loadAdminProducts();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  await loadAdminProducts();
}

async function loadAdminProducts() {
  const search = document.getElementById("admin-product-search").value.trim();
  const data = await apiFetch(`/api/products?all=true${search ? `&search=${encodeURIComponent(search)}` : ""}`);
  const tbody = document.getElementById("admin-products-tbody");
  tbody.innerHTML = data.products.length
    ? data.products
        .map(
          (p) => `<tr>
          <td><strong>${escapeHtml(p.name)}</strong></td>
          <td>${escapeHtml(p.category_name)}</td>
          <td>${escapeHtml(p.farm_name)}</td>
          <td>${formatCurrency(p.price)} / ${escapeHtml(p.unit)}</td>
          <td>${p.quantity}</td>
          <td>${statusBadgeHtml(p.availability_status)}</td>
          <td>
            <div class="action-btn-group">
              <button type="button" class="btn btn-secondary btn-sm" onclick="editAdminProduct(${p.id})">Edit</button>
              <button type="button" class="btn btn-outline-danger btn-sm" onclick="deleteAdminProduct(${p.id})">Delete</button>
            </div>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="7" class="empty-state">No products found.</td></tr>`;
}

function openAdminProductModal(p = null) {
  document.getElementById("product-modal-title").textContent = p ? "Edit Product" : "Add Product";
  document.getElementById("mp-id").value = p ? p.id : "";
  if (p) {
    document.getElementById("mp-farmer").value = p.farmer_id;
    document.getElementById("mp-name").value = p.name;
    document.getElementById("mp-category").value = p.category_id;
    document.getElementById("mp-price").value = p.price;
    document.getElementById("mp-quantity").value = p.quantity;
    document.getElementById("mp-unit").value = p.unit;
    document.getElementById("mp-status").value = p.availability_status;
    document.getElementById("mp-image-url").value = p.image_url;
    document.getElementById("mp-desc").value = p.description;
    document.getElementById("mp-featured").checked = Boolean(p.is_featured);
  } else {
    document.getElementById("admin-product-form").reset();
    document.getElementById("mp-image-url").value = "/images/products/default-product.svg";
  }
  document.getElementById("product-modal").classList.add("open");
}

async function editAdminProduct(id) {
  const data = await apiFetch(`/api/products/${id}`);
  openAdminProductModal(data.product);
}

async function deleteAdminProduct(id) {
  if (!confirm("Delete this product?")) return;
  try {
    const res = await apiFetch(`/api/products/${id}`, { method: "DELETE" });
    showToast(res.message);
    await loadAdminProducts();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initAdminCategories() {
  await loadAdminCategories();
  document.getElementById("cat-reset-btn").addEventListener("click", () => {
    document.getElementById("cat-id").value = "";
    document.getElementById("category-form").reset();
  });

  document.getElementById("category-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("cat-id").value;
    const payload = {
      name: document.getElementById("cat-name").value,
      icon: document.getElementById("cat-icon").value,
      description: document.getElementById("cat-desc").value,
      is_active: true,
    };
    try {
      const res = await apiFetch(id ? `/api/admin/categories/${id}` : "/api/admin/categories", {
        method: id ? "PUT" : "POST",
        body: payload,
      });
      showToast(res.message);
      document.getElementById("cat-id").value = "";
      document.getElementById("category-form").reset();
      await loadAdminCategories();
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}

async function loadAdminCategories() {
  const data = await apiFetch("/api/admin/categories");
  const tbody = document.getElementById("categories-tbody");
  tbody.innerHTML = data.categories
    .map(
      (c) => `<tr>
      <td>${escapeHtml(c.icon)}</td>
      <td><strong>${escapeHtml(c.name)}</strong></td>
      <td>${c.product_count}</td>
      <td>
        <div class="action-btn-group">
          <button type="button" class="btn btn-secondary btn-sm" onclick='fillCategoryForm(${JSON.stringify(c)})'>Edit</button>
          <button type="button" class="btn btn-outline-danger btn-sm" onclick="deleteCategory(${c.id})">Delete</button>
        </div>
      </td>
    </tr>`
    )
    .join("");
}

function fillCategoryForm(c) {
  document.getElementById("cat-id").value = c.id;
  document.getElementById("cat-name").value = c.name;
  document.getElementById("cat-icon").value = c.icon;
  document.getElementById("cat-desc").value = c.description;
}

async function deleteCategory(id) {
  if (!confirm("Delete this category?")) return;
  try {
    const res = await apiFetch(`/api/admin/categories/${id}`, { method: "DELETE" });
    showToast(res.message);
    await loadAdminCategories();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initAdminOrders() {
  await loadAdminOrders();
  document.getElementById("order-filter-btn").addEventListener("click", loadAdminOrders);
}

async function loadAdminOrders() {
  const search = document.getElementById("order-search").value.trim();
  const status = document.getElementById("order-status-filter").value;
  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (status) qs.set("status", status);

  const data = await apiFetch(`/api/admin/orders?${qs.toString()}`);
  const statuses = ["Pending", "Confirmed", "Processing", "Shipped", "Out for Delivery", "Delivered", "Cancelled"];
  const tbody = document.getElementById("admin-orders-tbody");
  tbody.innerHTML = data.orders.length
    ? data.orders
        .map(
          (o) => `<tr>
          <td><strong>${escapeHtml(o.order_number)}</strong><br><small class="text-muted">${escapeHtml(o.created_at)}</small></td>
          <td>${escapeHtml(o.customer_name)}<br><small class="text-muted">${escapeHtml(o.customer_email)}</small></td>
          <td>${o.item_count}</td>
          <td><strong>${formatCurrency(o.total_amount)}</strong></td>
          <td>${statusBadgeHtml(o.status)}</td>
          <td>
            <div style="display:flex;gap:6px;">
              <select class="form-control" style="padding:6px 8px;width:155px;" id="ao-status-${o.id}">
                ${statuses.map((s) => `<option ${o.status === s ? "selected" : ""}>${s}</option>`).join("")}
              </select>
              <button type="button" class="btn btn-primary btn-sm" onclick="updateAdminOrder(${o.id})">Save</button>
            </div>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="6" class="empty-state">No orders found.</td></tr>`;
}

async function updateAdminOrder(orderId) {
  const status = document.getElementById(`ao-status-${orderId}`).value;
  try {
    const res = await apiFetch(`/api/orders/${orderId}/status`, { method: "PUT", body: { status } });
    showToast(res.message);
    await loadAdminOrders();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initAdminDeliveries() {
  const modal = document.getElementById("delivery-modal");
  document.getElementById("close-delivery-modal").addEventListener("click", () => modal.classList.remove("open"));
  document.getElementById("delivery-filter-btn").addEventListener("click", loadAdminDeliveries);

  document.getElementById("delivery-update-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("del-id").value;
    try {
      const res = await apiFetch(`/api/deliveries/${id}`, {
        method: "PUT",
        body: {
          delivery_status: document.getElementById("del-status").value,
          driver_name: document.getElementById("del-driver").value,
          driver_phone: document.getElementById("del-phone").value,
          estimated_delivery: document.getElementById("del-eta").value,
          delivery_notes: document.getElementById("del-notes").value,
        },
      });
      showToast(res.message);
      modal.classList.remove("open");
      await loadAdminDeliveries();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  await loadAdminDeliveries();
}

async function loadAdminDeliveries() {
  const search = document.getElementById("delivery-search").value.trim();
  const status = document.getElementById("delivery-status-filter").value;
  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (status) qs.set("status", status);

  const data = await apiFetch(`/api/deliveries?${qs.toString()}`);
  const tbody = document.getElementById("deliveries-tbody");
  tbody.innerHTML = data.deliveries.length
    ? data.deliveries
        .map(
          (d) => `<tr>
          <td><strong>${escapeHtml(d.tracking_number)}</strong></td>
          <td>${escapeHtml(d.order_number)}</td>
          <td>${escapeHtml(d.customer_name)}<br><small class="text-muted">${escapeHtml(d.shipping_address)}</small></td>
          <td>${escapeHtml(d.driver_name)}<br><small class="text-muted">ETA: ${escapeHtml(d.estimated_delivery || "TBD")}</small></td>
          <td>${statusBadgeHtml(d.delivery_status)}</td>
          <td><button type="button" class="btn btn-secondary btn-sm" onclick='openDeliveryModal(${JSON.stringify(d)})'>Manage</button></td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="6" class="empty-state">No delivery records found.</td></tr>`;
}

function openDeliveryModal(d) {
  document.getElementById("del-id").value = d.id;
  document.getElementById("del-status").value = d.delivery_status;
  document.getElementById("del-driver").value = d.driver_name || "";
  document.getElementById("del-phone").value = d.driver_phone || "";
  document.getElementById("del-eta").value = d.estimated_delivery || "";
  document.getElementById("del-notes").value = d.delivery_notes || "";
  document.getElementById("delivery-modal").classList.add("open");
}

async function initAdminReports() {
  const data = await apiFetch("/api/admin/reports");
  document.getElementById("top-products-tbody").innerHTML = data.top_products.length
    ? data.top_products.map((p) => `<tr><td>${escapeHtml(p.product_name)}</td><td>${p.units_sold}</td><td>${formatCurrency(p.total_revenue)}</td></tr>`).join("")
    : `<tr><td colspan="3" class="empty-state">No sales yet.</td></tr>`;

  document.getElementById("top-farmers-tbody").innerHTML = data.top_farmers.length
    ? data.top_farmers.map((f) => `<tr><td>${escapeHtml(f.farm_name)}</td><td>${f.orders_fulfilled}</td><td>${formatCurrency(f.total_sales)}</td></tr>`).join("")
    : `<tr><td colspan="3" class="empty-state">No farmer sales yet.</td></tr>`;

  document.getElementById("status-breakdown-tbody").innerHTML = data.status_breakdown.length
    ? data.status_breakdown.map((s) => `<tr><td>${statusBadgeHtml(s.status)}</td><td>${s.count}</td><td>${formatCurrency(s.amount)}</td></tr>`).join("")
    : `<tr><td colspan="3" class="empty-state">No orders yet.</td></tr>`;

  document.getElementById("contact-messages-tbody").innerHTML = data.contact_messages.length
    ? data.contact_messages
        .map(
          (m) => `<tr>
          <td>${escapeHtml(m.name)}</td>
          <td>${escapeHtml(m.email)}</td>
          <td><strong>${escapeHtml(m.subject)}</strong></td>
          <td>${escapeHtml(m.message)}</td>
          <td>${statusBadgeHtml(m.status)}</td>
          <td><button type="button" class="btn btn-secondary btn-sm" onclick="markMessageResolved(${m.id})">Resolve</button></td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="6" class="empty-state">No contact messages yet.</td></tr>`;

  const exportBtn = document.getElementById("export-admin-sales-csv");
  if (exportBtn) {
    exportBtn.addEventListener("click", () => {
      const rows = [["Product", "Units Sold", "Total Revenue"]];
      (data.top_products || []).forEach((p) => rows.push([p.product_name, p.units_sold, p.total_revenue]));
      rows.push([]);
      rows.push(["Farm", "Orders Fulfilled", "Total Sales"]);
      (data.top_farmers || []).forEach((f) => rows.push([f.farm_name, f.orders_fulfilled, f.total_sales]));
      const csv = rows.map((row) => row.map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`).join(",")).join("\n");
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = "admin-sales-analytics.csv";
      link.click();
    });
  }

  const compBody = document.getElementById("admin-price-comparison-tbody");
  if (compBody) {
    const compRes = await apiFetch("/api/ai/price-comparison");
    const items = compRes.comparison.items || [];
    compBody.innerHTML = items.length
      ? items
          .map((i) => {
            const sign = i.diff_amount >= 0 ? "+" : "";
            return `<tr>
              <td><strong>${escapeHtml(i.product_name)}</strong></td>
              <td>${escapeHtml(i.farm_name)}</td>
              <td>${formatCurrency(i.current_price)} / ${escapeHtml(i.unit)}</td>
              <td><strong>${formatCurrency(i.predicted_price)}</strong> / ${escapeHtml(i.unit)}</td>
              <td>${sign}${formatCurrency(i.diff_amount)} (${sign}${i.diff_percent}%)</td>
              <td><span class="badge ${i.diff_percent >= 6 ? "badge-warning" : "badge-success"}">${escapeHtml(i.market_status)}</span></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="6" class="empty-state">No crop price benchmarks yet.</td></tr>`;
  }
}

async function markMessageResolved(id) {
  await apiFetch(`/api/admin/contact-messages/${id}`, { method: "PUT", body: { status: "resolved" } });
  showToast("Message marked resolved.");
  await initAdminReports();
}

async function initAdminProfile() {
  const data = await apiFetch("/api/admin/profile");
  const p = data.profile;
  document.getElementById("ap-name").value = p.full_name || "";
  document.getElementById("ap-email").value = p.email || "";
  document.getElementById("ap-phone").value = p.phone || "";
  document.getElementById("ap-address").value = p.address || "";

  document.getElementById("admin-profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/api/admin/profile", {
        method: "PUT",
        body: {
          full_name: document.getElementById("ap-name").value,
          phone: document.getElementById("ap-phone").value,
          address: document.getElementById("ap-address").value,
          new_password: document.getElementById("ap-password").value,
        },
      });
      showAlert("profile-alert", res.message, "success");
      showToast(res.message);
      document.getElementById("ap-password").value = "";
    } catch (err) {
      showAlert("profile-alert", err.message, "error");
    }
  });
}

async function initAdminSettings() {
  const data = await apiFetch("/api/admin/settings");
  const s = data.settings;
  document.getElementById("set-site-name").value = s.site_name || "Local Farmer Market";
  document.getElementById("set-support-email").value = s.support_email || "";
  document.getElementById("set-support-phone").value = s.support_phone || "";
  document.getElementById("set-delivery-fee").value = s.delivery_fee || "0.00";
  document.getElementById("set-currency").value = s.currency_symbol || "$";

  document.getElementById("admin-settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await apiFetch("/api/admin/settings", {
        method: "PUT",
        body: {
          site_name: document.getElementById("set-site-name").value,
          support_email: document.getElementById("set-support-email").value,
          support_phone: document.getElementById("set-support-phone").value,
          delivery_fee: document.getElementById("set-delivery-fee").value,
          currency_symbol: document.getElementById("set-currency").value,
        },
      });
      showToast(res.message);
    } catch (err) {
      showToast(err.message, "error");
    }
  });
}
