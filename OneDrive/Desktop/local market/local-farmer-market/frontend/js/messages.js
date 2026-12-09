/**
 * Direct Farmer-to-Customer Connection: Modal helper + Farmer/Customer Inbox pages.
 */

document.addEventListener("DOMContentLoaded", async () => {
  const page = document.body.dataset.page;
  if (page === "farmer-messages") {
    const user = await requireRole("farmer", "/pages/auth/farmer-login.html");
    if (!user) return;
    await initFarmerMessagesPage();
  } else if (page === "customer-messages") {
    const user = await requireRole("customer", "/pages/auth/customer-login.html");
    if (!user) return;
    await initCustomerMessagesPage(user);
  }
});

function openDirectFarmerModal({ farmerId, farmName, farmerName, productId = null, productName = "" }) {
  const modal = document.getElementById("direct-farmer-modal");
  if (!modal) return;
  document.getElementById("dfm-farmer-id").value = farmerId;
  document.getElementById("dfm-product-id").value = productId || "";
  document.getElementById("dfm-farm-title").textContent = `${farmName} (${farmerName || "Verified Grower"})`;
  document.getElementById("dfm-subject").value = productName ? `Inquiry about ${productName}` : "Direct Farm Inquiry";
  document.getElementById("dfm-alert").innerHTML = "";
  modal.classList.add("open");
}

function closeDirectFarmerModal() {
  const modal = document.getElementById("direct-farmer-modal");
  if (modal) modal.classList.remove("open");
}

async function bindDirectFarmerModal() {
  const form = document.getElementById("direct-farmer-form");
  if (!form) return;

  const user = await getCurrentUser();
  if (user) {
    const nameInput = document.getElementById("dfm-name");
    const emailInput = document.getElementById("dfm-email");
    const phoneInput = document.getElementById("dfm-phone");
    if (nameInput && !nameInput.value) nameInput.value = user.full_name || "";
    if (emailInput && !emailInput.value) emailInput.value = user.email || "";
    if (phoneInput && !phoneInput.value) phoneInput.value = user.phone || "";
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("dfm-submit-btn");
    btn.disabled = true;
    try {
      const payload = {
        farmer_id: Number(document.getElementById("dfm-farmer-id").value),
        product_id: document.getElementById("dfm-product-id").value || null,
        sender_name: document.getElementById("dfm-name").value,
        sender_email: document.getElementById("dfm-email").value,
        sender_phone: document.getElementById("dfm-phone").value,
        subject: document.getElementById("dfm-subject").value,
        message: document.getElementById("dfm-message").value,
      };
      const res = await apiFetch("/api/messages/farmer", { method: "POST", body: payload });
      showToast(res.message);
      showAlert("dfm-alert", res.message, "success");
      form.reset();
      setTimeout(closeDirectFarmerModal, 1100);
    } catch (err) {
      showAlert("dfm-alert", err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
}

async function initFarmerMessagesPage() {
  await loadFarmerInbox();
  const refreshBtn = document.getElementById("refresh-farmer-msgs-btn");
  if (refreshBtn) refreshBtn.addEventListener("click", loadFarmerInbox);
}

async function loadFarmerInbox() {
  const box = document.getElementById("farmer-messages-list");
  if (!box) return;
  try {
    const data = await apiFetch("/api/messages/farmer");
    const msgs = data.messages || [];
    if (!msgs.length) {
      box.innerHTML = `<div class="card"><div class="empty-state">No direct customer inquiries yet.</div></div>`;
      return;
    }
    box.innerHTML = msgs
      .map(
        (m) => `
      <div class="message-thread-card">
        <div class="d-flex justify-content-between align-items-start flex-wrap gap-2 mb-2">
          <div>
            <h4 class="mb-1" style="font-size:1.05rem;">${escapeHtml(m.subject)}</h4>
            <div class="small text-muted">
              From: <strong>${escapeHtml(m.sender_name)}</strong> (${escapeHtml(m.sender_email)}${m.sender_phone ? ` · ${escapeHtml(m.sender_phone)}` : ""})
              ${m.product_name ? ` · Product: <strong>${escapeHtml(m.product_name)}</strong>` : ""}
            </div>
          </div>
          <span class="badge ${m.status === "replied" ? "badge-success" : "badge-warning"}">${escapeHtml(m.status)}</span>
        </div>
        <p class="mb-2">${escapeHtml(m.message)}</p>
        ${
          m.farmer_reply
            ? `<div class="message-reply-box">
                 <strong class="small d-block mb-1" style="color:var(--primary-dark);">Your Reply:</strong>
                 <p class="mb-0 small">${escapeHtml(m.farmer_reply)}</p>
               </div>`
            : `<div class="mt-3">
                 <div class="input-group">
                   <input type="text" id="reply-input-${m.id}" class="form-control" placeholder="Write your direct reply to ${escapeHtml(m.sender_name)}...">
                   <button type="button" class="btn btn-primary btn-sm" onclick="sendFarmerReply(${m.id})">Send Reply</button>
                 </div>
               </div>`
        }
      </div>
    `
      )
      .join("");
  } catch (err) {
    box.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

async function sendFarmerReply(messageId) {
  const input = document.getElementById(`reply-input-${messageId}`);
  const reply = input ? input.value.trim() : "";
  if (reply.length < 2) return showToast("Please type a reply message.", "warning");
  try {
    const res = await apiFetch(`/api/messages/${messageId}/reply`, {
      method: "PUT",
      body: { reply },
    });
    showToast(res.message);
    await loadFarmerInbox();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function initCustomerMessagesPage(user) {
  try {
    const farmersRes = await apiFetch("/api/farmer/public");
    const sel = document.getElementById("cm-farmer-id");
    if (sel) {
      sel.innerHTML = (farmersRes.farmers || [])
        .map((f) => `<option value="${f.id}">${escapeHtml(f.farm_name)} — ${escapeHtml(f.full_name)} (${escapeHtml(f.farm_location)})</option>`)
        .join("");
    }
  } catch (err) {
    showToast(err.message, "error");
  }

  document.getElementById("customer-send-farmer-msg-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const payload = {
        farmer_id: Number(document.getElementById("cm-farmer-id").value),
        sender_name: user.full_name,
        sender_email: user.email,
        sender_phone: user.phone || "",
        subject: document.getElementById("cm-subject").value,
        message: document.getElementById("cm-message").value,
      };
      const res = await apiFetch("/api/messages/farmer", { method: "POST", body: payload });
      showToast(res.message);
      showAlert("cust-msg-alert", res.message, "success");
      document.getElementById("customer-send-farmer-msg-form").reset();
      await loadCustomerMessages();
    } catch (err) {
      showAlert("cust-msg-alert", err.message, "error");
    }
  });

  document.getElementById("refresh-cust-msgs-btn").addEventListener("click", loadCustomerMessages);
  await loadCustomerMessages();
}

async function loadCustomerMessages() {
  const box = document.getElementById("customer-messages-list");
  if (!box) return;
  try {
    const data = await apiFetch("/api/messages/customer");
    const msgs = data.messages || [];
    if (!msgs.length) {
      box.innerHTML = `<div class="card"><div class="empty-state">You have not messaged any farmers yet. Use the form on the left to connect directly!</div></div>`;
      return;
    }
    box.innerHTML = msgs
      .map(
        (m) => `
      <div class="message-thread-card">
        <div class="d-flex justify-content-between align-items-start flex-wrap gap-2 mb-2">
          <div>
            <h4 class="mb-1" style="font-size:1.02rem;">${escapeHtml(m.subject)}</h4>
            <div class="small text-muted">
              To: <strong>${escapeHtml(m.farm_name)}</strong> (${escapeHtml(m.farmer_name)} · 📞 ${escapeHtml(m.farmer_phone || "Available on request")})
              ${m.product_name ? ` · Product: <strong>${escapeHtml(m.product_name)}</strong>` : ""}
            </div>
          </div>
          <span class="badge ${m.status === "replied" ? "badge-success" : "badge-warning"}">${escapeHtml(m.status)}</span>
        </div>
        <p class="mb-2">${escapeHtml(m.message)}</p>
        ${
          m.farmer_reply
            ? `<div class="message-reply-box">
                 <strong class="small d-block mb-1" style="color:var(--primary-dark);">Farmer Reply:</strong>
                 <p class="mb-0 small">${escapeHtml(m.farmer_reply)}</p>
               </div>`
            : `<p class="small text-muted mb-0">⏳ Awaiting response from ${escapeHtml(m.farm_name)}.</p>`
        }
      </div>
    `
      )
      .join("");
  } catch (err) {
    box.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}
