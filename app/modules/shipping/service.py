import secrets

from app.core.base_repository import BaseRepository
from app.core.exceptions import NotFound, ValidationError
from app.modules.notifications.service import NotificationService


class ShippingService:
    CARRIERS = (
        "GHTK",
        "GHN",
        "Viettel Post",
        "J&T Express",
        "VNPost",
        "Ahamove",
    )

    def __init__(self):
        self.repo = BaseRepository()

    def create_shipment(self, order_id, carrier, fee=30000):
        carrier = (carrier or "").strip()
        if carrier not in self.CARRIERS:
            raise ValidationError("Vui lòng chọn đơn vị vận chuyển trong danh sách")
        try:
            fee = float(fee)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Phí vận chuyển không hợp lệ") from exc
        if fee < 0:
            raise ValidationError("Phí vận chuyển không thể âm")
        order = self.repo.fetch_one(
            "SELECT id, customer_id FROM orders "
            "WHERE id=%s AND status IN ('confirmed','shipping')",
            (order_id,),
        )
        if not order:
            raise NotFound("Đơn hàng chưa được xác nhận hoặc không tồn tại")
        if self.repo.fetch_one(
            "SELECT id FROM shipments WHERE order_id=%s", (order_id,)
        ):
            raise ValidationError("Đơn hàng đã có vận đơn")
        tracking_no = f"DM-{order_id:06d}-{secrets.token_hex(8).upper()}"
        with self.repo.cursor() as cur:
            cur.execute("""
                INSERT INTO shipments(order_id, carrier, tracking_no, fee)
                VALUES (%s,%s,%s,%s)
            """, (order_id, carrier, tracking_no, fee))
            shipment_id = cur.lastrowid
            NotificationService.insert_for_user(
                cur,
                order["customer_id"],
                "shipping",
                f"Đơn hàng #{order_id} đã có vận đơn",
                f"Đơn vị vận chuyển {carrier} đã tiếp nhận đơn hàng của bạn.",
                "/order/history",
            )
        return shipment_id

    def update_status(self, shipment_id, status):
        transitions = {
            "created": {"picked", "in_transit", "failed"},
            "picked": {"in_transit", "failed"},
            "in_transit": {"delivered", "failed", "returned"},
            "failed": {"picked", "in_transit"},
            "delivered": set(),
            "returned": set(),
        }
        with self.repo.cursor() as cur:
            cur.execute("""
                SELECT s.id, s.status, o.id AS order_id, o.customer_id
                FROM shipments s
                JOIN orders o ON o.id=s.order_id
                WHERE s.id=%s
                FOR UPDATE
            """, (shipment_id,))
            shipment = cur.fetchone()
            if not shipment:
                raise NotFound("Vận đơn không tồn tại")
            if (
                status != shipment["status"]
                and status not in transitions.get(shipment["status"], set())
            ):
                raise ValidationError(
                    f"Không thể chuyển vận đơn từ {shipment['status']} sang {status}"
                )
            cur.execute(
                "UPDATE shipments SET status=%s WHERE id=%s",
                (status, shipment_id),
            )
            if status != shipment["status"]:
                status_messages = {
                    "picked": "Đơn vị vận chuyển đã nhận hàng.",
                    "in_transit": "Đơn hàng đang trên đường giao đến bạn.",
                    "delivered": "Đơn hàng đã được giao thành công.",
                    "failed": "Đơn vị vận chuyển chưa thể giao hàng.",
                    "returned": "Đơn hàng đang được hoàn trả.",
                }
                NotificationService.insert_for_user(
                    cur,
                    shipment["customer_id"],
                    "shipping",
                    f"Cập nhật vận đơn đơn hàng #{shipment['order_id']}",
                    status_messages[status],
                    "/order/history",
                )