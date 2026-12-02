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

- Lấy dữ liệu trực tuyến cần container ra được Internet (HTTPS cổng 443). Nếu mạng chặn đi ra, chức năng này báo lỗi "Không tải được dữ liệu" còn phần còn lại vẫn chạy. Máy chủ chỉ tải được địa chỉ công cộng, không tới được MySQL hay mạng nội bộ.

## Đưa lên Internet
- Docker Compose mặc định chỉ mở Streamlit tại `127.0.0.1:8501`. Chạy reverse proxy HTTPS trên cùng máy và chuyển tiếp về địa chỉ này, bao gồm kết nối WebSocket. Nếu chạy proxy trong Docker, đặt proxy và ứng dụng chung mạng Docker riêng và chuyển tiếp tới `app:8501`.
- Không đưa tệp `.env` lên Git; dùng mật khẩu riêng cho môi trường thật.
- Ứng dụng có tài khoản riêng: khách chỉ xem và dự đoán; thêm nhà, lưu lịch sử, lưu mô hình cần đăng nhập; sửa/xóa nhà và quản lý tài khoản chỉ dành cho quản trị. Quản trị viên đầu tiên được tạo từ `ADMIN_USERNAME`/`ADMIN_PASSWORD` trong `.env` ở lần khởi động đầu (đặt mật khẩu mạnh, riêng).
- Demo public mặc định đặt `ALLOW_REGISTRATION=0`. Người vận hành cấp tài khoản qua CLI (`docker compose exec app python manage_users.py add TEN`).
- Đổi mật khẩu quản trị sau này: `docker compose exec app python manage_users.py passwd admin` (thay đổi `ADMIN_PASSWORD` trong `.env` không ghi đè tài khoản đã có).
- Dùng HTTPS tại reverse proxy để bảo vệ mật khẩu khi truyền qua mạng. Từ lần sai thứ 5, tài khoản vào thời gian chờ bắt đầu từ 2 giây và tăng tối đa đến 30 giây. Mật khẩu đúng có thể kết thúc thời gian chờ nếu nguồn kết nối còn lượt thử.
- Form đăng nhập và đăng ký dùng chung hạn mức 30 lượt mỗi phút cho từng nguồn. Chế độ cục bộ tính theo phiên Streamlit. Với triển khai công khai, chặn truy cập trực tiếp vào Streamlit và cấu hình reverse proxy ghi đè `X-Real-IP` bằng địa chỉ kết nối tin cậy trước khi đặt `TRUST_PROXY_IP=1`. Khi bật chế độ này, yêu cầu thiếu IP hợp lệ bị từ chối. Nếu chạy nhiều instance, cấu hình hạn mức tại proxy để áp dụng chung.
- Chỉ admin được tải URL hoặc tìm dữ liệu trên CKAN. Người dùng có thể tải CSV từ máy.

## Xử lý sự cố
- `required variable MYSQL_PASSWORD is missing` (hoặc `ADMIN_PASSWORD`): chưa tạo `.env` hoặc chưa điền mật khẩu.
- Ứng dụng khởi động lại liên tục: xem `docker compose logs app`; thường do mật khẩu trong `.env` khác với lần khởi tạo MySQL đầu tiên. Nếu mật khẩu đã đổi, chạy `docker compose down -v` để khởi tạo lại (mất dữ liệu).
- `exec /entrypoint.sh: no such file or directory`: `docker/entrypoint.sh` có ký tự xuống dòng kiểu Windows (CRLF), thường do Git trên Windows tự đổi khi clone (`core.autocrlf=true`), nên Linux trong container không đọc được dòng `#!/bin/sh`. Kho đã khắc phục bằng `.gitattributes` (ép tệp `.sh` và `Dockerfile` dùng LF) và bằng bước `sed` trong `Dockerfile`. Với bản clone cũ, chạy `sed -i 's/\r$//' docker/entrypoint.sh` rồi `docker compose up -d --build`.
- Cổng 8501 bị chiếm (thông báo `ports are not available`): đặt `APP_PORT=8502` trong `.env` rồi chạy lại `docker compose up -d`. Biến này chỉ có hiệu lực khi nằm trong tệp `.env` (không phải `.env.example`) và đặt cùng thư mục với `docker-compose.yml`; kiểm tra bằng `docker compose config`, cổng ngoài là giá trị `published`. Nếu Docker Desktop vẫn báo lỗi chuyển tiếp cổng, thoát hẳn Docker Desktop và mở lại.
