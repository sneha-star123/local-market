"""AI Demand Prediction powered by Google Gemini API + historical SQLite order analytics."""

from ai import call_gemini_json
from config.db import get_db


def predict_product_demand(product_name: str, category: str, season: str = "Current Season") -> dict:
    """Estimate agricultural product demand based on historical sales and Gemini AI."""
    db = get_db()
    sales_stats = db.execute(
        """SELECT COALESCE(SUM(oi.quantity), 0) AS total_units_sold,
                  COALESCE(SUM(oi.subtotal), 0) AS total_revenue,
                  COUNT(DISTINCT oi.order_id) AS order_count
           FROM order_items oi
           JOIN products p ON p.id = oi.product_id
           JOIN categories c ON c.id = p.category_id
           JOIN orders o ON o.id = oi.order_id
           WHERE o.status != 'Cancelled'
             AND (LOWER(c.name) = LOWER(?) OR LOWER(oi.product_name) LIKE ?)""",
        (category.strip(), f"%{product_name.strip().lower()}%"),
    ).fetchone()

    units_sold = float(sales_stats["total_units_sold"]) if sales_stats else 0.0
    revenue = float(sales_stats["total_revenue"]) if sales_stats else 0.0
    order_count = int(sales_stats["order_count"]) if sales_stats else 0

    prompt = f"""
    You are an agricultural demand forecasting specialist.
    Analyze the demand outlook for:
    - Product: {product_name}
    - Category: {category}
    - Season / Timeframe: {season}
    - Historical Marketplace Sales: {units_sold} units sold across {order_count} orders (${revenue:.2f} revenue).

    Respond strictly with a JSON object containing:
    {{
      "demand_level": "<High|Moderate|Steady>",
      "demand_score": <integer 1-100>,
      "projected_weekly_units": <integer>,
      "growth_trend": "<e.g. +14% expected over next 30 days>",
      "summary": "<concise 2-sentence forecast>",
      "recommendations": ["<actionable tip 1>", "<actionable tip 2>", "<actionable tip 3>"]
    }}
    """

    ai_result, model_used = call_gemini_json(prompt)
    if ai_result and "demand_level" in ai_result:
        return {
            "product_name": product_name,
            "category": category,
            "season": season,
            "demand_level": ai_result["demand_level"],
            "demand_score": int(ai_result.get("demand_score", 78)),
            "projected_weekly_units": int(ai_result.get("projected_weekly_units", max(15, int(units_sold * 2) + 10))),
            "growth_trend": ai_result.get("growth_trend", "+12% projected"),
            "summary": ai_result.get("summary", ""),
            "recommendations": ai_result.get("recommendations", []),
            "historical_units_sold": units_sold,
            "historical_orders": order_count,
            "model_used": model_used,
            "source": "gemini_ai",
        }

    # Historical-data-driven fallback
    base_score = 72
    if category.lower() in ("fresh vegetables", "fresh fruits", "organic products"):
        base_score += 12
    if units_sold > 5:
        base_score = min(95, base_score + int(units_sold))

    level = "High" if base_score >= 80 else ("Moderate" if base_score >= 60 else "Steady")
    projected_weekly = max(20, int(round(max(units_sold, 4) * 3.5)))
    return {
        "product_name": product_name,
        "category": category,
        "season": season,
        "demand_level": level,
        "demand_score": base_score,
        "projected_weekly_units": projected_weekly,
        "growth_trend": "+15% projected over next 30 days",
        "summary": (
            f"{product_name} in {category} shows {level.lower()} local demand ({base_score}/100) "
            f"backed by {order_count} historical orders and consistent fresh-food buyer interest."
        ),
        "recommendations": [
            f"Maintain at least {projected_weekly} units in weekly harvest inventory.",
            "Highlight farm origin and harvest freshness in your product description.",
            "Bundle complementary seasonal items to increase average order size.",
        ],
        "historical_units_sold": units_sold,
        "historical_orders": order_count,
        "model_used": model_used,
        "source": "market_analytics",
    }
