# Triển khai bằng Docker Compose

Chạy ứng dụng Streamlit và MySQL cùng nhau bằng một lệnh. Dữ liệu CSDL và mô hình người dùng lưu trong volume nên không mất khi khởi động lại.

## Yêu cầu
Máy chủ hoặc máy cá nhân đã cài Docker (có `docker compose`). Cần truy cập được Docker Hub để tải image `python:3.12-slim` và `mysql:8.0`.

## Chạy lần đầu
```
git clone https://github.com/KhaiNguyen54/2611COMP1804-LapTrinhPython-DoAn.git
cd 2611COMP1804-LapTrinhPython-DoAn
cp .env.example .env          # Windows: copy .env.example .env
# mở .env, đặt MYSQL_ROOT_PASSWORD và MYSQL_PASSWORD (tự đặt, đủ mạnh)
docker compose up -d --build
```
Mở `http://localhost:8501` (hoặc cổng đặt trong `APP_PORT`). Lần đầu, ứng dụng chờ MySQL sẵn sàng, tạo bảng và nạp 13,580 giao dịch rồi mới phục vụ; mất khoảng 1–2 phút.

Mô hình dự đoán nhà được huấn luyện sẵn lúc build image (chỉ dùng tập train) nên khớp phiên bản thư viện trong image.

## Vận hành
| Việc | Lệnh |
|---|---|
| Xem trạng thái | `docker compose ps` |
| Xem nhật ký | `docker compose logs -f app` |
| Dừng (giữ dữ liệu) | `docker compose down` |
| Cập nhật sau khi sửa mã | `docker compose up -d --build` |
| Nạp lại dữ liệu nhà từ đầu | `docker compose exec app python init_db.py --reset` |
| Xóa toàn bộ, gồm dữ liệu | `docker compose down -v` |
| Sao lưu CSDL | `docker compose exec -T db sh -c 'mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" nha_dat' > nha_dat.sql` |

## Thành phần
- `db`: MySQL 8.0, volume `db_data`, kiểm tra sức khỏe bằng `mysqladmin ping`. Cổng 3306 không mở ra ngoài, chỉ ứng dụng truy cập được.
- `app`: Streamlit, chạy bằng tài khoản không phải root, kiểm tra sức khỏe tại `/_stcore/health`. Volume `user_models` giữ các mô hình người dùng lưu ở tab "Dữ liệu của bạn".
- `docker/entrypoint.sh`: chờ MySQL, chạy `init_db.py` (an toàn khi chạy lại, không nhân đôi dữ liệu), bảo đảm có mô hình rồi chạy Streamlit.

## Đưa lên Internet
- Đặt ứng dụng sau một reverse proxy có HTTPS (Nginx, Caddy, Traefik…) trỏ về cổng 8501; Streamlit dùng WebSocket nên proxy cần cho phép nâng cấp kết nối.
- Không đưa tệp `.env` lên Git; dùng mật khẩu riêng cho môi trường thật.
- Ứng dụng không có đăng nhập: bất kỳ ai truy cập đều thêm/sửa/xóa được dữ liệu nhà. Nếu mở công khai, hãy giới hạn truy cập ở lớp proxy (mật khẩu cơ bản hoặc VPN).

## Xử lý sự cố
- `required variable MYSQL_PASSWORD is missing`: chưa tạo `.env` hoặc chưa điền mật khẩu.
- Ứng dụng khởi động lại liên tục: xem `docker compose logs app`; thường do mật khẩu trong `.env` khác với lần khởi tạo MySQL đầu tiên. Nếu mật khẩu đã đổi, chạy `docker compose down -v` để khởi tạo lại (mất dữ liệu).
- Cổng 8501 bị chiếm: đặt `APP_PORT=8502` trong `.env`.
