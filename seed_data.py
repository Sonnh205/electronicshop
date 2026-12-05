"""
Script nạp dữ liệu mẫu cho Điện Tử Shop (Schema v4).
Chạy seed: python seed_data.py
Chỉ nạp danh mục và sản phẩm: python seed_data.py --catalog-only
Đồng bộ vai trò và gộp tài khoản nhân viên cũ:
python seed_data.py --roles-only
"""
import argparse
import sys
from datetime import date, datetime
import mysql.connector
from flask import Flask
from config import Config
from app.core.security import hash_password

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="backslashreplace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="backslashreplace")

_app = Flask(__name__)
_app.config.from_object(Config)

USERS = [
    ("admin",      "admin123",   "Quản trị viên",  None,         "admin@dienmay.vn",      ["admin"]),
    ("manager",    "manager123", "Nguyễn Quản Lý", "management", "manager@dienmay.vn",    ["manager"]),
    ("sales",      "sales123", "Trần Bán Hàng", "operations", "sales@dienmay.vn", ["sales"]),
    ("cskh",       "cskh123",  "Hoàng CSKH", "customer_service", "cskh@dienmay.vn", ["cskh"]),
    ("customer1", "cus123",  "Khách Hàng 1", None, "customer1@example.com", ["customer"]),
    ("customer2", "cus123",  "Khách Hàng 2", None, "customer2@example.com", ["customer"]),
]

MERGED_ACCOUNT_USERS = (
    ("warehouse", "sales"),
    ("warranty", "cskh"),
    ("marketing", "cskh"),
)

ROLE_DEFINITIONS = {
    "admin": (
        "Admin — quản lý tài khoản, RBAC, cấu hình hệ thống, bảo mật và nhật ký",
        None,
    ),
    "manager": (
        "Quản lý — giám sát, điều phối và theo dõi hiệu quả",
        "management",
    ),
    "sales": ("Bán hàng và Kho — xử lý đơn, nhập xuất và kiểm kê", "operations"),
    "cskh": (
        "CSKH, Bảo hành và Marketing — hỗ trợ khách hàng, xử lý bảo hành và khuyến mãi",
        "customer_service",
    ),
    "customer": ("Khách hàng — mua hàng, thanh toán, theo dõi đơn", None),
}

ROLE_PERMISSIONS = {
    "admin": (
        "user.manage", "rbac.manage", "audit.view", "security.monitor",
        "system.config", "integration.manage",
    ),
    "manager": (
        "product.read", "order.read", "report.view", "report.export",
    ),
    "sales": (
        "product.read", "product.write", "price.propose", "order.read",
        "order.confirm", "order.cancel", "stock.import", "stock.export",
        "stock.count", "stock.adjust.propose", "shipping.manage",
    ),
    "cskh": (
        "product.read", "order.read", "warranty.process",
        "support.manage", "customer.manage", "promotion.propose",
        "voucher.manage",
    ),
    "customer": ("product.read", "order.read"),
}

PERMISSION_DEFINITIONS = {
    "price.propose": "Quản lý giá bán trực tiếp",
    "promotion.propose": "Quản lý khuyến mãi trực tiếp",
    "stock.adjust.propose": "Điều chỉnh tồn kho trực tiếp",
    "security.monitor": "Giám sát lịch sử đăng nhập và sự kiện bảo mật",
    "system.config": "Xem cấu hình hệ thống và trạng thái tích hợp",
    "integration.manage": "Xem cấu hình triển khai tích hợp thanh toán và email",
    "customer.manage": "Tra cứu thông tin khách hàng và xử lý tương tác",
    "voucher.manage": "Tạo và quản lý mã giảm giá",
    "stock.export": "Xuất hàng khỏi kho",
    "stock.count": "Kiểm kê hàng hóa",
    "shipping.manage": "Quản lý giao vận và theo dõi vận đơn",
}


def connect():
    try:
        return mysql.connector.connect(**Config.DB_CONFIG)
    except mysql.connector.Error as e:
        print(f"[LỖI] Không kết nối được MySQL: {e}")
        sys.exit(1)


def ensure_single_default_address_constraint(cur):
    cur.execute("DROP TRIGGER IF EXISTS trg_enforce_single_default_address")
    cur.execute(
        "DROP TRIGGER IF EXISTS trg_enforce_single_default_address_update")

    cur.execute("SHOW COLUMNS FROM addresses LIKE 'default_customer_id'")
    if not cur.fetchone():
        cur.execute("""
            ALTER TABLE addresses
            ADD COLUMN default_customer_id INT GENERATED ALWAYS AS (
                CASE WHEN is_default = 1 THEN customer_id ELSE NULL END
            ) STORED
        """)

    cur.execute("""
        SHOW INDEX FROM addresses
        WHERE Key_name='uq_addresses_one_default_per_customer'
    """)
    if not cur.fetchone():
        cur.execute("""
            CREATE UNIQUE INDEX uq_addresses_one_default_per_customer
            ON addresses(default_customer_id)
        """)


def ensure_account_merge_table(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS account_merges (
            source_user_id INT PRIMARY KEY,
            target_user_id INT NOT NULL,
            original_username VARCHAR(50) NOT NULL,
            merged_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT fk_account_merges_source
                FOREIGN KEY (source_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            CONSTRAINT fk_account_merges_target
                FOREIGN KEY (target_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
    """)


def _merge_customer_profile(cur, source_id, target_id):
    cur.execute(
        "SELECT tier, points, total_spent FROM customers WHERE user_id=%s",
        (source_id,),
    )
    source = cur.fetchone()
    if not source:
        return

    cur.execute(
        "SELECT tier, points, total_spent FROM customers WHERE user_id=%s",
        (target_id,),
    )
    target = cur.fetchone()
    if not target:
        cur.execute(
            "UPDATE customers SET user_id=%s WHERE user_id=%s",
            (target_id, source_id),
        )
        return

    tier_order = {"bronze": 0, "silver": 1, "gold": 2, "platinum": 3}
    tier = max((source[0], target[0]), key=tier_order.get)
    cur.execute("""
        UPDATE customers
        SET tier=%s, points=points+%s, total_spent=total_spent+%s
        WHERE user_id=%s
    """, (tier, source[1], source[2], target_id))
    cur.execute("DELETE FROM customers WHERE user_id=%s", (source_id,))


def _merge_carts(cur, source_id, target_id):
    cur.execute("SELECT id FROM carts WHERE customer_id=%s ORDER BY id", (source_id,))
    source_cart_ids = [row[0] for row in cur.fetchall()]
    cur.execute("SELECT id FROM carts WHERE customer_id=%s ORDER BY id", (target_id,))
    target_cart_ids = [row[0] for row in cur.fetchall()]
    cart_ids = target_cart_ids + source_cart_ids
    if not cart_ids:
        return

    target_cart_id = target_cart_ids[0] if target_cart_ids else source_cart_ids[0]
    if not target_cart_ids:
        cur.execute(
            "UPDATE carts SET customer_id=%s WHERE id=%s",
            (target_id, target_cart_id),
        )

    for source_cart_id in cart_ids:
        if source_cart_id == target_cart_id:
            continue
        cur.execute("""
            SELECT id, variant_id, qty FROM cart_items WHERE cart_id=%s
        """, (source_cart_id,))
        for item_id, variant_id, qty in cur.fetchall():
            cur.execute("""
                SELECT id FROM cart_items
                WHERE cart_id=%s AND variant_id=%s
            """, (target_cart_id, variant_id))
            target_item = cur.fetchone()
            if target_item:
                cur.execute(
                    "UPDATE cart_items SET qty=qty+%s WHERE id=%s",
                    (qty, target_item[0]),
                )
                cur.execute("DELETE FROM cart_items WHERE id=%s", (item_id,))
            else:
                cur.execute(
                    "UPDATE cart_items SET cart_id=%s WHERE id=%s",
                    (target_cart_id, item_id),
                )
        cur.execute("DELETE FROM carts WHERE id=%s", (source_cart_id,))


def merge_employee_accounts(cur):
    for source_username, target_username in MERGED_ACCOUNT_USERS:
        cur.execute("""
            SELECT id, username FROM users WHERE username=%s
        """, (source_username,))
        source = cur.fetchone()
        if not source:
            continue

        cur.execute("""
            SELECT target_user_id FROM account_merges WHERE source_user_id=%s
        """, (source[0],))
        existing_merge = cur.fetchone()
        if existing_merge:
            cur.execute(
                "SELECT id FROM users WHERE username=%s", (target_username,))
            target = cur.fetchone()
            if not target or target[0] != existing_merge[0]:
                raise RuntimeError(
                    f"Tài khoản '{source_username}' đã được gộp sang tài khoản khác."
                )
            continue

        cur.execute(
            "SELECT id FROM users WHERE username=%s", (target_username,))
        target = cur.fetchone()
        if not target:
            raise RuntimeError(
                f"Không tìm thấy tài khoản đích '{target_username}' "
                f"để gộp '{source_username}'."
            )
        source_id, target_id = source[0], target[0]

        _merge_customer_profile(cur, source_id, target_id)

        cur.execute("""
            SELECT EXISTS(
                SELECT 1 FROM addresses
                WHERE customer_id=%s AND is_default=1
            )
        """, (target_id,))
        target_has_default_address = cur.fetchone()[0]
        if target_has_default_address:
            cur.execute("""
                UPDATE addresses SET is_default=0
                WHERE customer_id=%s AND is_default=1
            """, (source_id,))
        cur.execute("""
            UPDATE addresses SET customer_id=%s WHERE customer_id=%s
        """, (target_id, source_id))

        cur.execute(
            "UPDATE orders SET customer_id=%s WHERE customer_id=%s",
            (target_id, source_id),
        )
        cur.execute(
            "UPDATE voucher_usages SET user_id=%s WHERE user_id=%s",
            (target_id, source_id),
        )
        _merge_carts(cur, source_id, target_id)

        cur.execute("""
            UPDATE support_tickets SET customer_id=%s WHERE customer_id=%s
        """, (target_id, source_id))
        cur.execute("""
            UPDATE support_tickets SET assigned_to=%s WHERE assigned_to=%s
        """, (target_id, source_id))
        cur.execute(
            "UPDATE tasks SET assignee_id=%s WHERE assignee_id=%s",
            (target_id, source_id),
        )

        cur.execute("""
            SELECT id, product_id FROM product_reviews WHERE customer_id=%s
        """, (source_id,))
        for review_id, product_id in cur.fetchall():
            cur.execute("""
                SELECT id FROM product_reviews
                WHERE product_id=%s AND customer_id=%s
            """, (product_id, target_id))
            if not cur.fetchone():
                cur.execute(
                    "UPDATE product_reviews SET customer_id=%s WHERE id=%s",
                    (target_id, review_id),
                )

        cur.execute("""
            INSERT IGNORE INTO user_roles(user_id, role_id, assigned_at, assigned_by)
            SELECT %s, role_id, assigned_at, assigned_by
            FROM user_roles WHERE user_id=%s
        """, (target_id, source_id))
        cur.execute("DELETE FROM user_roles WHERE user_id=%s", (source_id,))
        cur.execute("""
            UPDATE users SET status='inactive' WHERE id=%s
        """, (source_id,))
        cur.execute("""
            INSERT INTO account_merges(
                source_user_id, target_user_id, original_username
            )
            VALUES (%s, %s, %s)
        """, (source_id, target_id, source[1]))
        print(f"→ Đã gộp tài khoản '{source_username}' vào '{target_username}'.")


def sync_roles_and_permissions(cur):
    print("→ Sync roles and permissions...")
    for code, description in PERMISSION_DEFINITIONS.items():
        cur.execute("""
            INSERT INTO permissions (code, description)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE description=VALUES(description)
        """, (code, description))

    cur.execute("""
        INSERT INTO departments (code, name)
        VALUES ('operations', 'Bộ phận bán hàng và kho'),
               ('customer_service', 'Bộ phận CSKH, bảo hành và marketing')
        ON DUPLICATE KEY UPDATE name=VALUES(name)
    """)
    cur.execute("""
        SELECT id FROM departments
        WHERE code='operations'
    """)
    operations_department_id = cur.fetchone()[0]
    cur.execute("""
        SELECT id FROM departments
        WHERE code='customer_service'
    """)
    customer_service_department_id = cur.fetchone()[0]

    cur.execute("""
        UPDATE users u
        JOIN departments d ON d.id=u.department_id
        SET u.department_id = CASE
            WHEN d.code IN ('sales','warehouse') THEN %s
            WHEN d.code IN ('cskh','warranty','marketing') THEN %s
            ELSE NULL
        END
        WHERE d.code IN ('sales','warehouse','accounting',
                         'cskh','warranty','marketing')
    """, (operations_department_id, customer_service_department_id))
    cur.execute("""
        UPDATE tasks t
        JOIN departments d ON d.id=t.department_id
        SET t.department_id = CASE
            WHEN d.code IN ('sales','warehouse') THEN %s
            WHEN d.code IN ('cskh','warranty','marketing') THEN %s
            ELSE NULL
        END
        WHERE d.code IN ('sales','warehouse','accounting',
                         'cskh','warranty','marketing')
    """, (operations_department_id, customer_service_department_id))

    for old_role, merged_role in MERGED_ACCOUNT_USERS:
        cur.execute("""
            INSERT IGNORE INTO user_roles (user_id, role_id, assigned_by)
            SELECT ur.user_id, merged.id, ur.assigned_by
            FROM user_roles ur
            JOIN roles old ON old.id=ur.role_id
            JOIN roles merged ON merged.code=%s
            WHERE old.code=%s
        """, (merged_role, old_role))

    merge_employee_accounts(cur)

    cur.execute("""
        UPDATE users u
        JOIN user_roles ur ON ur.user_id=u.id
        JOIN roles r ON r.id=ur.role_id AND r.code='accountant'
        SET u.status='inactive'
        WHERE NOT EXISTS (
            SELECT 1
            FROM user_roles remaining
            JOIN roles remaining_role ON remaining_role.id=remaining.role_id
            WHERE remaining.user_id=u.id
              AND remaining_role.code != 'accountant'
        )
    """)
    if cur.rowcount:
        print(
            f"→ Đã vô hiệu hóa {cur.rowcount} tài khoản chỉ còn vai trò kế toán; "
            "quản trị viên có thể gán lại vai trò phù hợp."
        )

    for role_code, (role_name, department_code) in ROLE_DEFINITIONS.items():
        cur.execute("""
            UPDATE roles
            SET name=%s,
                department_id=(
                    SELECT id FROM departments WHERE code=%s
                )
            WHERE code=%s
        """, (role_name, department_code, role_code))
        if cur.rowcount == 0:
            cur.execute("SELECT id FROM roles WHERE code=%s", (role_code,))
            if not cur.fetchone():
                raise RuntimeError(
                    f"Role '{role_code}' không tồn tại. Hãy import schema trước."
                )

    for role_code, permission_codes in ROLE_PERMISSIONS.items():
        cur.execute("""
            DELETE rp FROM role_permissions rp
            JOIN roles r ON r.id=rp.role_id
            WHERE r.code=%s
        """, (role_code,))
        for permission_code in permission_codes:
            cur.execute("""
                INSERT INTO role_permissions (role_id, permission_id)
                SELECT r.id, p.id
                FROM roles r
                JOIN permissions p ON p.code=%s
                WHERE r.code=%s
            """, (permission_code, role_code))
            if cur.rowcount == 0:
                cur.execute("""
                    SELECT 1
                    FROM roles r
                    JOIN permissions p ON p.code=%s
                    WHERE r.code=%s
                """, (permission_code, role_code))
                if not cur.fetchone():
                    raise RuntimeError(
                        f"Không tìm thấy role '{role_code}' hoặc quyền "
                        f"'{permission_code}' trong schema."
                    )

    cur.execute("""
        DELETE FROM roles
        WHERE code IN ('warehouse','accountant','warranty','marketing')
    """)
    cur.execute("""
        DELETE FROM departments
        WHERE code IN ('sales','warehouse','accounting',
                       'cskh','warranty','marketing')
    """)


def seed_users(cur):
    print("→ Seed users + RBAC...")
    with _app.app_context():
        for username, password, full_name, dept_code, email, roles in USERS:
            dept_id = None
            if dept_code:
                cur.execute("SELECT id FROM departments WHERE code=%s", (dept_code,))
                row = cur.fetchone()
                dept_id = row[0] if row else None

            cur.execute("""
                INSERT INTO users (username, password_hash, full_name, email, department_id, status)
                VALUES (%s, %s, %s, %s, %s, 'active')
                ON DUPLICATE KEY UPDATE password_hash = VALUES(password_hash)
            """, (username, hash_password(password), full_name, email, dept_id))

            cur.execute("SELECT id FROM users WHERE username=%s", (username,))
            uid = cur.fetchone()[0]

            for role_code in roles:
                cur.execute("""
                    INSERT IGNORE INTO user_roles (user_id, role_id)
                    SELECT %s, id FROM roles WHERE code=%s
                """, (uid, role_code))

            # Nếu là customer, tạo profile
            if "customer" in roles:
                cur.execute("INSERT IGNORE INTO customers(user_id) VALUES (%s)", (uid,))

def seed_catalog(cur):
    print("→ Seed catalog...")
    cur.execute("""
        INSERT IGNORE INTO brands(id, name, slug)
        VALUES (1,'Dell','dell'), (2,'Apple','apple'), (3,'Samsung','samsung')
    """)
    cur.execute("""
        INSERT IGNORE INTO brands(name, slug)
        VALUES ('Xiaomi','xiaomi'), ('Acer','acer'),
               ('Logitech','logitech')
    """)
    cur.execute("""
        INSERT IGNORE INTO categories(id, parent_id, name, slug, level)
        VALUES (1,NULL,'Laptop','laptop',1), (2,NULL,'Điện thoại','dien-thoai',1),
               (3,1,'Dell','dell-laptop',2), (4,2,'Apple','iphone',2)
    """)
    cur.execute("""
        INSERT IGNORE INTO categories(parent_id, name, slug, level)
        VALUES
            (NULL,'Phụ kiện','phu-kien',1),
            (NULL,'Smartwatch','smartwatch',1),
            (NULL,'Đồng hồ','dong-ho',1),
            (NULL,'Tablet','tablet',1),
            (NULL,'Máy cũ','may-cu',1),
            (NULL,'Thu cũ','thu-cu',1),
            (NULL,'Màn hình','man-hinh',1),
            (NULL,'Máy in','may-in',1),
            (NULL,'Sim','sim',1),
            (NULL,'Thẻ cào','the-cao',1),
            (NULL,'Dịch vụ tiện ích','dich-vu-tien-ich',1),
            (NULL,'Tivi','tivi',1),
            (NULL,'Gia dụng','gia-dung',1)
    """)
    cur.execute("""
        INSERT IGNORE INTO products(id, category_id, brand_id, name, slug)
        VALUES (1,3,1,'Dell Inspiron 15','dell-inspiron-15'), (2,4,2,'iPhone 15','iphone-15')
    """)
    cur.execute("""
        INSERT IGNORE INTO product_variants(id, product_id, sku, variant_name, price, cost_price)
        VALUES (1,1,'DELL-I15','RAM 16GB',22000000,19000000), (2,2,'IP15-128','iPhone 15 128GB',25000000,22000000)
    """)

    sample_products = [
        ("dien-thoai", "samsung", "Samsung Galaxy A55", "samsung-galaxy-a55",
         "SAM-A55-128", "8GB / 128GB", 11990000, 9500000),
        ("dien-thoai", "xiaomi", "Xiaomi Redmi Note 13", "xiaomi-redmi-note-13",
         "XIA-RN13-256", "8GB / 256GB", 5990000, 4700000),
        ("laptop", "acer", "Acer Aspire 5", "acer-aspire-5",
         "ACER-A5-I5", "Core i5 / 16GB / 512GB", 16990000, 14500000),
        ("tablet", "apple", "iPad Gen 10", "ipad-gen-10",
         "IPAD-10-64", "Wi-Fi / 64GB", 9990000, 8500000),
        ("phu-kien", "apple", "Apple AirPods 3", "apple-airpods-3",
         "APPLE-AP3", "Hộp sạc Lightning", 3990000, 3200000),
        ("phu-kien", "logitech", "Logitech G304", "logitech-g304",
         "LOGI-G304", "Chuột không dây", 799000, 550000),
        ("smartwatch", "samsung", "Samsung Galaxy Watch 6", "samsung-watch-6",
         "SAM-W6-40", "Bluetooth / 40mm", 6490000, 5200000),
        ("tivi", "samsung", "Samsung Smart TV 4K 55 inch", "samsung-tv-4k-55",
         "SAM-TV55-4K", "Crystal UHD", 13990000, 11800000),
        ("gia-dung", "xiaomi", "Xiaomi Robot Vacuum S10", "xiaomi-vacuum-s10",
         "XIA-RVS10", "Robot hút bụi lau nhà", 6990000, 5700000),
    ]
    for (category_slug, brand_slug, name, slug, sku,
         variant_name, price, cost_price) in sample_products:
        cur.execute("""
            SELECT c.id, b.id
            FROM categories c
            CROSS JOIN brands b
            WHERE c.slug=%s AND c.status='active'
              AND b.slug=%s AND b.status='active'
        """, (category_slug, brand_slug))
        catalog_refs = cur.fetchone()
        if not catalog_refs:
            raise RuntimeError(
                f"Không tìm thấy danh mục '{category_slug}' hoặc thương hiệu '{brand_slug}'"
            )
        cur.execute("""
            INSERT IGNORE INTO products(category_id, brand_id, name, slug)
            VALUES (%s,%s,%s,%s)
        """, (catalog_refs[0], catalog_refs[1], name, slug))
        cur.execute("SELECT id FROM products WHERE slug=%s", (slug,))
        product = cur.fetchone()
        if not product:
            raise RuntimeError(f"Không thể tạo sản phẩm mẫu '{slug}'")
        cur.execute("""
            INSERT IGNORE INTO product_variants(
                product_id, sku, variant_name, price, cost_price
            )
            VALUES (%s,%s,%s,%s,%s)
        """, (product[0], sku, variant_name, price, cost_price))

    cur.execute("INSERT IGNORE INTO warehouses(id, name) VALUES (1,'Kho Hà Nội'), (2,'Kho HCM')")

    # Seed stock
    cur.execute("INSERT IGNORE INTO stock(warehouse_id, variant_id, on_hand) VALUES (1,1,10), (2,2,5)")
    cur.execute("""
        INSERT IGNORE INTO stock(warehouse_id, variant_id, on_hand)
        SELECT 1, id, 10 FROM product_variants
        WHERE sku IN (
            'SAM-A55-128','XIA-RN13-256','ACER-A5-I5','IPAD-10-64',
            'APPLE-AP3','LOGI-G304','SAM-W6-40','SAM-TV55-4K','XIA-RVS10'
        )
    """)
    cur.execute("""
        INSERT IGNORE INTO stock(warehouse_id, variant_id, on_hand)
        SELECT 1, id, 5 FROM product_variants WHERE sku='IP15-128'
    """)

def seed_orders(cur):
    print("→ Seed orders...")
    cur.execute("SELECT id FROM users WHERE username='customer1'")
    customer1 = cur.fetchone()
    cur.execute("SELECT id FROM users WHERE username='customer2'")
    customer2 = cur.fetchone()
    if not customer1 or not customer2:
        raise RuntimeError("Không tìm thấy tài khoản mẫu customer1/customer2")

    orders = [
        {
            "customer_id": customer1[0],
            "status": "delivered",
            "note": "DEMO-SEED: Đơn đã giao, đủ điều kiện thử đánh giá và bảo hành",
            "address": "12 P. Tràng Tiền, Hoàn Kiếm, Hà Nội",
            "phone": "0901234567",
            "skus": ("DELL-I15", "LOGI-G304"),
            "payment_method": "cod",
            "payment_status": "success",
            "shipment_status": "delivered",
            "carrier": "GHTK",
            "tracking_no": "DEMO-GHTK-DELIVERED",
        },
        {
            "customer_id": customer2[0],
            "status": "shipping",
            "note": "DEMO-SEED: Đơn đang vận chuyển, dùng thử theo dõi giao hàng",
            "address": "88 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh",
            "phone": "0912345678",
            "skus": ("SAM-A55-128", "APPLE-AP3"),
            "payment_method": "cod",
            "payment_status": "pending",
            "shipment_status": "in_transit",
            "carrier": "GHN",
            "tracking_no": "DEMO-GHN-IN-TRANSIT",
            "voucher_code": "DEMO-USED",
        },
        {
            "customer_id": customer2[0],
            "status": "confirmed",
            "note": "DEMO-SEED: Đơn đã xác nhận, chưa tạo vận đơn",
            "address": "25 Lê Lợi, Hải Châu, Đà Nẵng",
            "phone": "0912345678",
            "skus": ("ACER-A5-I5",),
            "payment_method": "cod",
            "payment_status": "pending",
        },
        {
            "customer_id": customer1[0],
            "status": "pending",
            "note": "DEMO-SEED: Đơn chờ xác nhận, thanh toán VNPay đang chờ",
            "address": "12 P. Tràng Tiền, Hoàn Kiếm, Hà Nội",
            "phone": "0901234567",
            "skus": ("IP15-128",),
            "payment_method": "vnpay",
            "payment_status": "pending",
        },
        {
            "customer_id": customer2[0],
            "status": "cancelled",
            "note": "DEMO-SEED: Đơn đã hủy để thử bộ lọc lịch sử",
            "address": "88 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh",
            "phone": "0912345678",
            "skus": ("XIA-RN13-256",),
            "payment_method": "cod",
            "payment_status": "failed",
        },
    ]

    for data in orders:
        cur.execute("SELECT id FROM orders WHERE note=%s LIMIT 1", (data["note"],))
        existing = cur.fetchone()
        if existing:
            order_id = existing[0]
        else:
            variant_data = []
            subtotal = 0
            cost_amount = 0
            for sku in data["skus"]:
                cur.execute("""
                    SELECT pv.id, pv.sku, pv.price, pv.cost_price,
                           pv.variant_name, p.name
                    FROM product_variants pv
                    JOIN products p ON p.id=pv.product_id
                    WHERE pv.sku=%s AND pv.status='active'
                """, (sku,))
                variant = cur.fetchone()
                if not variant:
                    raise RuntimeError(f"Không tìm thấy SKU mẫu '{sku}'")
                variant_data.append(variant)
                subtotal += float(variant[2])
                cost_amount += float(variant[3])

            voucher_id = None
            discount = 0
            if data.get("voucher_code"):
                cur.execute(
                    "SELECT id, value FROM vouchers WHERE code=%s",
                    (data["voucher_code"],),
                )
                voucher = cur.fetchone()
                if not voucher:
                    raise RuntimeError(
                        f"Không tìm thấy voucher mẫu '{data['voucher_code']}'"
                    )
                voucher_id = voucher[0]
                discount = min(float(voucher[1]), subtotal)

            shipping_fee = 30000
            total_amount = subtotal - discount + shipping_fee
            cur.execute("""
                INSERT INTO orders(
                    customer_id, status, subtotal, discount, shipping_fee,
                    total_amount, cost_amount, shipping_address, phone, note,
                    voucher_id
                )
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                data["customer_id"], data["status"], subtotal, discount,
                shipping_fee, total_amount, cost_amount, data["address"],
                data["phone"], data["note"], voucher_id,
            ))
            order_id = cur.lastrowid

            for variant in variant_data:
                cur.execute("""
                    INSERT INTO order_items(
                        order_id, variant_id, sku, product_name, qty,
                        unit_price, cost_price
                    )
                    VALUES (%s,%s,%s,%s,1,%s,%s)
                """, (
                    order_id, variant[0], variant[1], variant[5],
                    variant[2], variant[3],
                ))
                if data["status"] in {"delivered", "shipping"}:
                    reason = f"DEMO-SEED: {data['note']}"
                    cur.execute("""
                        UPDATE stock SET on_hand=on_hand-1
                        WHERE warehouse_id=1 AND variant_id=%s
                          AND on_hand-qty_reserved>=1
                    """, (variant[0],))
                    if cur.rowcount != 1:
                        raise RuntimeError(
                            f"Không đủ tồn kho mẫu cho SKU '{variant[1]}'"
                        )
                    cur.execute("""
                        INSERT INTO stock_movements(
                            warehouse_id, variant_id, type, qty, ref_type,
                            ref_id, reason
                        )
                        VALUES (1,%s,'EXPORT',-1,'ORDER',%s,%s)
                    """, (variant[0], order_id, reason))

            if voucher_id:
                cur.execute("""
                    INSERT INTO voucher_usages(voucher_id, user_id, order_id)
                    VALUES (%s,%s,%s)
                """, (voucher_id, data["customer_id"], order_id))
                cur.execute("""
                    UPDATE vouchers SET used_count=used_count+1, status='active'
                    WHERE id=%s
                """, (voucher_id,))

        cur.execute("""
            SELECT id FROM payments
            WHERE order_id=%s AND method=%s
            ORDER BY id LIMIT 1
        """, (order_id, data["payment_method"]))
        payment = cur.fetchone()
        if not payment:
            cur.execute("SELECT total_amount FROM orders WHERE id=%s", (order_id,))
            total_amount = cur.fetchone()[0]
            cur.execute("""
                INSERT INTO payments(order_id, method, amount, status, paid_at)
                VALUES (%s,%s,%s,%s,IF(%s='success',NOW(),NULL))
            """, (
                order_id, data["payment_method"], total_amount,
                data["payment_status"], data["payment_status"],
            ))

        if data.get("shipment_status"):
            cur.execute("SELECT id FROM shipments WHERE order_id=%s LIMIT 1", (order_id,))
            if not cur.fetchone():
                cur.execute("""
                    INSERT INTO shipments(
                        order_id, carrier, tracking_no, status, fee,
                        eta
                    )
                    VALUES (%s,%s,%s,%s,30000,DATE_ADD(CURDATE(), INTERVAL 2 DAY))
                """, (
                    order_id, data["carrier"], data["tracking_no"],
                    data["shipment_status"],
                ))

        cur.execute("""
            SELECT id FROM order_status_history
            WHERE order_id=%s LIMIT 1
        """, (order_id,))
        if not cur.fetchone():
            cur.execute("""
                INSERT INTO order_status_history(
                    order_id, from_status, to_status, changed_by, note
                )
                SELECT %s, NULL, %s, id, 'Dữ liệu minh họa'
                FROM users WHERE username='sales'
            """, (order_id, data["status"]))

    cur.execute("""
        SELECT oi.id, oi.variant_id, o.id
        FROM orders o
        JOIN order_items oi ON oi.order_id=o.id
        WHERE o.note LIKE 'DEMO-SEED: Đơn đã giao%'
          AND oi.sku='DELL-I15'
        LIMIT 1
    """)
    delivered_item = cur.fetchone()
    cur.execute("SELECT id FROM users WHERE username='cskh'")
    cskh = cur.fetchone()
    if not delivered_item or not cskh:
        raise RuntimeError("Không thể tạo dữ liệu mẫu bảo hành")

    cur.execute("""
        SELECT o.id, p.id
        FROM orders o
        JOIN payments p ON p.order_id=o.id
        WHERE o.note LIKE 'DEMO-SEED: Đơn đã giao%'
          AND p.status='success'
        ORDER BY p.id LIMIT 1
    """)
    delivered_payment = cur.fetchone()
    if not delivered_payment:
        raise RuntimeError("Không tìm thấy thanh toán thành công mẫu")
    cur.execute("""
        SELECT id FROM payment_transactions
        WHERE gateway_txn_id='DEMO-COD-PAYMENT-1' LIMIT 1
    """)
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO payment_transactions(
                payment_id, gateway, action, gateway_txn_id, status
            )
            VALUES (%s,'manual','payment','DEMO-COD-PAYMENT-1','success')
        """, (delivered_payment[1],))
    cur.execute("""
        SELECT id FROM refunds
        WHERE order_id=%s AND reason='DEMO-SEED: Thử quy trình hoàn tiền'
        LIMIT 1
    """, (delivered_payment[0],))
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO refunds(payment_id, order_id, amount, reason, status)
            VALUES (%s,%s,500000,'DEMO-SEED: Thử quy trình hoàn tiền','pending')
        """, (delivered_payment[1], delivered_payment[0]))

    serial = "DEMO-DELL-I15-0001"
    cur.execute("""
        INSERT IGNORE INTO serial_numbers(
            variant_id, serial, warehouse_id, status, sold_order_item_id
        )
        VALUES (%s,%s,1,'sold',%s)
    """, (delivered_item[1], serial, delivered_item[0]))
    cur.execute("""
        SELECT id FROM warranty_tickets
        WHERE serial=%s AND diagnosis LIKE 'DEMO-SEED:%'
        LIMIT 1
    """, (serial,))
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO warranty_tickets(
                order_item_id, serial, type, status, diagnosis
            )
            VALUES (%s,%s,'repair','diagnosing',
                    'DEMO-SEED: Máy khởi động chậm, đang kiểm tra')
        """, (delivered_item[0], serial))


def _ensure_demo_user_id(cur, username):
    cur.execute("SELECT id FROM users WHERE username=%s", (username,))
    row = cur.fetchone()
    if not row:
        raise RuntimeError(f"Không tìm thấy tài khoản mẫu '{username}'")
    return row[0]


def _ensure_demo_catalog_data(cur):
    cur.execute("""
        INSERT INTO vouchers(
            code, type, value, min_order, max_uses, per_user_limit,
            start_at, end_at, status
        )
        SELECT 'DEMO-WELCOME','percent',10,1000000,100,1,
               DATE_SUB(NOW(), INTERVAL 1 DAY),
               DATE_ADD(NOW(), INTERVAL 30 DAY),'active'
        WHERE NOT EXISTS (SELECT 1 FROM vouchers WHERE code='DEMO-WELCOME')
    """)
    cur.execute("""
        INSERT INTO vouchers(
            code, type, value, min_order, max_uses, per_user_limit,
            start_at, end_at, status
        )
        SELECT 'DEMO-USED','fixed',500000,1000000,100,1,
               DATE_SUB(NOW(), INTERVAL 1 DAY),
               DATE_ADD(NOW(), INTERVAL 30 DAY),'active'
        WHERE NOT EXISTS (SELECT 1 FROM vouchers WHERE code='DEMO-USED')
    """)

    cur.execute("""
        SELECT id FROM categories WHERE slug='dien-thoai' LIMIT 1
    """)
    phone_category = cur.fetchone()
    if not phone_category:
        raise RuntimeError("Không tìm thấy danh mục mẫu 'dien-thoai'")
    cur.execute("""
        SELECT id FROM promotions WHERE name='DEMO-SEED: Khuyến mãi điện thoại'
        LIMIT 1
    """)
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO promotions(
                name, category_id, scope, rule_json, budget,
                start_at, end_at, status
            )
            VALUES (
                'DEMO-SEED: Khuyến mãi điện thoại',%s,'category',
                JSON_OBJECT('type','percent','value',5),10000000,
                DATE_SUB(NOW(), INTERVAL 1 DAY),
                DATE_ADD(NOW(), INTERVAL 30 DAY),'active'
            )
        """, (phone_category[0],))

    cur.execute("""
        SELECT id FROM products WHERE slug='logitech-g304' LIMIT 1
    """)
    product = cur.fetchone()
    if not product:
        raise RuntimeError("Không tìm thấy sản phẩm mẫu Logitech G304")
    cur.execute("""
        INSERT IGNORE INTO product_variants(
            product_id, sku, variant_name, price, cost_price
        )
        VALUES (%s,'DEMO-LOW-G304','Màu trắng - số lượng thấp',849000,580000)
    """, (product[0],))
    cur.execute("""
        SELECT id FROM product_variants WHERE sku='DEMO-LOW-G304'
    """)
    low_stock_variant = cur.fetchone()
    cur.execute("""
        INSERT IGNORE INTO stock(warehouse_id, variant_id, on_hand)
        VALUES (1,%s,2)
    """, (low_stock_variant[0],))

    cur.execute("""
        SELECT id FROM suppliers WHERE name='Nhà cung cấp demo'
        LIMIT 1
    """)
    supplier = cur.fetchone()
    if not supplier:
        cur.execute("""
            INSERT INTO suppliers(name, phone, address, status)
            VALUES ('Nhà cung cấp demo','0281234567','Quận 1, TP. Hồ Chí Minh','active')
        """)
        supplier_id = cur.lastrowid
    else:
        supplier_id = supplier[0]
    cur.execute("""
        SELECT id FROM product_variants WHERE sku='SAM-A55-128'
    """)
    phone_variant = cur.fetchone()
    cur.execute("""
        SELECT id FROM stock_movements
        WHERE reason='DEMO-SEED: Nhập bổ sung Samsung A55' LIMIT 1
    """)
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO stock_movements(
                warehouse_id, variant_id, supplier_id, type, qty,
                ref_type, reason, created_by
            )
            VALUES (1,%s,%s,'IMPORT',5,'PURCHASE',
                    'DEMO-SEED: Nhập bổ sung Samsung A55',%s)
        """, (phone_variant[0], supplier_id, _ensure_demo_user_id(cur, "sales")))
        cur.execute("""
            UPDATE stock SET on_hand=on_hand+5
            WHERE warehouse_id=1 AND variant_id=%s
        """, (phone_variant[0],))


def seed_demo_operations(cur):
    print("→ Seed dữ liệu mẫu cho các chức năng...")
    customer1 = _ensure_demo_user_id(cur, "customer1")
    customer2 = _ensure_demo_user_id(cur, "customer2")
    manager = _ensure_demo_user_id(cur, "manager")
    cskh = _ensure_demo_user_id(cur, "cskh")
    admin = _ensure_demo_user_id(cur, "admin")

    cur.execute("""
        UPDATE customers SET tier='gold', points=1250, total_spent=25000000
        WHERE user_id=%s AND tier='bronze' AND points=0 AND total_spent=0
    """, (customer1,))
    cur.execute("""
        UPDATE customers SET tier='silver', points=420, total_spent=8500000
        WHERE user_id=%s AND tier='bronze' AND points=0 AND total_spent=0
    """, (customer2,))

    addresses = [
        (customer1, "Hà Nội", "Hoàn Kiếm", "Tràng Tiền",
         "12 P. Tràng Tiền", 1),
        (customer1, "Hà Nội", "Cầu Giấy", "Dịch Vọng",
         "45 P. Trần Thái Tông", 0),
        (customer2, "TP. Hồ Chí Minh", "Quận 1", "Bến Nghé",
         "88 Nguyễn Huệ", 1),
    ]
    for user_id, province, district, ward, detail, is_default in addresses:
        cur.execute("""
            SELECT id FROM addresses
            WHERE customer_id=%s AND province=%s AND district=%s
              AND ward=%s AND detail=%s
            LIMIT 1
        """, (user_id, province, district, ward, detail))
        if not cur.fetchone():
            if is_default:
                cur.execute("""
                    UPDATE addresses SET is_default=0
                    WHERE customer_id=%s AND is_default=1
                """, (user_id,))
            cur.execute("""
                INSERT INTO addresses(
                    customer_id, province, district, ward, detail, is_default
                )
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (user_id, province, district, ward, detail, is_default))

    for user_id, sku in ((customer1, "IP15-128"), (customer2, "SAM-W6-40")):
        cur.execute("SELECT id FROM carts WHERE customer_id=%s ORDER BY id LIMIT 1", (user_id,))
        cart = cur.fetchone()
        if not cart:
            cur.execute("INSERT INTO carts(customer_id) VALUES (%s)", (user_id,))
            cart_id = cur.lastrowid
        else:
            cart_id = cart[0]
        cur.execute("SELECT id FROM product_variants WHERE sku=%s", (sku,))
        variant = cur.fetchone()
        cur.execute("""
            INSERT IGNORE INTO cart_items(cart_id, variant_id, qty)
            VALUES (%s,%s,1)
        """, (cart_id, variant[0]))

    cur.execute("""
        SELECT category_id, name FROM (
            SELECT id AS category_id, name FROM categories
            WHERE slug IN ('laptop','dien-thoai')
        ) demo_categories
    """)
    for category_id, category_name in cur.fetchall():
        specifications = (
            ("RAM", "GB", "number", "16"),
            ("Hỗ trợ bảo hành", "tháng", "number", "12"),
        ) if category_name == "Laptop" else (
            ("Dung lượng", "GB", "number", "128"),
            ("Hỗ trợ bảo hành", "tháng", "number", "12"),
        )
        for name, unit, data_type, value in specifications:
            cur.execute("""
                INSERT IGNORE INTO specifications(
                    category_id, name, unit, data_type
                )
                VALUES (%s,%s,%s,%s)
            """, (category_id, name, unit, data_type))
            cur.execute("""
                SELECT id FROM specifications
                WHERE category_id=%s AND name=%s
            """, (category_id, name))
            spec = cur.fetchone()
            cur.execute("""
                SELECT p.id FROM products p
                JOIN categories c ON c.id=p.category_id
                WHERE c.id=%s OR c.parent_id=%s
                ORDER BY p.id LIMIT 1
            """, (category_id, category_id))
            product = cur.fetchone()
            if product:
                cur.execute("""
                    INSERT IGNORE INTO product_spec_values(product_id, spec_id, value)
                    VALUES (%s,%s,%s)
                """, (product[0], spec[0], value))

    reviews = [
        (customer1, "DELL-I15", 5, "Máy chạy ổn định, giao hàng nhanh."),
        (customer1, "LOGI-G304", 4, "Chuột nhẹ, kết nối tốt."),
        (customer2, "SAM-A55-128", 5, "Màn hình đẹp, pin dùng tốt."),
        (customer2, "APPLE-AP3", 4, "Âm thanh rõ, dễ kết nối."),
    ]
    for user_id, sku, rating, comment in reviews:
        cur.execute("""
            INSERT IGNORE INTO product_reviews(product_id, customer_id, rating, comment)
            SELECT pv.product_id,%s,%s,%s
            FROM product_variants pv WHERE pv.sku=%s
        """, (user_id, rating, comment, sku))

    cur.execute("""
        INSERT INTO warranty_policies(category_id, duration_months, description)
        SELECT id,12,'Bảo hành mẫu 12 tháng tại trung tâm dịch vụ'
        FROM categories
        WHERE slug IN ('laptop','dell-laptop','dien-thoai','iphone')
        ON DUPLICATE KEY UPDATE
            duration_months=VALUES(duration_months),
            description=VALUES(description)
    """)

    cur.execute("""
        SELECT id FROM orders WHERE note LIKE 'DEMO-SEED: Đơn đã giao%' LIMIT 1
    """)
    delivered_order = cur.fetchone()
    cur.execute("""
        SELECT id FROM orders WHERE note LIKE 'DEMO-SEED: Đơn đang vận chuyển%' LIMIT 1
    """)
    shipping_order = cur.fetchone()
    tickets = [
        (customer1, delivered_order[0], "DEMO-SEED: Hỏi tình trạng giao hàng",
         "Nhờ kiểm tra giúp lịch giao đơn hàng mẫu.", "open", cskh),
        (customer2, shipping_order[0], "DEMO-SEED: Tư vấn sản phẩm",
         "Tôi muốn được tư vấn thêm về sản phẩm.", "in_progress", cskh),
    ]
    for user_id, order_id, subject, content, status, assignee in tickets:
        cur.execute("SELECT id FROM support_tickets WHERE subject=%s LIMIT 1", (subject,))
        if not cur.fetchone():
            cur.execute("""
                INSERT INTO support_tickets(
                    customer_id, order_id, subject, content, status, assigned_to
                )
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (user_id, order_id, subject, content, status, assignee))

    tasks = [
        ("DEMO-SEED: Kiểm tra tồn kho mẫu", "sales", "operations", "todo"),
        ("DEMO-SEED: Liên hệ khách hàng", "cskh", "customer_service", "in_progress"),
        ("DEMO-SEED: Đối soát đơn hàng", "manager", "management", "done"),
        ("DEMO-SEED: Kiểm tra sản phẩm lỗi", "sales", "operations", "blocked"),
    ]
    for title, assignee_name, department_code, status in tasks:
        cur.execute("SELECT id FROM tasks WHERE title=%s LIMIT 1", (title,))
        if cur.fetchone():
            continue
        cur.execute("SELECT id FROM users WHERE username=%s", (assignee_name,))
        assignee = cur.fetchone()
        cur.execute("SELECT id FROM departments WHERE code=%s", (department_code,))
        department = cur.fetchone()
        cur.execute("""
            INSERT INTO tasks(
                title, assignee_id, department_id, status, due_date, created_by
            )
            VALUES (%s,%s,%s,%s,DATE_ADD(CURDATE(), INTERVAL 7 DAY),%s)
        """, (title, assignee[0], department[0], status, manager))

    alert_message = "DEMO-SEED: Có sản phẩm sắp hết hàng"
    cur.execute("SELECT id FROM alerts WHERE message=%s LIMIT 1", (alert_message,))
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO alerts(level, alert_type, message)
            VALUES ('warning','low_stock',%s)
        """, (alert_message,))

    attempts = [
        ("customer1", "192.0.2.10", 1, "DEMO-SEED: success"),
        ("unknown-demo", "192.0.2.11", 0, "DEMO-SEED: failure"),
    ]
    for username, ip, success, user_agent in attempts:
        cur.execute("""
            SELECT id FROM login_attempts
            WHERE username=%s AND user_agent=%s LIMIT 1
        """, (username, user_agent))
        if not cur.fetchone():
            cur.execute("""
                INSERT INTO login_attempts(username, ip, success, user_agent)
                VALUES (%s,%s,%s,%s)
            """, (username, ip, success, user_agent))

    cur.execute("""
        SELECT id FROM audit_logs
        WHERE user_id=%s AND action='demo_seed' AND entity='seed_data'
        LIMIT 1
    """, (admin,))
    if not cur.fetchone():
        cur.execute("""
            INSERT INTO audit_logs(user_id, action, entity, detail, ip)
            VALUES (%s,'demo_seed','seed_data',
                    JSON_OBJECT('description','Dữ liệu mẫu để thử chức năng'),
                    '192.0.2.12')
        """, (admin,))


def seed_demo_data(cur):
    _ensure_demo_catalog_data(cur)
    seed_orders(cur)
    seed_demo_operations(cur)
    seed_revenue_history(cur)


def seed_revenue_history(cur):
    print("→ Seed lịch sử doanh thu theo tháng và ngày...")
    customer_id = _ensure_demo_user_id(cur, "customer1")
    sales_id = _ensure_demo_user_id(cur, "sales")
    today = date.today()
    report_orders = []

    for month in range(1, today.month + 1):
        order_day = date(today.year, month, min(15, today.day) if month == today.month else 15)
        sku = ("DELL-I15", "SAM-A55-128", "LOGI-G304")[(month - 1) % 3]
        report_orders.append((order_day, sku, f"DEMO-REVENUE: {today.year}-{month:02d}"))

    recent_days = sorted({1, max(1, today.day // 2), today.day})
    for day in recent_days:
        order_day = date(today.year, today.month, day)
        report_orders.append((
            order_day,
            ("IP15-128", "SAM-A55-128", "LOGI-G304")[day % 3],
            f"DEMO-REVENUE: {order_day.isoformat()}",
        ))

    for order_day, sku, note in report_orders:
        cur.execute("SELECT id FROM orders WHERE note=%s LIMIT 1", (note,))
        if cur.fetchone():
            continue

        cur.execute("""
            SELECT pv.id, pv.sku, pv.price, pv.cost_price, p.name
            FROM product_variants pv
            JOIN products p ON p.id=pv.product_id
            WHERE pv.sku=%s AND pv.status='active'
        """, (sku,))
        variant = cur.fetchone()
        if not variant:
            raise RuntimeError(f"Không tìm thấy SKU doanh thu mẫu '{sku}'")

        total_amount = float(variant[2]) + 30000
        cur.execute("""
            INSERT INTO orders(
                customer_id, status, subtotal, shipping_fee, total_amount,
                cost_amount, shipping_address, phone, note, created_at
            )
            VALUES (%s,'delivered',%s,30000,%s,%s,
                    'Đơn minh họa báo cáo doanh thu','0901234567',%s,%s)
        """, (
            customer_id, variant[2], total_amount, variant[3], note,
            datetime.combine(order_day, datetime.min.time()),
        ))
        order_id = cur.lastrowid

        cur.execute("""
            INSERT INTO order_items(
                order_id, variant_id, sku, product_name, qty, unit_price, cost_price
            )
            VALUES (%s,%s,%s,%s,1,%s,%s)
        """, (order_id, variant[0], variant[1], variant[4], variant[2], variant[3]))
        cur.execute("""
            UPDATE stock SET on_hand=on_hand-1
            WHERE warehouse_id=1 AND variant_id=%s AND on_hand-qty_reserved>=1
        """, (variant[0],))
        if cur.rowcount != 1:
            raise RuntimeError(f"Không đủ tồn kho mẫu cho SKU '{variant[1]}'")
        cur.execute("""
            INSERT INTO stock_movements(
                warehouse_id, variant_id, type, qty, ref_type, ref_id,
                reason, created_by, created_at
            )
            VALUES (1,%s,'EXPORT',-1,'ORDER',%s,%s,%s,%s)
        """, (
            variant[0], order_id, note, sales_id,
            datetime.combine(order_day, datetime.min.time()),
        ))
        cur.execute("""
            INSERT INTO payments(order_id, method, amount, status, paid_at)
            VALUES (%s,'cod',%s,'success',%s)
        """, (
            order_id, total_amount,
            datetime.combine(order_day, datetime.min.time()),
        ))
        cur.execute("""
            INSERT INTO order_status_history(
                order_id, from_status, to_status, changed_by, note, created_at
            )
            VALUES (%s,'shipping','delivered',%s,'DEMO-REVENUE',%s)
        """, (
            order_id, sales_id,
            datetime.combine(order_day, datetime.min.time()),
        ))

def main():
    parser = argparse.ArgumentParser(description="Seed hoặc đồng bộ RBAC cho Điện Tử Shop.")
    parser.add_argument(
        "--roles-only",
        action="store_true",
        help=(
            "Đồng bộ vai trò/phòng ban và gộp tài khoản nhân viên cũ "
            "vào tài khoản tác nhân chuẩn; không nạp dữ liệu mẫu."
        ),
    )
    parser.add_argument(
        "--catalog-only",
        action="store_true",
        help="Chỉ bổ sung danh mục, sản phẩm và tồn kho mẫu; không tạo đơn hàng.",
    )
    args = parser.parse_args()
    if args.roles_only and args.catalog_only:
        parser.error("--roles-only và --catalog-only không thể dùng cùng lúc")

    print("=" * 60)
    title = (
        "  ĐỒNG BỘ VAI TRÒ — ĐIỆN TỬ SHOP" if args.roles_only
        else "  NẠP DANH MỤC — ĐIỆN TỬ SHOP" if args.catalog_only
        else "  SEED DATA v4 — ĐIỆN TỬ SHOP"
    )
    print(title)
    print("=" * 60)
    conn = connect()
    cur = conn.cursor()
    try:
        cur.execute("SHOW TABLES LIKE 'user_roles'")
        if not cur.fetchone():
            print("[LỖI] Bảng 'user_roles' chưa tồn tại. Hãy import schema v4 trước!")
            sys.exit(1)

        if not args.catalog_only:
            ensure_single_default_address_constraint(cur)
            ensure_account_merge_table(cur)
            sync_roles_and_permissions(cur)
        if args.catalog_only:
            seed_catalog(cur)
        elif not args.roles_only:
            seed_users(cur)
            seed_catalog(cur)
            seed_demo_data(cur)

        conn.commit()
        print(
            "✔ ĐỒNG BỘ VAI TRÒ THÀNH CÔNG" if args.roles_only
            else "✔ NẠP DANH MỤC THÀNH CÔNG" if args.catalog_only
            else "✔ SEED THÀNH CÔNG"
        )

    except Exception as e:
        conn.rollback()
        print(f"\n[LỖI] Seed thất bại: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    main()