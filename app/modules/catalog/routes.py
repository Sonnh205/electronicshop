import os
import uuid

from flask import render_template, request, abort, flash, redirect, url_for, session
from flask import current_app
from app.core.decorators import require_permission, require_role
from app.core.exceptions import AppException, ValidationError
from werkzeug.utils import secure_filename
from . import bp
from .service import CatalogService
from app.modules.search.service import SearchService

svc = CatalogService()
search_svc = SearchService()


def _save_product_image(upload):
    if not upload or not upload.filename:
        return None, None

    extension = upload.filename.rsplit(".", 1)[-1].lower() if "." in upload.filename else ""
    allowed_extensions = current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    if extension not in allowed_extensions:
        raise ValidationError("Ảnh phải có định dạng PNG, JPG, JPEG, GIF hoặc WEBP")

    signature = upload.stream.read(12)
    upload.stream.seek(0)
    valid_signatures = {
        "png": signature.startswith(b"\x89PNG\r\n\x1a\n"),
        "jpg": signature.startswith(b"\xff\xd8\xff"),
        "jpeg": signature.startswith(b"\xff\xd8\xff"),
        "gif": signature.startswith((b"GIF87a", b"GIF89a")),
        "webp": signature.startswith(b"RIFF") and signature[8:12] == b"WEBP",
    }
    if not valid_signatures.get(extension, False):
        raise ValidationError("Tệp tải lên không phải ảnh hợp lệ")

    safe_name = secure_filename(upload.filename)
    if not safe_name:
        raise ValidationError("Tên tệp ảnh không hợp lệ")

    filename = f"{uuid.uuid4().hex}_{safe_name}"
    relative_path = f"uploads/products/{filename}"
    upload_dir = os.path.join(current_app.static_folder, "uploads", "products")
    os.makedirs(upload_dir, exist_ok=True)
    upload.save(os.path.join(upload_dir, filename))
    return url_for("static", filename=relative_path), os.path.join(upload_dir, filename)


@bp.route("/")
def list_products_view():
    keyword = (request.args.get("q") or "").strip()
    min_price = request.args.get("min_price", type=float)
    max_price = request.args.get("max_price", type=float)
    brand = request.args.get("brand_id", type=int)
    category = request.args.get("category_id", type=int)
    sort = request.args.get("sort", "newest")
    products = search_svc.search(
        keyword, min_price, max_price, brand, sort, category,
    )
    return render_template(
        "catalog/list.html",
        products=products,
        brands=search_svc.list_brands(),
        categories=search_svc.list_categories(),
        keyword=keyword,
        min_price=min_price,
        max_price=max_price,
        brand_id=brand,
        category_id=category,
        sort=sort,
    )


@bp.route("/<int:product_id>")
def detail(product_id):
    product = svc.get_product(product_id)
    if not product or product["category_slug"] in SearchService.HIDDEN_CATEGORY_SLUGS:
        abort(404)
    return render_template("catalog/detail.html", product=product)


@bp.route("/<int:product_id>/reviews", methods=["POST"])
@require_role("customer")
def add_review(product_id):
    try:
        svc.add_review(
            product_id,
            session["user_id"],
            request.form.get("rating", ""),
            request.form.get("comment", ""),
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Cảm ơn bạn đã đánh giá sản phẩm.", "success")
    return redirect(url_for("catalog.detail", product_id=product_id))


@bp.route("/compare")
def compare():
    ids = request.args.getlist("id", type=int)[:4]
    items = [svc.get_product(i) for i in ids]
    items = [i for i in items if i]
    return render_template("catalog/compare.html", items=items)


@bp.route("/manage")
@require_role("sales", "manager")
@require_permission("product.write", "product.read")
def manage_products():
    if session.get("role") == "manager":
        return render_template(
            "manager/products.html",
            products=svc.products_for_management(),
            variants=svc.variants_for_management(),
        )
    return render_template(
        "catalog/manage.html",
        variants=svc.variants_for_management(),
        products=svc.products_for_management(),
        categories=svc.categories_for_management(),
        active_categories=svc.active_categories(),
        brands=svc.active_brands(),
    )


@bp.route("/prices")
@require_role("sales")
@require_permission("price.propose")
def manage_prices():
    return render_template(
        "catalog/prices.html",
        variants=svc.variants_for_management(),
    )


@bp.route("/manage/products/<int:product_id>", methods=["POST"])
@require_role("sales")
@require_permission("product.write")
def update_product(product_id):
    try:
        svc.update_product(
            product_id,
            request.form.get("name", ""),
            request.form.get("description", ""),
            request.form.get("status", ""),
            request.form.get("category_id"),
            request.form.get("brand_id"),
            request.form.get("slug", ""),
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã cập nhật thông tin sản phẩm.", "success")
    return redirect(url_for("catalog.manage_products"))


@bp.route("/manage/products", methods=["POST"])
@require_role("sales")
@require_permission("product.write")
def create_product():
    image_path = None
    try:
        image_url, image_path = _save_product_image(request.files.get("image"))
        svc.create_product(
            request.form.get("name", ""),
            request.form.get("slug", ""),
            request.form.get("description", ""),
            request.form.get("category_id", ""),
            request.form.get("brand_id", ""),
            request.form.get("sku", ""),
            request.form.get("variant_name", ""),
            request.form.get("price", ""),
            request.form.get("cost_price", ""),
            image_url,
        )
    except AppException as exc:
        if image_path and os.path.exists(image_path):
            os.remove(image_path)
        flash(exc.message, "danger")
    except Exception:
        if image_path and os.path.exists(image_path):
            os.remove(image_path)
        raise
    else:
        flash("Đã thêm sản phẩm và biến thể đầu tiên.", "success")
    return redirect(url_for("catalog.manage_products"))


@bp.route("/manage/categories", methods=["POST"])
@require_role("sales")
@require_permission("product.write")
def create_category():
    try:
        svc.create_category(
            request.form.get("name", ""),
            request.form.get("slug", ""),
            request.form.get("parent_id") or None,
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã thêm danh mục.", "success")
    return redirect(url_for("catalog.manage_products"))


@bp.route("/manage/categories/<int:category_id>", methods=["POST"])
@require_role("sales")
@require_permission("product.write")
def update_category(category_id):
    try:
        svc.update_category(
            category_id,
            request.form.get("name", ""),
            request.form.get("slug", ""),
            request.form.get("status", ""),
        )
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã cập nhật danh mục.", "success")
    return redirect(url_for("catalog.manage_products"))


@bp.route("/manage/<int:variant_id>/price", methods=["POST"])
@require_role("sales")
@require_permission("price.propose")
def update_price(variant_id):
    try:
        svc.update_price(variant_id, request.form.get("price", ""))
    except AppException as exc:
        flash(exc.message, "danger")
    else:
        flash("Đã cập nhật giá bán.", "success")
    return redirect(url_for("catalog.manage_products"))