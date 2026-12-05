-- ============================================================
-- ĐIỆN TỬ SHOP — DATABASE SCHEMA v4
-- Đã xử lý 11 vấn đề toàn vẹn dữ liệu (Trigger, Unique, Check nâng cao)
-- ============================================================

CREATE DATABASE IF NOT EXISTS dienmay_shop
  CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE dienmay_shop;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS
    voucher_usages, audit_logs,
    account_merges,
    login_attempts, user_roles, role_permissions,
    permissions, roles, departments,
    notifications, tasks, alerts,
    product_reviews, support_tickets, addresses, customers,
    promotions, vouchers,
    warranty_tickets, warranty_policies,
    shipments,
    payment_transactions, refunds, payments,
    order_status_history, order_items, orders,
    cart_items, carts,
    serial_numbers, stock_movements, stock, suppliers, warehouses,
    product_spec_values, specifications,
    product_images, product_variants, products,
    categories, brands,
    users;
SET FOREIGN_KEY_CHECKS = 1;

-- ============================================================
-- 1. DEPARTMENTS
-- ============================================================
CREATE TABLE departments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_departments_status CHECK (status IN ('active','inactive'))
);

-- ============================================================
-- 2. USERS
-- ============================================================
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE,
    phone VARCHAR(20),
    department_id INT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    failed_attempts INT NOT NULL DEFAULT 0,
    locked_until DATETIME NULL,
    last_login DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_users_department FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL,
    CONSTRAINT chk_users_status CHECK (status IN ('active','inactive','banned'))
);

CREATE TABLE account_merges (
    source_user_id INT PRIMARY KEY,
    target_user_id INT NOT NULL,
    original_username VARCHAR(50) NOT NULL,
    merged_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_account_merges_source
        FOREIGN KEY (source_user_id) REFERENCES users(id) ON DELETE RESTRICT,
    CONSTRAINT fk_account_merges_target
        FOREIGN KEY (target_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

-- ============================================================
-- 3. RBAC
-- ============================================================
CREATE TABLE roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    department_id INT NULL,
    description VARCHAR(255),
    is_system TINYINT NOT NULL DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_roles_department FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL
);

CREATE TABLE permissions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(60) NOT NULL UNIQUE,
    description VARCHAR(255)
);

CREATE TABLE role_permissions (
    role_id INT NOT NULL,
    permission_id INT NOT NULL,
    PRIMARY KEY (role_id, permission_id),
    CONSTRAINT fk_rp_role FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
    CONSTRAINT fk_rp_permission FOREIGN KEY (permission_id) REFERENCES permissions(id) ON DELETE CASCADE
);

CREATE TABLE user_roles (
    user_id INT NOT NULL,
    role_id INT NOT NULL,
    assigned_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    assigned_by INT NULL,
    PRIMARY KEY (user_id, role_id),
    CONSTRAINT fk_ur_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_ur_role FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
    CONSTRAINT fk_ur_assigned_by FOREIGN KEY (assigned_by) REFERENCES users(id) ON DELETE SET NULL
);

-- ============================================================
-- 4. AUDIT LOGIN
-- ============================================================
CREATE TABLE login_attempts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50),
    ip VARCHAR(45),
    success TINYINT NOT NULL DEFAULT 0,
    user_agent VARCHAR(255),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_username_time (username, created_at),
    INDEX idx_ip_time (ip, created_at)
);

-- ============================================================
-- 5. CATALOG
-- ============================================================
CREATE TABLE categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    parent_id INT NULL,
    name VARCHAR(100) NOT NULL,
    slug VARCHAR(120) NOT NULL UNIQUE,
    level INT NOT NULL DEFAULT 1,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    CONSTRAINT fk_categories_parent FOREIGN KEY (parent_id) REFERENCES categories(id) ON DELETE SET NULL,
    CONSTRAINT chk_categories_level CHECK (level BETWEEN 1 AND 5)
);

CREATE TABLE brands (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    slug VARCHAR(120) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'active'
);

CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    brand_id INT NOT NULL,
    name VARCHAR(200) NOT NULL,
    slug VARCHAR(220) NOT NULL UNIQUE,
    description TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    CONSTRAINT fk_products_brand FOREIGN KEY (brand_id) REFERENCES brands(id) ON DELETE RESTRICT
);

CREATE TABLE product_variants (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    sku VARCHAR(50) NOT NULL UNIQUE,
    variant_name VARCHAR(200),
    price DECIMAL(12,2) NOT NULL DEFAULT 0,
    cost_price DECIMAL(12,2) NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_variants_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT chk_variants_price CHECK (price >= 0),
    CONSTRAINT chk_variants_cost_price CHECK (cost_price >= 0)
);

CREATE TABLE product_images (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    url VARCHAR(255) NOT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    CONSTRAINT fk_images_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

-- Vấn đề 10: Chống trùng tên thuộc tính trong cùng 1 danh mục
CREATE TABLE specifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    name VARCHAR(80) NOT NULL,
    unit VARCHAR(20),
    data_type VARCHAR(20) NOT NULL DEFAULT 'string',
    CONSTRAINT fk_specs_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    CONSTRAINT chk_specs_type CHECK (data_type IN ('string','number','boolean')),
    UNIQUE KEY uq_specs_category_name (category_id, name) -- ⬅️ ĐÃ THÊM
);

CREATE TABLE product_spec_values (
    product_id INT NOT NULL,
    spec_id INT NOT NULL,
    value VARCHAR(255),
    PRIMARY KEY (product_id, spec_id),
    CONSTRAINT fk_psv_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT fk_psv_spec FOREIGN KEY (spec_id) REFERENCES specifications(id) ON DELETE CASCADE
);

-- ============================================================
-- 6. INVENTORY
-- ============================================================
CREATE TABLE warehouses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    address VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'active'
);

CREATE TABLE suppliers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    phone VARCHAR(20),
    address VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'active'
);

CREATE TABLE stock (
    warehouse_id INT NOT NULL,
    variant_id INT NOT NULL,
    on_hand INT NOT NULL DEFAULT 0,
    qty_reserved INT NOT NULL DEFAULT 0,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (warehouse_id, variant_id),
    CONSTRAINT fk_stock_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE,
    CONSTRAINT fk_stock_variant FOREIGN KEY (variant_id) REFERENCES product_variants(id) ON DELETE CASCADE,
    CONSTRAINT chk_stock_on_hand CHECK (on_hand >= 0),
    CONSTRAINT chk_stock_reserved CHECK (qty_reserved >= 0),
    CONSTRAINT chk_stock_reserved_le CHECK (qty_reserved <= on_hand)
);

CREATE TABLE stock_movements (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    warehouse_id INT NOT NULL,
    variant_id INT NOT NULL,
    supplier_id INT NULL,
    type VARCHAR(20) NOT NULL,
    qty INT NOT NULL,
    ref_type VARCHAR(30) NULL,
    ref_id INT NULL,
    reason VARCHAR(255),
    created_by INT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_movements_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE RESTRICT,
    CONSTRAINT fk_movements_variant FOREIGN KEY (variant_id) REFERENCES product_variants(id) ON DELETE RESTRICT,
    CONSTRAINT fk_movements_user FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_movements_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL,
    CONSTRAINT chk_movements_type CHECK (type IN ('IMPORT','EXPORT','ADJUST','TRANSFER_IN','TRANSFER_OUT'))
    -- Vấn đề 2: Bỏ CHECK (qty <> 0), sẽ dùng Trigger để kiểm soát âm/dương
);

-- ============================================================
-- 7. CART & ORDER
-- ============================================================
CREATE TABLE carts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NULL,
    session_id VARCHAR(100) NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_carts_customer FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE cart_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    cart_id INT NOT NULL,
    variant_id INT NOT NULL,
    qty INT NOT NULL,
    added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_cart_items_cart FOREIGN KEY (cart_id) REFERENCES carts(id) ON DELETE CASCADE,
    CONSTRAINT fk_cart_items_variant FOREIGN KEY (variant_id) REFERENCES product_variants(id) ON DELETE CASCADE,
    CONSTRAINT chk_cart_items_qty CHECK (qty > 0),
    UNIQUE KEY uq_cart_variant (cart_id, variant_id)
);

CREATE TABLE vouchers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    type VARCHAR(20) NOT NULL,
    value DECIMAL(12,2) NOT NULL,
    min_order DECIMAL(12,2) NOT NULL DEFAULT 0,
    max_uses INT NOT NULL DEFAULT 0,
    used_count INT NOT NULL DEFAULT 0,
    per_user_limit INT NOT NULL DEFAULT 1,
    start_at DATETIME NOT NULL,
    end_at DATETIME NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    CONSTRAINT chk_vouchers_type CHECK (type IN ('fixed','percent')),
    CONSTRAINT chk_vouchers_status CHECK (status IN ('pending','active','expired','disabled')),
    CONSTRAINT chk_vouchers_value CHECK ((type='fixed' AND value > 0) OR (type='percent' AND value BETWEEN 0 AND 100)),
    CONSTRAINT chk_vouchers_min_order CHECK (min_order >= 0),
    CONSTRAINT chk_vouchers_used CHECK (used_count >= 0 AND (max_uses = 0 OR used_count <= max_uses)),
    CONSTRAINT chk_vouchers_time CHECK (end_at > start_at),
    -- Vấn đề 5: Các giới hạn không được âm
    CONSTRAINT chk_vouchers_max_uses CHECK (max_uses >= 0),
    CONSTRAINT chk_vouchers_per_user CHECK (per_user_limit >= 0)
);

CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'pending',
    subtotal DECIMAL(12,2) NOT NULL DEFAULT 0,
    discount DECIMAL(12,2) NOT NULL DEFAULT 0,
    shipping_fee DECIMAL(12,2) NOT NULL DEFAULT 0,
    total_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    cost_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    shipping_address VARCHAR(500) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    note TEXT,
    voucher_id INT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE RESTRICT,
    CONSTRAINT fk_orders_voucher FOREIGN KEY (voucher_id) REFERENCES vouchers(id) ON DELETE SET NULL,
    CONSTRAINT chk_orders_status CHECK (status IN ('pending','confirmed','shipping','delivered','cancelled','returned','refunded')),
    CONSTRAINT chk_orders_subtotal CHECK (subtotal >= 0),
    CONSTRAINT chk_orders_discount CHECK (discount >= 0),
    CONSTRAINT chk_orders_shipping_fee CHECK (shipping_fee >= 0),
    CONSTRAINT chk_orders_total CHECK (total_amount >= 0),
    -- Vấn đề 4: cost_amount không được âm
    CONSTRAINT chk_orders_cost CHECK (cost_amount >= 0),
    CONSTRAINT chk_orders_discount_le CHECK (discount <= subtotal)
);

CREATE TABLE order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    variant_id INT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    qty INT NOT NULL,
    unit_price DECIMAL(12,2) NOT NULL,
    cost_price DECIMAL(12,2) NOT NULL DEFAULT 0,
    CONSTRAINT fk_oi_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_oi_variant FOREIGN KEY (variant_id) REFERENCES product_variants(id) ON DELETE RESTRICT,
    CONSTRAINT chk_oi_qty CHECK (qty > 0),
    CONSTRAINT chk_oi_unit_price CHECK (unit_price >= 0),
    CONSTRAINT chk_oi_cost_price CHECK (cost_price >= 0)
);

CREATE TABLE serial_numbers (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    variant_id INT NOT NULL,
    serial VARCHAR(100) NOT NULL UNIQUE,
    warehouse_id INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'in_stock',
    sold_order_item_id INT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_serial_variant FOREIGN KEY (variant_id) REFERENCES product_variants(id) ON DELETE CASCADE,
    CONSTRAINT fk_serial_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE RESTRICT,
    -- Vấn đề 1: Bổ sung FK cho sold_order_item_id
    CONSTRAINT fk_serial_order_item FOREIGN KEY (sold_order_item_id) REFERENCES order_items(id) ON DELETE SET NULL,
    CONSTRAINT chk_serial_status CHECK (status IN ('in_stock','reserved','sold','in_warranty','scrapped'))
);

-- Vấn đề 5: Bảng lịch sử sử dụng voucher
CREATE TABLE voucher_usages (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    voucher_id INT NOT NULL,
    user_id INT NOT NULL,
    order_id INT NOT NULL,
    used_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_vu_voucher FOREIGN KEY (voucher_id) REFERENCES vouchers(id) ON DELETE CASCADE,
    CONSTRAINT fk_vu_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_vu_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    UNIQUE KEY uq_voucher_order (voucher_id, order_id)
);

CREATE TABLE order_status_history (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    from_status VARCHAR(30),
    to_status VARCHAR(30) NOT NULL,
    changed_by INT NULL,
    note VARCHAR(255),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_osh_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    CONSTRAINT fk_osh_user FOREIGN KEY (changed_by) REFERENCES users(id) ON DELETE SET NULL
);

-- ============================================================
-- 8. PAYMENT
-- ============================================================
CREATE TABLE payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    method VARCHAR(20) NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    paid_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_payments_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    CONSTRAINT chk_payments_method CHECK (method IN ('cod','bank','vnpay','momo')),
    CONSTRAINT chk_payments_status CHECK (status IN ('pending','processing','success','failed','refunded')),
    CONSTRAINT chk_payments_amount CHECK (amount >= 0)
);

CREATE TABLE payment_transactions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    payment_id INT NOT NULL,
    gateway VARCHAR(30) NOT NULL,
    action VARCHAR(30) NOT NULL,
    request_payload JSON NULL,
    response_payload JSON NULL,
    gateway_txn_id VARCHAR(100) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pt_payment FOREIGN KEY (payment_id) REFERENCES payments(id) ON DELETE CASCADE,
    CONSTRAINT chk_pt_gateway CHECK (gateway IN ('vnpay','momo','bank','manual')),
    CONSTRAINT chk_pt_status CHECK (status IN ('pending','success','failed','timeout'))
);

CREATE TABLE refunds (
    id INT AUTO_INCREMENT PRIMARY KEY,
    payment_id INT NOT NULL,
    order_id INT NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    reason VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    approved_by INT NULL,
    approved_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_refunds_payment FOREIGN KEY (payment_id) REFERENCES payments(id) ON DELETE RESTRICT,
    CONSTRAINT fk_refunds_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE RESTRICT,
    CONSTRAINT fk_refunds_approver FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_refunds_amount CHECK (amount > 0),
    CONSTRAINT chk_refunds_status CHECK (status IN ('pending','approved','rejected','completed'))
);

-- ============================================================
-- 9. SHIPPING
-- ============================================================
CREATE TABLE shipments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    carrier VARCHAR(50) NOT NULL,
    tracking_no VARCHAR(100),
    status VARCHAR(30) NOT NULL DEFAULT 'created',
    fee DECIMAL(12,2) NOT NULL DEFAULT 0,
    eta DATE NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_shipments_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    CONSTRAINT chk_shipments_status CHECK (status IN ('created','picked','in_transit','delivered','failed','returned')),
    CONSTRAINT chk_shipments_fee CHECK (fee >= 0)
);

-- ============================================================
-- 10. WARRANTY
-- ============================================================
CREATE TABLE warranty_policies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    duration_months INT NOT NULL,
    description VARCHAR(255),
    CONSTRAINT fk_wp_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    CONSTRAINT chk_wp_duration CHECK (duration_months > 0),
    -- Vấn đề 6: Mỗi danh mục chỉ có 1 chính sách bảo hành
    UNIQUE KEY uq_wp_category (category_id)
);

CREATE TABLE warranty_tickets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_item_id INT NOT NULL,
    serial VARCHAR(100) NULL,
    type VARCHAR(30) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'received',
    diagnosis TEXT,
    resolution TEXT,
    approved_by INT NULL,
    approved_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_wt_order_item FOREIGN KEY (order_item_id) REFERENCES order_items(id) ON DELETE CASCADE,
    CONSTRAINT fk_wt_approver FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL,
    -- Vấn đề 8: Serial phải tồn tại trong hệ thống
    CONSTRAINT fk_wt_serial FOREIGN KEY (serial) REFERENCES serial_numbers(serial) ON DELETE SET NULL,
    CONSTRAINT chk_wt_type CHECK (type IN ('repair','replace','refund')),
    CONSTRAINT chk_wt_status CHECK (status IN ('received','diagnosing','approved','rejected','repaired','replaced','refunded','closed'))
);

-- ============================================================
-- 11. PROMOTION
-- ============================================================
CREATE TABLE promotions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    category_id INT NULL,
    scope VARCHAR(50),
    rule_json JSON,
    budget DECIMAL(12,2) NOT NULL DEFAULT 0,
    start_at DATETIME NOT NULL,
    end_at DATETIME NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    CONSTRAINT fk_promotions_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    CONSTRAINT chk_promotions_budget CHECK (budget >= 0),
    CONSTRAINT chk_promotions_time CHECK (end_at > start_at)
);

-- ============================================================
-- 12. CUSTOMER
-- ============================================================
-- Vấn đề 9: customers.user_id là duy nhất, các bảng khác dùng user_id (customer_id)
CREATE TABLE customers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    tier VARCHAR(20) NOT NULL DEFAULT 'bronze',
    points INT NOT NULL DEFAULT 0,
    total_spent DECIMAL(12,2) NOT NULL DEFAULT 0,
    CONSTRAINT fk_customers_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT chk_customers_tier CHECK (tier IN ('bronze','silver','gold','platinum')),
    CONSTRAINT chk_customers_points CHECK (points >= 0),
    CONSTRAINT chk_customers_total_spent CHECK (total_spent >= 0)
);

CREATE TABLE addresses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL, -- Thực chất là user_id
    province VARCHAR(80) NOT NULL,
    district VARCHAR(80) NOT NULL,
    ward VARCHAR(80) NOT NULL,
    detail VARCHAR(255) NOT NULL,
    is_default TINYINT NOT NULL DEFAULT 0,
    default_customer_id INT GENERATED ALWAYS AS (
        CASE WHEN is_default = 1 THEN customer_id ELSE NULL END
    ) STORED,
    CONSTRAINT fk_addresses_customer FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE, -- ⬅️ Trỏ thẳng về users.id
    CONSTRAINT chk_addresses_default CHECK (is_default IN (0,1)),
    UNIQUE KEY uq_addresses_one_default_per_customer (default_customer_id)
);

CREATE TABLE support_tickets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL, -- Thực chất là user_id
    order_id INT NULL,
    subject VARCHAR(200) NOT NULL,
    content TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'open',
    assigned_to INT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_st_customer FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE, -- ⬅️ Trỏ thẳng về users.id
    CONSTRAINT fk_st_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE SET NULL,
    CONSTRAINT fk_st_assignee FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_st_status CHECK (status IN ('open','in_progress','resolved','closed'))
);

CREATE TABLE product_reviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    customer_id INT NOT NULL, -- Thực chất là user_id
    rating INT NOT NULL,
    comment TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_pr_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    CONSTRAINT fk_pr_customer FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE, -- ⬅️ Trỏ thẳng về users.id
    CONSTRAINT chk_pr_rating CHECK (rating BETWEEN 1 AND 5),
    UNIQUE KEY uq_pr_product_customer (product_id, customer_id)
);

-- ============================================================
-- 13. AUDIT
-- ============================================================
CREATE TABLE audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    action VARCHAR(60) NOT NULL,
    entity VARCHAR(50) NOT NULL,
    entity_id INT NULL,
    detail JSON,
    ip VARCHAR(45),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

-- ============================================================
-- 14. ALERTS & TASKS
-- ============================================================
CREATE TABLE alerts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    level VARCHAR(10) NOT NULL DEFAULT 'warning',
    alert_type VARCHAR(40) NOT NULL,
    message TEXT NOT NULL,
    is_ack TINYINT NOT NULL DEFAULT 0,
    acked_by INT NULL,
    acked_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_alerts_acker FOREIGN KEY (acked_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_alerts_level CHECK (level IN ('info','warning','critical')),
    CONSTRAINT chk_alerts_ack CHECK (is_ack IN (0,1))
);

CREATE TABLE tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    assignee_id INT NULL,
    department_id INT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'todo',
    due_date DATE,
    created_by INT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_tasks_assignee FOREIGN KEY (assignee_id) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_tasks_department FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE SET NULL,
    CONSTRAINT fk_tasks_creator FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_tasks_status CHECK (status IN ('todo','in_progress','done','blocked'))
);

CREATE TABLE notifications (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    recipient_id INT NOT NULL,
    category VARCHAR(30) NOT NULL,
    title VARCHAR(150) NOT NULL,
    message VARCHAR(500) NOT NULL,
    target_url VARCHAR(255) NOT NULL DEFAULT '/',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    read_at DATETIME NULL,
    KEY idx_notifications_recipient_read_created (recipient_id, read_at, created_at),
    KEY idx_notifications_recipient_created (recipient_id, created_at),
    CONSTRAINT fk_notifications_recipient
        FOREIGN KEY (recipient_id) REFERENCES users(id) ON DELETE CASCADE
);

-- ============================================================
-- 15. VIEWS
-- ============================================================
CREATE OR REPLACE VIEW v_variant_stock AS
SELECT
    pv.id AS variant_id,
    pv.sku,
    pv.product_id,
    p.name AS product_name,
    pv.variant_name,
    pv.price,
    pv.cost_price,
    COALESCE(SUM(s.on_hand), 0) AS total_on_hand,
    COALESCE(SUM(s.qty_reserved), 0) AS total_reserved,
    COALESCE(SUM(s.on_hand - s.qty_reserved), 0) AS total_available
FROM product_variants pv
JOIN products p ON p.id = pv.product_id
LEFT JOIN stock s ON s.variant_id = pv.id
GROUP BY pv.id, pv.sku, pv.product_id, p.name, pv.variant_name, pv.price, pv.cost_price;

CREATE OR REPLACE VIEW v_order_summary AS
SELECT
    o.id AS order_id,
    o.customer_id,
    u.username AS customer_username,
    o.status,
    o.total_amount,
    o.cost_amount,
    (o.total_amount - o.cost_amount) AS gross_profit,
    COUNT(oi.id) AS item_count,
    o.created_at
FROM orders o
JOIN users u ON u.id = o.customer_id
LEFT JOIN order_items oi ON oi.order_id = o.id
GROUP BY o.id, o.customer_id, u.username, o.status, o.total_amount, o.cost_amount, o.created_at;

-- ============================================================
-- 16. TRIGGERS (Xử lý các vấn đề logic nghiệp vụ)
-- ============================================================

DELIMITER $$

-- Vấn đề 2: Kiểm soát số lượng âm/dương của stock_movements
CREATE TRIGGER trg_check_stock_movement_qty
BEFORE INSERT ON stock_movements
FOR EACH ROW
BEGIN
    IF NEW.type IN ('IMPORT', 'TRANSFER_IN') AND NEW.qty <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Nhập kho/Chuyển đến phải có số lượng > 0';
    ELSEIF NEW.type IN ('EXPORT', 'TRANSFER_OUT') AND NEW.qty >= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Xuất kho/Chuyển đi phải có số lượng < 0';
    ELSEIF NEW.type = 'ADJUST' AND NEW.qty = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Điều chỉnh kho không thể bằng 0';
    END IF;
END$$

-- Vấn đề 3: Đảm bảo payment_id và order_id trong refunds thuộc cùng 1 đơn
CREATE TRIGGER trg_check_refund_match
BEFORE INSERT ON refunds
FOR EACH ROW
BEGIN
    DECLARE v_payment_order_id INT;
    SELECT order_id INTO v_payment_order_id FROM payments WHERE id = NEW.payment_id;
    IF v_payment_order_id != NEW.order_id THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Khoản thanh toán không thuộc đơn hàng đang hoàn tiền';
    END IF;
END$$

DELIMITER ;

-- ============================================================
-- 17. SEED DATA (RBAC & DEPARTMENTS)
-- ============================================================
INSERT INTO departments (code, name) VALUES
('management', 'Ban quản lý'),
('operations', 'Bộ phận bán hàng và kho'),
('customer_service', 'Bộ phận CSKH, bảo hành và marketing');

INSERT INTO roles (code, name, department_id, is_system) VALUES
('admin',      'Admin — tài khoản, RBAC, cấu hình hệ thống, bảo mật và nhật ký', NULL, 1),
('manager',    'Quản lý — giám sát, điều phối và theo dõi hiệu quả', (SELECT id FROM departments WHERE code='management'), 1),
('sales',      'Bán hàng và Kho — xử lý đơn, nhập xuất và kiểm kê', (SELECT id FROM departments WHERE code='operations'), 1),
('cskh',       'CSKH, Bảo hành và Marketing — hỗ trợ khách hàng, xử lý bảo hành và khuyến mãi', (SELECT id FROM departments WHERE code='customer_service'), 1),
('customer',   'Khách hàng — mua hàng, thanh toán, theo dõi đơn', NULL, 1);

INSERT INTO permissions (code, description) VALUES
('user.manage',        'Quản lý tài khoản người dùng'),
('rbac.manage',        'Quản lý phân quyền'),
('audit.view',         'Xem audit log'),
('security.monitor',   'Giám sát lịch sử đăng nhập và sự kiện bảo mật'),
('system.config',      'Xem cấu hình hệ thống và trạng thái tích hợp'),
('integration.manage','Xem cấu hình triển khai tích hợp thanh toán và email'),
('customer.manage',    'Tra cứu thông tin khách hàng và xử lý tương tác'),
('voucher.manage',     'Tạo và quản lý mã giảm giá'),
('product.read',       'Xem sản phẩm'),
('product.write',      'Thêm/sửa sản phẩm'),
('price.propose',      'Quản lý giá bán trực tiếp'),
('promotion.propose',  'Quản lý khuyến mãi trực tiếp'),
('stock.import',       'Nhập kho'),
('stock.export',       'Xuất hàng khỏi kho'),
('stock.count',        'Kiểm kê hàng hóa'),
('stock.adjust',       'Điều chỉnh tồn kho'),
('stock.adjust.propose','Điều chỉnh tồn kho trực tiếp'),
('order.read',         'Xem đơn hàng'),
('order.confirm',      'Xác nhận đơn hàng'),
('order.cancel',       'Hủy đơn hàng'),
('shipping.manage',    'Quản lý giao vận và theo dõi vận đơn'),
('warranty.process',   'Xử lý bảo hành'),
('support.manage',     'Tiếp nhận và xử lý yêu cầu hỗ trợ khách hàng'),
('report.view',        'Xem báo cáo'),
('report.export',      'Xuất báo cáo');

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.code='admin' AND p.code IN (
    'user.manage','rbac.manage','audit.view','security.monitor',
    'system.config','integration.manage'
);

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.code='manager' AND p.code IN (
    'product.read','order.read','report.view','report.export'
);

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.code='sales' AND p.code IN (
    'product.read','product.write','price.propose','order.read',
    'order.confirm','order.cancel','stock.import','stock.export',
    'stock.count','stock.adjust.propose','shipping.manage'
);

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.code='cskh' AND p.code IN (
    'product.read','order.read','warranty.process',
    'support.manage','customer.manage','promotion.propose','voucher.manage'
);

INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
WHERE r.code='customer' AND p.code IN ('product.read','order.read');