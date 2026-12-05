# Dien May Shop

## Dữ liệu mẫu để thử chức năng

Sau khi import `schema.sql` và cấu hình kết nối MySQL trong biến môi trường hoặc
`config.py`, chạy trong thư mục `dienmay_shop`:

```powershell
python seed_data.py
```

Tài khoản đăng nhập mẫu:

| Vai trò | Tên đăng nhập | Mật khẩu |
|---|---|---|
| Quản trị | `admin` | `admin123` |
| Quản lý | `manager` | `manager123` |
| Bán hàng / kho | `sales` | `sales123` |
| CSKH / bảo hành | `cskh` | `cskh123` |
| Khách hàng 1 | `customer1` | `cus123` |
| Khách hàng 2 | `customer2` | `cus123` |

Seed tạo danh mục và sản phẩm có tồn kho, giỏ hàng và địa chỉ khách hàng, đơn
hàng ở nhiều trạng thái, lịch sử trạng thái, thanh toán mẫu, vận đơn, voucher
đang hoạt động và đã sử dụng, khuyến mãi, đánh giá, chính sách và yêu cầu bảo
hành, yêu cầu hỗ trợ, công việc, cảnh báo tồn kho, lịch sử đăng nhập và audit
log. Dữ liệu mẫu được nhận diện để chạy lại seed không tạo thêm các bản ghi
minh họa chính.

Seed cũng tạo đơn hàng đã giao rải theo từng tháng từ đầu năm hiện tại đến
tháng hiện tại, cùng một số đơn trong tháng này để xem chi tiết doanh thu theo
ngày. Vào **Báo cáo doanh thu** bằng tài khoản `manager` hoặc `admin`; báo cáo
mặc định mở tháng hiện tại, nút **Xem cả năm** hiển thị doanh thu theo tháng.

Mã `DEMO-WELCOME` có thể dùng thử khi checkout; đơn vận chuyển mẫu đã dùng mã
`DEMO-USED`. Đơn chờ xác nhận của `customer1` có phương thức VNPay đang chờ;
cần cấu hình thông tin VNPay Sandbox theo hướng dẫn bên dưới mới khởi tạo được
giao dịch thật trên sandbox.

## Thử thanh toán VNPay Sandbox

1. Đăng ký tài khoản merchant thử nghiệm trên VNPay Sandbox và lấy `vnp_TmnCode` cùng `vnp_HashSecret`.
2. Mở một cửa sổ PowerShell chạy `ngrok http 5080`, rồi mở cửa sổ PowerShell khác, vào thư mục `dienmay_shop` và chạy `.\start_vnpay_sandbox.ps1`. Nhập URL HTTPS ngrok khi được hỏi. Script luôn chạy ứng dụng trên cổng 5080; nếu cổng đang bận, hãy dừng ứng dụng cũ rồi chạy lại. Không lưu Hash Secret vào mã nguồn hoặc commit giá trị này.
3. Mở địa chỉ localhost mà script in ra, đăng nhập tài khoản khách hàng, thêm sản phẩm vào giỏ và chọn thanh toán VNPay khi đặt hàng.
4. Trên trang thanh toán Sandbox, chọn ngân hàng NCB và dùng thẻ thử nghiệm:
   - Số thẻ: `9704198526191432198`
   - Tên chủ thẻ: `NGUYEN VAN A`
   - Ngày phát hành: `07/15`
   - OTP: `123456`

Ứng dụng tạo URL thanh toán tại `https://sandbox.vnpayment.vn/paymentv2/vpcpay.html`, ký dữ liệu bằng HMAC-SHA512, xác minh chữ ký và số tiền của kết quả trả về, rồi cập nhật trạng thái thanh toán.

### URL trả kết quả và IPN

- Mặc định, cả `python run.py` và script Sandbox đều chạy trên cổng 5080; URL trả kết quả mặc định là `http://localhost:5080/payment/vnpay/return`.
- Script PowerShell đặt URL trả kết quả theo địa chỉ HTTPS ngrok bạn nhập. VNPay phải truy cập được URL này.
- IPN endpoint là `/payment/vnpay/ipn`. Cấu hình URL này trong trang quản trị Merchant Sandbox. IPN cần một URL công khai mà máy chủ VNPay truy cập được; địa chỉ localhost chỉ dùng để thử luồng trả kết quả trên trình duyệt.

Có thể cấu hình thủ công qua biến môi trường `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET`, `VNPAY_PAY_URL` và `VNPAY_RETURN_URL`. URL thanh toán mặc định đã trỏ tới Sandbox. `VNPAY_TMN_CODE` và `VNPAY_HASH_SECRET` là thông tin do VNPay cấp, không dùng thông tin merchant production trong môi trường thử nghiệm.
