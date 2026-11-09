# Nguồn dữ liệu

Tệp: `data/melb_data.csv` (dữ liệu thô, giữ nguyên, không sửa tay).

## Mô tả (đã kiểm tra trực tiếp trên tệp)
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
- Bộ dữ liệu: **Melbourne Housing Dataset** trên Kaggle, tài khoản đăng tải `ronikmalhotra` (theo đường dẫn): https://www.kaggle.com/datasets/ronikmalhotra/melbourne-housing-dataset
- Tệp dùng trong dự án: `melb_data.csv`.

## Thông tin cần bổ sung
Giấy phép sử dụng (mục License trên trang Kaggle) và ngày tải: _chưa ghi, cần bổ sung_.
