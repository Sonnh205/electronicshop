from flask import jsonify, redirect, render_template, request, session, url_for

from app.core.decorators import require_login
from . import bp
from .service import NotificationService

service = NotificationService()


def _wants_json():
    return request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest"


@bp.route("/")
@require_login
def index():
    user_id = session["user_id"]
    return render_template(
        "notifications/index.html",
        notifications=service.list_for_user(user_id),
        unread_count=service.unread_count(user_id),
    )


@bp.route("/api/recent")
@require_login
def recent():
    user_id = session["user_id"]
    return jsonify({
        "unread_count": service.unread_count(user_id),
        "notifications": service.recent_for_user(user_id),
    })


@bp.route("/<int:notification_id>/read", methods=["POST"])
@require_login
def mark_read(notification_id):
    marked = service.mark_read(notification_id, session["user_id"])
    if _wants_json():
        if not marked:
            return jsonify({"ok": False, "message": "Không tìm thấy thông báo."}), 404
        return jsonify({"ok": True})
    return redirect(url_for("notifications.index"))


@bp.route("/read-all", methods=["POST"])
@require_login
def mark_all_read():
    service.mark_all_read(session["user_id"])
    if _wants_json():
        return jsonify({"ok": True})
    return redirect(url_for("notifications.index"))
