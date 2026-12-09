/**
 * Customer Shopping Cart and Checkout flow.
 */

document.addEventListener("DOMContentLoaded", async () => {
  const user = await requireRole("customer", "/pages/auth/customer-login.html");
  if (!user) return;

  // Prefill customer address & phone
  document.getElementById("co-address").value = user.address || "";
  document.getElementById("co-phone").value = user.phone || "";

  await loadCart();
  bindCheckoutForm();
});

async function loadCart() {
  const tbody = document.getElementById("cart-items-tbody");
  try {
    const data = await apiFetch("/api/cart");
    const cart = data.cart;

    document.getElementById("cart-subtotal").textContent = formatCurrency(cart.subtotal);
    document.getElementById("cart-delivery-fee").textContent = formatCurrency(cart.delivery_fee);
    document.getElementById("cart-total").textContent = formatCurrency(cart.total);

    const placeBtn = document.getElementById("place-order-btn");
    if (!cart.items.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">Your shopping cart is empty. <a href="/pages/customer/marketplace.html">Browse Marketplace</a></td></tr>`;
      placeBtn.disabled = true;
      return;
    }

    placeBtn.disabled = false;
    tbody.innerHTML = cart.items
      .map(
        (item) => `
      <tr>
        <td>
          <div style="display:flex;align-items:center;gap:10px;">
            <img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.name)}" style="width:48px;height:48px;border-radius:8px;object-fit:cover;">
            <div>
              <strong>${escapeHtml(item.name)}</strong><br>
              <small class="text-muted">${escapeHtml(item.farm_name)} · Max ${item.available_quantity} ${escapeHtml(item.unit)}</small>
            </div>
          </div>
        </td>
        <td>${formatCurrency(item.price)} / ${escapeHtml(item.unit)}</td>
        <td>
          <div style="display:flex;align-items:center;gap:6px;">
            <input type="number" class="form-control" style="width:82px;padding:6px 8px;" value="${item.quantity}" min="0.5" step="0.5" max="${item.available_quantity}" id="qty-input-${item.cart_item_id}">
            <button type="button" class="btn btn-secondary btn-sm" onclick="updateCartQty(${item.cart_item_id})">Update</button>
          </div>
        </td>
        <td><strong>${formatCurrency(item.subtotal)}</strong></td>
        <td><button type="button" class="btn btn-outline-danger btn-sm" onclick="removeCartItem(${item.cart_item_id})">✕</button></td>
      </tr>
    `
      )
      .join("");
  } catch (err) {
    showAlert("cart-alert", err.message, "error");
  }
}

async function updateCartQty(cartItemId) {
  const input = document.getElementById(`qty-input-${cartItemId}`);
  const qty = parseFloat(input.value);
  try {
    const data = await apiFetch(`/api/cart/items/${cartItemId}`, {
      method: "PUT",
      body: { quantity: qty },
    });
    showToast(data.message);
    await loadCart();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function removeCartItem(cartItemId) {
  try {
    await apiFetch(`/api/cart/items/${cartItemId}`, { method: "DELETE" });
    showToast("Item removed from cart.");
    await loadCart();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function bindCheckoutForm() {
  const form = document.getElementById("checkout-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("place-order-btn");
    btn.disabled = true;
    try {
      const payload = {
        shipping_address: document.getElementById("co-address").value,
        contact_phone: document.getElementById("co-phone").value,
        payment_method: document.getElementById("co-payment").value,
        notes: document.getElementById("co-notes").value,
      };
      const data = await apiFetch("/api/orders", { method: "POST", body: payload });
      showToast(data.message);
      window.location.href = `/pages/customer/orders.html?placed=${encodeURIComponent(data.order.order_number)}`;
    } catch (err) {
      showAlert("cart-alert", err.message, "error");
      btn.disabled = false;
    }
  });
}
