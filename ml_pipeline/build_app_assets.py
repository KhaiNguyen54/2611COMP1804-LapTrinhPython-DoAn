"""Tạo bảng tra cứu suburb (từ TRAIN) và dải sai số (từ VALIDATION) cho giao diện. Không dùng test."""
import json
import pathlib
import numpy as np, pandas as pd, joblib
import features as F

tr = pd.read_csv("data/train.csv"); va = pd.read_csv("data/val.csv", parse_dates=["Date"])


def mode(s):
    return s.mode().iloc[0]


sub = tr.groupby("Suburb").agg(CouncilArea=("CouncilArea", mode), Regionname=("Regionname", mode),
      Distance=("Distance", "median"), Lattitude=("Lattitude", "median"), Longtitude=("Longtitude", "median"),
      Propertycount=("Propertycount", "median"), median_price=("Price", "median"), n_train=("Price", "size")).round(4)
pipe = joblib.load("models/best_pipeline.joblib")
pred = np.exp(pipe.predict(va[F.FEATURES])); lr = np.log(va["Price"].values / pred)   # log(thật/dự đoán)
q = {k: float(np.quantile(lr, v)) for k, v in {"p10": .10, "p90": .90}.items()}
meta = {"suburbs": sub.reset_index().to_dict("records"), "log_ratio_q": q,
        "types": sorted(tr.Type.unique()), "year_min": 1800, "last_train_date": str(tr.Date.max())[:10],
        "defaults": {"Landsize": float(tr.Landsize.median()), "BuildingArea": float(tr.BuildingArea.median()), "YearBuilt": float(tr.YearBuilt.median())}}
pathlib.Path("models/app_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(sub), "suburbs;", q)
