"""Phân tích và trực quan hóa dữ liệu giá nhà (dùng chung cho tab Phân tích trong app và kiểm thử).
Mọi con số trong nhận xét đều được tính từ dữ liệu, không viết cứng."""
import pathlib

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

import features as F

DATA = pathlib.Path(__file__).parent.parent / "data" / "melb_data.csv"
TYPE_NAMES = {"h": "Nhà riêng (h)", "t": "Liền kề (t)", "u": "Căn hộ (u)"}


def load_clean() -> pd.DataFrame:
    raw = pd.read_csv(DATA)
    raw["Date"] = pd.to_datetime(raw["Date"], format="%d/%m/%Y")
    return F.engineer(F.clean(raw))


# ------------------------------------------------------------------ bảng thống kê (groupby / lọc / sắp xếp)
def stats_by(df: pd.DataFrame, col: str, sort_desc: bool = True) -> pd.DataFrame:
    t = df.groupby(col, observed=True)["Price"].agg(so_giao_dich="count", gia_trung_vi="median", gia_trung_binh="mean").round(0)
    return t.sort_values("gia_trung_vi", ascending=not sort_desc)


def stats_by_distance(df: pd.DataFrame) -> pd.DataFrame:
    band = pd.cut(df["Distance"], [0, 5, 10, 15, 20, 100], labels=["0–5 km", "5–10 km", "10–15 km", "15–20 km", ">20 km"])
    return stats_by(df.assign(KhoangCach=band), "KhoangCach", sort_desc=False).sort_index()


def stats_by_rooms(df: pd.DataFrame, max_rooms: int = 6) -> pd.DataFrame:
    return stats_by(df[df["Rooms"] <= max_rooms], "Rooms", sort_desc=False).sort_index()


def top_suburbs(df: pd.DataFrame, n: int = 5, min_count: int = 30) -> tuple:
    s = stats_by(df, "Suburb")
    s = s[s["so_giao_dich"] >= min_count]
    return s.head(n), s.tail(n).iloc[::-1]


def quarterly(df: pd.DataFrame) -> pd.Series:
    q = df.groupby(df["Date"].dt.to_period("Q"))["Price"].median()
    return q


def overview(df: pd.DataFrame) -> dict:
    return {"rows": len(df), "cols": df.shape[1], "suburbs": int(df["Suburb"].nunique()),
            "median_price": float(df["Price"].median()), "mean_price": float(df["Price"].mean()),
            "date_min": df["Date"].min().date(), "date_max": df["Date"].max().date(),
            "missing_pct": (df[["BuildingArea", "YearBuilt", "Car", "Landsize", "Bathroom"]].isna().mean() * 100).round(1).to_dict()}


# ------------------------------------------------------------------ nhận xét tính từ dữ liệu
def insights(df: pd.DataFrame) -> list:
    out = []
    t = stats_by(df, "Type")
    h, u = t.loc["h", "gia_trung_vi"], t.loc["u", "gia_trung_vi"]
    out.append(f"**Loại nhà:** giá trung vị nhà riêng là {h:,.0f} AUD, gấp {h / u:.1f} lần căn hộ ({u:,.0f} AUD). "
               f"Liền kề ở giữa với {t.loc['t', 'gia_trung_vi']:,.0f} AUD.")
    r = stats_by(df[df["Regionname"].map(df["Regionname"].value_counts()) >= 100], "Regionname")
    out.append(f"**Vùng:** {r.index[0]} đắt nhất (trung vị {r.iloc[0]['gia_trung_vi']:,.0f} AUD), "
               f"{r.index[-1]} rẻ nhất trong các vùng có từ 100 giao dịch ({r.iloc[-1]['gia_trung_vi']:,.0f} AUD).")
    d = stats_by_distance(df)
    out.append(f"**Khoảng cách:** trong bán kính 5 km giá trung vị là {d.iloc[0]['gia_trung_vi']:,.0f} AUD, "
               f"còn xa hơn 20 km chỉ {d.iloc[-1]['gia_trung_vi']:,.0f} AUD (tương quan giá–khoảng cách {df['Price'].corr(df['Distance']):.2f}).")
    rm = stats_by_rooms(df)
    out.append(f"**Số phòng:** giá trung vị tăng từ {rm.iloc[0]['gia_trung_vi']:,.0f} AUD (1 phòng) lên {rm.loc[4, 'gia_trung_vi']:,.0f} AUD (4 phòng); "
               f"tương quan giá–số phòng {df['Price'].corr(df['Rooms']):.2f}.")
    q = quarterly(df)
    q = q[df.groupby(df["Date"].dt.to_period("Q")).size() >= 200]
    out.append(f"**Theo thời gian:** giá trung vị theo quý (các quý có từ 200 giao dịch) dao động {q.min():,.0f}–{q.max():,.0f} AUD, "
               f"đỉnh ở quý {q.idxmax()}.")
    return out


# ------------------------------------------------------------------ biểu đồ
def _chart(title, *, grid_axis="y"):
    f, ax = plt.subplots(figsize=(6.4, 3.8), facecolor="#fffefa")
    ax.set_facecolor("#fffefa")
    ax.set_title(title, x=0, ha="left", fontsize=13, fontweight="semibold", color="#21382f", pad=13)
    ax.xaxis.label.set_color("#536259")
    ax.yaxis.label.set_color("#536259")
    ax.tick_params(axis="both", labelsize=9, length=0, colors="#536259")
    for spine in ax.spines.values():
        spine.set_visible(False)
    if grid_axis:
        ax.set_axisbelow(True)
        ax.grid(axis=grid_axis, color="#e2e7df", linewidth=.8)
    return f, ax


def fig_price_hist(df):
    f, ax = _chart("Phân phối giá giao dịch")
    sns.histplot(df["Price"] / 1e6, bins=60, ax=ax, color="#38654f", edgecolor="#fffefa", linewidth=.35)
    ax.set_xlabel("Giá (triệu AUD)")
    ax.set_ylabel("Số giao dịch")
    f.tight_layout()
    return f


def fig_region_bar(df):
    f, ax = _chart("Giá trung vị theo vùng", grid_axis="x")
    r = stats_by(df, "Regionname", sort_desc=False)
    (r["gia_trung_vi"] / 1e6).plot.barh(ax=ax, color="#38654f")
    ax.set_xlabel("Giá trung vị (triệu AUD)")
    ax.set_ylabel("")
    f.tight_layout()
    return f


def fig_trend(df):
    f, ax = _chart("Giá trung vị theo quý")
    n = df.groupby(df["Date"].dt.to_period("Q")).size()
    q = quarterly(df)[n >= 200]
    x = range(len(q))
    ax.plot(x, q.values / 1e6, marker="o", markersize=4, linewidth=2.1, color="#38654f")
    for i, v in zip(x, q.values / 1e6):
        ax.annotate(f"{v:.3f}", (i, v), textcoords="offset points", xytext=(0, 7), ha="center",
                    fontsize=8, color="#536259")
    ax.set_xticks(list(x))
    ax.set_xticklabels([str(p) for p in q.index])
    ax.set_ylim(0.7, 1.1)
    ax.set_xlabel("Quý bán (chỉ quý có từ 200 giao dịch)")
    ax.set_ylabel("Giá trung vị (triệu AUD)")
    f.tight_layout()
    return f


def fig_distance_scatter(df, n=3000):
    f, ax = _chart("Giá và khoảng cách đến trung tâm")
    s = df.sample(min(n, len(df)), random_state=0)
    ax.scatter(s["Distance"], s["Price"] / 1e6, s=8, alpha=.3, color="#38654f", linewidths=0)
    ax.set_ylim(0, 5)
    ax.set_xlabel("Khoảng cách đến trung tâm (km)")
    ax.set_ylabel("Giá (triệu AUD)")
    f.tight_layout()
    return f


def fig_type_box(df):
    f, ax = _chart("Giá theo loại nhà")
    sns.boxplot(data=df.assign(Loai=df["Type"].map(TYPE_NAMES), GiaTrieu=df["Price"] / 1e6),
                x="Loai", y="GiaTrieu", ax=ax, showfliers=False, color="#92b49d")
    ax.set_xlabel("")
    ax.set_ylabel("Giá (triệu AUD)")
    f.tight_layout()
    return f


def fig_corr(df):
    f, ax = _chart("Ma trận tương quan", grid_axis=None)
    cols = ["Price", "Rooms", "Bathroom", "Car", "Distance", "Landsize", "BuildingArea", "HouseAge"]
    sns.heatmap(df[cols].corr(), annot=True, fmt=".2f", cmap=sns.diverging_palette(45, 140, as_cmap=True),
                center=0, vmin=-1, vmax=1, linewidths=.4, linecolor="#fffefa", ax=ax, annot_kws={"size": 8})
    f.tight_layout()
    return f


FIGURES = [("Phân phối giá", fig_price_hist), ("Giá theo vùng", fig_region_bar), ("Giá theo quý", fig_trend),
           ("Giá và khoảng cách", fig_distance_scatter), ("Giá theo loại nhà", fig_type_box), ("Tương quan", fig_corr)]
