# Kiến trúc tổng quan

Ứng dụng Streamlit duy nhất, gồm bốn lớp: dữ liệu, xử lý, mô hình, giao diện, và một CSDL MySQL.

```mermaid
flowchart LR
    CSV[data/melb_data.csv] --> CLEAN[features.clean / engineer]
    CLEAN --> SPLIT[Chia theo thời gian<br/>train · val · test]
    SPLIT --> PRE[Tiền xử lý<br/>fit chỉ trên train]
    PRE --> MODEL[HistGradientBoosting<br/>train_model.py]
    MODEL --> PRED[predictor.py]
    CLEAN --> AN[analysis.py]
    CLEAN --> SEED[init_db.py]
    SEED --> DB[(MySQL<br/>suburbs · houses · predictions · users)]
    PRED --> UI[app.py · Streamlit]
    WEB[Internet: đường dẫn CSV/JSON · cổng CKAN] --> ONL[online.py<br/>chặn SSRF · giới hạn]
    ONL --> CSV2
    CSV2[CSV giá bất kỳ do người dùng tải lên] --> AUTO[automl.py<br/>làm sạch · chia · huấn luyện · dự đoán]
    AUTO --> UI
    AN --> UI
    DB <--> UI
```

## Thành phần (thư mục `ml_pipeline/`)
| Tệp | Vai trò |
|---|---|
| `features.py` | Làm sạch, tạo biến, bộ tiền xử lý. Dùng chung cho huấn luyện và giao diện nên hai phía không lệch nhau |
| `01_eda.py` … `05_final_test.py`, `03_model.py` | Các bước pipeline ML (notebook marimo), nhật ký ở `PIPELINE.md` |
| `train_model.py` | Huấn luyện lại mô hình cuối tại máy (chỉ dùng tập train) |
| `predictor.py` | Nạp mô hình, dựng dòng đầu vào, dự đoán và khoảng sai số 80% |
| `analysis.py` | Thống kê (`groupby`), nhận xét tính từ dữ liệu, 6 biểu đồ |
| `validation.py` | Kiểm tra và chuẩn hóa dữ liệu nhà, ngưỡng khớp ràng buộc CSDL |
| `db.py`, `sql/schema.sql`, `init_db.py` | Lớp MySQL, lược đồ, tạo và nạp CSDL |
| `online.py` | Lấy dữ liệu trực tuyến: tải CSV/JSON từ đường dẫn, tìm và nạp bộ dữ liệu từ cổng CKAN; chặn truy cập mạng nội bộ (SSRF), giới hạn dung lượng và thời gian |
| `automl.py`, `ui_custom.py` | Huấn luyện và dự đoán trên dữ liệu giá bất kỳ: nhận cột giá/ngày, làm sạch có báo cáo, chia dữ liệu, baseline + 3 mô hình, test một lần, dự đoán đơn/hàng loạt, lưu/nạp mô hình |
| `auth.py`, `ui_auth.py`, `manage_users.py` | Tài khoản: băm mật khẩu, đăng ký/đăng nhập, khóa tạm khi sai nhiều lần, bảng phân quyền `can()`; giao diện đăng nhập ở thanh bên và tab quản lý tài khoản; dòng lệnh quản lý tài khoản |
| `app.py`, `ui_manage.py` | Giao diện: 6 tab (Dự đoán, Phân tích dữ liệu, Dữ liệu của bạn, Quản lý nhà, Lịch sử dự đoán, Về mô hình) và tab Tài khoản chỉ hiện cho quản trị |
| `Dockerfile`, `docker-compose.yml`, `docker/entrypoint.sh` | Đóng gói và triển khai (ứng dụng + MySQL), xem `docs/05_TrienKhai.md` |
| `tests/` | Kiểm thử `pytest` (xử lý dữ liệu, CSDL thật, mô hình, giao diện) |

## Luồng dữ liệu của ứng dụng
1. Người dùng nhập thông tin nhà ở tab **Dự đoán**; `predictor.py` dựng đầu vào và trả giá dự đoán cùng khoảng 80%.
2. Đăng nhập rồi bấm **Lưu vào lịch sử** để ghi vào bảng `predictions` (gắn với người dùng).
3. Tab **Quản lý nhà** thêm, xem, sửa, xóa, tìm kiếm, lọc trên bảng `houses`; tab **Lịch sử dự đoán** xem, cập nhật giá thực tế, xóa.
4. Tab **Phân tích dữ liệu** đọc dữ liệu đã làm sạch và hiển thị thống kê, biểu đồ, nhận xét.
5. Tab **Dữ liệu của bạn**: tải CSV giá bất kỳ (hoặc lấy từ Internet: đường dẫn CSV/JSON, cổng dữ liệu mở CKAN) → chọn cột giá → huấn luyện (có báo cáo sai số và biểu đồ) → dự đoán một dòng hoặc cả tệp → tải kết quả; mô hình có thể lưu vào `models/user/` và nạp lại.

Khi chưa kết nối được MySQL, các tab dự đoán, phân tích và thông tin mô hình vẫn dùng được; hai tab CSDL hiện hướng dẫn kết nối và chưa đăng nhập được.

## Phân quyền
| Quyền | Khách | Người dùng | Quản trị |
|---|---|---|---|
| Dự đoán, phân tích, huấn luyện thử trên CSV, xem/tìm kiếm nhà | có | có | có |
| Lưu lịch sử dự đoán, thêm nhà, lưu mô hình, lấy dữ liệu từ Internet | không | có | có |
| Sửa/xóa nhà | không | chỉ nhà do mình thêm | mọi nhà (kể cả dữ liệu gốc) |
| Xem/sửa/xóa lịch sử dự đoán | không | của mình | tất cả |
| Quản lý tài khoản | không | không | có |

Phiên đăng nhập chỉ nằm trong trình duyệt đang mở (tải lại trang là đăng nhập lại).

## Quyết định thiết kế
- Mô hình huấn luyện trên log(giá), chia dữ liệu theo thời gian, tập test chỉ chạy một lần (chi tiết ở `ml_pipeline/PIPELINE.md`).
- Không lưu file mô hình `.joblib` trong Git vì phụ thuộc phiên bản scikit-learn; ứng dụng tự huấn luyện lại ở lần chạy đầu.
- Mọi truy vấn dùng tham số; tên cột sắp xếp lấy từ danh sách cố định; mật khẩu chỉ đọc từ biến môi trường hoặc `.env`.
