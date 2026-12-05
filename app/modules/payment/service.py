import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from flask import current_app

from app.core.base_repository import BaseRepository
from app.core.exceptions import NotFound, ValidationError


class PaymentService:
    METHODS = ["cod", "bank", "vnpay", "momo"]

    def __init__(self):
        self.repo = BaseRepository()

    @staticmethod
    def vnpay_configured():
        return bool(
            re.fullmatch(
                r"[A-Za-z0-9]{8}",
                current_app.config.get("VNPAY_TMN_CODE", ""),
            )
            and current_app.config.get("VNPAY_HASH_SECRET", "").strip()
            and current_app.config.get("VNPAY_PAY_URL")
            and current_app.config.get("VNPAY_RETURN_URL")
        )

    @staticmethod
    def _signature(params, secret):
        signed_params = {
            key: value
            for key, value in params.items()
            if key.startswith("vnp_")
            and key not in {"vnp_SecureHash", "vnp_SecureHashType"}
        }
        query = urlencode(sorted(signed_params.items()))
        return hmac.new(
            secret.strip().encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha512,
        ).hexdigest()

    def create_for_customer(self, order_id, customer_id, method):
        if method not in {"cod", "vnpay"}:
            raise ValidationError("Phương thức thanh toán không hợp lệ")
        if method == "vnpay" and not self.vnpay_configured():
            raise ValidationError("VNPay Sandbox chưa được cấu hình")

        order = self.repo.fetch_one("""
            SELECT id, total_amount
            FROM orders
            WHERE id=%s AND customer_id=%s
        """, (order_id, customer_id))
        if not order:
            raise NotFound("Đơn hàng không tồn tại")
        existing = self.repo.fetch_one(
            "SELECT id, method FROM payments WHERE order_id=%s ORDER BY id LIMIT 1",
            (order_id,),
        )
        if existing:
            if existing["method"] != method:
                raise ValidationError("Đơn hàng đã có phương thức thanh toán khác")
            return existing["id"]
        return self.repo.execute("""
            INSERT INTO payments(order_id, method, amount, status)
            VALUES (%s,%s,%s,'pending')
        """, (order_id, method, order["total_amount"]))

    def create_vnpay_url(self, order_id, customer_id, client_ip):
        if not self.vnpay_configured():
            raise ValidationError("VNPay Sandbox chưa được cấu hình")

        payment = self.repo.fetch_one("""
            SELECT p.id, p.amount, p.status, p.method
            FROM payments p
            JOIN orders o ON o.id=p.order_id
            WHERE o.id=%s AND o.customer_id=%s
            ORDER BY p.id DESC
            LIMIT 1
        """, (order_id, customer_id))
        if not payment:
            raise NotFound("Không tìm thấy thanh toán cho đơn hàng")
        if payment["method"] != "vnpay":
            raise ValidationError("Đơn hàng không sử dụng VNPay")
        if payment["status"] == "success":
            raise ValidationError("Đơn hàng này đã được thanh toán")
        if payment["status"] not in {"pending", "failed"}:
            raise ValidationError("Thanh toán hiện không thể thực hiện")

        amount = Decimal(str(payment["amount"])) * 100
        if amount != amount.to_integral_value():
            raise ValidationError("Số tiền thanh toán phải là số nguyên VND")
        amount_text = str(int(amount))
        if len(amount_text) > 12:
            raise ValidationError("Số tiền vượt quá giới hạn VNPay")

        now = datetime.now(timezone(timedelta(hours=7)))
        params = {
            "vnp_Version": "2.1.0",
            "vnp_Command": "pay",
            "vnp_TmnCode": current_app.config["VNPAY_TMN_CODE"].strip(),
            "vnp_Amount": amount_text,
            "vnp_CurrCode": "VND",
            "vnp_TxnRef": f"{payment['id']}{time.time_ns()}",
            "vnp_OrderInfo": f"Thanh toan don hang {order_id}",
            "vnp_OrderType": "other",
            "vnp_Locale": "vn",
            "vnp_BankCode": "VNBANK",
            "vnp_ReturnUrl": current_app.config["VNPAY_RETURN_URL"].strip(),
            "vnp_IpAddr": client_ip or "127.0.0.1",
            "vnp_CreateDate": now.strftime("%Y%m%d%H%M%S"),
            "vnp_ExpireDate": (now + timedelta(minutes=15)).strftime("%Y%m%d%H%M%S"),
        }
        signature = self._signature(
            params,
            current_app.config["VNPAY_HASH_SECRET"],
        )
        query = urlencode(sorted(params.items()))
        query += "&vnp_SecureHash=" + signature

        self.repo.execute("""
            INSERT INTO payment_transactions(
                payment_id, gateway, action, request_payload,
                gateway_txn_id, status
            )
            VALUES (%s, 'vnpay', 'payment', %s, %s, 'pending')
        """, (
            payment["id"],
            json.dumps(params, ensure_ascii=False),
            params["vnp_TxnRef"],
        ))
        return current_app.config["VNPAY_PAY_URL"].strip() + "?" + query

    def verify_vnpay_signature(self, params):
        secret = current_app.config.get("VNPAY_HASH_SECRET", "").strip()
        supplied = params.get("vnp_SecureHash", "")
        if not secret or not supplied:
            return False
        expected = self._signature(params, secret)
        return hmac.compare_digest(expected.lower(), supplied.lower())

    def process_vnpay_callback(self, params):
        if not self.verify_vnpay_signature(params):
            raise ValidationError("Chữ ký phản hồi VNPay không hợp lệ")
        if params.get("vnp_TmnCode") != current_app.config.get("VNPAY_TMN_CODE", "").strip():
            raise ValidationError("Mã merchant trong phản hồi VNPay không hợp lệ")

        txn_ref = params.get("vnp_TxnRef")
        try:
            response_amount = int(params.get("vnp_Amount", ""))
        except (TypeError, ValueError) as exc:
            raise ValidationError("Số tiền phản hồi VNPay không hợp lệ") from exc
        response_code = params.get("vnp_ResponseCode")
        transaction_status = params.get("vnp_TransactionStatus")
        if not txn_ref or not response_code or not transaction_status:
            raise ValidationError("Dữ liệu phản hồi VNPay không đầy đủ")

        transaction = self.repo.fetch_one("""
            SELECT pt.id AS transaction_id, pt.payment_id,
                   p.order_id, p.amount, p.status AS payment_status
            FROM payment_transactions pt
            JOIN payments p ON p.id=pt.payment_id
            WHERE pt.gateway='vnpay' AND p.method='vnpay'
              AND pt.gateway_txn_id=%s
            LIMIT 1
        """, (txn_ref,))
        if not transaction:
            raise NotFound("Không tìm thấy giao dịch VNPay")
        try:
            expected_amount = int(Decimal(str(transaction["amount"])) * 100)
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationError("Số tiền đơn hàng không hợp lệ") from exc
        if response_amount != expected_amount:
            raise ValidationError("Số tiền phản hồi không khớp với đơn hàng")

        succeeded = response_code == "00" and transaction_status == "00"
        safe_response = {
            key: value
            for key, value in params.items()
            if key not in {"vnp_SecureHash", "vnp_SecureHashType"}
        }
        with self.repo.cursor() as cur:
            cur.execute("""
                SELECT p.status
                FROM payments p
                JOIN payment_transactions pt ON pt.payment_id=p.id
                WHERE pt.id=%s
                FOR UPDATE
            """, (transaction["transaction_id"],))
            locked_payment = cur.fetchone()
            if not locked_payment:
                raise NotFound("Không tìm thấy thanh toán")
            cur.execute("""
                UPDATE payment_transactions
                SET status=%s, response_payload=%s
                WHERE id=%s
            """, (
                "success" if succeeded else "failed",
                json.dumps(safe_response, ensure_ascii=False),
                transaction["transaction_id"],
            ))
            if succeeded:
                cur.execute("""
                    UPDATE payments SET status='success', paid_at=NOW()
                    WHERE id=%s AND status<>'success'
                """, (transaction["payment_id"],))
            elif locked_payment["status"] != "success":
                cur.execute("""
                    UPDATE payments SET status='failed'
                    WHERE id=%s AND status<>'success'
                """, (transaction["payment_id"],))

        if succeeded:
            from app.modules.order.service import OrderService
            OrderService().process_automatically(transaction["order_id"])

        return {
            "order_id": transaction["order_id"],
            "payment_id": transaction["payment_id"],
            "success": succeeded,
        }

    def mark_paid(self, payment_id, gateway_txn=None):
        with self.repo.cursor() as cur:
            cur.execute("SELECT method FROM payments WHERE id=%s", (payment_id,))
            payment = cur.fetchone()
            if not payment:
                raise NotFound("Giao dịch thanh toán không tồn tại")

            cur.execute("""
                UPDATE payments SET status='success', paid_at=%s
                WHERE id=%s
            """, (datetime.now(), payment_id))

            if gateway_txn:
                gateway = "manual" if payment["method"] == "cod" else payment["method"]
                cur.execute("""
                    INSERT INTO payment_transactions(
                        payment_id, gateway, action, gateway_txn_id, status
                    )
                    VALUES (%s, %s, 'payment', %s, 'success')
                """, (payment_id, gateway, gateway_txn))

    def refund(self, payment_id, order_id, amount, reason):
        return self.repo.execute("""
            INSERT INTO refunds(payment_id, order_id, amount, reason, status)
            VALUES (%s,%s,%s,%s,'pending')
        """, (payment_id, order_id, amount, reason))

    def list_by_order(self, order_id):
        return self.repo.fetch_all(
            "SELECT * FROM payments WHERE order_id=%s", (order_id,))
