# Shopee Plus Miễn Phí — bản cài đặt PC (Windows)

Phần mềm quản lý gian hàng Shopee miễn phí, nhẹ máy, dùng được ngoại tuyến.
Không cần mua key, không tắt Windows Defender.

## Tính năng

- **Tổng quan:** số sản phẩm, lịch đẩy tới hạn, đơn chờ xác nhận, doanh thu,
  cảnh báo tồn kho thấp, thông tin shop, nút mở Kênh Người Bán Shopee.
- **Sản phẩm:** thêm/sửa/xóa/tìm kiếm, nhập/xuất CSV
  (`ten,sku,gia,ton_kho,link,danh_muc,mo_ta`).
- **Lịch đẩy sản phẩm:** hẹn giờ đẩy, lặp lại theo giờ, tô đậm lịch tới hạn,
  app nhắc bằng hộp thoại + tiếng bíp khi đang mở; bấm **Đã đẩy** để hẹn lần sau.
- **Đơn & khách hàng:** ghi đơn theo trạng thái, nhập/xuất CSV
  (`ma_don,khach_hang,san_pham,gia_tri,trang_thai`).
- **Mẫu tin nhắn:** đơn mới / đang giao / đã giao / xin đánh giá /
  khuyến mãi khách cũ — tự điền tên khách, sản phẩm, mã đơn; sửa rồi sao chép.
- **Trả lời đánh giá:** tạo câu trả lời theo 1–5 sao rồi sao chép.
- **Sao lưu:** xuất/khôi phục file JSON, nạp dữ liệu mẫu, xóa dữ liệu có xác nhận.

## An toàn tài khoản

- App **không lưu mật khẩu, cookie hay token** Shopee; không tự đăng nhập.
- Không seeding, like/follow chéo, nhắn tin hàng loạt, không sao chép
  sản phẩm của shop khác.
- Đẩy sản phẩm và gửi tin được bạn tự xác nhận trên trang chính thức
  của Shopee (nút **Mở Kênh Người Bán Shopee** trong app).

## Cài đặt (người dùng)

1. Tải `ShopeePlusFree-Setup.exe` từ mục **Releases** của kho GitHub
   (bản `pc-latest`).
2. Chạy file cài đặt, bấm **Next → Install → Finish**.
   Không cần quyền Administrator.
3. Cài xong có biểu tượng **Shopee Plus Miễn Phí** ngoài Desktop và trong
   Start Menu; app tự mở ngay sau khi cài.
4. Dữ liệu lưu tại `%APPDATA%\ShopeePlusFree\` nên cài bản mới chép đè
   không mất dữ liệu. Gỡ cài đặt trong **Settings → Apps** như phần mềm thường.

> Windows có thể hiện cảnh báo SmartScreen vì bộ cài chưa có chữ ký số
> thương mại. Chỉ chạy bộ cài tải từ kho GitHub của chính bạn.

## Chạy từ mã nguồn (kiểm thử)

Yêu cầu Python 3.12+ (ứng dụng chỉ dùng thư viện chuẩn):

```powershell
python shopee_plus_free.py
python -m unittest discover -s tests -v
```

## Tự đóng gói bộ cài trên Windows

```powershell
pip install pyinstaller pillow
python tools\make_icon.py
pyinstaller --noconfirm ShopeePlusFree.spec
# Cài Inno Setup 6, sau đó:
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
# Kết quả: Output\ShopeePlusFree-Setup.exe
```

Hoặc đẩy mã nguồn lên GitHub: workflow
`.github/workflows/build-windows.yml` tự build trên máy Windows của GitHub
Actions, tải bộ cài lên artifact và phát hành vào Release `pc-latest`
mỗi lần đẩy lên nhánh `main`.

## Cấu trúc thư mục

| File | Vai trò |
|---|---|
| `shopee_plus_free.py` | Toàn bộ ứng dụng (giao diện Tkinter + SQLite) |
| `tests/test_logic.py` | Kiểm thử logic không cần màn hình |
| `tools/make_icon.py` | Tạo `app.ico` |
| `app.ico` | Biểu tượng ứng dụng |
| `ShopeePlusFree.spec` | Cấu hình PyInstaller (một file .exe, không console) |
| `installer.iss` | Cấu hình bộ cài Inno Setup |
| `.github/workflows/build-windows.yml` | Tự động build + phát hành |
