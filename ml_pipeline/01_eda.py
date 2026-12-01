import marimo
app = marimo.App()

@app.cell
def _():
    import json, pathlib
    import numpy as np, pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import seaborn as sns
    FIG = pathlib.Path("figures")
    FIG.mkdir(exist_ok=True)
    def save(fig, name):
        fig.tight_layout()
        fig.savefig(FIG / name, dpi=110)
        plt.close(fig)
    return FIG, json, np, pd, plt, save, sns

@app.cell
def _(pd):
    # BƯỚC 1: đọc dữ liệu thô (chỉ đọc, không sửa)
    df = pd.read_csv("../data/melb_data.csv")
    df["Date"] = pd.to_datetime(df["Date"], format="%d/%m/%Y")
    df.shape
    return (df,)

@app.cell
def _(df, json, np):
    num = df.select_dtypes("number").columns.tolist()
    cat = [c for c in df.columns if c not in num and c != "Date"]
    miss = df.isna().sum()
    profile = {
        "rows": int(len(df)), "cols": int(df.shape[1]),
        "target": "Price",
        "kinds": {"numeric": num, "categorical": cat, "datetime": ["Date"]},
        "missing": {k: int(v) for k, v in miss[miss > 0].items()},
        "duplicates": int(df.duplicated().sum()),
        "date_range": [str(df.Date.min().date()), str(df.Date.max().date())],
        "leakage_suspects": {
            "Address": "gần như định danh duy nhất từng căn (13,378/13,580 giá trị) -> loại khỏi mô hình",
            "Bedroom2": "gần trùng Rooms (nguồn khác) -> dư thừa",
            "Method/SellerG": "thông tin về quá trình bán, không chắc có tại thời điểm định giá -> cân nhắc",
        },
        "invalid_values": {
            "Landsize==0": int((df.Landsize == 0).sum()),
            "BuildingArea==0": int((df.BuildingArea == 0).sum()),
            "YearBuilt<1800": int((df.YearBuilt < 1800).sum()),
            "Bedroom2==0": int((df.Bedroom2 == 0).sum()),
            "Landsize>100000": int((df.Landsize > 100000).sum()),
        },
        "traits": {"task": "regression", "size": "medium (13,580)", "has_datetime": True,
                   "has_groups": False, "high_card_categoricals": ["Suburb", "SellerG", "CouncilArea", "Postcode"],
                   "target_skew": float(df.Price.skew())},
    }
    json.dump(profile, open("data_profile.json", "w"), ensure_ascii=False, indent=2)
    profile
    return (profile,)

@app.cell
def _(df, plt, save, sns):
    # BƯỚC 2: EDA
    m = (df.isna().mean() * 100).sort_values(ascending=False)
    m = m[m > 0]
    f, ax = plt.subplots(figsize=(6, 3.5))
    ax.barh(m.index, m.values, color="#c0504d")
    ax.set_xlabel("% thiếu")
    ax.set_title("Tỉ lệ dữ liệu thiếu")
    save(f, "01_missingness.png")

    f, axs = plt.subplots(1, 2, figsize=(10, 3.8))
    sns.histplot(df.Price, bins=60, ax=axs[0])
    axs[0].set_title("Phân phối giá (lệch phải)")
    sns.histplot(df.Price.apply(lambda x: __import__("numpy").log1p(x)), bins=60, ax=axs[1], color="teal")
    axs[1].set_title("log(Giá) — gần đối xứng hơn")
    save(f, "02_target_distribution.png")

    cols = ["Rooms", "Distance", "Bathroom", "Car", "Landsize", "BuildingArea", "YearBuilt"]
    f, axs = plt.subplots(2, 4, figsize=(14, 6))
    for a, c in zip(axs.ravel(), cols):
        d = df[c].dropna()
        d = d[d <= d.quantile(0.99)] if c in ("Landsize", "BuildingArea") else d
        if c == "YearBuilt": d = d[d > 1800]
        sns.histplot(d, bins=40, ax=a)
        a.set_title(c)
    axs.ravel()[-1].axis("off")
    save(f, "02_distributions.png")

    f, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(df.select_dtypes("number").corr(), annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax, annot_kws={"size": 7})
    ax.set_title("Tương quan các biến số")
    save(f, "02_correlations.png")

    mth = df.set_index("Date").Price.resample("MS").agg(["count", "median"])
    f, ax = plt.subplots(figsize=(10, 3.5))
    ax.bar(mth.index, mth["count"], width=20, color="#4f81bd")
    ax.set_title("Số giao dịch theo tháng (độ phủ thời gian)")
    save(f, "02_temporal_coverage.png")

    f, axs = plt.subplots(1, 2, figsize=(12, 4))
    sns.boxplot(data=df, x="Type", y="Price", ax=axs[0])
    axs[0].set_title("Giá theo loại nhà (h/u/t)")
    order = df.groupby("Regionname").Price.median().sort_values().index
    sns.boxplot(data=df, y="Regionname", x="Price", order=order, ax=axs[1])
    axs[1].set_title("Giá theo vùng")
    save(f, "02_price_by_category.png")
    df.groupby("Type").Price.median()
    return

@app.cell
def _(df):
    df.groupby(df.Date.dt.to_period("Q")).size()
    return

if __name__ == "__main__":
    app.run()
