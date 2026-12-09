"""AI prediction and recommendation routes powered by Google Gemini API."""

from flask import Blueprint, g, jsonify, request
from ai.demandPrediction import predict_product_demand
from ai.pricePrediction import get_price_comparison_report, predict_product_price
from ai.recommendations import get_recommendations
from middleware.authMiddleware import load_current_user, role_required
from models.predictionModel import PredictionModel
from utils.validators import parse_positive_float

prediction_bp = Blueprint("predictions", __name__, url_prefix="/api/ai")


@prediction_bp.route("/price-prediction", methods=["POST"])
@role_required("farmer", "admin")
def price_prediction():
    """Predict suitable agricultural product price via Gemini AI."""
    data = request.get_json(silent=True) or {}
    product_name = (data.get("product_name") or "").strip()
    category = (data.get("category") or "Fresh Vegetables").strip()
    unit = (data.get("unit") or "kg").strip()
    quality_grade = (data.get("quality_grade") or "Organic / Fresh").strip()
    location = (data.get("location") or g.current_user.get("farm_location") or "Local Market").strip()

    if len(product_name) < 2:
        return jsonify({"success": False, "error": "Please enter a product name."}), 400

    quantity, err = parse_positive_float(data.get("quantity", 50), "Quantity")
    if err:
        return jsonify({"success": False, "error": err}), 400

    result = predict_product_price(
        product_name=product_name,
        category=category,
        quantity=quantity,
        unit=unit,
        quality_grade=quality_grade,
        location=location,
    )
    PredictionModel.save_prediction(
        user_id=g.current_user["id"],
        prediction_type="price",
        product_name=product_name,
        category=category,
        input_payload=data,
        result_payload=result,
        model_used=result.get("model_used", ""),
    )
    return jsonify({"success": True, "prediction": result})


@prediction_bp.route("/demand-prediction", methods=["POST"])
@role_required("farmer", "admin")
def demand_prediction():
    """Estimate demand for an agricultural product via Gemini AI + historical sales."""
    data = request.get_json(silent=True) or {}
    product_name = (data.get("product_name") or "").strip()
    category = (data.get("category") or "Fresh Vegetables").strip()
    season = (data.get("season") or "Current Season").strip()

    if len(product_name) < 2:
        return jsonify({"success": False, "error": "Please enter a product name."}), 400

    result = predict_product_demand(product_name=product_name, category=category, season=season)
    PredictionModel.save_prediction(
        user_id=g.current_user["id"],
        prediction_type="demand",
        product_name=product_name,
        category=category,
        input_payload=data,
        result_payload=result,
        model_used=result.get("model_used", ""),
    )
    return jsonify({"success": True, "prediction": result})


@prediction_bp.route("/recommendations", methods=["GET"])
def recommendations():
    """Return personalized or related agricultural product recommendations."""
    user = load_current_user()
    customer_id = user.get("customer_id") if user and user["role"] == "customer" else None
    product_id_raw = request.args.get("product_id")
    limit_raw = request.args.get("limit", "4")

    product_id = int(product_id_raw) if product_id_raw and product_id_raw.isdigit() else None
    limit = min(8, max(1, int(limit_raw))) if limit_raw.isdigit() else 4

    result = get_recommendations(customer_id=customer_id, current_product_id=product_id, limit=limit)
    return jsonify({"success": True, "recommendations": result})


@prediction_bp.route("/history", methods=["GET"])
@role_required("farmer", "admin")
def prediction_history():
    """Return recent saved AI predictions for the logged-in user."""
    history = PredictionModel.list_for_user(g.current_user["id"], limit=10)
    return jsonify({"success": True, "history": history})


@prediction_bp.route("/price-comparison", methods=["GET"])
def price_comparison():
    """Return Current vs. AI-Predicted Crop Price Comparison across active marketplace crops."""
    category_raw = request.args.get("category_id")
    search = (request.args.get("search") or "").strip()
    category_id = int(category_raw) if category_raw and category_raw.isdigit() else None
    report = get_price_comparison_report(category_id=category_id, search=search)
    return jsonify({"success": True, "comparison": report})


@prediction_bp.route("/crop-price-predict", methods=["POST"])
def public_crop_price_predict():
    """Predict crop price and return Current Market Avg vs Predicted Price comparison."""
    data = request.get_json(silent=True) or {}
    product_name = (data.get("product_name") or "").strip()
    category = (data.get("category") or "Fresh Vegetables").strip()
    unit = (data.get("unit") or "kg").strip()
    quality_grade = (data.get("quality_grade") or "Organic / Fresh").strip()
    location = (data.get("location") or "Local Market").strip()

    if len(product_name) < 2:
        return jsonify({"success": False, "error": "Please enter a crop or product name."}), 400

    quantity, err = parse_positive_float(data.get("quantity", 50), "Quantity")
    if err:
        return jsonify({"success": False, "error": err}), 400

    result = predict_product_price(
        product_name=product_name,
        category=category,
        quantity=quantity,
        unit=unit,
        quality_grade=quality_grade,
        location=location,
    )
    user = load_current_user()
    if user:
        PredictionModel.save_prediction(
            user_id=user["id"],
            prediction_type="price",
            product_name=product_name,
            category=category,
            input_payload=data,
            result_payload=result,
            model_used=result.get("model_used", ""),
        )
    return jsonify({"success": True, "prediction": result})
