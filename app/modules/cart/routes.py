from flask import (render_template, redirect, url_for, session,
                   request, jsonify)
from app.core.decorators import require_role
from . import bp
from .service import CartService

svc = CartService()


@bp.route("/")
@require_role("customer")
def view():
    items = svc.get_items(session["user_id"])
    total = sum(i["sale_price"] * i["qty"] for i in items)
    return render_template("cart/view.html", items=items, total=total)


@bp.route("/add/<int:variant_id>", methods=["POST"])
@require_role("customer")
def add(variant_id):
    svc.add(session["user_id"], variant_id, 1)
    return redirect(url_for("cart.view"))


@bp.route("/api/add/<int:variant_id>", methods=["POST"])
@require_role("customer")
def api_add(variant_id):
    data = request.get_json(silent=True) or {}
    qty = int(data.get("qty", 1))
    svc.add(session["user_id"], variant_id, qty)
    return jsonify({"ok": True, "cart_count": svc.count(session["user_id"])})


@bp.route("/api/remove/<int:cart_item_id>", methods=["POST"])
@require_role("customer")
def api_remove(cart_item_id):
    svc.remove(cart_item_id)
    return jsonify({"ok": True, "cart_count": svc.count(session["user_id"])})