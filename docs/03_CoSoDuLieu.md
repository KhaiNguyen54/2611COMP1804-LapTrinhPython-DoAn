# Cơ sở dữ liệu MySQL

## Mô hình dữ liệu
```mermaid
erDiagram
    suburbs ||--o{ houses : "có"
    suburbs ||--o{ predictions : "thuộc"
    houses  |o--o{ predictions : "liên kết (tùy chọn)"
    users   |o--o{ predictions : "của"
    users   |o--o{ houses : "thêm"
    suburbs { varchar suburb PK  varchar council_area  varchar region_name  double distance  double latitude  double longitude  int property_count }
    houses { int house_id PK  varchar suburb FK  int created_by FK  char property_type  tinyint rooms  tinyint bathroom  tinyint car  double landsize  double building_area  smallint year_built  date sale_date  bigint price  varchar address  varchar note }
    users { int user_id PK  varchar username UK  varchar password_hash  varchar role  tinyint failed_logins  datetime locked_until  datetime last_login }
    predictions { int prediction_id PK  int house_id FK  int user_id FK  varchar suburb FK  char property_type  tinyint rooms  bigint predicted_price  bigint price_low  bigint price_high  bigint actual_price  varchar model_version }
```
- `suburbs`: bảng tra cứu 314 suburb (vùng, hội đồng, khoảng cách, tọa độ).
- `houses`: dữ liệu nhà (13,580 dòng sau khi nạp). Giá trị chưa biết lưu NULL. `created_by` là người thêm (NULL với dữ liệu gốc nạp từ tệp hoặc khi tài khoản đã bị xóa); chỉ người đó và quản trị sửa/xóa được.
- `predictions`: lịch sử dự đoán; có thể ghi giá thực tế sau này. Xóa nhà thì `house_id` thành NULL, lịch sử được giữ. Mỗi lượt gắn với người tạo (`user_id`); xóa tài khoản thì `user_id` thành NULL, lượt dự đoán được giữ.
- `users`: tài khoản. `username` duy nhất (lưu chữ thường), `password_hash` là băm PBKDF2 có muối, `role` là `admin` hoặc `user`, `failed_logins`/`locked_until` phục vụ khóa tạm khi đăng nhập sai.

Ràng buộc: khóa chính, khóa ngoại, NOT NULL, CHECK (loại nhà h/t/u, số phòng 1–20, giá > 0, diện tích > 0, năm xây 1800–2030, cận dưới ≤ dự đoán ≤ cận trên). Script đầy đủ: `ml_pipeline/sql/schema.sql`.

## Cài đặt và chạy
1. Cài MySQL (8.0 trở lên) và tạo tài khoản có quyền tạo CSDL, hoặc dùng `root` khi học tập.
2. Sao chép `ml_pipeline/.env.example` thành `ml_pipeline/.env` và điền máy chủ, tài khoản, mật khẩu (hoặc đặt các biến môi trường `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`).
3. Trong `ml_pipeline/`: `python init_db.py` tạo CSDL, bảng và nạp dữ liệu. Chạy lại an toàn; `--reset` để nạp lại dữ liệu nhà và lịch sử từ đầu (không xóa tài khoản), `--no-seed` chỉ tạo bảng. CSDL tạo từ phiên bản cũ (chưa có tài khoản) được nâng cấp tự động khi chạy lại lệnh này; ứng dụng sẽ báo cần chạy `init_db.py` nếu chưa nâng cấp.
   Tạo quản trị viên đầu tiên: đặt `ADMIN_USERNAME` và `ADMIN_PASSWORD` rồi chạy `init_db.py`, hoặc `python manage_users.py add TEN --role admin` (hỏi mật khẩu trên dòng nhắc). Quên mật khẩu: `python manage_users.py passwd TEN`.
4. `streamlit run app.py`.

## Thao tác trên giao diện
- **Quản lý nhà**: danh sách có lọc theo suburb, loại nhà, khoảng giá, số phòng, ngày bán, từ khóa; sắp xếp; phân trang (ai cũng xem được). Người dùng đăng nhập thêm nhà mới, có ô "Chỉ nhà do tôi thêm" và cột "Người thêm"; sửa hoặc xóa theo mã nhà do chính mình thêm, quản trị sửa/xóa mọi nhà (xóa cần tick xác nhận).
- **Lịch sử dự đoán** (cần đăng nhập): lọc theo suburb, cập nhật giá thực tế, xóa; người dùng chỉ thấy lượt của mình, quản trị thấy tất cả.
- **Tài khoản** (quản trị): xem danh sách, đổi vai trò, đặt lại mật khẩu (mở khóa), xóa; không thể xóa hay hạ quyền quản trị viên cuối cùng.

## Kiểm thử
`python -m pytest -q` trong `ml_pipeline/`. Kiểm thử CSDL chạy trên MySQL thật bằng CSDL tạm `<tên>_test` và tự xóa khi xong; nếu không kết nối được MySQL thì các kiểm thử này được bỏ qua. Trên GitHub, workflow `.github/workflows/ci.yml` chạy cùng bộ kiểm thử với MySQL 8.0.
