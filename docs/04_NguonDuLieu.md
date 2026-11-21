# Nguồn dữ liệu

Tệp: `data/melb_data.csv` (dữ liệu thô, giữ nguyên, không sửa tay).

## Mô tả 
- 13,580 bản ghi × 21 thuộc tính; mỗi dòng là một giao dịch bán nhà ở Melbourne (Úc).
- Giai đoạn bán: 28/01/2016 – 23/09/2017; 314 suburb; giá từ 85,000 đến 9,000,000 AUD.
- Không có dòng trùng lặp. Thiếu dữ liệu: `BuildingArea` 47.5%, `YearBuilt` 39.6%, `CouncilArea` 10.1%, `Car` 0.5%.
- Giá trị bất thường được xử lý ở `features.clean` (năm xây trước 1800, diện tích bằng 0 hoặc quá lớn, số phòng tắm bằng 0).

| Nhóm | Cột |
|---|---|
| Vị trí | Suburb, Address, Postcode, Regionname, CouncilArea, Lattitude, Longtitude, Distance, Propertycount |
| Căn nhà | Type (h/t/u), Rooms, Bedroom2, Bathroom, Car, Landsize, BuildingArea, YearBuilt |
| Giao dịch | Price (AUD), Date, Method, SellerG |

## Nguồn
- Bộ dữ liệu: **Melbourne Housing Snapshot** trên Kaggle, do Tony Pino tạo, đăng bởi tài khoản `dansbecker`: https://www.kaggle.com/datasets/dansbecker/melbourne-housing-snapshot
- Tệp dùng trong dự án: `melb_data.csv`.
- Giấy phép sử dụng: CC BY-NC-SA 4.0 (ghi công, phi thương mại, chia sẻ tương tự). Khi chia sẻ lại hoặc biến đổi dữ liệu phải giữ thông tin ghi công và tuân thủ giấy phép.
- Cách thu thập gốc: cào dữ liệu web (web scraping) từ các tin đăng bán nhà công khai trên https://www.domain.com.au; bộ dữ liệu là bản chụp tại một thời điểm. Dự án không tự cào dữ liệu: tệp CSV được tải thủ công từ Kaggle và đặt vào `data/`.
