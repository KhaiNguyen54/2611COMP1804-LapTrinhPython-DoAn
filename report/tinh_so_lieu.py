"""Tính lại các số liệu của Chương 4 (Phép 1 đến Phép 9) từ data/melb_data.csv.

Các phép dùng hàm sẵn có của ml_pipeline/analysis.py (stats_by, stats_by_distance, stats_by_rooms, top_suburbs,
quarterly) được gọi lại nguyên văn; các phép còn lại (Spearman, chỉ số điều chỉnh, bảng chéo vùng x loại nhà,
phân khúc giá) chỉ có ở tệp này, không có trong ứng dụng.

Chạy từ thư mục gốc của repo:  python report/tinh_so_lieu.py
"""
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ml_pipeline"))
import analysis as A  # noqa: E402

pd.set_option("display.width", 200, "display.max_columns", 30, "display.float_format", "{:,.3f}".format)


def title(s):
    print(f"\n===== {s} =====")


def main():
    df = A.load_clean()

    title("Phép 1: thống kê mô tả giá")
    p = df["Price"]
    print(p.describe().round(0).to_string())
    print(p.quantile([.1, .9, .99]).to_string())
    print("skew", p.skew(), "skew(log)", np.log(p).skew(), "CV", p.std() / p.mean())
    print(df[["Rooms", "Bathroom", "Car", "Distance", "Landsize", "BuildingArea", "HouseAge"]].agg(["count", "mean", "median", "max"]).T.to_string())

    title("Phép 2: theo loại nhà (analysis.stats_by)")
    t = A.stats_by(df, "Type")
    t["ty_le_%"] = (t["so_giao_dich"] / len(df) * 100).round(1)
    t["CV"] = df.groupby("Type")["Price"].std() / df.groupby("Type")["Price"].mean()
    print(t.to_string())
    print(df.groupby("Type")[["BuildingArea", "Rooms", "Distance"]].median().to_string())

    title("Phép 3: theo vùng và suburb")
    print(A.stats_by(df, "Regionname").to_string())
    top, bottom = A.top_suburbs(df)
    print(top.to_string()); print(bottom.to_string())
    n = df["Suburb"].value_counts()
    print("suburb", len(n), ">=30:", (n >= 30).sum(), "<5:", (n < 5).sum())
    for s in ["Werribee", "Melbourne"]:
        d = df[df["Suburb"] == s]
        print(s, d["Distance"].median(), (d["Type"] == ("h" if s == "Werribee" else "u")).mean())

    title("Phép 4: theo năm và quý")
    print(df.groupby(df["Date"].dt.year)["Price"].agg(["count", "median", "mean"]).to_string())
    q = df.groupby(df["Date"].dt.to_period("Q"))["Price"].agg(["count", "median"])
    print(q.to_string())

    title("Phép 5: Pearson và Spearman")
    cols = ["Price", "Rooms", "Bathroom", "Car", "Distance", "Landsize", "BuildingArea", "HouseAge", "Lattitude", "Longtitude", "Propertycount"]
    pe, sp = df[cols].corr()["Price"], df[cols].corr(method="spearman")["Price"]
    print(pd.DataFrame({"pearson": pe, "spearman": sp}).drop("Price").sort_values("spearman", key=abs, ascending=False).to_string())
    print("Rooms-Bathroom", df["Rooms"].corr(df["Bathroom"]), "Rooms-BuildingArea", df["Rooms"].corr(df["BuildingArea"]),
          "YearBuilt-Distance", df["YearBuilt"].corr(df["Distance"]), "Rooms-log(Price)", df["Rooms"].corr(np.log(df["Price"])))

    yb = df.dropna(subset=["YearBuilt"])
    era = pd.cut(yb["YearBuilt"], [0, 1960, 2000, 2020], right=False, labels=["<1960", "1960-1999", "2000+"])
    print(yb.groupby(era, observed=True).agg(n=("Price", "size"), price=("Price", "median"), dist=("Distance", "median"),
                                             unit_share=("Type", lambda s: (s == "u").mean())).to_string())

    title("Phép 6: chỉ số điều chỉnh")
    ref = df.groupby(["Suburb", "Type"])["Price"].transform("median")
    df = df.assign(ratio=df["Price"] / ref)
    g = df.groupby(df["Date"].dt.to_period("Q"))
    print(pd.DataFrame({"n": g.size(), "median": g["Price"].median(), "ratio": g["ratio"].median()}).to_string())
    m = df.groupby(df["Date"].dt.to_period("M"))
    print(pd.DataFrame({"n": m.size(), "median": m["Price"].median(), "southern": m["Regionname"].apply(lambda s: (s == "Southern Metropolitan").mean() * 100),
                        "house": m["Type"].apply(lambda s: (s == "h").mean() * 100), "ratio": m["ratio"].median()}).to_string())
    print(df[df["Type"] == "h"].groupby(df["Date"].dt.to_period("M"))["Price"].median().loc["2017-06":"2017-08"].to_string())

    title("Phép 7: vùng x loại nhà")
    pv = df.pivot_table(index="Regionname", columns="Type", values="Price", aggfunc=["median", "count"])
    print(pv.to_string())

    title("Phép 8: khoảng cách và số phòng")
    print(A.stats_by_distance(df).to_string())
    band = pd.cut(df["Distance"], [0, 5, 10, 15, 20, 100], labels=["0-5", "5-10", "10-15", "15-20", ">20"])
    print(df.groupby([band, "Type"], observed=True)["Price"].agg(["median", "count"]).unstack().to_string())
    print("ty le can ho theo khoang:", df.groupby(band, observed=True)["Type"].apply(lambda s: (s == "u").mean() * 100).round(1).to_dict())
    print("corr Distance theo loai:", {k: round(v["Price"].corr(v["Distance"]), 3) for k, v in df.groupby("Type")})
    print(A.stats_by_rooms(df).to_string())

    title("Phép 9: phân khúc giá")
    b = pd.cut(df["Price"], [0, 6e5, 1e6, 1.5e6, 1e8], right=False, labels=["<600k", "600k-1M", "1M-1.5M", ">1.5M"])
    print(df.groupby(b, observed=True).agg(n=("Price", "size"), price=("Price", "median"), rooms=("Rooms", "median"),
                                           land=("Landsize", "median"), area=("BuildingArea", "median"), dist=("Distance", "median")).to_string())
    print(df.groupby(b, observed=True).apply(lambda d: pd.Series({"house%": (d["Type"] == "h").mean() * 100, "unit%": (d["Type"] == "u").mean() * 100,
                                                                  "south%": (d["Regionname"] == "Southern Metropolitan").mean() * 100})).to_string())


if __name__ == "__main__":
    main()
