"""AI Product Recommendations powered by Google Gemini API + customer history."""

import json
from ai import call_gemini_json
from config.db import get_db


def get_recommendations(customer_id: int | None = None, current_product_id: int | None = None, limit: int = 4) -> dict:
    """Recommend personalized or related agricultural products."""
    db = get_db()

    # Load all available catalog products
    catalog_rows = db.execute(
        """SELECT p.id, p.name, p.price, p.unit, p.image_url, p.quantity, p.description,
                  c.name AS category_name, f.farm_name, f.farm_location
           FROM products p
           JOIN categories c ON c.id = p.category_id
           JOIN farmers f ON f.id = p.farmer_id
           JOIN users u ON u.id = f.user_id
           WHERE p.availability_status = 'available' AND p.quantity > 0
             AND f.approval_status = 'approved' AND u.is_active = 1
           ORDER BY p.is_featured DESC, p.created_at DESC"""
    ).fetchall()
    catalog = [dict(r) for r in catalog_rows]
    if not catalog:
        return {"products": [], "reason": "No available products found.", "model_used": "none", "source": "catalog"}

    browsing_history = []
    purchased_names = []
    preferred_cats = ""
    if customer_id:
        cust = db.execute("SELECT preferred_categories, browsing_history FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if cust:
            preferred_cats = cust["preferred_categories"] or ""
            try:
                browsing_history = json.loads(cust["browsing_history"] or "[]")
            except json.JSONDecodeError:
                browsing_history = []
        bought = db.execute(
            """SELECT DISTINCT oi.product_name
               FROM order_items oi
               JOIN orders o ON o.id = oi.order_id
               WHERE o.customer_id = ?
               ORDER BY o.created_at DESC
               LIMIT 10""",
            (customer_id,),
        ).fetchall()
        purchased_names = [r["product_name"] for r in bought]

    current_product = None
    if current_product_id:
        current_product = next((p for p in catalog if p["id"] == current_product_id), None)

    candidates = [p for p in catalog if p["id"] != current_product_id]
    if not candidates:
        candidates = catalog

    candidate_summary = [
        {"id": p["id"], "name": p["name"], "category": p["category_name"], "price": p["price"]}
        for p in candidates[:20]
    ]

    prompt = f"""
    You are a personalized shopping assistant for a Local Farmer Market.
    Select up to {limit} product IDs from the catalog below that best match this shopper.
    - Preferred categories: {preferred_cats or 'Fresh produce & organic goods'}
    - Recently viewed: {browsing_history[:5]}
    - Past purchases: {purchased_names[:5]}
    - Currently viewing product: {current_product['name'] + ' (' + current_product['category_name'] + ')' if current_product else 'Marketplace'}
    - Available Catalog: {json.dumps(candidate_summary)}

    Respond strictly with a JSON object:
    {{
      "recommended_ids": [<int>, ...],
      "reason": "<short friendly 1-sentence reason why these are recommended>"
    }}
    """

    ai_result, model_used = call_gemini_json(prompt)
    selected = []
    reason = "Fresh picks curated for your kitchen from local farms."
    source = "market_analytics"

    if ai_result and isinstance(ai_result.get("recommended_ids"), list):
        id_map = {p["id"]: p for p in candidates}
        for pid in ai_result["recommended_ids"]:
            if pid in id_map and id_map[pid] not in selected:
                selected.append(id_map[pid])
        if selected:
            reason = ai_result.get("reason", reason)
            source = "gemini_ai"

    if not selected:
        # Prioritize same category if viewing a product, or preferred categories
        preferred_list = [s.strip().lower() for s in preferred_cats.split(",") if s.strip()]
        def score_product(prod: dict) -> int:
            score = 0
            if current_product and prod["category_name"] == current_product["category_name"]:
                score += 5
            if prod["category_name"].lower() in preferred_list:
                score += 4
            if prod["name"] in browsing_history:
                score += 2
            return score

        ranked = sorted(candidates, key=score_product, reverse=True)
        selected = ranked[:limit]
        if current_product:
            reason = f"Related fresh items complementary to {current_product['name']}."
        elif preferred_cats:
            reason = f"Curated from your interests in {preferred_cats}."

    return {
        "products": selected[:limit],
        "reason": reason,
        "model_used": model_used,
        "source": source,
    }
