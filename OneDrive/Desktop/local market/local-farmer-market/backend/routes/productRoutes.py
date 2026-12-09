"""Product and public category routes."""

import os
import secrets
from pathlib import Path
from flask import Blueprint, current_app, g, jsonify, request
from werkzeug.utils import secure_filename
from middleware.authMiddleware import load_current_user, role_required
from models.customerModel import CustomerModel
from models.productModel import ProductModel
from utils.validators import allowed_file, parse_non_negative_float, parse_positive_float

product_bp = Blueprint("products", __name__, url_prefix="/api/products")


@product_bp.route("/categories", methods=["GET"])
def get_categories():
    """Return active categories for homepage, marketplace, and forms."""
    include_inactive = request.args.get("all") == "true"
    categories = ProductModel.list_categories(active_only=not include_inactive)
    return jsonify({"success": True, "categories": categories})


@product_bp.route("", methods=["GET"])
def list_products():
    """List products with optional search, category, price range, and sort filters."""
    search = (request.args.get("search") or "").strip()
    category_id_raw = request.args.get("category_id")
    category_name = (request.args.get("category") or "").strip()
    min_price_raw = request.args.get("min_price")
    max_price_raw = request.args.get("max_price")
    featured = request.args.get("featured") == "true"
    include_all = request.args.get("all") == "true"
    sort = (request.args.get("sort") or "newest").strip()

    category_id = int(category_id_raw) if category_id_raw and category_id_raw.isdigit() else None
    min_price = float(min_price_raw) if min_price_raw not in (None, "") else None
    max_price = float(max_price_raw) if max_price_raw not in (None, "") else None

    user = load_current_user()
    only_available = True
    if include_all and user and user["role"] == "admin":
        only_available = False

    products = ProductModel.list_products(
        search=search,
        category_id=category_id,
        category_name=category_name,
        min_price=min_price,
        max_price=max_price,
        only_available=only_available,
        featured_only=featured,
        sort=sort,
    )
    return jsonify({"success": True, "products": products})


@product_bp.route("/<int:product_id>", methods=["GET"])
def get_product_detail(product_id: int):
    """Fetch single product detail and log browsing history for logged-in customers."""
    product = ProductModel.find_by_id(product_id)
    if not product:
        return jsonify({"success": False, "error": "Product not found."}), 404

    user = load_current_user()
    if user and user["role"] == "customer" and user.get("customer_id"):
        CustomerModel.record_browsing_item(user["customer_id"], product["name"])

    return jsonify({"success": True, "product": product})


def _save_uploaded_image(file_storage) -> tuple[str | None, str | None]:
    """Validate and store uploaded product image under uploads/products/."""
    if not file_storage or not file_storage.filename:
        return None, None
    if not allowed_file(file_storage.filename):
        return None, "Unsupported image format. Allowed: png, jpg, jpeg, gif, webp, svg."

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = secure_filename(file_storage.filename)
    unique_name = f"{secrets.token_hex(6)}_{safe_name}"
    dest = upload_dir / unique_name
    file_storage.save(str(dest))
    return f"/uploads/products/{unique_name}", None


@product_bp.route("", methods=["POST"])
@role_required("farmer", "admin")
def create_product():
    """Allow an approved farmer or admin to add a new product (JSON or multipart form)."""
    user = g.current_user

    if user["role"] == "farmer":
        if user.get("approval_status") != "approved":
            return jsonify({
                "success": False,
                "error": "Your farmer registration must be approved by an admin before adding products.",
            }), 403
        farmer_id = user.get("farmer_id")
    else:
        raw_fid = request.form.get("farmer_id") if request.form else (request.get_json(silent=True) or {}).get("farmer_id")
        if not raw_fid:
            return jsonify({"success": False, "error": "farmer_id is required when admin creates a product."}), 400
        farmer_id = int(raw_fid)

    data = request.form.to_dict() if request.form else (request.get_json(silent=True) or {})
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()
    unit = (data.get("unit") or "kg").strip()
    availability_status = (data.get("availability_status") or "available").strip()
    is_featured = 1 if str(data.get("is_featured", "0")).lower() in ("1", "true", "yes") else 0

    try:
        category_id = int(data.get("category_id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Please select a valid category."}), 400

    price, price_err = parse_positive_float(data.get("price"), "Product price")
    if price_err:
        return jsonify({"success": False, "error": price_err}), 400

    quantity, qty_err = parse_non_negative_float(data.get("quantity"), "Available quantity")
    if qty_err:
        return jsonify({"success": False, "error": qty_err}), 400

    if len(name) < 2:
        return jsonify({"success": False, "error": "Product name must be at least 2 characters."}), 400
    if len(description) < 5:
        return jsonify({"success": False, "error": "Product description is required."}), 400

    image_url = (data.get("image_url") or "").strip() or "/images/products/default-product.svg"
    if "image" in request.files and request.files["image"].filename:
        uploaded_url, img_err = _save_uploaded_image(request.files["image"])
        if img_err:
            return jsonify({"success": False, "error": img_err}), 400
        if uploaded_url:
            image_url = uploaded_url

    product_id = ProductModel.create_product(
        farmer_id=farmer_id,
        category_id=category_id,
        name=name,
        description=description,
        image_url=image_url,
        price=price,
        quantity=quantity,
        unit=unit,
        availability_status=availability_status,
        is_featured=is_featured,
    )
    created = ProductModel.find_by_id(product_id)
    return jsonify({"success": True, "message": "Product created successfully!", "product": created}), 201


@product_bp.route("/<int:product_id>", methods=["PUT"])
@role_required("farmer", "admin")
def update_product(product_id: int):
    """Update an existing product (owner farmer or admin)."""
    existing = ProductModel.find_by_id(product_id)
    if not existing:
        return jsonify({"success": False, "error": "Product not found."}), 404

    user = g.current_user
    if user["role"] == "farmer" and existing["farmer_id"] != user.get("farmer_id"):
        return jsonify({"success": False, "error": "You can only edit your own products."}), 403

    data = request.form.to_dict() if request.form else (request.get_json(silent=True) or {})
    name = (data.get("name") or existing["name"]).strip()
    description = (data.get("description") or existing["description"]).strip()
    unit = (data.get("unit") or existing["unit"]).strip()
    availability_status = (data.get("availability_status") or existing["availability_status"]).strip()
    if availability_status not in ("available", "out_of_stock", "inactive"):
        return jsonify({"success": False, "error": "Invalid availability status."}), 400

    is_featured = existing["is_featured"]
    if "is_featured" in data and user["role"] == "admin":
        is_featured = 1 if str(data.get("is_featured")).lower() in ("1", "true", "yes") else 0

    try:
        category_id = int(data.get("category_id", existing["category_id"]))
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Invalid category ID."}), 400

    price, price_err = parse_positive_float(data.get("price", existing["price"]), "Product price")
    if price_err:
        return jsonify({"success": False, "error": price_err}), 400

    quantity, qty_err = parse_non_negative_float(data.get("quantity", existing["quantity"]), "Available quantity")
    if qty_err:
        return jsonify({"success": False, "error": qty_err}), 400

    image_url = (data.get("image_url") or existing["image_url"]).strip()
    if "image" in request.files and request.files["image"].filename:
        uploaded_url, img_err = _save_uploaded_image(request.files["image"])
        if img_err:
            return jsonify({"success": False, "error": img_err}), 400
        if uploaded_url:
            image_url = uploaded_url

    ProductModel.update_product(
        product_id=product_id,
        category_id=category_id,
        name=name,
        description=description,
        image_url=image_url,
        price=price,
        quantity=quantity,
        unit=unit,
        availability_status=availability_status,
        is_featured=is_featured,
    )
    return jsonify({"success": True, "message": "Product updated successfully!", "product": ProductModel.find_by_id(product_id)})


@product_bp.route("/<int:product_id>", methods=["DELETE"])
@role_required("farmer", "admin")
def delete_product(product_id: int):
    """Delete a product (owner farmer or admin)."""
    existing = ProductModel.find_by_id(product_id)
    if not existing:
        return jsonify({"success": False, "error": "Product not found."}), 404

    user = g.current_user
    if user["role"] == "farmer" and existing["farmer_id"] != user.get("farmer_id"):
        return jsonify({"success": False, "error": "You can only delete your own products."}), 403

    try:
        ProductModel.delete_product(product_id)
    except Exception:
        # If referenced in historical order_items, mark inactive instead of violating FK integrity
        ProductModel.update_product(
            product_id,
            existing["category_id"],
            existing["name"],
            existing["description"],
            existing["image_url"],
            existing["price"],
            0,
            existing["unit"],
            "inactive",
            existing["is_featured"],
        )
        return jsonify({"success": True, "message": "Product had existing order history and was archived (set inactive)."})

    return jsonify({"success": True, "message": "Product deleted successfully."})
