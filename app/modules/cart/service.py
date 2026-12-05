from app.core.base_repository import BaseRepository


class CartService:
    def __init__(self):
        self.repo = BaseRepository()

    def _get_or_create_cart(self, customer_id):
        row = self.repo.fetch_one(
            "SELECT id FROM carts WHERE customer_id=%s", (customer_id,))
        if row:
            return row["id"]
        return self.repo.execute(
            "INSERT INTO carts(customer_id) VALUES (%s)", (customer_id,))

    def add(self, customer_id, variant_id, qty=1):
        cart_id = self._get_or_create_cart(customer_id)
        existing = self.repo.fetch_one(
            "SELECT id FROM cart_items WHERE cart_id=%s AND variant_id=%s",
            (cart_id, variant_id))
        if existing:
            self.repo.execute(
                "UPDATE cart_items SET qty=qty+%s WHERE id=%s",
                (qty, existing["id"]))
        else:
            self.repo.execute(
                "INSERT INTO cart_items(cart_id,variant_id,qty) VALUES (%s,%s,%s)",
                (cart_id, variant_id, qty))

    def get_items(self, customer_id):
        items = self.repo.fetch_all("""
            SELECT ci.id, ci.qty, pv.id AS variant_id, pv.sku,
                   pv.variant_name, pv.price, p.name AS product_name,
                   p.category_id,
                   p.status AS product_status,
                   COALESCE(vs.total_available, 0) AS stock_qty
            FROM cart_items ci
            JOIN carts c ON ci.cart_id=c.id
            JOIN product_variants pv ON ci.variant_id=pv.id
            JOIN products p ON pv.product_id=p.id
            LEFT JOIN v_variant_stock vs ON vs.variant_id=pv.id
            WHERE c.customer_id=%s
        """, (customer_id,))
        from app.modules.promotion.service import PromotionService
        return PromotionService().add_sale_prices(items, price_key="price")

    def count(self, customer_id):
        row = self.repo.fetch_one("""
            SELECT COALESCE(SUM(ci.qty),0) AS total
            FROM cart_items ci JOIN carts c ON ci.cart_id=c.id
            WHERE c.customer_id=%s
        """, (customer_id,))
        return int(row["total"] or 0)

    def remove(self, cart_item_id):
        self.repo.execute("DELETE FROM cart_items WHERE id=%s", (cart_item_id,))

    def clear(self, customer_id):
        self.repo.execute("""
            DELETE ci FROM cart_items ci JOIN carts c ON ci.cart_id=c.id
            WHERE c.customer_id=%s
        """, (customer_id,))