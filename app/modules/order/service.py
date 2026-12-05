import re

from app.core.base_repository import BaseRepository
from app.core.exceptions import NotFound, ValidationError
from app.modules.cart.service import CartService
from app.modules.notifications.service import NotificationService
from app.modules.promotion.service import PromotionService


class OrderService:
    def __init__(self):
        self.repo = BaseRepository()
        self.cart = CartService()
        self.promotion = PromotionService()

    def place_order(self, customer_id, shipping_address, phone, voucher_code=None,
                    payment_method="cod"):
        if payment_method not in {"cod", "vnpay"}:
            raise ValidationError("Phương thức thanh toán không hợp lệ")
        phone = (phone or "").strip()
        if not re.fullmatch(r"[0-9]{10}", phone):
            raise ValidationError("Số điện thoại phải gồm đúng 10 chữ số")
        items = self.cart.get_items(customer_id)
        if not items:
            raise ValidationError("Giỏ hàng trống")

        subtotal = 0
        cost_total = 0
        promotions = self.promotion.list_active_promotions()
        promotion_discount = 0
        for i in items:
            if i.get("product_status") != "active":
                raise ValidationError(f"SKU {i['sku']} đã ngừng kinh doanh")
            # Lấy tồn kho từ View
            variant = self.repo.fetch_one(
                "SELECT price, cost_price, total_available FROM v_variant_stock WHERE variant_id=%s",
                (i["variant_id"],))
            if not variant or variant["total_available"] < i["qty"]:
                raise ValidationError(f"SKU {i['sku']} không đủ tồn kho")
            subtotal += float(variant["price"]) * i["qty"]
            cost_total += float(variant["cost_price"]) * i["qty"]
            line_discount, _ = self.promotion.product_discount(
                float(variant["price"]), i["category_id"], promotions,
            )
            promotion_discount += line_discount * i["qty"]

        discount = 0
        voucher_id = None
        if voucher_code:
            # 1. Tính tiền giảm giá
            discount = self.promotion.apply_voucher(
                voucher_code, subtotal, customer_id)
            discount = min(discount, subtotal - promotion_discount)
            # 2. Lấy voucher_id
            v_row = self.repo.fetch_one("SELECT id FROM vouchers WHERE code=%s", (voucher_code,))
            if v_row:
                voucher_id = v_row["id"]

        shipping_fee = 30000
        discount += promotion_discount
        total = subtotal - discount + shipping_fee

        # 3. Tạo đơn hàng
        order_id = self.repo.execute("""
            INSERT INTO orders(customer_id, status, subtotal, discount,
                shipping_fee, total_amount, cost_amount, shipping_address, phone, voucher_id)
            VALUES (%s,'pending',%s,%s,%s,%s,%s,%s,%s,%s)
        """, (customer_id, subtotal, discount, shipping_fee, total,
              cost_total, shipping_address, phone, voucher_id))

        self.repo.execute("""
            INSERT INTO payments(order_id, method, amount, status)
            VALUES (%s, %s, %s, 'pending')
        """, (order_id, payment_method, total))

        # 4. Ghi log sử dụng voucher vào bảng mới
        if voucher_id:
            self.repo.execute("""
                INSERT INTO voucher_usages(voucher_id, user_id, order_id)
                VALUES (%s, %s, %s)
            """, (voucher_id, customer_id, order_id))

        for i in items:
            # 5. Tạo chi tiết đơn hàng
            self.repo.execute("""
                INSERT INTO order_items(order_id, variant_id, sku, product_name,
                    qty, unit_price, cost_price)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, (order_id, i["variant_id"], i["sku"], i["product_name"],
                  i["qty"], i["price"], 0))

            # 6. Trừ kho trực tiếp (mặc định kho ID=1)
            self.repo.execute("""
                UPDATE stock SET on_hand = on_hand - %s
                WHERE warehouse_id=1 AND variant_id=%s
            """, (i["qty"], i["variant_id"]))

            # 7. Ghi log xuất kho (Trigger sẽ kiểm tra qty < 0)
            self.repo.execute("""
                INSERT INTO stock_movements(warehouse_id, variant_id, type, qty, ref_type, ref_id)
                VALUES (1, %s, 'EXPORT', %s, 'ORDER', %s)
            """, (i["variant_id"], -i["qty"], order_id))

        self.cart.clear(customer_id)
        if payment_method == "cod":
            self.process_automatically(order_id)
        return order_id

    def process_automatically(self, order_id):
        """Tự xử lý toàn bộ đơn hàng: xác nhận, tạo vận đơn và hoàn tất giao hàng."""
        with self.repo.cursor() as cur:
            cur.execute(
                "SELECT id, customer_id, status, total_amount "
                "FROM orders WHERE id=%s FOR UPDATE",
                (order_id,),
            )
            order = cur.fetchone()
            if not order or order["status"] == "delivered":
                return
            if order["status"] in {"cancelled", "returned", "refunded"}:
                return

            customer_id = order["customer_id"]

            if order["status"] == "pending":
                cur.execute(
                    "UPDATE orders SET status='confirmed' WHERE id=%s",
                    (order_id,),
                )
                cur.execute("""
                    INSERT INTO order_status_history(
                        order_id, from_status, to_status, changed_by, note
                    )
                    VALUES (%s,'pending','confirmed',%s,%s)
                """, (order_id, customer_id, "Hệ thống tự động xác nhận"))

            cur.execute(
                "UPDATE orders SET status='shipping' WHERE id=%s",
                (order_id,),
            )
            cur.execute("""
                INSERT INTO order_status_history(
                    order_id, from_status, to_status, changed_by, note
                )
                VALUES (%s,'confirmed','shipping',%s,%s)
            """, (order_id, customer_id, "Hệ thống tự động tạo và gửi vận đơn"))

            cur.execute(
                "SELECT id FROM shipments WHERE order_id=%s ORDER BY id DESC LIMIT 1",
                (order_id,),
            )
            shipment = cur.fetchone()
            if not shipment:
                tracking_no = f"DM-AUTO-{order_id:06d}"
                cur.execute("""
                    INSERT INTO shipments(order_id, carrier, tracking_no, status, fee)
                    VALUES (%s,'GHTK',%s,'delivered',30000)
                """, (order_id, tracking_no))
                shipment_id = cur.lastrowid
            else:
                shipment_id = shipment["id"]
                cur.execute(
                    "UPDATE shipments SET status='delivered' WHERE id=%s",
                    (shipment_id,),
                )

            cur.execute(
                "UPDATE orders SET status='delivered' WHERE id=%s",
                (order_id,),
            )
            cur.execute("""
                INSERT INTO order_status_history(
                    order_id, from_status, to_status, changed_by, note
                )
                VALUES (%s,'shipping','delivered',%s,%s)
            """, (order_id, customer_id, "Hệ thống tự động hoàn tất giao hàng"))

            cur.execute(
                "UPDATE payments SET status='success', paid_at=NOW() "
                "WHERE order_id=%s AND status<>'success'",
                (order_id,),
            )

            NotificationService.insert_for_user(
                cur,
                customer_id,
                "order",
                f"Đơn hàng #{order_id} đã hoàn tất",
                "Đơn hàng đã được hệ thống xác nhận, vận chuyển và giao thành công.",
                "/order/history",
            )

    def history(self, customer_id):
        return self.repo.fetch_all("""
            SELECT o.*,
                   (SELECT p.method FROM payments p
                    WHERE p.order_id=o.id ORDER BY p.id DESC LIMIT 1)
                       AS payment_method,
                   (SELECT p.status FROM payments p
                    WHERE p.order_id=o.id ORDER BY p.id DESC LIMIT 1)
                       AS payment_status,
                   (SELECT s.status FROM shipments s
                    WHERE s.order_id=o.id ORDER BY s.id DESC LIMIT 1)
                       AS shipment_status,
                   (SELECT s.tracking_no FROM shipments s
                    WHERE s.order_id=o.id ORDER BY s.id DESC LIMIT 1)
                       AS tracking_no,
                   (SELECT s.carrier FROM shipments s
                    WHERE s.order_id=o.id ORDER BY s.id DESC LIMIT 1)
                       AS carrier
            FROM orders o
            WHERE o.customer_id=%s
            ORDER BY o.created_at DESC
        """, (customer_id,))

    def list_for_staff(self):
        return self.repo.fetch_all("""
            SELECT o.*, u.username AS customer_username, u.full_name AS customer_name,
                   s.id AS shipment_id, s.carrier, s.tracking_no,
                   s.status AS shipment_status
            FROM orders o
            JOIN users u ON u.id = o.customer_id
            LEFT JOIN shipments s ON s.id=(
                SELECT MAX(latest.id) FROM shipments latest
                WHERE latest.order_id=o.id
            )
            ORDER BY o.created_at DESC
            LIMIT 200
        """)

    def get(self, order_id):
        order = self.repo.fetch_one("SELECT * FROM orders WHERE id=%s", (order_id,))
        if order:
            order["items"] = self.repo.fetch_all(
                "SELECT * FROM order_items WHERE order_id=%s", (order_id,))
            # Truy vấn thẳng vào bảng users vì customer_id thực chất là user_id
            u = self.repo.fetch_one(
                "SELECT full_name FROM users WHERE id=%s",
                (order["customer_id"],))
            order["customer_name"] = u["full_name"] if u else "Khách"
        return order

    def update_status(self, order_id, new_status, changed_by, note=None):
        transitions = {
            "pending": {"confirmed", "cancelled"},
            "confirmed": {"shipping", "cancelled"},
            "shipping": {"delivered", "returned"},
            "delivered": {"returned"},
        }
        if new_status not in {
            "pending", "confirmed", "shipping", "delivered",
            "cancelled", "returned", "refunded",
        }:
            raise ValidationError("Trạng thái đơn hàng không hợp lệ")

        with self.repo.cursor() as cur:
            cur.execute(
                "SELECT status, customer_id FROM orders WHERE id=%s",
                (order_id,),
            )
            order = cur.fetchone()
            if not order:
                raise NotFound("Đơn hàng không tồn tại")
            old_status = order["status"]
            if new_status not in transitions.get(old_status, set()):
                raise ValidationError(
                    f"Không thể chuyển đơn từ {old_status} sang {new_status}"
                )
            cur.execute(
                "UPDATE orders SET status=%s WHERE id=%s",
                (new_status, order_id),
            )
            cur.execute("""
                INSERT INTO order_status_history(
                    order_id, from_status, to_status, changed_by, note
                )
                VALUES (%s,%s,%s,%s,%s)
            """, (order_id, old_status, new_status, changed_by, note))
            status_messages = {
                "confirmed": "đã được xác nhận",
                "shipping": "đang được giao đến bạn",
                "delivered": "đã được giao thành công",
                "cancelled": "đã bị hủy",
                "returned": "đang được hoàn trả",
            }
            NotificationService.insert_for_user(
                cur,
                order["customer_id"],
                "order",
                f"Cập nhật đơn hàng #{order_id}",
                f"Đơn hàng #{order_id} {status_messages.get(new_status, new_status)}.",
                "/order/history",
            )