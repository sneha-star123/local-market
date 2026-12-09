/**
 * Customer Orders History and Live Order Tracking page logic.
 */

const TRACKING_STAGES = [
  "Pending",
  "Confirmed",
  "Processing",
  "Shipped",
  "Out for Delivery",
  "Delivered",
];

document.addEventListener("DOMContentLoaded", async () => {
  const user = await requireRole("customer", "/pages/auth/customer-login.html");
  if (!user) return;

  const page = document.body.dataset.page;
  if (page === "customer-orders") {
    initCustomerOrdersPage();
  } else if (page === "customer-tracking") {
    initTrackingPage();
  }
});

async function initCustomerOrdersPage() {
  const params = new URLSearchParams(window.location.search);
  const placedOrder = params.get("placed");
  if (placedOrder) {
    showAlert(
      "order-confirmation-banner",
      `🎉 Order Confirmed! Your unique Order ID is ${placedOrder}. You can track your delivery progress below.`,
      "success"
    );
  }

  const container = document.getElementById("customer-orders-list");
  try {
    const data = await apiFetch("/api/orders/my");
    if (!data.orders.length) {
      container.innerHTML = `<div class="card"><div class="empty-state">You have not placed any orders yet. <a href="/pages/customer/marketplace.html">Start Shopping</a></div></div>`;
      return;
    }

    container.innerHTML = data.orders
      .map(
        (order) => `
      <div class="card" style="margin-bottom:18px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;padding-bottom:12px;border-bottom:1px solid var(--border);margin-bottom:12px;">
          <div>
            <strong style="font-size:1.08rem;">${escapeHtml(order.order_number)}</strong>
            <span class="text-muted" style="margin-left:10px;font-size:0.86rem;">Placed on ${escapeHtml(order.created_at)}</span>
            ${order.tracking_number ? `<div class="text-muted" style="font-size:0.84rem;">Tracking #: <strong>${escapeHtml(order.tracking_number)}</strong></div>` : ""}
          </div>
          <div style="display:flex;align-items:center;gap:12px;">
            ${statusBadgeHtml(order.status)}
            <strong style="font-size:1.1rem;color:var(--primary-dark);">${formatCurrency(order.total_amount)}</strong>
            <a href="/pages/customer/tracking.html?q=${encodeURIComponent(order.order_number)}" class="btn btn-secondary btn-sm">Track Order</a>
          </div>
        </div>
        <div class="table-responsive">
          <table class="data-table">
            <thead><tr><th>Product</th><th>Farm</th><th>Qty</th><th>Unit Price</th><th>Subtotal</th></tr></thead>
            <tbody>
              ${(order.items || [])
                .map(
                  (i) => `
                <tr>
                  <td>${escapeHtml(i.product_name)}</td>
                  <td>${escapeHtml(i.farm_name)}</td>
                  <td>${i.quantity} ${escapeHtml(i.unit)}</td>
                  <td>${formatCurrency(i.unit_price)}</td>
                  <td>${formatCurrency(i.subtotal)}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `
      )
      .join("");
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

async function initTrackingPage() {
  const form = document.getElementById("track-order-form");
  const input = document.getElementById("track-query");
  const params = new URLSearchParams(window.location.search);
  const initialQuery = params.get("q");

  if (initialQuery) {
    input.value = initialQuery;
    await lookupOrderTracking(initialQuery);
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    await lookupOrderTracking(input.value.trim());
  });
}

async function lookupOrderTracking(query) {
  const container = document.getElementById("tracking-result-container");
  try {
    const data = await apiFetch(`/api/deliveries/track/${encodeURIComponent(query)}`);
    const d = data.delivery;
    const order = data.order;
    const isCancelled = d.delivery_status === "Cancelled";
    const currentIndex = TRACKING_STAGES.indexOf(d.delivery_status);

    const stepperHtml = isCancelled
      ? `<div class="alert alert-error">This order was <strong>Cancelled</strong>.</div>`
      : `<div class="tracking-stepper">
          ${TRACKING_STAGES.map((stage, idx) => {
            const cls = idx < currentIndex ? "completed" : idx === currentIndex ? "current" : "";
            return `<div class="track-step ${cls}">${idx + 1}. ${stage}</div>`;
          }).join("")}
        </div>`;

    container.innerHTML = `
      <div class="card">
        <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:12px;">
          <div>
            <h3>Order ${escapeHtml(d.order_number)}</h3>
            <p class="text-muted">Tracking Number: <strong>${escapeHtml(d.tracking_number)}</strong></p>
          </div>
          <div>${statusBadgeHtml(d.delivery_status)}</div>
        </div>
        ${stepperHtml}
        <div class="form-grid-2" style="margin-top:16px;">
          <div>
            <p><strong>Courier / Driver:</strong> ${escapeHtml(d.driver_name)} (${escapeHtml(d.driver_phone)})</p>
            <p><strong>Estimated Delivery:</strong> ${escapeHtml(d.estimated_delivery || "Scheduled")}</p>
            <p><strong>Latest Update:</strong> ${escapeHtml(d.delivery_notes || "")}</p>
          </div>
          <div>
            <p><strong>Shipping Address:</strong> ${escapeHtml(d.shipping_address)}</p>
            <p><strong>Order Total:</strong> ${formatCurrency(order ? order.total_amount : d.total_amount)}</p>
          </div>
        </div>
      </div>
    `;
  } catch (err) {
    container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}
