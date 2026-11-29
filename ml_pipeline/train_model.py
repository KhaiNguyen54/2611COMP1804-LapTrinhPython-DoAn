"""Huấn luyện lại mô hình cuối bằng đúng phiên bản thư viện đang cài trên máy.
Chỉ dùng tập train (giống bản gốc), tham số lấy từ models/best_params.json.
Chạy:  python train_model.py"""
import json, pathlib
import sklearn
import pandas as pd, joblib
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline
import features as F

BASE = pathlib.Path(__file__).parent


def train_and_save():
    tr = pd.read_csv(BASE / "data" / "train.csv", parse_dates=["Date"])
    prm = json.loads((BASE / "models" / "best_params.json").read_text(encoding="utf-8"))
    pipe = Pipeline([("pre", F.build_preprocessor()), ("model", HistGradientBoostingRegressor(**prm))])
    pipe.fit(tr[F.FEATURES], tr["y"])
    pipe.model_version = f"HistGB-sklearn{sklearn.__version__}"[:40]
    joblib.dump(pipe, BASE / "models" / "best_pipeline.joblib")
    return pipe


if __name__ == "__main__":
    train_and_save()
    print("Đã huấn luyện lại và lưu models/best_pipeline.joblib")
