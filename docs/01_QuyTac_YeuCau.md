# Bộ quy tắc và tiêu chí nghiệm thu

Đề tài 8: **Ứng dụng dự đoán giá bằng Machine Learning** (dữ liệu nhà đất, mô hình hồi quy).
Kết quả cần đạt: tiền xử lý dữ liệu, huấn luyện mô hình, đánh giá sai số, giao diện nhập dữ liệu và hiển thị kết quả dự đoán.

Tài liệu này là chuẩn để đối chiếu trước mỗi lần nộp. Mỗi quy tắc có **tiêu chí đạt** kiểm tra được.

## 1. Dữ liệu
**Quy tắc:** dùng dữ liệu thực tế (file, API, web scraping hoặc Open Data) và mô tả rõ nguồn.

Tiêu chí đạt:
- README và notebook có mục "Nguồn dữ liệu": tên bộ dữ liệu, nơi lấy, giấy phép, ngày tải, cách thu thập, số bản ghi và số thuộc tính, ý nghĩa từng cột chính.
- Dữ liệu thô giữ nguyên trong `data/`, không sửa tay. Mọi biến đổi đều qua mã.
- Quy mô tối thiểu khoảng 500 bản ghi và 5 thuộc tính.

## 2. Xử lý dữ liệu
**Quy tắc:** dùng thư viện Python phù hợp (NumPy, Pandas, scikit-learn) để làm sạch, biến đổi, tổng hợp.

Tiêu chí đạt:
- Có bước kiểm tra kiểu dữ liệu, dữ liệu thiếu, trùng lặp, giá trị lỗi, kèm số liệu.
- Mỗi quy tắc làm sạch ghi rõ số dòng bị ảnh hưởng, không xóa dòng khi chưa nêu lý do.
- Dùng `groupby`, lọc, sắp xếp hoặc tổng hợp.
- Phần tiền xử lý dùng chung giữa huấn luyện và giao diện (một nguồn duy nhất, `features.py`) để hai phía không lệch nhau.
- Thống kê dùng để điền, chuẩn hóa, mã hóa chỉ học từ tập train.

## 3. Phân tích và trực quan hóa
**Quy tắc:** có thống kê, chỉ số và biểu đồ giúp người dùng hiểu dữ liệu.

Tiêu chí đạt:
- Ít nhất 5 phép phân tích/thống kê, 4 biểu đồ thuộc ít nhất 3 dạng khác nhau, 3 nhận xét có ý nghĩa rút ra từ dữ liệu, mỗi nhận xét dẫn số liệu cụ thể.
- Biểu đồ có tiêu đề, nhãn trục, đơn vị.
- Phần phân tích hiển thị được trong ứng dụng (không chỉ nằm trong notebook).
- Notebook theo luồng: Dataset → Data Cleaning → Analysis → Visualization → Conclusions.

## 4. Mô hình Machine Learning (theo đề tài 8)
**Quy tắc:** làm đủ chuỗi tiền xử lý, huấn luyện, đánh giá sai số, dự đoán, và báo cáo trung thực.

Tiêu chí đạt:
- Chia dữ liệu trước khi học thống kê; dữ liệu có thời gian thì chia theo thời gian.
- Có baseline để so sánh; mô hình được chọn dựa trên validation.
- Tập test chỉ chạy một lần ở cuối, báo cáo cả khi kết quả không đẹp.
- Báo cáo sai số bằng đơn vị gốc (MAE, MAPE, RMSE, R²) và nêu phân khúc mô hình yếu.
- Mô hình không phụ thuộc file nhị phân gắn với phiên bản thư viện: có `train_model.py` huấn luyện lại tại máy.
- Nhật ký các bước và quyết định lưu trong `ml_pipeline/PIPELINE.md`.

### Huấn luyện và dự đoán trên dữ liệu giá bất kỳ
Ứng dụng cho phép tải một tệp CSV giá bất kỳ, huấn luyện và dự đoán trên đó. Bộ huấn luyện áp dụng cùng kỷ luật như trên:
- Tự nhận cột giá và cột ngày; có cột ngày thì chia theo thời gian, nếu không thì chia ngẫu nhiên cố định seed và có cảnh báo.
- Làm sạch có báo cáo từng quy tắc; loại cột mã định danh, địa chỉ/mô tả tự do, hằng số và cột trùng gần như hoàn toàn với giá (nghi rò rỉ).
- Luôn có baseline; chọn mô hình theo validation; test chỉ chấm một lần cho mô hình đã chọn.
- Báo sai số bằng đơn vị gốc, khoảng ước lượng 80% và cảnh báo khi kết quả đáng ngờ (R² quá cao, sai số test lệch xa validation, dữ liệu nhỏ).
- Dự đoán được một dòng hoặc cả tệp CSV (tải kết quả về); lưu và nạp lại mô hình do chính ứng dụng tạo.
- Có kiểm thử khóa các lỗi quan trọng: chia theo thời gian, loại cột rò rỉ, dữ liệu nhiễu thuần túy không được dự đoán được.

## 5. Giao diện
**Quy tắc:** ứng dụng web tương tác bằng Streamlit.

Tiêu chí đạt:
- Có form nhập dữ liệu, nút/kết quả hiển thị dự đoán rõ ràng, kèm khoảng sai số và cảnh báo khi dự đoán kém chắc chắn.
- Kiểm tra đầu vào, báo lỗi dễ hiểu, không để ứng dụng sập khi nhập giá trị bất thường.
- Chạy được bằng một lệnh: `streamlit run app.py`.

## 6. Cơ sở dữ liệu
**Quy tắc:** ứng dụng phải kết nối và lưu trữ dữ liệu trong một CSDL, có đủ thao tác cơ bản.

Tiêu chí đạt:
- Dùng **MySQL** (yêu cầu của môn học); script tạo CSDL có trong repo và chạy lặp lại không lỗi.
- Thông tin kết nối (máy chủ, tài khoản, mật khẩu) đọc từ biến môi trường hoặc tệp cấu hình không đưa lên repo; repo chỉ có tệp mẫu.
- Thêm, xem, sửa, xóa được bản ghi trên giao diện.
- Tìm kiếm và lọc được theo ít nhất các điều kiện chính (suburb, loại nhà, khoảng giá, thời gian).
- Có ràng buộc dữ liệu (khóa chính, kiểu, NOT NULL, UNIQUE khi cần) và ca kiểm thử khóa các lỗi đã gặp.
- Truy vấn dùng tham số, không ghép chuỗi SQL từ dữ liệu người dùng.

## 6b. Tài khoản và phân quyền
**Quy tắc:** người dùng có tài khoản riêng lưu trong MySQL; thao tác ghi dữ liệu chung cần đăng nhập và đúng quyền.

Tiêu chí đạt:
- Đăng ký, đăng nhập, đăng xuất, đổi mật khẩu trên giao diện; quản trị viên xem danh sách, đổi vai trò, đặt lại mật khẩu, xóa tài khoản.
- Mật khẩu chỉ lưu dạng băm có muối riêng (PBKDF2-HMAC-SHA256, từ 600,000 vòng); không ghi mật khẩu thô vào CSDL, log hay mã.
- Đăng nhập sai luôn báo cùng một thông điệp (không lộ tên nào có thật); sai 5 lần liên tiếp thì khóa tài khoản 5 phút.
- Ba mức quyền: khách (xem, dự đoán, phân tích, huấn luyện thử), người dùng (thêm nhà rồi sửa/xóa nhà do chính mình thêm, lưu và quản lý lịch sử dự đoán của riêng mình, lưu mô hình), quản trị (sửa/xóa mọi nhà kể cả dữ liệu gốc, xem mọi lịch sử, quản lý tài khoản). Quyền kiểm tra lại ở mỗi lần chạy giao diện nên đổi vai trò có hiệu lực ngay.
- Không bao giờ để hệ thống không còn quản trị viên; quản trị viên đầu tiên tạo qua biến môi trường `ADMIN_USERNAME`/`ADMIN_PASSWORD` hoặc `manage_users.py`, không có tài khoản mặc định cố định.
- Có kiểm thử khóa các lỗi quan trọng: băm đúng, chống chèn SQL ở đăng nhập, khóa tạm, phân quyền, người dùng không sửa/xóa được lịch sử hay nhà của người khác, nâng cấp CSDL cũ.

## 7. Tích hợp
**Quy tắc:** giao diện, xử lý dữ liệu, mô hình và CSDL là một ứng dụng thống nhất, hoạt động ổn định.

Tiêu chí đạt:
- Một luồng chạy xuyên suốt: nhập liệu → xử lý → dự đoán → lưu CSDL → xem/lọc/sửa/xóa lại.
- Cài và chạy từ máy sạch chỉ bằng `requirements.txt` và README; không cần thao tác thủ công ẩn.
- Có kiểm thử cho phần xử lý, mô hình và CSDL; chạy kiểm thử trước khi push.

## 8. Khuyến khích (làm thêm khi dư thời gian)
- Lấy dữ liệu trực tuyến qua đường dẫn CSV/JSON hoặc API cổng dữ liệu mở CKAN (đã làm, mục "Dữ liệu trực tuyến" bên dưới); web scraping chưa làm.
- Triển khai ứng dụng bằng **Docker Compose** (ứng dụng + MySQL chạy cùng nhau bằng một lệnh), hướng dẫn ở `docs/05_TrienKhai.md`.
- Tiêu chí: mật khẩu chỉ đặt trong tệp `.env` không đưa lên Git; CSDL và mô hình người dùng lưu trong volume; ứng dụng tự khởi tạo CSDL khi chạy lần đầu.

### Dữ liệu trực tuyến
Tab "Dữ liệu của bạn" có thể lấy dữ liệu từ Internet: dán đường dẫn trực tiếp tới CSV/JSON, hoặc tìm và nạp bộ dữ liệu từ cổng CKAN (mặc định data.gov.au, hoặc nhập địa chỉ CKAN khác).
- Chỉ người dùng đã đăng nhập mới dùng được, vì máy chủ ứng dụng tự gọi địa chỉ do người dùng nhập.
- Chống SSRF: chỉ http/https và cổng 80/443/8080/8443; không user:pass@; mọi IP của tên miền phải là IP công cộng (chặn localhost, mạng nội bộ, 169.254.169.254…); kết nối thẳng tới IP đã kiểm tra; kiểm tra lại từng chặng chuyển hướng (tối đa 3, không hạ https xuống http).
- Giới hạn 20 MB, 15 giây mỗi thao tác mạng, 40 giây tổng; trang web (HTML) và JSON không có danh sách bản ghi bị từ chối với thông điệp dễ hiểu.
- Hiển thị nguồn, giấy phép (nếu cổng cung cấp) và thời điểm lấy; kết quả được lưu đệm 10 phút để không gọi lặp.
- Kiểm thử bằng máy chủ HTTP giả chạy trên máy, không phụ thuộc Internet; có ca khóa từng lớp chặn (địa chỉ nội bộ, cổng lạ, chuyển hướng, dung lượng).

## 9. Tiêu chí đánh giá chính (đề cương)
Thu thập và tổ chức dữ liệu · Xử lý dữ liệu bằng thư viện Python · Phân tích và trực quan hóa · Giao diện người dùng · Cơ sở dữ liệu · Mức độ hoàn thiện của ứng dụng.

## 10. Làm việc nhóm với Git, kiểm thử, báo cáo
- Mỗi commit một dòng nội dung ngắn, không thân commit, không thông tin phiên làm việc.
- Chạy kiểm thử và tóm tắt kết quả trước khi push `main`; đẩy nhánh làm việc để kiểm trước, `main` chỉ gộp khi đã xem tóm tắt.
- Đổi hành vi thì cập nhật cùng lúc mã, kiểm thử, README, docs và báo cáo; rà lại số liệu cũ.
- Không dùng ảnh chụp màn hình giả; chưa có ảnh thì để khung giữ chỗ.
- Sau mỗi công việc phải có tóm tắt: đã làm gì, kết quả kiểm thử, còn gì chưa làm.
