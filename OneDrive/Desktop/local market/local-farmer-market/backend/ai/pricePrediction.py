"""AI Crop Price Prediction and Current vs. Predicted Price Comparison."""

from ai import call_gemini_json
from config.db import get_db


def _compute_crop_predicted_price(
    product_name: str,
    current_price: float,
    category_avg: float,
    quantity: float,
    farming_type: str = "",
    total_units_sold: float = 0.0,
) -> tuple[float, str, str]:
    """Compute realistic AI-modeled predicted crop price when comparing live catalog crops."""
    name_l = product_name.lower()
    is_organic = "organic" in name_l or "organic" in (farming_type or "").lower() or "heirloom" in name_l
    seasonal_factor = 1.08 if any(k in name_l for k in ("tomato", "mango", "spinach", "honey", "apple")) else 1.04
    demand_factor = 1.05 if total_units_sold >= 3 else 1.0
    supply_factor = 0.96 if quantity >= 200 else (1.03 if quantity < 70 else 1.0)
    organic_factor = 1.07 if is_organic else 1.0

    # Blend category benchmark and current farm price with seasonal & demand factors
    baseline = (current_price * 0.65) + (category_avg * 0.35)
    predicted = round(baseline * seasonal_factor * demand_factor * supply_factor * organic_factor, 2)

    diff_pct = ((predicted - current_price) / current_price * 100.0) if current_price > 0 else 0.0
    if diff_pct >= 6.0:
        status = "Underpriced vs AI Target"
        insight = "Strong demand & seasonal upside support a higher fair-value price."
    elif diff_pct <= -6.0:
        status = "Above AI Target"
        insight = "Listed above AI benchmark; competitive bundle pricing could boost volume."
    else:
        status = "Optimal Market Price"
        insight = "Well-aligned with current regional agricultural supply and demand."

    return predicted, status, insight


def get_price_comparison_report(category_id: int | None = None, search: str = "") -> dict:
    """Compare current crop listing prices against AI-predicted optimal prices across the marketplace."""
    db = get_db()

    cat_rows = db.execute(
        """SELECT p.category_id, ROUND(AVG(p.price), 2) AS cat_avg
           FROM products p
           WHERE p.availability_status != 'inactive'
           GROUP BY p.category_id"""
    ).fetchall()
    cat_avgs = {int(r["category_id"]): float(r["cat_avg"]) for r in cat_rows}

    query = """
        SELECT p.id, p.name, p.price AS current_price, p.quantity, p.unit, p.image_url,
               p.availability_status, c.id AS category_id, c.name AS category_name, c.icon AS category_icon,
               f.id AS farmer_id, f.farm_name, f.farm_location, f.farming_type,
               COALESCE((SELECT SUM(oi.quantity)
                         FROM order_items oi
                         JOIN orders o ON o.id = oi.order_id
                         WHERE oi.product_id = p.id AND o.status != 'Cancelled'), 0) AS units_sold
        FROM products p
        JOIN categories c ON c.id = p.category_id
        JOIN farmers f ON f.id = p.farmer_id
        JOIN users u ON u.id = f.user_id
        WHERE f.approval_status = 'approved' AND u.is_active = 1 AND p.availability_status != 'inactive'
    """
    params = []
    if category_id:
        query += " AND p.category_id = ?"
        params.append(category_id)
    if search:
        like = f"%{search.strip()}%"
        query += " AND (p.name LIKE ? OR c.name LIKE ? OR f.farm_name LIKE ?)"
        params.extend([like, like, like])
    query += " ORDER BY c.id ASC, p.name ASC"

    rows = db.execute(query, params).fetchall()
    items = []
    for r in rows:
        current_price = float(r["current_price"])
        cat_avg = cat_avgs.get(int(r["category_id"]), current_price)
        predicted_price, market_status, insight = _compute_crop_predicted_price(
            product_name=r["name"],
            current_price=current_price,
            category_avg=cat_avg,
            quantity=float(r["quantity"]),
            farming_type=r["farming_type"],
            total_units_sold=float(r["units_sold"]),
        )
        diff_amount = round(predicted_price - current_price, 2)
        diff_percent = round((diff_amount / current_price * 100.0), 1) if current_price > 0 else 0.0

        items.append({
            "product_id": r["id"],
            "product_name": r["name"],
            "category_id": r["category_id"],
            "category_name": r["category_name"],
            "category_icon": r["category_icon"],
            "farm_name": r["farm_name"],
            "farm_location": r["farm_location"],
            "unit": r["unit"],
            "quantity": float(r["quantity"]),
            "units_sold": float(r["units_sold"]),
            "current_price": round(current_price, 2),
            "category_avg": round(cat_avg, 2),
            "predicted_price": predicted_price,
            "diff_amount": diff_amount,
            "diff_percent": diff_percent,
            "market_status": market_status,
            "insight": insight,
            "image_url": r["image_url"],
        })

    avg_current = round(sum(i["current_price"] for i in items) / len(items), 2) if items else 0.0
    avg_predicted = round(sum(i["predicted_price"] for i in items) / len(items), 2) if items else 0.0
    underpriced_count = sum(1 for i in items if i["market_status"] == "Underpriced vs AI Target")
    optimal_count = sum(1 for i in items if i["market_status"] == "Optimal Market Price")

    return {
        "items": items,
        "summary": {
            "total_crops": len(items),
            "avg_current_price": avg_current,
            "avg_predicted_price": avg_predicted,
            "avg_variance_percent": round(((avg_predicted - avg_current) / avg_current * 100.0), 1) if avg_current > 0 else 0.0,
            "underpriced_count": underpriced_count,
            "optimal_count": optimal_count,
        },
    }


def predict_product_price(
    product_name: str,
    category: str,
    quantity: float,
    unit: str = "kg",
    quality_grade: str = "Organic / Fresh",
    location: str = "Local Market",
) -> dict:
    """Predict optimal agricultural selling price per unit using Gemini API with database market context."""
    db = get_db()
    stats = db.execute(
        """SELECT ROUND(AVG(p.price), 2) AS avg_price,
                  ROUND(MIN(p.price), 2) AS min_price,
                  ROUND(MAX(p.price), 2) AS max_price,
                  COUNT(*) AS listings
           FROM products p
           JOIN categories c ON c.id = p.category_id
           WHERE LOWER(c.name) = LOWER(?) OR LOWER(p.name) LIKE ?""",
        (category.strip(), f"%{product_name.strip().lower()}%"),
    ).fetchone()

    avg_price = float(stats["avg_price"]) if stats and stats["avg_price"] is not None else 3.75
    min_price = float(stats["min_price"]) if stats and stats["min_price"] is not None else round(avg_price * 0.75, 2)
    max_price = float(stats["max_price"]) if stats and stats["max_price"] is not None else round(avg_price * 1.35, 2)
    listings = int(stats["listings"]) if stats else 0

    prompt = f"""
    You are an agricultural market pricing analyst for a local farmer-to-consumer marketplace.
    Predict a fair, competitive retail price per {unit} in USD for the following product:
    - Product Name: {product_name}
    - Category: {category}
    - Available Harvest Quantity: {quantity} {unit}
    - Quality / Farming Method: {quality_grade}
    - Region: {location}
    - Current Marketplace Benchmark: avg=${avg_price}, min=${min_price}, max=${max_price} across {listings} comparable listings.

    Respond strictly with a JSON object containing:
    {{
      "recommended_price": <float>,
      "min_competitive_price": <float>,
      "max_competitive_price": <float>,
      "confidence": "<High|Medium>",
      "pricing_strategy": "<concise 2-sentence explanation>",
      "market_factors": ["<factor 1>", "<factor 2>", "<factor 3>"]
    }}
    """

    ai_result, model_used = call_gemini_json(prompt)
    if ai_result and "recommended_price" in ai_result:
        recommended = round(float(ai_result["recommended_price"]), 2)
        diff_amt = round(recommended - avg_price, 2)
        diff_pct = round((diff_amt / avg_price * 100.0), 1) if avg_price > 0 else 0.0
        return {
            "product_name": product_name,
            "category": category,
            "unit": unit,
            "recommended_price": recommended,
            "min_competitive_price": round(float(ai_result.get("min_competitive_price", min_price)), 2),
            "max_competitive_price": round(float(ai_result.get("max_competitive_price", max_price)), 2),
            "confidence": ai_result.get("confidence", "High"),
            "pricing_strategy": ai_result.get("pricing_strategy", ""),
            "market_factors": ai_result.get("market_factors", []),
            "benchmark_avg": avg_price,
            "diff_amount": diff_amt,
            "diff_percent": diff_pct,
            "model_used": model_used,
            "source": "gemini_ai",
        }

    # Deterministic agricultural pricing fallback
    quality_multiplier = 1.12 if "organic" in quality_grade.lower() or "heirloom" in quality_grade.lower() else 1.03
    bulk_discount = 0.96 if quantity >= 150 else 1.0
    recommended = round(avg_price * quality_multiplier * bulk_discount, 2)
    diff_amt = round(recommended - avg_price, 2)
    diff_pct = round((diff_amt / avg_price * 100.0), 1) if avg_price > 0 else 0.0
    return {
        "product_name": product_name,
        "category": category,
        "unit": unit,
        "recommended_price": recommended,
        "min_competitive_price": round(recommended * 0.85, 2),
        "max_competitive_price": round(recommended * 1.18, 2),
        "confidence": "High" if listings > 0 else "Medium",
        "pricing_strategy": (
            f"Based on {listings} comparable marketplace listings (avg ${avg_price}/{unit}), "
            f"a retail price of ${recommended}/{unit} balances strong farmer margins with direct-to-consumer affordability."
        ),
        "market_factors": [
            f"Current market benchmark average: ${avg_price}/{unit}",
            f"Quality adjustment ({quality_grade}): +{int((quality_multiplier - 1) * 100)}% premium",
            f"Supply volume ({quantity} {unit}): {'bulk-ready supply' if quantity >= 150 else 'fresh batch supply'}",
        ],
        "benchmark_avg": avg_price,
        "diff_amount": diff_amt,
        "diff_percent": diff_pct,
        "model_used": model_used,
        "source": "market_analytics",
    }
