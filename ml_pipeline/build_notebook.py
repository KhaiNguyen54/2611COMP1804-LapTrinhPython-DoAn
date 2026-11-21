import nbformat as nbf

nb = nbf.v4.new_notebook()
C = []


def md(s):
    C.append(nbf.v4.new_markdown_cell(s))


def code(s):
    C.append(nbf.v4.new_code_cell(s))


md("""# Phân tích và dự đoán giá nhà Melbourne
**Luồng thực hiện:** Dataset → Data Cleaning → Analysis → Visualization → Model → Conclusions

Thư viện sử dụng: NumPy, Pandas, Matplotlib, Seaborn (và scikit-learn cho phần mô hình).""")

md("""## 1. Dataset
**Nguồn dữ liệu:** bộ dữ liệu *Melbourne Housing Snapshot* trên Kaggle (https://www.kaggle.com/datasets/dansbecker/melbourne-housing-snapshot), do Tony Pino tạo, đăng bởi tài khoản `dansbecker`, tệp `melb_data.csv`, tập giao dịch nhà ở tại Melbourne (Úc). Giấy phép: CC BY-NC-SA 4.0 (ghi công, phi thương mại, chia sẻ tương tự). Mỗi dòng là một căn nhà/đơn vị đã bán, gồm giá bán (AUD), loại nhà, số phòng, diện tích, năm xây, khoảng cách đến trung tâm, vị trí và ngày bán.

**Quy mô:** 13,580 bản ghi × 21 thuộc tính (vượt yêu cầu tối thiểu 500 bản ghi và 5 thuộc tính). Giao dịch trải từ 28/01/2016 đến 23/09/2017.""")

code("""import numpy as np, pandas as pd
import matplotlib.pyplot as plt, seaborn as sns
import features as F
sns.set_theme(style="whitegrid")
pd.set_option("display.width", 140)

# Đọc dữ liệu bằng Pandas
raw = pd.read_csv("../data/melb_data.csv")
print(raw.shape)
raw.head()""")

md("### Kiểm tra kiểu dữ liệu")
code("""raw["Date"] = pd.to_datetime(raw["Date"], format="%d/%m/%Y")   # chuyển cột ngày về datetime
raw.dtypes""")

md("## 2. Phát hiện dữ liệu thiếu, trùng và lỗi")
code("""missing = pd.DataFrame({"số ô thiếu": raw.isna().sum(), "% thiếu": (raw.isna().mean() * 100).round(1)})
print(missing[missing["số ô thiếu"] > 0])
print("\\nSố dòng trùng lặp:", raw.duplicated().sum())

errors = {
    "YearBuilt < 1800 (năm vô lý)": int((raw.YearBuilt < 1800).sum()),
    "Landsize == 0": int((raw.Landsize == 0).sum()),
    "Landsize > 100,000 m²": int((raw.Landsize > 100000).sum()),
    "BuildingArea == 0": int((raw.BuildingArea == 0).sum()),
    "BuildingArea > 10,000 m²": int((raw.BuildingArea > 10000).sum()),
    "Bathroom == 0": int((raw.Bathroom == 0).sum()),
}
pd.Series(errors, name="số dòng lỗi")""")

md("""**Nhận xét:** `BuildingArea` thiếu gần một nửa và `YearBuilt` thiếu khoảng 40%, nên không thể xóa dòng thiếu. Không có dòng trùng. Có một số giá trị bất thường (năm 1196, diện tích đất hàng trăm nghìn m², giá trị 0) cần xử lý.""")

md("## 3. Làm sạch dữ liệu\nCác quy tắc nằm trong `features.clean`: đặt giá trị vô lý thành thiếu (NaN), điền `CouncilArea` thiếu bằng `Unknown`. **Không xóa dòng nào** để giữ đủ dữ liệu; các ô thiếu được điền bằng median ở bước tiền xử lý (chỉ học từ tập train).")
code("""df = F.engineer(F.clean(raw))            # thêm SaleMonth, HouseAge
compare = pd.DataFrame({"thiếu trước": raw.isna().sum(), "thiếu sau": df.isna().sum()})
print("Số dòng trước/sau:", len(raw), "/", len(df))
compare[(compare.sum(axis=1)) > 0]""")

md("## 4. Phân tích và thống kê\nCác phép phân tích dùng `groupby`, lọc, sắp xếp và tổng hợp.")
md("### Phân tích 1: Thống kê mô tả giá")
code("""df["Price"].describe().round(0)""")
md("### Phân tích 2: Giá theo loại nhà (h = nhà riêng, t = liền kề, u = căn hộ)")
code("""by_type = df.groupby("Type")["Price"].agg(số_giao_dịch="count", giá_trung_vị="median", giá_trung_bình="mean").round(0)
by_type""")
md("### Phân tích 3: Giá theo vùng, sắp xếp giảm dần")
code("""by_region = (df.groupby("Regionname")["Price"].agg(số_giao_dịch="count", giá_trung_vị="median")
             .sort_values("giá_trung_vị", ascending=False).round(0))
by_region""")
md("### Phân tích 4: Giá theo khoảng cách đến trung tâm")
code("""df["DistBand"] = pd.cut(df["Distance"], [0, 5, 10, 15, 20, 50], labels=["0-5 km", "5-10 km", "10-15 km", "15-20 km", ">20 km"])
by_dist = df.groupby("DistBand", observed=True)["Price"].agg(số_giao_dịch="count", giá_trung_vị="median").round(0)
by_dist""")
md("### Phân tích 5: Giá theo số phòng")
code("""by_rooms = df[df["Rooms"] <= 6].groupby("Rooms")["Price"].agg(số_giao_dịch="count", giá_trung_vị="median").round(0)
by_rooms""")
md("### Phân tích 6: Top 5 suburb đắt và rẻ nhất (lọc suburb có ≥ 30 giao dịch)")
code("""sub = df.groupby("Suburb")["Price"].agg(số_giao_dịch="count", giá_trung_vị="median").query("số_giao_dịch >= 30")
print("Đắt nhất:"); print(sub.sort_values("giá_trung_vị", ascending=False).head(5).round(0))
print("\\nRẻ nhất:"); print(sub.sort_values("giá_trung_vị").head(5).round(0))""")
md("### Phân tích 7: Giá theo thập niên xây dựng và theo quý")
code("""age = df.groupby(pd.cut(df["YearBuilt"], [1799, 1920, 1960, 2000, 2020],
                        labels=["trước 1920", "1920-1960", "1960-2000", "sau 2000"]), observed=True)["Price"].median().round(0)
quarter = df.groupby(df["Date"].dt.to_period("Q"))["Price"].median().round(0)
print("Theo năm xây:"); print(age); print("\\nTheo quý bán:"); print(quarter)
print("\\nTương quan Price-Rooms:", round(df.Price.corr(df.Rooms), 2), "| Price-Distance:", round(df.Price.corr(df.Distance), 2))""")

md("## 5. Trực quan hóa\n6 biểu đồ thuộc 6 dạng khác nhau: cột, đường, phân tán, histogram, boxplot, heatmap.")
code("""fig, axs = plt.subplots(2, 3, figsize=(17, 9))

# 1. Biểu đồ cột: giá trung vị theo vùng
(by_region["giá_trung_vị"] / 1e6).sort_values().plot.barh(ax=axs[0, 0], color="#4f81bd")
axs[0, 0].set_title("Giá trung vị theo vùng (triệu AUD)"); axs[0, 0].set_ylabel("")

# 2. Biểu đồ đường: giá trung vị theo quý
(quarter / 1e6).plot(ax=axs[0, 1], marker="o", color="#c0504d")
axs[0, 1].set_title("Giá trung vị theo quý bán (triệu AUD)"); axs[0, 1].set_xlabel("")

# 3. Biểu đồ phân tán: khoảng cách và giá
s = df.sample(3000, random_state=0)
axs[0, 2].scatter(s["Distance"], s["Price"] / 1e6, s=6, alpha=.4)
axs[0, 2].set_ylim(0, 5); axs[0, 2].set_xlabel("Khoảng cách đến trung tâm (km)"); axs[0, 2].set_ylabel("Giá (triệu AUD)")
axs[0, 2].set_title("Giá giảm dần khi xa trung tâm")

# 4. Histogram: phân phối giá
sns.histplot(df["Price"] / 1e6, bins=60, ax=axs[1, 0], color="teal"); axs[1, 0].set_xlabel("Giá (triệu AUD)")
axs[1, 0].set_title("Phân phối giá (lệch phải)")

# 5. Boxplot: giá theo loại nhà
sns.boxplot(data=df, x="Type", y=df["Price"] / 1e6, ax=axs[1, 1], showfliers=False); axs[1, 1].set_ylabel("Giá (triệu AUD)")
axs[1, 1].set_title("Giá theo loại nhà")

# 6. Heatmap: tương quan
cols = ["Price", "Rooms", "Bathroom", "Car", "Distance", "Landsize", "BuildingArea", "HouseAge"]
sns.heatmap(df[cols].corr(), annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=axs[1, 2], annot_kws={"size": 8})
axs[1, 2].set_title("Ma trận tương quan")
plt.tight_layout(); plt.show()""")

md("""## 6. Mô hình dự đoán giá
Quy trình đã thực hiện (chi tiết trong `PIPELINE.md` và các file `02_prep.py`, `03_model.py`, `04_error_analysis.py`, `05_final_test.py`):

1. Chia dữ liệu **theo thời gian**: train (đến 06/2017), validation, test.
2. Tiền xử lý chỉ học từ train: điền median + cờ thiếu, log và chuẩn hóa, one-hot, target-encoding cho `Suburb`, `CouncilArea`.
3. So sánh baseline (dummy, Ridge) với Random Forest và HistGradientBoosting, chọn theo MAE trên validation.
4. Chạy test **đúng một lần** với mô hình đã chọn.""")
code("""import json, pathlib
val = pd.DataFrame(json.loads(pathlib.Path("val_results.json").read_text())["val_results"]).T.round(3)
test = json.loads(pathlib.Path("test_results.json").read_text())
print("Kết quả trên VALIDATION:"); display(val)
print("\\nKết quả cuối trên TEST (1 lần duy nhất):")
display(pd.DataFrame({"HistGB (tuned)": test["model"], "Dummy (median)": test["dummy_train_median"]}).round(3))
print(f"Trong ±10% giá thật: {test['within_10pct']:.1f}% | trong ±20%: {test['within_20pct']:.1f}%")""")
code("""from IPython.display import Image, display
for f in ["figures/12_model_comparison.png", "figures/12_residuals.png", "figures/12_feature_importance.png", "figures/14_test_results.png"]:
    display(Image(f))""")

md("""## 7. Kết luận

**Nhận xét rút ra từ dữ liệu**

1. **Loại nhà và quy mô quyết định giá mạnh.** Giá trung vị nhà riêng (h) là khoảng 1,080,000 AUD, gấp gần 2 lần căn hộ (u, 560,000 AUD); nhà liền kề (t) ở giữa với 846,750 AUD. Giá cũng tăng đều theo số phòng: từ 385,000 AUD (1 phòng) lên 1,285,000 AUD (4 phòng) và 1,660,000 AUD (5 phòng); tương quan giữa giá và số phòng là 0.50.
2. **Vị trí là yếu tố lớn thứ hai.** Vùng Southern Metropolitan có giá trung vị 1,250,000 AUD, cao gấp hơn 1.5 lần Northern và Western Metropolitan (khoảng 800,000 AUD). Giá giảm dần theo khoảng cách: 1,000,000 AUD trong bán kính 5 km so với 690,000 AUD ở xa hơn 20 km. Các suburb đắt nhất (Albert Park, Canterbury, Balwyn, Brighton) đều quanh 1.8–1.9 triệu AUD, còn Werribee và Sunbury chỉ khoảng 490,000–500,000 AUD.
3. **Nhà cũ xây trước 1920 lại đắt nhất.** Giá trung vị nhóm này là 1,355,000 AUD, cao hơn nhóm 1960–2000 (725,000 AUD). Đây là tương quan, không phải quan hệ nhân quả: nhà cổ tập trung ở các khu gần trung tâm và có giá trị vị trí cao.
4. **Thị trường khá ổn định trong giai đoạn quan sát.** Giá trung vị theo quý dao động trong khoảng 860,000–955,000 AUD, đỉnh ở quý 1/2017.

**Mô hình:** HistGradientBoosting đạt MAE khoảng 182,000 AUD (MAPE 15.8%, R² 0.81) trên tập test, giảm khoảng 61% sai số so với dự đoán bằng giá trung vị. Sai số test cao hơn validation (MAE 138,000 AUD) vì cấu hình được chọn trên validation và thị trường có dịch chuyển theo thời gian.

**Hạn chế:** dữ liệu chỉ phủ 20 tháng (2016–2017); một nửa giá trị `BuildingArea` và 40% `YearBuilt` phải điền; mô hình kém chính xác hơn với nhà dưới 600,000 AUD (MAPE khoảng 22% trên test) và nhà trên 1.5 triệu AUD; không có thông tin tình trạng nhà, nên phần biến động còn lại không giải thích được. Cần huấn luyện lại định kỳ khi giá thị trường thay đổi.""")

nb["cells"] = C
nb.metadata["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
nbf.write(nb, "Housing_Price_Analysis.ipynb")
print("written")
