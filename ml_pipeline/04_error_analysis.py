import marimo
app = marimo.App()

@app.cell
def _():
    import json
    import numpy as np, pandas as pd, joblib
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import features as F
    # BƯỚC 13: phân tích lỗi CHỈ trên validation. Tập test không được đọc ở đây.
    pipe = joblib.load("models/best_pipeline.joblib")
    va = pd.read_csv("data/val.csv", parse_dates=["Date"])
    va["pred"] = np.exp(pipe.predict(va[F.FEATURES]))
    va["err"] = va["pred"] - va["Price"]
    va["abs_err"] = va["err"].abs()
    va["ape"] = va["abs_err"] / va["Price"] * 100
    return F, json, np, pd, plt, va

@app.cell
def _(json, pd, plt, va):
    _by_type = va.groupby("Type").agg(n=("Price", "size"), MAE=("abs_err", "mean"), MAPE=("ape", "mean"), bias=("err", "median")).round(0)
    _by_reg = va.groupby("Regionname").agg(n=("Price", "size"), MAE=("abs_err", "mean"), MAPE=("ape", "mean"), bias=("err", "median")).round(0).sort_values("MAE")
    _va2 = va.assign(area_missing=va["BuildingArea"].isna().map({True: "thiếu BuildingArea", False: "có BuildingArea"}))
    _by_miss = _va2.groupby("area_missing").agg(n=("Price", "size"), MAE=("abs_err", "mean"), MAPE=("ape", "mean")).round(0)
    _q = pd.qcut(va["Distance"], 4)
    _by_dist = va.groupby(_q, observed=True).agg(n=("Price", "size"), MAE=("abs_err", "mean"), MAPE=("ape", "mean")).round(0)
    _worst = va.nlargest(8, "abs_err")[["Suburb", "Type", "Rooms", "Landsize", "BuildingArea", "Price", "pred", "err"]].round(0)
    _f, _axs = plt.subplots(1, 3, figsize=(16, 4.2))
    _by_type["MAPE"].plot.bar(ax=_axs[0], color="#4f81bd")
    _axs[0].set_title("MAPE (%) theo loại nhà")
    _axs[0].set_xlabel("")
    _by_reg["MAPE"].plot.barh(ax=_axs[1], color="#4f81bd")
    _axs[1].set_title("MAPE (%) theo vùng")
    _axs[1].set_ylabel("")
    _by_dist["MAPE"].plot.bar(ax=_axs[2], color="#4f81bd")
    _axs[2].set_title("MAPE (%) theo khoảng cách đến trung tâm (tứ phân vị)")
    _axs[2].set_xlabel("")
    _f.tight_layout()
    _f.savefig("figures/13_error_by_segment.png", dpi=110)
    plt.close(_f)
    out = {"by_type": _by_type.reset_index().to_dict("records"), "by_region": _by_reg.reset_index().to_dict("records"),
           "by_missing_area": _by_miss.reset_index().to_dict("records"), "by_distance": _by_dist.reset_index().astype({"Distance": str}).to_dict("records"),
           "worst": _worst.to_dict("records"),
           "share_error_top5pct": float(va.nlargest(int(len(va) * .05), "abs_err")["abs_err"].sum() / va["abs_err"].sum())}
    json.dump(out, open("error_analysis.json", "w"), ensure_ascii=False, indent=1, default=str)
    print(_by_type, _by_reg, _by_miss, _by_dist, _worst, sep="\n\n")
    print("top5% share:", out["share_error_top5pct"])
    return

if __name__ == "__main__":
    app.run()
