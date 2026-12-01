import marimo
app = marimo.App()

@app.cell
def _():
    import json, pathlib
    import numpy as np, pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import features as F
    pathlib.Path("figures").mkdir(exist_ok=True)
    pathlib.Path("data").mkdir(exist_ok=True)
    def save(fig, name):
        fig.tight_layout()
        fig.savefig("figures/" + name, dpi=110)
        plt.close(fig)
    raw = pd.read_csv("../data/melb_data.csv")
    raw["Date"] = pd.to_datetime(raw["Date"], format="%d/%m/%Y")
    return F, json, np, pd, plt, raw, save

@app.cell
def _(F, raw, pd, plt, save):
    # BƯỚC 4: làm sạch — báo cáo trước/sau
    clean = F.clean(raw)
    rep = pd.DataFrame({"thiếu_trước": raw.isna().sum(), "thiếu_sau": clean.isna().sum()})
    rep = rep[(rep.thiếu_trước > 0) | (rep.thiếu_sau > 0)]
    rules = {
        "YearBuilt<1800 -> NaN": int((raw.YearBuilt < 1800).sum()),
        "Landsize==0 -> NaN": int((raw.Landsize == 0).sum()),
        "Landsize>100000 -> NaN": int((raw.Landsize > 100000).sum()),
        "BuildingArea==0 -> NaN": int((raw.BuildingArea == 0).sum()),
        "BuildingArea>10000 -> NaN": int((raw.BuildingArea > 10000).sum()),
        "Bathroom==0 -> NaN": int((raw.Bathroom == 0).sum()),
        "CouncilArea NaN -> 'Unknown'": int(raw.CouncilArea.isna().sum()),
    }
    _f, _axs = plt.subplots(1, 2, figsize=(11, 3.8))
    rep.plot.barh(ax=_axs[0])
    _axs[0].set_title("Số ô thiếu: trước vs sau làm sạch")
    _axs[1].barh(list(rules), list(rules.values()), color="#4f81bd")
    _axs[1].set_title("Số dòng bị ảnh hưởng theo quy tắc")
    save(_f, "04_cleaning_rules.png")
    return clean, rep, rules

@app.cell
def _(F, clean, np, pd, plt, save):
    # BƯỚC 5–6: kỹ thuật dữ liệu + chia theo thời gian (theo ngày, không cắt giữa một ngày)
    df = F.engineer(clean).sort_values("Date").reset_index(drop=True)
    df["y"] = np.log(df["Price"])
    d_tr = df["Date"].quantile(0.70)
    d_va = df["Date"].quantile(0.85)
    train = df[df.Date <= d_tr]
    val = df[(df.Date > d_tr) & (df.Date <= d_va)]
    test = df[df.Date > d_va]
    assert len(train) + len(val) + len(test) == len(df)
    assert train.Date.max() < val.Date.min() and val.Date.max() < test.Date.min()
    train.to_csv("data/train.csv", index=False)
    val.to_csv("data/val.csv", index=False)
    test.to_csv("data/test.csv", index=False)
    _f, _ax = plt.subplots(figsize=(10, 3.5))
    for _n, _p, _c in [("train", train, "#4f81bd"), ("validation", val, "#f79646"), ("test", test, "#c0504d")]:
        _m = _p.set_index("Date").Price.resample("MS").count()
        _ax.bar(_m.index, _m.values, width=20, color=_c, label=f"{_n} ({len(_p)})")
    _ax.legend()
    _ax.set_title("Chia theo thời gian: train < val < test")
    save(_f, "06_time_split.png")
    split_info = {"train": [len(train), str(train.Date.min().date()), str(train.Date.max().date())],
                  "val": [len(val), str(val.Date.min().date()), str(val.Date.max().date())],
                  "test": [len(test), str(test.Date.min().date()), str(test.Date.max().date())]}
    return df, split_info, test, train, val

@app.cell
def _(F, np, pd, plt, save, train, val):
    # BƯỚC 7–8: preprocessing, fit CHỈ trên train; val chỉ transform
    pre = F.build_preprocessor()
    Xtr = pre.fit_transform(train[F.FEATURES], train["y"])
    Xva = pre.transform(val[F.FEATURES])
    names = pre.get_feature_names_out()
    checks = {"n_features": int(Xtr.shape[1]), "nan_train": int(np.isnan(Xtr).sum()), "nan_val": int(np.isnan(Xva).sum())}
    _f, _axs = plt.subplots(1, 2, figsize=(11, 3.8))
    _axs[0].hist(train["Price"], bins=50, alpha=.6, label="train", density=True)
    _axs[0].hist(val["Price"], bins=50, alpha=.6, label="val", density=True)
    _axs[0].set_title("Phân phối giá: train vs val (có dịch chuyển?)")
    _axs[0].legend()
    _te = pd.Series(Xtr[:, [i for i, n in enumerate(names) if n == "te__Suburb"][0]], index=train.index)
    _axs[1].scatter(_te, train["y"], s=4, alpha=.4)
    _axs[1].set_xlabel("Suburb (target-encoded)")
    _axs[1].set_ylabel("log(Price)")
    _axs[1].set_title("Đặc trưng Suburb sau mã hóa")
    save(_f, "08_preprocessing_checks.png")
    shift = {"median_price_train": float(train.Price.median()), "median_price_val": float(val.Price.median())}
    return checks, shift

@app.cell
def _(checks, json, rep, rules, shift, split_info):
    print(json.dumps({"rules": rules, "split": split_info, "checks": checks, "shift": shift}, ensure_ascii=False, indent=1))
    return

if __name__ == "__main__":
    app.run()
