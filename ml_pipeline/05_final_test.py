"""BƯỚC 14: đánh giá cuối trên tập test — CHỈ CHẠY MỘT LẦN. Mô hình đã đóng băng (fit trên train)."""
import json, os, sys
import numpy as np, pandas as pd, joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import features as F

if os.path.exists("test_results.json"):
    sys.exit("Test đã được chạy. Không chạy lại để tránh tinh chỉnh theo test.")

pipe = joblib.load("models/best_pipeline.joblib")
tr = pd.read_csv("data/train.csv"); te = pd.read_csv("data/test.csv", parse_dates=["Date"])
pred = np.exp(pipe.predict(te[F.FEATURES])); y = te["Price"].values; e = pred - y
def m(p):
    e = p - y
    return {"MAE": float(np.abs(e).mean()), "MAPE": float((np.abs(e) / y).mean() * 100),
            "RMSE": float(np.sqrt((e ** 2).mean())), "R2": float(1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum())}
res = {"n_test": int(len(te)), "period": [str(te.Date.min().date()), str(te.Date.max().date())],
       "model": m(pred), "dummy_train_median": m(np.full_like(y, tr.Price.median(), dtype=float)),
       "median_error_AUD": float(np.median(e)), "within_10pct": float((np.abs(e) / y <= .10).mean() * 100),
       "within_20pct": float((np.abs(e) / y <= .20).mean() * 100)}
res["by_band"] = {}
for lo, hi in [(0, 6e5), (6e5, 1e6), (1e6, 1.5e6), (1.5e6, 1e9)]:
    k = (y >= lo) & (y < hi); res["by_band"][f"{int(lo/1e3)}k-{'max' if hi>1e8 else str(int(hi/1e3))+'k'}"] = [int(k.sum()), float((np.abs(e[k]) / y[k]).mean() * 100)]
json.dump(res, open("test_results.json", "w"), ensure_ascii=False, indent=1)

f, ax = plt.subplots(1, 3, figsize=(15, 4.2))
ax[0].scatter(y / 1e6, pred / 1e6, s=4, alpha=.4); ax[0].plot([0, 5], [0, 5], "r--"); ax[0].set_xlim(0, 5); ax[0].set_ylim(0, 5)
ax[0].set_xlabel("Giá thật (triệu AUD)"); ax[0].set_ylabel("Giá dự đoán"); ax[0].set_title("TEST: dự đoán vs thực tế")
ax[1].hist(e / 1e3, bins=80, range=(-800, 800)); ax[1].axvline(0, color="r"); ax[1].set_title("TEST: phân phối sai số (nghìn AUD)")
ax[2].bar(["Dummy", "Mô hình"], [res["dummy_train_median"]["MAE"], res["model"]["MAE"]], color=["#999", "#c0504d"])
for i, v in enumerate([res["dummy_train_median"]["MAE"], res["model"]["MAE"]]): ax[2].text(i, v, f"{v:,.0f}", ha="center", va="bottom")
ax[2].set_title("TEST: MAE (AUD)"); f.tight_layout(); f.savefig("figures/14_test_results.png", dpi=110); plt.close(f)
print(json.dumps(res, ensure_ascii=False, indent=1))
