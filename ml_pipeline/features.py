"""Các bước dùng chung cho notebook, huấn luyện và giao diện (train/inference không lệch nhau)."""
import numpy as np, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler, TargetEncoder

DROP_COLS = ["Address", "Bedroom2", "Method", "SellerG", "Postcode"]
LOG_COLS = ["Landsize", "BuildingArea"]
NUM_COLS = ["Rooms", "Bathroom", "Car", "Distance", "YearBuilt", "Lattitude", "Longtitude", "Propertycount", "SaleMonth", "HouseAge"]
OHE_COLS = ["Type", "Regionname"]
TE_COLS = ["Suburb", "CouncilArea"]
FEATURES = LOG_COLS + NUM_COLS + OHE_COLS + TE_COLS


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Bước 4: quy tắc làm sạch cố định (không dùng thống kê của tập nào)."""
    d = df.copy()
    d["Date"] = pd.to_datetime(d["Date"], format="%d/%m/%Y", errors="coerce") if d["Date"].dtype == object or str(d["Date"].dtype).startswith("str") else d["Date"]
    d.loc[d["YearBuilt"] < 1800, "YearBuilt"] = np.nan          # năm vô lý
    d.loc[d["Landsize"] == 0, "Landsize"] = np.nan              # 0 = không có dữ liệu đất
    d.loc[d["Landsize"] > 100_000, "Landsize"] = np.nan         # ngoại lai phi thực tế
    d.loc[d["BuildingArea"] == 0, "BuildingArea"] = np.nan
    d.loc[d["BuildingArea"] > 10_000, "BuildingArea"] = np.nan
    d.loc[d["Bathroom"] == 0, "Bathroom"] = np.nan
    d["CouncilArea"] = d["CouncilArea"].fillna("Unknown")
    return d


def engineer(df: pd.DataFrame) -> pd.DataFrame:
    """Bước 5/7: biến dẫn xuất chỉ dựa trên chính dòng đó."""
    d = df.copy()
    d["SaleMonth"] = d["Date"].dt.month
    d["HouseAge"] = d["Date"].dt.year - d["YearBuilt"]
    d.loc[d["HouseAge"] < 0, "HouseAge"] = np.nan
    return d


def build_preprocessor() -> ColumnTransformer:
    """Bước 8: mọi thống kê (median, scale, target-encoding) chỉ fit trên train."""
    log_pipe = Pipeline([("log", FunctionTransformer(np.log1p, feature_names_out="one-to-one")),
                         ("imp", SimpleImputer(strategy="median", add_indicator=True)),
                         ("sc", StandardScaler())])
    num_pipe = Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)),
                         ("sc", StandardScaler())])
    return ColumnTransformer([
        ("log", log_pipe, LOG_COLS),
        ("num", num_pipe, NUM_COLS),
        ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False), OHE_COLS),
        ("te", TargetEncoder(target_type="continuous", random_state=0), TE_COLS),
    ])
