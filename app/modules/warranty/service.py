from app.core.base_repository import BaseRepository
from app.core.exceptions import NotFound, ValidationError


class WarrantyService:
    def __init__(self):
        self.repo = BaseRepository()

    def lookup_serial(self, serial):
        return self.repo.fetch_one("""
            SELECT sn.*, pv.sku, pv.variant_name, p.name AS product_name
            FROM serial_numbers sn
            JOIN product_variants pv ON sn.variant_id=pv.id
            JOIN products p ON pv.product_id=p.id
            WHERE sn.serial=%s
        """, (serial,))

    def customer_order_items(self, customer_id):
        return self.repo.fetch_all("""
            SELECT oi.id, oi.order_id, oi.product_name, oi.sku, oi.qty
            FROM order_items oi
            JOIN orders o ON o.id=oi.order_id
            WHERE o.customer_id=%s AND o.status='delivered'
            ORDER BY o.created_at DESC
        """, (customer_id,))

    def customer_tickets(self, customer_id):
        return self.repo.fetch_all("""
            SELECT wt.*, oi.order_id, oi.product_name, oi.sku
            FROM warranty_tickets wt
            JOIN order_items oi ON oi.id=wt.order_item_id
            JOIN orders o ON o.id=oi.order_id
            WHERE o.customer_id=%s
            ORDER BY wt.created_at DESC
        """, (customer_id,))

    def create_ticket(self, customer_id, order_item_id, serial, wtype, diagnosis):
        if wtype not in {"repair", "replace", "refund"}:
            raise ValidationError("Loại yêu cầu bảo hành không hợp lệ")
        item = self.repo.fetch_one("""
            SELECT oi.id, oi.variant_id
            FROM order_items oi
            JOIN orders o ON o.id=oi.order_id
            WHERE oi.id=%s AND o.customer_id=%s AND o.status='delivered'
        """, (order_item_id, customer_id))
        if not item:
            raise ValidationError("Chỉ có thể yêu cầu bảo hành cho đơn đã giao")
        serial = (serial or "").strip() or None
        if serial:
            match = self.repo.fetch_one("""
                SELECT serial FROM serial_numbers
                WHERE serial=%s AND variant_id=%s
                  AND sold_order_item_id=%s
                  AND status IN ('sold','in_warranty')
            """, (serial, item["variant_id"], order_item_id))
            if not match:
                raise ValidationError("Số serial không thuộc sản phẩm trong đơn này")
            active_ticket = self.repo.fetch_one("""
                SELECT id FROM warranty_tickets
                WHERE serial=%s AND status NOT IN ('closed','rejected')
                LIMIT 1
            """, (serial,))
            if active_ticket:
                raise ValidationError("Serial này đang có phiếu bảo hành chưa xử lý xong")
        else:
            active_ticket = self.repo.fetch_one("""
                SELECT id FROM warranty_tickets
                WHERE order_item_id=%s AND serial IS NULL
                  AND status NOT IN ('closed','rejected')
                LIMIT 1
            """, (order_item_id,))
            if active_ticket:
                raise ValidationError("Sản phẩm này đang có phiếu bảo hành chưa xử lý xong")
        diagnosis = (diagnosis or "").strip()
        if not diagnosis:
            raise ValidationError("Vui lòng mô tả tình trạng sản phẩm")
        return self.repo.execute("""
            INSERT INTO warranty_tickets(order_item_id, serial, type, diagnosis)
            VALUES (%s,%s,%s,%s)
        """, (order_item_id, serial, wtype, diagnosis))

    def staff_queue(self):
        return self.repo.fetch_all("""
            SELECT wt.*, oi.order_id, oi.product_name, oi.sku,
                   u.full_name AS customer_name, u.username AS customer_username
            FROM warranty_tickets wt
            JOIN order_items oi ON oi.id=wt.order_item_id
            JOIN orders o ON o.id=oi.order_id
            JOIN users u ON u.id=o.customer_id
            ORDER BY wt.created_at DESC
            LIMIT 200
        """)

    def update_ticket(self, ticket_id, status, diagnosis, resolution):
        with self.repo.cursor() as cur:
            cur.execute("""
                SELECT status, type FROM warranty_tickets
                WHERE id=%s FOR UPDATE
            """, (ticket_id,))
            ticket = cur.fetchone()
            if not ticket:
                raise NotFound("Phiếu bảo hành không tồn tại")

            transitions = {
                "received": {"diagnosing", "rejected"},
                "diagnosing": {"rejected", "repaired", "replaced", "refunded"},
                "approved": {"replaced", "refunded", "closed"},
                "repaired": {"closed"},
                "replaced": {"closed"},
                "refunded": {"closed"},
                "rejected": {"closed"},
            }
            if status not in transitions.get(ticket["status"], set()):
                raise ValidationError(
                    f"Không thể chuyển phiếu từ {ticket['status']} sang {status}"
                )
            if status in {"replaced", "refunded"} and ticket["type"] == "repair":
                raise ValidationError("Yêu cầu sửa chữa không thể đổi mới hoặc hoàn tiền")
            if status == "repaired" and ticket["type"] != "repair":
                raise ValidationError("Chỉ yêu cầu sửa chữa mới có thể chuyển sang đã sửa")
            if status == "replaced" and ticket["type"] != "replace":
                raise ValidationError("Chỉ yêu cầu đổi mới mới có thể chuyển sang đã đổi")
            if status == "refunded" and ticket["type"] != "refund":
                raise ValidationError("Chỉ yêu cầu hoàn tiền mới có thể chuyển sang đã hoàn")

            cur.execute("""
                UPDATE warranty_tickets
                SET status=%s, diagnosis=%s, resolution=%s
                WHERE id=%s
            """, (
                status,
                (diagnosis or "").strip() or None,
                (resolution or "").strip() or None,
                ticket_id,
            ))