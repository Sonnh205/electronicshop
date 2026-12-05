from app.core.base_repository import BaseRepository


class CatalogRepository(BaseRepository):
    def list_home_products(self, sort="newest", limit=24):
        order_by = {
            "featured": "sold_qty DESC, p.created_at DESC",
            "price": "min_price ASC, p.created_at DESC",
            "newest": "p.created_at DESC, p.id DESC",
        }.get(sort, "p.created_at DESC, p.id DESC")
        return self.fetch_all(f"""
            SELECT p.id, p.name, p.slug, b.name AS brand, c.name AS category,
                   c.id AS category_id,
                   MIN(pv.price) AS min_price, MAX(pv.price) AS max_price,
                   (SELECT url FROM product_images
                    WHERE product_id=p.id ORDER BY sort_order, id LIMIT 1) AS image,
                   MAX(COALESCE(sales.sold_qty, 0)) AS sold_qty
            FROM products p
            JOIN brands b ON p.brand_id=b.id
            JOIN categories c ON p.category_id=c.id
            JOIN product_variants pv
              ON pv.product_id=p.id AND pv.status='active'
            LEFT JOIN (
                SELECT pv.product_id, SUM(oi.qty) AS sold_qty
                FROM order_items oi
                JOIN product_variants pv ON pv.id=oi.variant_id
                JOIN orders o ON o.id=oi.order_id
                WHERE o.status NOT IN ('cancelled','returned','refunded')
                GROUP BY pv.product_id
            ) sales ON sales.product_id=p.id
            WHERE p.status='active'
            GROUP BY p.id
            ORDER BY {order_by}
            LIMIT %s
        """, (limit,))

    def list_products(self, category_id=None, brand_id=None, limit=100):
        sql = """
            SELECT p.id, p.name, p.slug, b.name AS brand, c.name AS category,
                   c.id AS category_id,
                   MIN(pv.price) AS min_price, MAX(pv.price) AS max_price,
                   (SELECT url FROM product_images WHERE product_id=p.id LIMIT 1) AS image
            FROM products p
            JOIN brands b ON p.brand_id=b.id
            JOIN categories c ON p.category_id=c.id
            JOIN product_variants pv
              ON pv.product_id=p.id AND pv.status='active'
            WHERE p.status='active'
        """
        params = []
        if category_id:
            sql += " AND p.category_id=%s"
            params.append(category_id)
        if brand_id:
            sql += " AND p.brand_id=%s"
            params.append(brand_id)
        sql += " GROUP BY p.id LIMIT %s"
        params.append(limit)
        return self.fetch_all(sql, params)

    def get_product(self, product_id):
        return self.fetch_one("""
            SELECT p.*, b.name AS brand_name, c.name AS category_name,
                   c.slug AS category_slug,
                   (SELECT url FROM product_images
                    WHERE product_id=p.id
                    ORDER BY sort_order, id
                    LIMIT 1) AS image
            FROM products p
            JOIN brands b ON p.brand_id=b.id
            JOIN categories c ON p.category_id=c.id
            WHERE p.id=%s AND p.status='active'
        """, (product_id,))

    def variants_of(self, product_id):
        return self.fetch_all("""
            SELECT pv.*, COALESCE(vs.total_available, 0) AS stock_qty
            FROM product_variants pv
            LEFT JOIN v_variant_stock vs ON vs.variant_id = pv.id
            WHERE pv.product_id=%s AND pv.status='active'
        """, (product_id,))

    def specs_of(self, product_id):
        return self.fetch_all("""
            SELECT s.name, s.unit, psv.value
            FROM product_spec_values psv
            JOIN specifications s ON psv.spec_id=s.id
            WHERE psv.product_id=%s
        """, (product_id,))