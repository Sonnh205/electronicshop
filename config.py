import os


class Config:
    # ============================================================
    # CORE
    # ============================================================
    SECRET_KEY = os.environ.get("SECRET_KEY", "dienmay-dev-secret-CHANGE-ME-IN-PRODUCTION")
    DEBUG = os.environ.get("FLASK_DEBUG", "True") == "True"

    # ============================================================
    # DATABASE
    # ============================================================
    DB_CONFIG = {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": int(os.environ.get("DB_PORT", 3306)),
        "user": os.environ.get("DB_USER", "root"),
        "password": os.environ.get("DB_PASSWORD", ""),
        "database": os.environ.get("DB_NAME", "dienmay_shop"),
        "charset": "utf8mb4",
        "autocommit": False,
    }
    DB_POOL_SIZE = int(os.environ.get("DB_POOL_SIZE", 10))

    # ============================================================
    # VNPAY SANDBOX
    # ============================================================
    VNPAY_TMN_CODE = os.environ.get("VNPAY_TMN_CODE", "").strip()
    VNPAY_HASH_SECRET = os.environ.get("VNPAY_HASH_SECRET", "")
    VNPAY_PAY_URL = os.environ.get(
        "VNPAY_PAY_URL",
        "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html",
    )
    VNPAY_RETURN_URL = os.environ.get(
        "VNPAY_RETURN_URL",
        "http://localhost:5080/payment/vnpay/return",
    )

    # ============================================================
    # SESSION & COOKIE BẢO MẬT
    # ============================================================
    SESSION_COOKIE_NAME = "dienmay_session"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "False") == "True"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"          # Lax / Strict / None
    PERMANENT_SESSION_LIFETIME = 1800         # 30 phút (giây)
    SESSION_REFRESH_EACH_REQUEST = True

    # ============================================================
    # ARGON2ID — HASH MẬT KHẨU
    # ============================================================
    ARGON2_TIME_COST = 3                      # số vòng lặp
    ARGON2_MEMORY_COST = 65536                # 64 MB
    ARGON2_PARALLELISM = 2                    # số luồng
    ARGON2_HASH_LEN = 32                      # độ dài hash
    ARGON2_SALT_LEN = 16                      # độ dài salt

    # ============================================================
    # RATE LIMITING — CHỐNG DÒ MẬT KHẨU
    # ============================================================
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    RATELIMIT_LOGIN = "10 per 15 minutes"
    RATELIMIT_REGISTER = "3 per hour"
    RATELIMIT_GLOBAL_DEFAULT = "200 per hour"

    # Ngưỡng service-level (đếm login_attempts trong DB)
    LOGIN_MAX_FAILURES = 10
    LOGIN_FAILURE_WINDOW_MIN = 15

    # ============================================================
    # RBAC
    # ============================================================
    RBAC_DEFAULT_ROLE = "customer"
    RBAC_SUPER_ROLE = "admin"

    # ============================================================
    # NGƯỠNG PHÊ DUYỆT (FR-MGR)
    # ============================================================

    # ============================================================
    # PAGINATION
    # ============================================================
    ITEMS_PER_PAGE = 12

    # ============================================================
    # UPLOAD
    # ============================================================
    UPLOAD_FOLDER = os.path.join("static", "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024       # 5 MB
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    # ============================================================
    # JSON
    # ============================================================
    JSON_AS_ASCII = False
    JSON_SORT_KEYS = False