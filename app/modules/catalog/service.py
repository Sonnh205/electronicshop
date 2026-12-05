import math
import re

from app.core.base_repository import BaseRepository
from app.core.exceptions import NotFound, ValidationError
from mysql.connector.errors import IntegrityError
from .repository import CatalogRepository


class CatalogService:
    def __init__(self):
        self.repo = CatalogRepository()
        self.base = BaseRepository()

    def list_products(self, category_id=None, brand_id=None):
        from app.modules.promotion.service import PromotionService

        products = self.repo.list_products(category_id, brand_id)
        return PromotionService().add_sale_prices(products)

    def home_products(self, sort="newest", limit=24):
        from app.modules.promotion.service import PromotionService

        products = self.repo.list_home_products(sort, limit)
        return PromotionService().add_sale_prices(products)

    def get_product(self, product_id):
        prod = self.repo.get_product(product_id)
        if not prod:
            return None
        prod["variants"] = self.repo.variants_of(product_id)
        from app.modules.promotion.service import PromotionService
        PromotionService().add_sale_prices(
            prod["variants"], price_key="price",
            category_id=prod["category_id"],
        )
        prod["specs"] = self.repo.specs_of(product_id)
        prod["reviews"] = self.repo.fetch_all("""
            SELECT pr.rating, pr.comment, pr.created_at, u.full_name
            FROM product_reviews pr
            JOIN users u ON u.id=pr.customer_id
            WHERE pr.product_id=%s
            ORDER BY pr.created_at DESC
        """, (product_id,))
        return prod

    def add_review(self, product_id, customer_id, rating, comment):
        try:
            rating = int(rating)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Điểm đánh giá không hợp lệ") from exc
        comment = (comment or "").strip()
        if not 1 <= rating <= 5:
            raise ValidationError("Điểm đánh giá phải từ 1 đến 5")
        if len(comment) > 2000:
            raise ValidationError("Nội dung đánh giá không được vượt quá 2000 ký tự")
        product = self.base.fetch_one(
            "SELECT id FROM products WHERE id=%s AND status='active'",
            (product_id,),
        )
        if not product:
            raise NotFound("Sản phẩm không tồn tại")
        purchase = self.base.fetch_one("""
            SELECT 1
            FROM orders o
            JOIN order_items oi ON oi.order_id=o.id
            JOIN product_variants pv ON pv.id=oi.variant_id
            WHERE o.customer_id=%s AND pv.product_id=%s AND o.status='delivered'
            LIMIT 1
        """, (customer_id, product_id))
        if not purchase:
            raise ValidationError("Chỉ khách đã nhận sản phẩm mới có thể đánh giá")
        if self.base.fetch_one("""
            SELECT id FROM product_reviews
            WHERE product_id=%s AND customer_id=%s
        """, (product_id, customer_id)):
            raise ValidationError("Bạn đã đánh giá sản phẩm này")
        try:
            self.base.execute("""
                INSERT INTO product_reviews(product_id, customer_id, rating, comment)
                VALUES (%s,%s,%s,%s)
            """, (product_id, customer_id, rating, comment or None))
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise ValidationError("Bạn đã đánh giá sản phẩm này") from exc
            raise

    def update_price(self, sku, new_price):
        self.base.execute(
            "UPDATE product_variants SET price=%s WHERE sku=%s",
            (new_price, sku))

    def get_variant_by_sku(self, sku):
        return self.base.fetch_one(
            "SELECT * FROM product_variants WHERE sku=%s", (sku,))

    def variants_for_management(self):
        return self.base.fetch_all("""
            SELECT pv.id, pv.sku, pv.variant_name, pv.price, pv.cost_price,
                   p.name AS product_name
            FROM product_variants pv
            JOIN products p ON p.id=pv.product_id
            WHERE pv.status='active' AND p.status='active'
            ORDER BY p.name, pv.sku
        """)

    def products_for_management(self):
        return self.base.fetch_all("""
            SELECT p.id, p.name, p.slug, p.description, p.status,
                   p.category_id, p.brand_id, c.name AS category_name,
                   b.name AS brand_name,
                   (SELECT url FROM product_images
                    WHERE product_id=p.id
                    ORDER BY sort_order, id
                    LIMIT 1) AS image
            FROM products p
            JOIN categories c ON c.id=p.category_id
            JOIN brands b ON b.id=p.brand_id
            ORDER BY p.name
        """)

    def categories_for_management(self):
        return self.base.fetch_all("""
            SELECT c.id, c.parent_id, c.name, c.slug, c.level, c.status,
                   parent.name AS parent_name
            FROM categories c
            LEFT JOIN categories parent ON parent.id=c.parent_id
            ORDER BY c.level, c.name
        """)

    def active_categories(self):
        return self.base.fetch_all("""
            SELECT id, name FROM categories
            WHERE status='active'
            ORDER BY name
        """)

    def active_brands(self):
        return self.base.fetch_all("""
            SELECT id, name FROM brands
            WHERE status='active'
            ORDER BY name
        """)

    @staticmethod
    def _validate_slug(slug, label):
        slug = (slug or "").strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValidationError(f"{label} phải là chữ thường không dấu, số hoặc dấu gạch ngang")
        return slug

    def create_category(self, name, slug, parent_id=None):
        name = (name or "").strip()
        slug = self._validate_slug(slug, "Slug danh mục")
        if not name or len(name) > 100:
            raise ValidationError("Tên danh mục phải từ 1 đến 100 ký tự")
        parent = None
        if parent_id:
            try:
                parent_id = int(parent_id)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Danh mục cha không hợp lệ") from exc
            parent = self.base.fetch_one(
                "SELECT id, level FROM categories WHERE id=%s AND status='active'",
                (parent_id,),
            )
            if not parent:
                raise NotFound("Danh mục cha không tồn tại hoặc đã ngừng hoạt động")
        level = int(parent["level"]) + 1 if parent else 1
        if level > 5:
            raise ValidationError("Danh mục không được sâu quá 5 cấp")
        if self.base.fetch_one(
            "SELECT id FROM categories WHERE slug=%s", (slug,)
        ):
            raise ValidationError("Slug danh mục đã tồn tại")
        try:
            self.base.execute("""
                INSERT INTO categories(parent_id, name, slug, level)
                VALUES (%s,%s,%s,%s)
            """, (parent_id, name, slug, level))
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise ValidationError("Slug danh mục đã tồn tại") from exc
            raise

    def update_category(self, category_id, name, slug, status):
        name = (name or "").strip()
        slug = self._validate_slug(slug, "Slug danh mục")
        if not name or len(name) > 100:
            raise ValidationError("Tên danh mục phải từ 1 đến 100 ký tự")
        if status not in {"active", "inactive"}:
            raise ValidationError("Trạng thái danh mục không hợp lệ")
        category = self.base.fetch_one(
            "SELECT id FROM categories WHERE id=%s", (category_id,))
        if not category:
            raise NotFound("Danh mục không tồn tại")
        duplicate = self.base.fetch_one(
            "SELECT id FROM categories WHERE slug=%s AND id<>%s",
            (slug, category_id),
        )
        if duplicate:
            raise ValidationError("Slug danh mục đã tồn tại")
        try:
            self.base.execute("""
                UPDATE categories SET name=%s, slug=%s, status=%s WHERE id=%s
            """, (name, slug, status, category_id))
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise ValidationError("Slug danh mục đã tồn tại") from exc
            raise

    def create_product(self, name, slug, description, category_id, brand_id,
                       sku, variant_name, price, cost_price, image_url=None):
        name = (name or "").strip()
        description = (description or "").strip() or None
        slug = self._validate_slug(slug, "Slug sản phẩm")
        sku = (sku or "").strip().upper()
        variant_name = (variant_name or "").strip() or None
        if not name or len(name) > 200:
            raise ValidationError("Tên sản phẩm phải từ 1 đến 200 ký tự")
        if len(sku) > 50 or not re.fullmatch(r"[A-Z0-9_-]+", sku):
            raise ValidationError("SKU chỉ chứa chữ in hoa, số, gạch ngang hoặc gạch dưới")
        try:
            category_id, brand_id = int(category_id), int(brand_id)
            price, cost_price = float(price), float(cost_price)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Danh mục, thương hiệu hoặc giá không hợp lệ") from exc
        if not math.isfinite(price) or price <= 0:
            raise ValidationError("Giá bán phải lớn hơn 0")
        if not math.isfinite(cost_price) or cost_price < 0:
            raise ValidationError("Giá vốn không thể âm")
        if not self.base.fetch_one(
            "SELECT id FROM categories WHERE id=%s AND status='active'",
            (category_id,),
        ):
            raise NotFound("Danh mục không tồn tại hoặc đã ngừng hoạt động")
        if not self.base.fetch_one(
            "SELECT id FROM brands WHERE id=%s AND status='active'", (brand_id,)
        ):
            raise NotFound("Thương hiệu không tồn tại hoặc đã ngừng hoạt động")
        try:
            with self.base.cursor() as cur:
                cur.execute("""
                    INSERT INTO products(category_id, brand_id, name, slug, description)
                    VALUES (%s,%s,%s,%s,%s)
                """, (category_id, brand_id, name, slug, description))
                product_id = cur.lastrowid
                cur.execute("""
                    INSERT INTO product_variants(
                        product_id, sku, variant_name, price, cost_price
                    )
                    VALUES (%s,%s,%s,%s,%s)
                """, (product_id, sku, variant_name, price, cost_price))
                if image_url:
                    cur.execute("""
                        INSERT INTO product_images(product_id, url, sort_order)
                        VALUES (%s,%s,0)
                    """, (product_id, image_url))
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise ValidationError("Slug sản phẩm hoặc SKU đã tồn tại") from exc
            raise

    def update_product(self, product_id, name, description, status,
                       category_id=None, brand_id=None, slug=None):
        name = (name or "").strip()
        description = (description or "").strip() or None
        if not name or len(name) > 200:
            raise ValidationError("Tên sản phẩm phải từ 1 đến 200 ký tự")
        if status not in {"active", "inactive"}:
            raise ValidationError("Trạng thái sản phẩm không hợp lệ")
        product = self.base.fetch_one(
            "SELECT id, slug FROM products WHERE id=%s", (product_id,))
        if not product:
            raise NotFound("Sản phẩm không tồn tại")
        slug = self._validate_slug(slug or product["slug"], "Slug sản phẩm")
        duplicate = self.base.fetch_one(
            "SELECT id FROM products WHERE slug=%s AND id<>%s",
            (slug, product_id),
        )
        if duplicate:
            raise ValidationError("Slug sản phẩm đã tồn tại")
        fields = [name, slug, description, status]
        category_clause = ""
        if category_id:
            try:
                category_id = int(category_id)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Danh mục không hợp lệ") from exc
            if not self.base.fetch_one(
                "SELECT id FROM categories WHERE id=%s AND status='active'",
                (category_id,),
            ):
                raise NotFound("Danh mục không tồn tại hoặc đã ngừng hoạt động")
            category_clause = ", category_id=%s"
            fields.append(category_id)
        brand_clause = ""
        if brand_id:
            try:
                brand_id = int(brand_id)
            except (TypeError, ValueError) as exc:
                raise ValidationError("Thương hiệu không hợp lệ") from exc
            if not self.base.fetch_one(
                "SELECT id FROM brands WHERE id=%s AND status='active'",
                (brand_id,),
            ):
                raise NotFound("Thương hiệu không tồn tại hoặc đã ngừng hoạt động")
            brand_clause = ", brand_id=%s"
            fields.append(brand_id)
        self.base.execute(f"""
            UPDATE products
            SET name=%s, slug=%s, description=%s, status=%s
                {category_clause}{brand_clause}
            WHERE id=%s
        """, (*fields, product_id))

    def update_price(self, variant_id, new_price):
        try:
            new_price = float(new_price)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Giá bán không hợp lệ") from exc
        if new_price <= 0 or not math.isfinite(new_price):
            raise ValidationError("Giá bán phải lớn hơn 0")

        variant = self.base.fetch_one("""
            SELECT sku, price FROM product_variants
            WHERE id=%s AND status='active'
        """, (variant_id,))
        if not variant:
            raise NotFound("Sản phẩm không tồn tại hoặc đã ngừng kinh doanh")
        if new_price == float(variant["price"]):
            raise ValidationError("Giá mới phải khác giá hiện tại")

        self.base.execute(
            "UPDATE product_variants SET price=%s WHERE sku=%s",
            (new_price, variant["sku"]),
        )