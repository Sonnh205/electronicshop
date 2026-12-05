import json
import math
import re
from datetime import datetime
from mysql.connector.errors import IntegrityError

from app.core.base_repository import BaseRepository
from app.core.exceptions import ValidationError
from app.modules.notifications.service import NotificationService


class PromotionService:
    def __init__(self):
        self.repo = BaseRepository()

    @staticmethod
    def _parse_rule(rule_json):
        try:
            rule = json.loads(rule_json) if isinstance(rule_json, str) else rule_json
            if not isinstance(rule, dict):
                return None
            rule_type = rule.get("type")
            value = float(rule.get("value"))
            if not math.isfinite(value) or value <= 0:
                return None
            if rule_type == "percent" and value <= 100:
                return {"type": rule_type, "value": value}
            if rule_type == "fixed":
                return {"type": rule_type, "value": value}
        except (TypeError, ValueError, json.JSONDecodeError):
            return None
        return None

    @staticmethod
    def product_discount(price, category_id, promotions):
        best_discount = 0
        promotion_name = None
        for promotion in promotions:
            category_ids = promotion.get(
                "category_ids", {promotion.get("category_id")}
            )
            if promotion["scope"] == "category" and category_id not in category_ids:
                continue
            rule = PromotionService._parse_rule(promotion["rule_json"])
            if not rule:
                continue
            discount = (
                price * rule["value"] / 100
                if rule["type"] == "percent"
                else rule["value"]
            )
            discount = min(price, discount)
            if discount > best_discount:
                best_discount = discount
                promotion_name = promotion["name"]
        return best_discount, promotion_name

    def add_sale_prices(self, products, price_key="min_price", category_id=None):
        if not products:
            return products
        promotions = self.list_active_promotions()
        for product in products:
            price = float(product[price_key])
            product_category_id = product.get("category_id", category_id)
            discount, promotion_name = self.product_discount(
                price, product_category_id, promotions,
            )
            product["sale_price"] = max(0, price - discount)
            product["discount_amount"] = discount
            product["promotion_name"] = promotion_name
            product["discount_percent"] = (
                round(discount * 100 / price) if price else 0
            )
        return products

    def list_active_promotions(self):
        promotions = self.repo.fetch_all("""
            SELECT id, name, scope, category_id, rule_json
            FROM promotions
            WHERE status='active' AND start_at<=NOW() AND end_at>NOW()
            ORDER BY start_at DESC, id DESC
        """)
        if not promotions:
            return promotions

        children_by_parent = {}
        for category in self.repo.fetch_all(
            "SELECT id, parent_id FROM categories"
        ):
            if category["parent_id"] is not None:
                children_by_parent.setdefault(category["parent_id"], []).append(
                    category["id"]
                )
        for promotion in promotions:
            descendants = {promotion["category_id"]}
            pending = [promotion["category_id"]]
            while pending:
                parent_id = pending.pop()
                for child_id in children_by_parent.get(parent_id, []):
                    if child_id not in descendants:
                        descendants.add(child_id)
                        pending.append(child_id)
            promotion["category_ids"] = descendants
        return promotions

    def apply_voucher(self, code, subtotal, customer_id=None):
        v = self.repo.fetch_one(
            "SELECT * FROM vouchers WHERE code=%s AND status IN ('active','pending')",
            (code,),
        )
        if not v:
            raise ValidationError("Voucher không hợp lệ")
        now = datetime.now()
        if not v["start_at"] <= now < v["end_at"]:
            raise ValidationError("Mã giảm giá chưa bắt đầu hoặc đã hết hạn")
        if subtotal < float(v["min_order"]):
            raise ValidationError("Chưa đạt giá trị tối thiểu")
        if v["max_uses"] and v["used_count"] >= v["max_uses"]:
            raise ValidationError("Voucher đã hết lượt")
        if customer_id and v["per_user_limit"]:
            usage = self.repo.fetch_one("""
                SELECT COUNT(*) AS used
                FROM voucher_usages
                WHERE voucher_id=%s AND user_id=%s
            """, (v["id"], customer_id))
            if usage["used"] >= v["per_user_limit"]:
                raise ValidationError("Bạn đã sử dụng hết lượt của mã giảm giá")
        if v["type"] == "fixed":
            discount = float(v["value"])
        else:
            discount = subtotal * float(v["value"]) / 100
        discount = min(discount, subtotal)
        with self.repo.cursor() as cur:
            cur.execute("""
                UPDATE vouchers SET used_count=used_count+1, status='active'
                WHERE id=%s AND status IN ('active','pending')
                  AND start_at<=NOW() AND end_at>NOW()
                  AND (max_uses=0 OR used_count<max_uses)
            """, (v["id"],))
            if cur.rowcount != 1:
                raise ValidationError("Mã giảm giá đã hết lượt hoặc không còn hiệu lực")
        return discount

    def create_promotion(self, name, scope, rule_json, budget,
                         start_at, end_at, category_id=None):
        name = (name or "").strip()
        scope = (scope or "").strip()
        if not name or len(name) > 150:
            raise ValidationError("Tên chương trình phải từ 1 đến 150 ký tự")
        if scope not in {"all", "category"}:
            raise ValidationError("Phạm vi khuyến mãi không hợp lệ")
        if scope == "category":
            try:
                category_id = int(category_id)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Vui lòng chọn danh mục áp dụng") from exc
            category = self.repo.fetch_one("""
                SELECT id FROM categories WHERE id=%s AND status='active'
            """, (category_id,))
            if not category:
                raise ValidationError("Danh mục áp dụng không tồn tại")
        else:
            category_id = None
        try:
            budget = float(budget)
            start = datetime.fromisoformat(start_at)
            end = datetime.fromisoformat(end_at)
            rule = json.loads(rule_json)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ValidationError("Thời gian, ngân sách hoặc quy tắc khuyến mãi không hợp lệ") from exc
        if not math.isfinite(budget) or budget < 0:
            raise ValidationError("Ngân sách phải là số không âm")
        if end <= start:
            raise ValidationError("Thời gian kết thúc phải sau thời gian bắt đầu")
        if not isinstance(rule, dict):
            raise ValidationError("Quy tắc khuyến mãi phải là một đối tượng JSON")
        if not self._parse_rule(rule):
            raise ValidationError(
                "Quy tắc phải có type là percent hoặc fixed và value hợp lệ"
            )

        now = datetime.now()
        status = "expired" if end <= now else "active" if start <= now else "scheduled"
        with self.repo.cursor() as cur:
            cur.execute("""
                INSERT INTO promotions(
                    name, scope, category_id, rule_json, budget, start_at, end_at, status
                )
                VALUES (%s,%s,%s,JSON_EXTRACT(%s,'$'),%s,%s,%s,%s)
            """, (
                name, scope, category_id, json.dumps(rule, ensure_ascii=False), budget,
                start.strftime("%Y-%m-%d %H:%M:%S"),
                end.strftime("%Y-%m-%d %H:%M:%S"), status,
            ))
            promotion_id = cur.lastrowid
            NotificationService.insert_promotion_notifications(cur, promotion_id)
        return promotion_id

    def list_categories(self):
        return self.repo.fetch_all("""
            SELECT id, name FROM categories
            WHERE status='active'
            ORDER BY name
        """)

    def list_promotions(self):
        return self.repo.fetch_all("""
            SELECT id, name, scope, budget, start_at, end_at,
                   CASE
                       WHEN end_at <= NOW() THEN 'expired'
                       WHEN start_at <= NOW() THEN 'active'
                       ELSE 'scheduled'
                   END AS status
            FROM promotions
            ORDER BY start_at DESC
            LIMIT 100
        """)

    def list_vouchers(self):
        return self.repo.fetch_all("""
            SELECT id, code, type, value, min_order, max_uses, used_count,
                   start_at, end_at,
                   CASE
                       WHEN end_at <= NOW() THEN 'expired'
                       WHEN start_at <= NOW() THEN 'active'
                       ELSE 'scheduled'
                   END AS status
            FROM vouchers
            ORDER BY start_at DESC
            LIMIT 200
        """)

    def list_available_vouchers(self, customer_id):
        return self.repo.fetch_all("""
            SELECT v.id, v.code, v.type, v.value, v.min_order,
                   v.start_at, v.end_at
            FROM vouchers v
            LEFT JOIN (
                SELECT voucher_id, COUNT(*) AS used_count
                FROM voucher_usages
                WHERE user_id=%s
                GROUP BY voucher_id
            ) vu ON vu.voucher_id=v.id
            WHERE v.status IN ('active','pending')
              AND v.start_at<=NOW() AND v.end_at>NOW()
              AND (v.max_uses=0 OR v.used_count<v.max_uses)
              AND (v.per_user_limit=0
                   OR COALESCE(vu.used_count,0)<v.per_user_limit)
            ORDER BY v.end_at, v.code
        """, (customer_id,))

    def create_voucher(self, code, voucher_type, value, min_order, max_uses,
                       start_at, end_at):
        code = (code or "").strip().upper()
        if not re.fullmatch(r"[A-Z0-9_-]{1,50}", code):
            raise ValidationError("Mã giảm giá chỉ gồm chữ, số, gạch ngang hoặc gạch dưới")
        if voucher_type not in {"fixed", "percent"}:
            raise ValidationError("Loại mã giảm giá không hợp lệ")
        try:
            value = float(value)
            min_order = float(min_order)
            max_uses = int(max_uses)
            start = datetime.fromisoformat(start_at)
            end = datetime.fromisoformat(end_at)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Giá trị hoặc thời gian mã giảm giá không hợp lệ") from exc
        if not math.isfinite(value) or not math.isfinite(min_order):
            raise ValidationError("Giá trị mã giảm giá không hợp lệ")
        if voucher_type == "fixed" and value <= 0:
            raise ValidationError("Mức giảm cố định phải lớn hơn 0")
        if voucher_type == "percent" and not 0 < value <= 100:
            raise ValidationError("Mức giảm phần trăm phải từ trên 0 đến 100")
        if min_order < 0 or max_uses < 0:
            raise ValidationError("Điều kiện áp dụng không thể âm")
        if end <= start or end <= datetime.now():
            raise ValidationError("Thời gian kết thúc phải ở tương lai và sau thời gian bắt đầu")
        if self.repo.fetch_one("SELECT id FROM vouchers WHERE code=%s", (code,)):
            raise ValidationError("Mã giảm giá đã tồn tại")
        status = "active" if start <= datetime.now() else "pending"
        with self.repo.cursor() as cur:
            try:
                cur.execute("""
                    INSERT INTO vouchers(
                        code, type, value, min_order, max_uses,
                        start_at, end_at, status
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                """, (
                    code, voucher_type, value, min_order, max_uses,
                    start.strftime("%Y-%m-%d %H:%M:%S"),
                    end.strftime("%Y-%m-%d %H:%M:%S"),
                    status,
                ))
            except IntegrityError as exc:
                if exc.errno == 1062:
                    raise ValidationError("Mã giảm giá đã tồn tại") from exc
                raise
            voucher_id = cur.lastrowid
            NotificationService.insert_voucher_notifications(cur, voucher_id)
        return voucher_id