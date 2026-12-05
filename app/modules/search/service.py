from app.core.base_repository import BaseRepository
from app.modules.promotion.service import PromotionService


class SearchService:
    HIDDEN_CATEGORY_SLUGS = (
        "may-cu",
        "thu-cu",
        "sim",
        "the-cao",
        "dich-vu-tien-ich",
        "gia-dung",
        "may-in",
    )

    def __init__(self):
        self.repo = BaseRepository()

    def search(self, keyword=None, min_price=None, max_price=None,
               brand_id=None, sort="newest", category_id=None):
        sql = """
            SELECT p.id, p.name, c.id AS category_id, c.name AS category,
                   MIN(pv.price) AS min_price,
                   (SELECT url FROM product_images WHERE product_id=p.id LIMIT 1) AS image,
                   b.name AS brand
            FROM products p
            JOIN brands b ON p.brand_id=b.id
            JOIN categories c ON c.id=p.category_id
            JOIN product_variants pv
              ON pv.product_id=p.id AND pv.status='active'
            WHERE p.status='active'
              AND c.slug NOT IN (%s,%s,%s,%s,%s,%s,%s)
        """
        params = list(self.HIDDEN_CATEGORY_SLUGS)
        if keyword:
            sql += " AND (p.name LIKE %s OR b.name LIKE %s)"
            params += [f"%{keyword}%", f"%{keyword}%"]
        if min_price is not None:
            sql += " AND pv.price >= %s"
            params.append(min_price)
        if max_price is not None:
            sql += " AND pv.price <= %s"
            params.append(max_price)
        if brand_id:
            sql += " AND p.brand_id = %s"
            params.append(brand_id)
        if category_id:
            sql += """
                AND (
                    p.category_id = %s
                    OR p.category_id IN (
                        SELECT id FROM categories WHERE parent_id = %s
                    )
                )
            """
            params.extend((category_id, category_id))

        sql += " GROUP BY p.id"
        if sort == "price_asc":
            sql += " ORDER BY min_price ASC"
        elif sort == "price_desc":
            sql += " ORDER BY min_price DESC"
        else:
            sql += " ORDER BY p.created_at DESC"

        products = self.repo.fetch_all(sql, params)
        return PromotionService().add_sale_prices(products)

    def list_brands(self):
        return self.repo.fetch_all("SELECT id, name FROM brands ORDER BY name")

    def list_categories(self):
        return self.repo.fetch_all("""
            SELECT id, parent_id, name, slug, level FROM categories
            WHERE status='active'
              AND slug NOT IN (%s,%s,%s,%s,%s,%s,%s)
            ORDER BY CASE slug
                WHEN 'dien-thoai' THEN 1
                WHEN 'laptop' THEN 2
                WHEN 'phu-kien' THEN 3
                WHEN 'smartwatch' THEN 4
                WHEN 'dong-ho' THEN 5
                WHEN 'tablet' THEN 6
                ELSE 99
            END, name
        """, self.HIDDEN_CATEGORY_SLUGS)