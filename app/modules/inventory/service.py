from app.core.base_repository import BaseRepository
from app.core.exceptions import ValidationError


class InventoryService:
    def __init__(self):
        self.repo = BaseRepository()

    @staticmethod
    def _validate_stock_target(cur, warehouse_id, variant_id, reason):
        if len((reason or "").strip()) > 255:
            raise ValidationError("Ghi chú không được vượt quá 255 ký tự")
        cur.execute("""
            SELECT 1
            FROM warehouses w
            JOIN product_variants pv ON pv.id=%s
            WHERE w.id=%s AND w.status='active' AND pv.status='active'
        """, (variant_id, warehouse_id))
        if not cur.fetchone():
            raise ValidationError("Kho hoặc sản phẩm không tồn tại/đang ngừng hoạt động")

    def list_stock(self):
        return self.repo.fetch_all("""
            SELECT s.warehouse_id, s.variant_id, s.on_hand, s.qty_reserved,
                   w.name AS warehouse_name, pv.sku, pv.variant_name
            FROM stock s
            JOIN warehouses w ON w.id = s.warehouse_id
            JOIN product_variants pv ON pv.id = s.variant_id
            ORDER BY w.name, pv.sku
        """)

    def list_movements(self, limit=100):
        return self.repo.fetch_all("""
            SELECT sm.*, w.name AS warehouse_name, pv.sku
            FROM stock_movements sm
            JOIN warehouses w ON w.id = sm.warehouse_id
            JOIN product_variants pv ON pv.id = sm.variant_id
            ORDER BY sm.created_at DESC
            LIMIT %s
        """, (limit,))

    def list_variants(self):
        return self.repo.fetch_all("""
            SELECT id, sku, variant_name
            FROM product_variants
            WHERE status='active'
            ORDER BY sku
        """)

    def list_warehouses(self):
        return self.repo.fetch_all("""
            SELECT id, name
            FROM warehouses
            WHERE status='active'
            ORDER BY name
        """)

    def adjust_stock(self, warehouse_id, variant_id, delta, reason=""):
        if delta == 0:
            raise ValidationError("Số lượng điều chỉnh không thể bằng 0")
        with self.repo.cursor() as cur:
            self._validate_stock_target(cur, warehouse_id, variant_id, reason)
            cur.execute("""
                SELECT on_hand, qty_reserved FROM stock
                WHERE warehouse_id=%s AND variant_id=%s FOR UPDATE
            """, (warehouse_id, variant_id))
            stock = cur.fetchone()
            if not stock:
                raise ValidationError("Không tìm thấy mặt hàng trong kho")
            if stock["on_hand"] + delta < stock["qty_reserved"]:
                raise ValidationError(
                    "Tồn kho sau điều chỉnh không thể thấp hơn số lượng đang giữ"
                )
            cur.execute("""
                INSERT INTO stock_movements(
                    warehouse_id, variant_id, type, qty, ref_type, reason
                )
                VALUES (%s,%s,'ADJUST',%s,'MANUAL',%s)
            """, (warehouse_id, variant_id, delta, reason))
            cur.execute("""
                UPDATE stock SET on_hand=on_hand+%s
                WHERE warehouse_id=%s AND variant_id=%s
            """, (delta, warehouse_id, variant_id))

    def count_stock(self, warehouse_id, variant_id, counted_qty, reason=""):
        if counted_qty < 0:
            raise ValidationError("Số lượng kiểm kê không thể âm")
        with self.repo.cursor() as cur:
            self._validate_stock_target(cur, warehouse_id, variant_id, reason)
            cur.execute("""
                SELECT on_hand, qty_reserved
                FROM stock
                WHERE warehouse_id=%s AND variant_id=%s
                FOR UPDATE
            """, (warehouse_id, variant_id))
            stock = cur.fetchone()
            if not stock:
                raise ValidationError("Không tìm thấy mặt hàng trong kho")
            if counted_qty < stock["qty_reserved"]:
                raise ValidationError(
                    "Số lượng thực tế không thể thấp hơn số lượng đang được giữ"
                )
            delta = counted_qty - stock["on_hand"]
            if delta == 0:
                raise ValidationError("Số lượng kiểm kê không thay đổi")
            cur.execute("""
                INSERT INTO stock_movements(
                    warehouse_id, variant_id, type, qty, ref_type, reason
                )
                VALUES (%s,%s,'ADJUST',%s,'STOCK_COUNT',%s)
            """, (warehouse_id, variant_id, delta, reason))
            cur.execute("""
                UPDATE stock SET on_hand=%s
                WHERE warehouse_id=%s AND variant_id=%s
            """, (counted_qty, warehouse_id, variant_id))

    def import_stock(self, warehouse_id, variant_id, qty, reason=""):
        if qty <= 0:
            raise ValidationError("Số lượng nhập kho phải lớn hơn 0")
        # Trigger yêu cầu qty > 0 cho IMPORT
        with self.repo.cursor() as cur:
            self._validate_stock_target(cur, warehouse_id, variant_id, reason)
            cur.execute("""
                INSERT INTO stock_movements(
                    warehouse_id, variant_id, type, qty, reason
                )
                VALUES (%s,%s,'IMPORT',%s,%s)
            """, (warehouse_id, variant_id, qty, reason))

            cur.execute("""
                INSERT INTO stock(warehouse_id, variant_id, on_hand)
                VALUES (%s,%s,%s)
                ON DUPLICATE KEY UPDATE on_hand = on_hand + %s
            """, (warehouse_id, variant_id, qty, qty))

    def export_stock(self, warehouse_id, variant_id, qty, reason=""):
        if qty <= 0:
            raise ValidationError("Số lượng xuất kho phải lớn hơn 0")

        with self.repo.cursor() as cur:
            self._validate_stock_target(cur, warehouse_id, variant_id, reason)
            cur.execute("""
                UPDATE stock
                SET on_hand = on_hand - %s
                WHERE warehouse_id=%s AND variant_id=%s
                  AND on_hand - qty_reserved >= %s
            """, (qty, warehouse_id, variant_id, qty))
            if cur.rowcount != 1:
                raise ValidationError("Kho không đủ tồn khả dụng để xuất")

            cur.execute("""
                INSERT INTO stock_movements(
                    warehouse_id, variant_id, type, qty, reason
                )
                VALUES (%s,%s,'EXPORT',%s,%s)
            """, (warehouse_id, variant_id, -qty, reason))