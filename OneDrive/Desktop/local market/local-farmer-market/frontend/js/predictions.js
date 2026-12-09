/**
 * Google Gemini AI features: Price Prediction, Demand Prediction,
 * Current vs. Predicted Price Comparison, and Product Recommendations.
 */

document.addEventListener("DOMContentLoaded", () => {
  if (document.body.dataset.page === "price-comparison") {
    initPriceComparisonPage();
  }
});

async function requestPricePrediction(payload) {
  const data = await apiFetch("/api/ai/price-prediction", {
    method: "POST",
    body: payload,
  });
  return data.prediction;
}

async function requestPublicCropPricePrediction(payload) {
  const data = await apiFetch("/api/ai/crop-price-predict", {
    method: "POST",
    body: payload,
  });
  return data.prediction;
}

async function requestDemandPrediction(payload) {
  const data = await apiFetch("/api/ai/demand-prediction", {
    method: "POST",
    body: payload,
  });
  return data.prediction;
}

async function loadAiRecommendations(gridId, reasonId, productId = null, limit = 4) {
  const grid = document.getElementById(gridId);
  if (!grid) return;
  try {
    const query = productId ? `?product_id=${productId}&limit=${limit}` : `?limit=${limit}`;
    const data = await apiFetch(`/api/ai/recommendations${query}`);
    const rec = data.recommendations;
    if (reasonId) {
      const reasonEl = document.getElementById(reasonId);
      if (reasonEl) reasonEl.textContent = rec.reason || "Recommended fresh produce for you.";
    }
    if (!rec.products || !rec.products.length) {
      grid.innerHTML = `<div class="empty-state">No recommendations available yet.</div>`;
      return;
    }
    grid.innerHTML = rec.products.map(renderProductCardHtml).join("");
  } catch (err) {
    grid.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
  }
}

function renderPricePredictionHtml(pred, showApplyButton = true) {
  const factors = (pred.market_factors || [])
    .map((f) => `<li style="margin-bottom:4px;">${escapeHtml(f)}</li>`)
    .join("");
  const diffAmt = Number(pred.diff_amount || (pred.recommended_price - pred.benchmark_avg));
  const diffPct = Number(pred.diff_percent || (pred.benchmark_avg ? (diffAmt / pred.benchmark_avg) * 100 : 0));
  const diffSign = diffAmt >= 0 ? "+" : "";

  return `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <strong>AI Recommended Price</strong>
      <span class="badge badge-success">${escapeHtml(pred.confidence)} Confidence</span>
    </div>
    <div class="ai-metric-highlight">${formatCurrency(pred.recommended_price)} / ${escapeHtml(pred.unit)}</div>
    <div class="row g-2 my-2">
      <div class="col-6">
        <div class="p-2 rounded bg-light border">
          <small class="text-muted d-block">Current Market Avg</small>
          <strong>${formatCurrency(pred.benchmark_avg)} / ${escapeHtml(pred.unit)}</strong>
        </div>
      </div>
      <div class="col-6">
        <div class="p-2 rounded bg-light border">
          <small class="text-muted d-block">Predicted vs Current</small>
          <strong style="color:${diffAmt >= 0 ? "var(--primary-dark)" : "var(--warning)"};">
            ${diffSign}${formatCurrency(diffAmt)} (${diffSign}${diffPct.toFixed(1)}%)
          </strong>
        </div>
      </div>
    </div>
    <p class="text-muted" style="font-size:0.85rem;margin:6px 0;">
      Competitive Range: ${formatCurrency(pred.min_competitive_price)} – ${formatCurrency(pred.max_competitive_price)}
    </p>
    <p style="font-size:0.9rem;margin:8px 0;">${escapeHtml(pred.pricing_strategy)}</p>
    ${factors ? `<ul style="padding-left:18px;font-size:0.84rem;color:var(--text-muted);">${factors}</ul>` : ""}
    ${
      showApplyButton
        ? `<div style="margin-top:10px;">
             <button type="button" class="btn btn-primary btn-sm" onclick="applyPredictedPrice(${Number(pred.recommended_price)})">Use Recommended Price</button>
           </div>`
        : ""
    }
  `;
}

function renderDemandPredictionHtml(pred) {
  const tips = (pred.recommendations || [])
    .map((t) => `<li style="margin-bottom:4px;">${escapeHtml(t)}</li>`)
    .join("");
  return `
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
      <strong>AI Demand Forecast</strong>
      <span class="badge badge-info">${escapeHtml(pred.demand_level)} Demand (${pred.demand_score}/100)</span>
    </div>
    <div class="ai-metric-highlight">${pred.projected_weekly_units} units / week</div>
    <p class="text-muted" style="font-size:0.85rem;margin:6px 0;">
      Trend: <strong>${escapeHtml(pred.growth_trend)}</strong> · Historical Orders: ${pred.historical_orders}
    </p>
    <p style="font-size:0.9rem;margin:8px 0;">${escapeHtml(pred.summary)}</p>
    ${tips ? `<ul style="padding-left:18px;font-size:0.84rem;color:var(--text-muted);">${tips}</ul>` : ""}
  `;
}

async function initPriceComparisonPage() {
  try {
    const catRes = await apiFetch("/api/products/categories");
    const filterCat = document.getElementById("pc-filter-category");
    if (filterCat) {
      (catRes.categories || []).forEach((c) => {
        const opt = document.createElement("option");
        opt.value = c.id;
        opt.textContent = `${c.icon || "🌱"} ${c.name}`;
        filterCat.appendChild(opt);
      });
    }
  } catch (err) {
    showToast(err.message, "error");
  }

  document.getElementById("pc-filter-form").addEventListener("submit", (e) => {
    e.preventDefault();
    loadPriceComparisonData();
  });

  document.getElementById("public-price-predict-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const out = document.getElementById("pc-predict-result");
    out.style.display = "block";
    out.innerHTML = "Analyzing crop market trends & predicting optimal price...";
    try {
      const pred = await requestPublicCropPricePrediction({
        product_name: document.getElementById("pc-crop-name").value,
        category: document.getElementById("pc-crop-category").value,
        unit: document.getElementById("pc-crop-unit").value,
        quantity: parseFloat(document.getElementById("pc-crop-qty").value) || 100,
        quality_grade: document.getElementById("pc-crop-quality").value,
      });
      out.innerHTML = renderPricePredictionHtml(pred, false);
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
    }
  });

  await loadPriceComparisonData();
}

async function loadPriceComparisonData() {
  const search = document.getElementById("pc-search")?.value.trim() || "";
  const categoryId = document.getElementById("pc-filter-category")?.value || "";
  const qs = new URLSearchParams();
  if (search) qs.set("search", search);
  if (categoryId) qs.set("category_id", categoryId);

  try {
    const data = await apiFetch(`/api/ai/price-comparison?${qs.toString()}`);
    const comp = data.comparison;
    const s = comp.summary;

    document.getElementById("pc-total-crops").textContent = s.total_crops;
    document.getElementById("pc-avg-current").textContent = formatCurrency(s.avg_current_price);
    document.getElementById("pc-avg-predicted").textContent = formatCurrency(s.avg_predicted_price);
    const sign = s.avg_variance_percent >= 0 ? "+" : "";
    document.getElementById("pc-avg-variance").textContent = `${sign}${s.avg_variance_percent}%`;

    const chartBox = document.getElementById("pc-visual-chart");
    const items = comp.items || [];
    const maxPrice = Math.max(1, ...items.flatMap((i) => [i.current_price, i.predicted_price]));

    chartBox.innerHTML = items.length
      ? items
          .slice(0, 7)
          .map((i) => {
            const curPct = Math.round((i.current_price / maxPrice) * 100);
            const predPct = Math.round((i.predicted_price / maxPrice) * 100);
            const vSign = i.diff_percent >= 0 ? "+" : "";
            return `
            <div class="comparison-row">
              <div class="comparison-row-head">
                <strong>${escapeHtml(i.product_name)} <span class="text-muted fw-normal">(${escapeHtml(i.farm_name)})</span></strong>
                <span class="badge ${i.diff_percent >= 6 ? "badge-warning" : i.diff_percent <= -6 ? "badge-info" : "badge-success"}">${vSign}${i.diff_percent}%</span>
              </div>
              <div class="comparison-bar-group">
                <div class="comparison-bar-line">
                  <span class="text-muted">Current</span>
                  <div class="comparison-track"><div class="comparison-fill-current" style="width:${curPct}%"></div></div>
                  <strong>${formatCurrency(i.current_price)}/${escapeHtml(i.unit)}</strong>
                </div>
                <div class="comparison-bar-line">
                  <span class="text-muted">AI Predicted</span>
                  <div class="comparison-track"><div class="comparison-fill-predicted" style="width:${predPct}%"></div></div>
                  <strong>${formatCurrency(i.predicted_price)}/${escapeHtml(i.unit)}</strong>
                </div>
              </div>
            </div>`;
          })
          .join("")
      : `<div class="empty-state">No crops matched your comparison filter.</div>`;

    const tbody = document.getElementById("pc-comparison-tbody");
    tbody.innerHTML = items.length
      ? items
          .map((i) => {
            const vSign = i.diff_amount >= 0 ? "+" : "";
            const badgeCls =
              i.market_status === "Underpriced vs AI Target"
                ? "badge-warning"
                : i.market_status === "Above AI Target"
                ? "badge-info"
                : "badge-success";
            return `
            <tr>
              <td><strong>${escapeHtml(i.product_name)}</strong></td>
              <td>${escapeHtml(i.category_icon || "🌱")} ${escapeHtml(i.category_name)}</td>
              <td>${escapeHtml(i.farm_name)}</td>
              <td><strong>${formatCurrency(i.current_price)}</strong> / ${escapeHtml(i.unit)}</td>
              <td>${formatCurrency(i.category_avg)}</td>
              <td><strong style="color:var(--primary-dark);">${formatCurrency(i.predicted_price)}</strong> / ${escapeHtml(i.unit)}</td>
              <td><strong style="color:${i.diff_amount >= 0 ? "var(--primary-dark)" : "var(--warning)"};">${vSign}${formatCurrency(i.diff_amount)} (${vSign}${i.diff_percent}%)</strong></td>
              <td><span class="badge ${badgeCls}">${escapeHtml(i.market_status)}</span></td>
              <td><a href="/pages/customer/product-details.html?id=${i.product_id}" class="btn btn-secondary btn-sm">View Crop</a></td>
            </tr>`;
          })
          .join("")
      : `<tr><td colspan="9" class="empty-state">No crop listings found.</td></tr>`;
  } catch (err) {
    showToast(err.message, "error");
  }
}
