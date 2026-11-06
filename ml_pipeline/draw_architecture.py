import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(15, 9))
ax.set_xlim(0, 15); ax.set_ylim(-1.2, 8.2); ax.axis("off")


def box(x, y, w, h, title, lines, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.15", fc=color, ec="#333", lw=1.2))
    ax.text(x + w / 2, y + h - 0.25, title, ha="center", va="top", fontsize=10.5, fontweight="bold")
    ax.text(x + w / 2, y + h - 0.75, "\n".join(lines), ha="center", va="top", fontsize=8.3, linespacing=1.4)


def arrow(a, b, ls="-"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=15, lw=1.6, color="#333", linestyle=ls))


ax.text(7.5, 7.9, "Kiến trúc pipeline dự đoán giá nhà Melbourne", ha="center", fontsize=15, fontweight="bold")
ax.text(0.1, 7.05, "HUẤN LUYỆN (offline)", fontsize=10, color="#555", fontweight="bold")
W, H, Y = 2.75, 2.4, 4.5
xs = [0.1, 3.05, 6.0, 8.95, 11.9]
box(xs[0], Y, W, H, "1. Dữ liệu thô", ["melb_data.csv", "13,580 dòng × 21 cột", "Giao dịch 01/2016–09/2017"], "#dbe5f1")
box(xs[1], Y, W, H, "2. Làm sạch", ["7 quy tắc (features.clean)", "Giá trị vô lý → thiếu", "Bỏ Address, Method, SellerG"], "#e5eed8")
box(xs[2], Y, W, H, "3. Chia theo thời gian", ["Train 70% (đến 06/2017)", "Validation 15%", "Test 15% (chạm 1 lần)"], "#fde9d9")
box(xs[3], Y, W, H, "4. Tiền xử lý", ["Điền median + cờ thiếu", "log1p + chuẩn hóa", "One-hot + Target-encoding", "(fit chỉ trên train)"], "#e4dfec")
box(xs[4], Y, W, H, "5. Huấn luyện", ["Ridge, RandomForest,", "HistGradientBoosting", "Chọn theo MAE validation", "Mục tiêu: log(Price)"], "#fff2cc")
for i in range(4):
    arrow((xs[i] + W + 0.02, Y + H / 2), (xs[i + 1] - 0.02, Y + H / 2))
arrow((xs[4] + W / 2, Y - 0.02), (xs[4] + W / 2, 3.72))
box(11.9, 1.3, W, 2.4, "6. Đánh giá", ["Val: MAE 138k, MAPE 13.5%", "Test: MAE 182k, MAPE 15.8%", "R² test 0.81", "Phân tích lỗi theo phân khúc"], "#f2dcdb")
box(8.95, 1.3, W, 2.4, "7. Đóng gói", ["best_pipeline.joblib", "(tiền xử lý + mô hình)", "app_metadata.json", "(bảng suburb, dải sai số)"], "#daeef3")
arrow((11.88, 2.5), (xs[3] + W + 0.02, 2.5))

ax.text(0.1, 3.5, "SUY LUẬN (online)", fontsize=10, color="#555", fontweight="bold")
box(0.1, 0.6, 2.75, 2.4, "A. Giao diện Streamlit", ["Người dùng nhập: suburb,", "loại nhà, số phòng, diện tích,", "năm xây, tháng bán"], "#dbe5f1")
box(3.05, 0.6, 2.75, 2.4, "B. Tự điền vị trí", ["Suburb → vùng, hội đồng,", "khoảng cách, tọa độ", "(tra từ dữ liệu train)"], "#e5eed8")
box(6.0, 0.6, 2.75, 2.4, "C. Mô hình", ["Cùng pipeline đã lưu", "exp(dự đoán log-giá)", "→ giá AUD"], "#fff2cc")
box(8.95, -0.9, 5.7, 1.0, "D. Kết quả hiển thị", ["Giá dự đoán + khoảng 80% (từ sai số validation) + so với trung vị suburb"], "#f2dcdb")
arrow((2.87, 1.8), (3.03, 1.8)); arrow((5.82, 1.8), (5.98, 1.8)); arrow((7.4, 0.58), (9.2, 0.12))
arrow((8.93, 2.0), (8.77, 2.0), ls="--")
ax.text(0.1, -1.0, "Giám sát: theo dõi dịch chuyển giá và MAPE theo tháng, huấn luyện lại khi vượt ngưỡng (xem PIPELINE.md)", fontsize=8.5, color="#555", style="italic")
fig.savefig("figures/architecture.png", dpi=120, bbox_inches="tight")
print("ok")
