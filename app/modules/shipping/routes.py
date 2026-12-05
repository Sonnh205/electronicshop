from flask import request, redirect, url_for, flash
from app.core.decorators import require_permission, require_role
from app.core.exceptions import AppException
from . import bp
from .service import ShippingService

svc = ShippingService()


@bp.route("/create", methods=["POST"])
@require_role("sales")
@require_permission("shipping.manage")
def create():
    flash("Vận đơn được hệ thống tạo tự động.", "info")
    return redirect(url_for("order.manage"))


@bp.route("/<int:shipment_id>/status", methods=["POST"])
@require_role("sales")
@require_permission("shipping.manage")
def update_status(shipment_id):
    flash("Trạng thái vận đơn được hệ thống cập nhật tự động.", "info")
    return redirect(url_for("order.manage"))