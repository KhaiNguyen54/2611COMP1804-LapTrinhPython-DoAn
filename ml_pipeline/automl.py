"""Huấn luyện và dự đoán trên một bộ dữ liệu giá bất kỳ do người dùng tải lên.

Kỷ luật giống pipeline chính (xem PIPELINE.md):
- làm sạch có báo cáo từng quy tắc, không dùng thống kê của val/test;
- chia dữ liệu TRƯỚC khi học bất kỳ thống kê nào; có cột ngày thì chia theo thời gian;
- mọi bộ điền/chuẩn hóa/mã hóa chỉ học từ train (gói trong Pipeline);
- luôn có baseline; chọn mô hình theo validation; tập test chỉ chấm một lần cho mô hình đã chọn;
- báo sai số bằng đơn vị gốc và cảnh báo khi kết quả đáng ngờ.
"""
from __future__ import annotations

import csv
import codecs
import io
import json
import pathlib
import re
import tempfile
import unicodedata
import warnings
from pickle import UnpicklingError
from threading import Lock
from dataclasses import dataclass, field
from zipfile import BadZipFile, ZipFile
from zlib import error as DecompressionError

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, TargetEncoder

BASE = pathlib.Path(__file__).parent
MODEL_DIR = BASE / "models" / "user"
MIN_ROWS, WARN_ROWS, MAX_ROWS = 50, 300, 200_000
MAX_COLUMNS = 150
MAX_CELLS = 2_000_000
MODEL_LIMIT = 5
MODEL_BYTES = 100 * 1024**2
_storage_lock = Lock()
LOW_CARD = 15          # ít hơn ngần này giá trị khác nhau -> one-hot, ngược lại target-encoding
SEED = 0
TARGET_HINT = re.compile(r"price|gia|giá|cost|value|amount|salary|rent|fare|revenue|sale|target|total", re.I)
ID_HINT = re.compile(r"(^|[^a-z])(id|index|stt|uuid)([^a-z]|$)", re.I)
CSV_ENCODINGS = {None: "Tự nhận diện", "utf-8-sig": "UTF-8", "utf-16": "UTF-16 (có BOM)",
                 "cp1258": "Windows-1258 (tiếng Việt)", "cp1252": "Windows-1252 (Tây Âu)", "latin-1": "Latin-1"}
CSV_SEPARATORS = {None: "Tự nhận diện", ",": "Dấu phẩy (,)", ";": "Chấm phẩy (;)", "\t": "Tab", "|": "Gạch đứng (|)"}
CSV_DECIMALS = {None: "Tự nhận diện", ".": "Dấu chấm (1,234.56)", ",": "Dấu phẩy (1.234,56)"}


# ------------------------------------------------------------------ đọc dữ liệu
def read_csv_bytes(data: bytes, *, min_columns: int = 2, text_columns=(), encoding=None, decimal=None, sep=None) -> pd.DataFrame:
    """Đọc CSV và lưu quy ước số để dùng khi phân tích và huấn luyện."""
    if encoding not in CSV_ENCODINGS:
        raise ValueError("Mã hóa CSV không được hỗ trợ.")
    if decimal not in CSV_DECIMALS or sep not in CSV_SEPARATORS:
        raise ValueError("Dấu thập phân hoặc dấu tách cột CSV không được hỗ trợ.")
    if encoding is None and data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        encoding = "utf-16"
    variants = {}
    for enc in (encoding,) if encoding else ("utf-8-sig", "cp1258", "cp1252"):
        try:
            decoded = data.decode(enc)
            variants[decoded] = enc
            if enc == "utf-8-sig":
                break
        except UnicodeDecodeError:
            continue
    if len(variants) > 1:
        raise ValueError("Không xác định được mã hóa CSV. Chọn Windows-1258 hoặc Windows-1252 khi tải tệp lên.")
    text = next(iter(variants), "")
    if not text.strip() or "\x00" in text:
        raise ValueError("Không đọc được tệp (rỗng hoặc sai mã hóa).")
    if sep is None:
        try:
            sep = csv.Sniffer().sniff(text[:5000], delimiters=",;\t|").delimiter
        except csv.Error:
            sep = ","
    try:
        header = pd.read_csv(io.StringIO(text), sep=sep, nrows=0)
        columns = len(header.columns)
        _check_data_size(0, columns)
        df = pd.read_csv(io.StringIO(text), sep=sep, dtype="string", nrows=MAX_CELLS // columns + 1)
        _check_data_size(*df.shape)
    except pd.errors.ParserError as exc:
        line = re.search(r"line ([0-9]+)", str(exc))
        position = f" gần dòng {line[1]}" if line else ""
        raise ValueError(f"Tệp CSV có cấu trúc không hợp lệ{position}. Kiểm tra dấu phân cách và số ô trên từng dòng.") from exc
    if not isinstance(df.index, pd.RangeIndex) and not df.empty:
        raise ValueError("Tệp CSV có dòng thừa ô so với tiêu đề. Kiểm tra số ô trên từng dòng.")
    df.columns = [str(c).strip() for c in df.columns]
    if not df.columns.is_unique:
        raise ValueError("Tệp có tên cột trùng nhau sau khi bỏ khoảng trắng.")
    if df.shape[1] < min_columns:
        raise ValueError(f"Tệp cần có ít nhất {min_columns} cột. Kiểm tra dấu tách cột CSV.")
    if decimal is not None:
        df.attrs["decimal"] = decimal
        return df
    for c in df.columns:
        if c in text_columns:
            continue
        tokens = df[c].str.strip()
        # Pandas tự đọc "1.200" thành 1.2 và làm mất thông tin về dấu phân cách.
        if tokens.str.fullmatch(r"[+-]?[0-9]{1,3}\.[0-9]{3}", na=False).any():
            continue
        numeric = pd.to_numeric(tokens, errors="coerce")
        if numeric.notna().any() and numeric.notna().sum() == tokens.notna().sum():
            df[c] = numeric
    return df


def _check_data_size(rows: int, columns: int) -> None:
    if columns > MAX_COLUMNS:
        raise ValueError(f"Dữ liệu có {columns} cột. Chỉ hỗ trợ tối đa {MAX_COLUMNS} cột.")
    if rows * columns > MAX_CELLS:
        raise ValueError(f"Dữ liệu vượt giới hạn {MAX_CELLS:,} ô. Hãy giảm số dòng hoặc số cột.")


_NUMBER = {
    ".": r"[+-]?(?:(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",
    ",": r"[+-]?(?:(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,[0-9]*)?|,[0-9]+)(?:[eE][+-]?[0-9]+)?",
}


def _parse_numeric(s: pd.Series, decimal=None, *, strict=True) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return s
    clean = (s.astype("string")
             .str.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,"))
             .str.replace(r"[\s$€£₫%]", "", regex=True)
             .str.replace(r"^\(([0-9.,]+)\)$", r"-\1", regex=True))
    if decimal is None or strict:
        dot = clean.str.fullmatch(_NUMBER["."], na=False)
        comma = clean.str.fullmatch(_NUMBER[","], na=False)
        if strict:
            malformed = clean.str.fullmatch(r"[+-]?[0-9]+(?:[.,][0-9]+){2,}", na=False) & ~(dot | comma)
            if malformed.any():
                raise ValueError(f"Cột '{s.name}' có số sai định dạng: '{clean[malformed].iloc[0]}'.")
    if decimal is None:
        uses_dot, uses_comma = (dot & ~comma).any(), (comma & ~dot).any()
        ambiguous = (dot & comma & clean.str.contains(r"[.,]")).any()
        if (uses_dot and uses_comma) or (ambiguous and not (uses_dot or uses_comma)):
            raise ValueError(f"Cột '{s.name}' có dấu phân cách số chưa rõ. Chọn dấu thập phân trong tùy chọn CSV "
                             "hoặc chuẩn hóa cột trước khi tải lên.")
        decimal = "," if uses_comma else "."
    group = "." if decimal == "," else ","
    clean = clean.where(clean.str.fullmatch(_NUMBER[decimal], na=False))
    values = pd.to_numeric(clean.str.replace(group, "", regex=False).str.replace(decimal, ".", regex=False), errors="coerce")
    values.attrs["decimal"] = decimal
    return values


def _to_numeric(s: pd.Series, decimal=None):
    """Nhận diện cột số, kể cả chuỗi định dạng tiền, nếu đọc được ít nhất 95%."""
    if pd.api.types.is_numeric_dtype(s):
        return s
    num = _parse_numeric(s, decimal, strict=False)
    n = s.notna().sum()
    return num if n and num.notna().sum() >= 0.95 * n else None


def _guess_dayfirst(sample: pd.Series) -> bool:
    """Suy ra thứ tự ngày/tháng từ bằng chứng: số > 12 ở vị trí đầu => ngày trước; ở vị trí hai => tháng trước.
    Dạng ISO (yyyy-mm-dd) không phụ thuộc. Nếu mơ hồ hoàn toàn thì ưu tiên ngày/tháng/năm."""
    m = sample.str.extract(r"^\s*(\d{1,2})[/.\-](\d{1,2})[/.\-]\d{2,4}")
    if m.dropna().empty:
        return False
    a, b = pd.to_numeric(m[0]), pd.to_numeric(m[1])
    if (a > 12).any():
        return True
    if (b > 12).any():
        return False
    return True


def _date_values(s: pd.Series, dayfirst: bool) -> pd.Series:
    """Đọc ISO theo năm-tháng-ngày và dùng dayfirst cho các dạng ngày còn lại."""
    text = s.astype("string").str.strip()
    iso = text.str.match(r"^\d{4}-\d{2}-\d{2}(?:$|[T ])", na=False)
    dates = pd.to_datetime(text.where(iso), format="ISO8601", errors="coerce", utc=True)
    dates.loc[~iso] = pd.to_datetime(text.loc[~iso], format="mixed", errors="coerce", dayfirst=dayfirst, utc=True)
    return dates.dt.tz_convert(None)


def _parse_dates(s: pd.Series):
    """Trả (chuỗi datetime, dayfirst) nếu cột là ngày (≥90% parse được), ngược lại None."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return _date_values(s, False), False
    if pd.api.types.is_numeric_dtype(s) or s.dropna().empty:
        return None
    text = s.astype("string")
    dayfirst = _guess_dayfirst(text.dropna().head(5000))
    parsed = _date_values(text, dayfirst)
    if parsed.notna().sum() < 0.9 * text.notna().sum():
        return None
    return parsed, dayfirst


def column_profile(df: pd.DataFrame) -> pd.DataFrame:
    _check_data_size(*df.shape)
    decimal = df.attrs.get("decimal")
    rows = []
    for c in df.columns:
        s = df[c]
        kind = "ngày" if _parse_dates(s) is not None else ("số" if _to_numeric(s, decimal) is not None else "chữ")
        rows.append({"Cột": c, "Kiểu": kind, "Giá trị khác nhau": int(s.nunique()),
                     "% thiếu": round(s.isna().mean() * 100, 1), "Ví dụ": str(s.dropna().iloc[0]) if s.notna().any() else ""})
    return pd.DataFrame(rows)


def suggest_target(df: pd.DataFrame) -> list:
    """Các cột số xếp theo khả năng là cột giá (tên gợi ý trước, rồi theo thứ tự cột từ phải sang)."""
    decimal = df.attrs.get("decimal")
    nums = [c for c in df.columns if _to_numeric(df[c], decimal) is not None and _parse_dates(df[c]) is None and df[c].nunique() > 5]
    hinted = [c for c in nums if TARGET_HINT.search(c)]
    return hinted + [c for c in reversed(nums) if c not in hinted]


def detect_time_columns(df: pd.DataFrame) -> list:
    return [c for c in df.columns if _parse_dates(df[c]) is not None]


# ------------------------------------------------------------------ biến đổi dùng chung cho huấn luyện và dự đoán
def _date_feature_names(spec: dict, column: str) -> tuple:
    # Mô hình đã lưu trước đây dùng tên mặc định.
    return spec.get("date_features", {}).get(column, (f"{column}__thang", f"{column}__thu"))


def _derive(raw: pd.DataFrame, spec: dict) -> pd.DataFrame:
    """Áp dụng đúng các phép biến đổi đã học: ép số, tách ngày thành tháng/thứ, chọn đúng cột đặc trưng."""
    d = pd.DataFrame(index=raw.index)
    for c in spec["numeric_in"]:
        d[c] = _parse_numeric(raw[c], spec.get("decimals", {}).get(c, "."), strict=False) if c in raw else np.nan
    for c in spec["category_in"]:
        d[c] = raw[c].astype("string").str.strip() if c in raw else pd.NA
    for c, dayfirst in spec["date_in"].items():
        dates = _date_values(raw[c], dayfirst) if c in raw else pd.Series(pd.NaT, index=raw.index)
        month, weekday = _date_feature_names(spec, c)
        d[month] = dates.dt.month
        d[weekday] = dates.dt.dayofweek
    return d[spec["features"]]


def _is_id_like(name: str, s: pd.Series, n: int) -> bool:
    ratio = s.nunique() / max(n, 1)
    if pd.api.types.is_numeric_dtype(s):
        return bool(ID_HINT.search(name)) and ratio > 0.9
    return ratio > 0.5 and s.nunique() > 50  # chữ gần như duy nhất mỗi dòng (địa chỉ, mã, mô tả tự do)


# ------------------------------------------------------------------ chuẩn bị dữ liệu
@dataclass
class Prepared:
    X: pd.DataFrame
    y: pd.Series
    dates: object
    indices: tuple
    spec: dict
    rules: list
    log_target: bool
    warnings: list = field(default_factory=list)


def _clean_rows(df: pd.DataFrame, target: str, seed: int, rules: list) -> pd.DataFrame:
    """Lấy mẫu nếu quá lớn, ép cột giá thành số, bỏ dòng giá lỗi và dòng trùng; ghi từng quy tắc vào `rules`."""
    n0 = len(df)
    if n0 > MAX_ROWS:
        df = df.sample(MAX_ROWS, random_state=seed)
        rules.append((f"Lấy ngẫu nhiên {MAX_ROWS:,} dòng để huấn luyện nhanh", n0 - MAX_ROWS))
    y_all = _parse_numeric(df[target], df.attrs.get("decimal"), strict=False)
    if not y_all.notna().any():
        raise ValueError(f"Cột '{target}' không phải số, không thể làm cột giá cần dự đoán.")
    df[target] = y_all
    bad = df[target].isna() | ~np.isfinite(df[target].astype(float))
    if bad.any():
        rules.append(("Bỏ dòng thiếu hoặc không hợp lệ ở cột giá", int(bad.sum())))
        df = df[~bad]
    dup = df.duplicated()
    if dup.any():
        rules.append(("Bỏ dòng trùng lặp hoàn toàn", int(dup.sum())))
        df = df[~dup]
    return df


def _clean_dates(df: pd.DataFrame, time_col, rules: list):
    """Đọc cột ngày dùng để chia theo thời gian, bỏ dòng không có ngày hợp lệ. Trả (df, dates hoặc None)."""
    if not time_col:
        return df, None
    if time_col not in df.columns:
        raise ValueError(f"Không có cột ngày '{time_col}'.")
    parsed = _parse_dates(df[time_col])
    if parsed is None:
        raise ValueError(f"Cột '{time_col}' không đọc được thành ngày.")
    dates = parsed[0]
    nat = dates.isna()
    if nat.any():
        rules.append(("Bỏ dòng không có ngày hợp lệ (cần để chia theo thời gian)", int(nat.sum())))
        df, dates = df[~nat], dates[~nat]
    return df, dates


def _classify_columns(df: pd.DataFrame, skip: set):
    """Phân từng cột thành số / chữ / ngày hoặc loại bỏ kèm lý do. Cột số được ép kiểu ngay trong `df`
    (df là bản sao của hàm gọi). Trả (numeric_in, category_in, date_in, dropped)."""
    numeric_in, category_in, date_in, dropped = [], [], {}, []
    decimals = {}
    decimal = df.attrs.get("decimal")
    for c in df.columns:
        if c in skip:
            continue
        s = df[c]
        if s.nunique(dropna=True) <= 1:
            dropped.append((c, "hằng số hoặc rỗng"))
            continue
        if s.isna().mean() > 0.95:
            dropped.append((c, "thiếu hơn 95%"))
            continue
        num = _to_numeric(s, decimal)
        parsed = _parse_dates(s) if num is None else None
        if parsed is not None:
            date_in[c] = parsed[1]
            continue
        if num is not None:
            if _is_id_like(c, num, len(df)):
                dropped.append((c, "giống cột mã định danh"))
                continue
            decimals[c] = num.attrs.get("decimal", decimal or ".")
            numeric_in.append(c)
            df[c] = num
            continue
        if _is_id_like(c, s, len(df)):
            dropped.append((c, "gần như duy nhất mỗi dòng (địa chỉ/mã/mô tả)"))
            continue
        category_in.append(c)
    return numeric_in, category_in, date_in, dropped, decimals


def _find_leaky(df: pd.DataFrame, y: pd.Series, numeric_in: list) -> list:
    """Cột số có |tương quan| ≥ 0.995 với giá: nghi chứa sẵn đáp án."""
    leaky = []
    for c in numeric_in:
        pair = pd.concat([df[c].astype(float), y], axis=1).dropna()
        if len(pair) >= 30 and pair.iloc[:, 0].std() > 0 and abs(pair.corr().iloc[0, 1]) >= 0.995:
            leaky.append(c)
    return leaky


def prepare(df: pd.DataFrame, target: str, time_col: str = None, drop_cols=(), seed: int = SEED) -> Prepared:
    _check_data_size(*df.shape)
    if target not in df.columns:
        raise ValueError(f"Không có cột '{target}'.")
    rules, warns = [], []
    df = _clean_rows(df.copy(), target, seed, rules)
    df, dates = _clean_dates(df, time_col, rules)
    if len(df) < MIN_ROWS:
        raise ValueError(f"Chỉ còn {len(df)} dòng hợp lệ, cần ít nhất {MIN_ROWS} để huấn luyện.")
    if len(df) < WARN_ROWS:
        warns.append(f"Dữ liệu nhỏ ({len(df)} dòng): kết quả sai số kém ổn định, chỉ nên xem như tham khảo.")

    indices = split_indices(len(df), dates, seed)
    train = df.iloc[indices[0]].copy()
    y = df[target].astype(float)
    y_train = y.iloc[indices[0]]
    if y_train.nunique() < 2:
        raise ValueError(f"Cột giá '{target}' cần ít nhất hai mức giá khác nhau trong tập huấn luyện.")
    numeric_in, category_in, date_in, dropped, decimals = _classify_columns(train, {target, *drop_cols})
    leaky = _find_leaky(train, y_train, numeric_in)
    if leaky:
        numeric_in = [c for c in numeric_in if c not in leaky]
        dropped += [(c, "gần như trùng cột giá (nghi rò rỉ đáp án)") for c in leaky]
        warns.append("Đã loại cột nghi rò rỉ đáp án: " + ", ".join(leaky))
    rules += [(f"Loại cột '{c}': {why}", len(df)) for c, why in dropped]
    if not (numeric_in or category_in or date_in):
        raise ValueError("Không còn cột đặc trưng nào dùng được sau khi làm sạch.")

    features = numeric_in + category_in
    used = set(features)
    date_features = {}
    for c in date_in:
        names = []
        for name in _date_feature_names({}, c):
            while name in used:
                name += "_"
            used.add(name)
            names.append(name)
        date_features[c] = tuple(names)
        features.extend(names)
    spec = {"decimals": decimals, "numeric_in": numeric_in, "category_in": category_in, "date_in": date_in,
            "date_features": date_features, "features": features}
    X = _derive(df, spec)
    for c in numeric_in:
        invalid_count = int((df[c].notna() & X[c].isna()).sum())
        if invalid_count:
            rules.append((f"Coi số sai định dạng hoặc không hợp lệ ở cột '{c}' là giá trị thiếu", invalid_count))
    log_target = bool(y_train.min() > 0 and abs(y_train.skew()) > 1.0)
    if log_target:
        rules.append(("Huấn luyện trên log(giá) vì giá lệch phải mạnh (kết quả vẫn báo bằng đơn vị gốc)", 0))
    return Prepared(X, y, dates, indices, spec, rules, log_target, warns)


# ------------------------------------------------------------------ chia dữ liệu
def split_indices(n: int, dates=None, seed: int = SEED, frac=(0.70, 0.15)) -> tuple:
    """Chỉ số train/val/test. Có ngày: theo thời gian (train sớm nhất); không: ngẫu nhiên cố định seed."""
    if len(frac) != 2 or any(not 0 < f < 1 for f in frac) or sum(frac) >= 1:
        raise ValueError("Tỷ lệ chia tập cần hai giá trị dương với tổng nhỏ hơn 1.")
    if dates is not None:
        if len(dates) != n:
            raise ValueError("Số ngày phải bằng số dòng dữ liệu.")
        order = np.argsort(dates.values, kind="stable")
        d = dates.values[order]
        cuts = np.flatnonzero(d[1:] != d[:-1]) + 1
        cuts = cuts[(cuts >= 5) & (cuts <= n - 5)]
        if len(cuts) < 2 or cuts[-1] - cuts[0] < 5:
            raise ValueError("Không đủ mốc ngày để chia ba tập theo thời gian, mỗi tập cần ít nhất 5 dòng.")
        first = cuts[cuts <= cuts[-1] - 5]
        a = first[np.argmin(abs(first - n * frac[0]))]
        second = cuts[cuts >= a + 5]
        b = second[np.argmin(abs(second - n * sum(frac)))]
        tr, va, te = order[:a], order[a:b], order[b:]
    else:
        order = np.random.default_rng(seed).permutation(n)
        a, b = int(n * frac[0]), int(n * (frac[0] + frac[1]))
        tr, va, te = order[:a], order[a:b], order[b:]
    if sum(map(len, (tr, va, te))) != n or len(set(tr) | set(va) | set(te)) != n:
        raise RuntimeError("Chỉ số chia tập bị trùng hoặc thiếu.")
    return tr, va, te


# ------------------------------------------------------------------ mô hình
def build_preprocessor(X: pd.DataFrame) -> ColumnTransformer:
    num = [c for c in X.columns if pd.api.types.is_numeric_dtype(X[c])]
    cat = [c for c in X.columns if c not in num]
    low = [c for c in cat if X[c].nunique() <= LOW_CARD]
    high = [c for c in cat if c not in low]
    parts = []
    if num:
        parts.append(("num", Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)), ("sc", StandardScaler())]), num))
    if low:
        parts.append(("low", Pipeline([("imp", SimpleImputer(strategy="constant", fill_value="(thiếu)")),
                                       ("ohe", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), low))
    if high:
        parts.append(("high", Pipeline([("imp", SimpleImputer(strategy="constant", fill_value="(thiếu)")),
                                        ("te", TargetEncoder(target_type="continuous", random_state=SEED))]), high))
    return ColumnTransformer(parts)


def _as_object(X: pd.DataFrame) -> pd.DataFrame:
    X = X.copy()
    for c in X.columns:
        if not pd.api.types.is_numeric_dtype(X[c]):
            X[c] = X[c].astype(object).where(X[c].notna(), np.nan)
    return X


def metrics(y, p) -> dict:
    y, p = np.asarray(y, float), np.asarray(p, float)
    e = p - y
    nz = y != 0
    ss = ((y - y.mean()) ** 2).sum()
    return {"MAE": float(np.abs(e).mean()), "RMSE": float(np.sqrt((e ** 2).mean())),
            "R2": float(1 - (e ** 2).sum() / ss) if ss > 0 else float("nan"),
            "MAPE": float((np.abs(e[nz]) / np.abs(y[nz])).mean() * 100) if nz.any() else float("nan")}


@dataclass
class TrainedModel:
    pipeline: Pipeline
    spec: dict
    meta: dict
    evaluation: dict          # dữ liệu để vẽ biểu đồ (không lưu vào JSON)


def _candidates(seed):
    return {"Ridge (đơn giản)": Ridge(alpha=1.0),
            "Random Forest": RandomForestRegressor(n_estimators=150, min_samples_leaf=2, n_jobs=1, random_state=seed),
            "Gradient Boosting": HistGradientBoostingRegressor(random_state=seed)}


BASE_NAME = "Baseline (luôn đoán trung vị)"


def _identity(v):
    return v


def _fit_all(Xtr, ytr, Xva, yva, fwd, inv, seed) -> dict:
    """Huấn luyện baseline và các mô hình ứng viên trên train, đo sai số trên validation."""
    models = {BASE_NAME: DummyRegressor(strategy="median"), **_candidates(seed)}
    results = {}
    for name, model in models.items():
        pipe = Pipeline([("pre", build_preprocessor(Xtr)), ("model", model)]).fit(Xtr, fwd(ytr))
        results[name] = {"pipe": pipe, "val": metrics(yva, inv(pipe.predict(Xva)))}
    return results


def _residual_interval(yva, pva, log_target: bool) -> dict:
    """Khoảng ước lượng 80% từ phần dư trên validation (tỉ lệ nếu huấn luyện trên log, ngược lại cộng trừ)."""
    if log_target and np.all(yva > 0):
        resid, interval = np.log(yva / np.maximum(pva, 1e-9)), {"mode": "ratio"}
    else:
        resid, interval = yva - pva, {"mode": "add"}
    interval.update({"q10": float(np.quantile(resid, 0.10)), "q90": float(np.quantile(resid, 0.90))})
    return interval


def _result_warnings(test_m: dict, val_mae: float, has_time: bool) -> list:
    """Cảnh báo khi kết quả đáng ngờ (R² quá cao, test lệch xa validation, chia ngẫu nhiên)."""
    out = []
    if test_m["R2"] >= 0.98:
        out.append(f"R² trên test rất cao ({test_m['R2']:.3f}): hãy kiểm tra xem có cột nào chứa sẵn đáp án (rò rỉ) không.")
    if test_m["MAE"] > 1.5 * val_mae:
        out.append("Sai số test cao hơn validation đáng kể: dữ liệu giai đoạn sau khác giai đoạn trước hoặc validation quá nhỏ.")
    if not has_time:
        out.append("Chia ngẫu nhiên (không có cột ngày): phù hợp để so sánh, nhưng chưa phản ánh dự đoán cho tương lai.")
    return out


def _importance(pipe, Xva, yva, inv, seed: int) -> list:
    """Mức quan trọng đặc trưng (hoán vị trên validation, chỉ để giải thích)."""
    idx = np.random.default_rng(seed).choice(len(Xva), min(len(Xva), 1500), replace=False)

    def score(model, X, y):
        return -np.abs(y - inv(model.predict(X))).mean()

    imp = permutation_importance(pipe, Xva.iloc[idx], yva[idx], n_repeats=3, random_state=seed, scoring=score)
    ranked = sorted(zip(Xva.columns, imp.importances_mean), key=lambda t: -t[1])[:12]
    return [[a, float(b)] for a, b in ranked]


def _input_schema(Xtr: pd.DataFrame, spec: dict) -> dict:
    """Mô tả từng cột đầu vào (khoảng giá trị, danh sách lựa chọn) để giao diện dựng form."""
    schema = {}
    for c in spec["numeric_in"]:
        s = Xtr[c].dropna()
        schema[c] = {"kind": "number", "median": float(s.median()), "min": float(s.min()), "max": float(s.max())}
    for c in spec["category_in"]:
        schema[c] = {"kind": "category", "choices": [str(v) for v in Xtr[c].dropna().value_counts().head(200).index]}
    for c in spec["date_in"]:
        schema[c] = {"kind": "date"}
    return schema


def train(df: pd.DataFrame, target: str, time_col: str = None, drop_cols=(), seed: int = SEED) -> TrainedModel:
    p = prepare(df, target, time_col, drop_cols, seed)
    X, y = _as_object(p.X), p.y
    warns = list(p.warnings)
    if not time_col and p.spec["date_in"]:
        warns.append("Dữ liệu có cột ngày nhưng bạn không chọn chia theo thời gian: dữ liệu được chia ngẫu nhiên, "
                     "sai số có thể lạc quan hơn thực tế khi dự đoán tương lai.")
    tr, va, te = p.indices
    Xtr, Xva, Xte = X.iloc[tr], X.iloc[va], X.iloc[te]
    ytr, yva, yte = y.iloc[tr].values, y.iloc[va].values, y.iloc[te].values
    fwd, inv = (np.log, np.exp) if p.log_target else (_identity, _identity)

    results = _fit_all(Xtr, ytr, Xva, yva, fwd, inv, seed)
    best = min((n for n in results if n != BASE_NAME), key=lambda n: results[n]["val"]["MAE"])
    best_pipe, best_val = results[best]["pipe"], results[best]["val"]
    if best_val["MAE"] >= results[BASE_NAME]["val"]["MAE"]:
        warns.append("Không mô hình nào tốt hơn baseline trên validation: các cột hiện có gần như không giải thích được giá.")

    # Tập test: chấm đúng một lần, chỉ cho mô hình đã chọn và baseline
    pte = inv(best_pipe.predict(Xte))
    test_m = metrics(yte, pte)
    test_base = metrics(yte, inv(results[BASE_NAME]["pipe"].predict(Xte)))
    pva = inv(best_pipe.predict(Xva))
    interval = _residual_interval(yva, pva, p.log_target)
    warns += _result_warnings(test_m, best_val["MAE"], bool(time_col))

    meta = {
        "target": target, "time_col": time_col, "log_target": p.log_target, "best_model": best,
        "n_rows": int(len(X)), "n_train": int(len(tr)), "n_val": int(len(va)), "n_test": int(len(te)),
        "split": "theo thời gian" if time_col else "ngẫu nhiên", "interval": interval, "schema": _input_schema(Xtr, p.spec),
        "val": {n: r["val"] for n, r in results.items()}, "test": {"model": test_m, "baseline": test_base},
        "rules": [list(r) for r in p.rules], "warnings": warns,
        "importance": _importance(best_pipe, Xva, yva, inv, seed),
        "sklearn": sklearn.__version__, "trained_at": pd.Timestamp.now().isoformat(timespec="seconds"),
    }
    ev = {"y_test": yte, "p_test": pte, "y_val": yva, "p_val": pva}
    return TrainedModel(best_pipe, p.spec, meta, ev)


# ------------------------------------------------------------------ dự đoán
def _prediction_input_checks(m, raw, X):
    """Tách lỗi chặn dự đoán khỏi cảnh báo về miền dữ liệu huấn luyện."""
    invalid = np.zeros(len(raw), dtype=bool)
    notes = {}

    def report(mask, message, *, blocked=False):
        rows = np.flatnonzero(mask)
        if blocked:
            invalid[rows] = True
        for i in rows:
            notes.setdefault(int(i), []).append(message)

    schema = m.meta.get("schema", {})
    for c in m.spec["numeric_in"]:
        if c not in raw:
            continue
        present = raw[c].astype("string").str.strip().fillna("").ne("")
        values = X[c].to_numpy(dtype=float, na_value=np.nan)
        # Một số mô hình scikit-learn chuyển đầu vào sang float32 khi dự đoán.
        valid = np.isfinite(values) & (np.abs(values) <= np.finfo(np.float32).max)
        report(present & ~valid, f"Lỗi ở cột '{c}': số không hợp lệ hoặc quá lớn.", blocked=True)
        bounds = schema.get(c, {})
        if "min" in bounds and "max" in bounds:
            report(valid & ((values < bounds["min"]) | (values > bounds["max"])),
                   f"Cảnh báo ở cột '{c}': ngoài khoảng số đã huấn luyện.")

    for c in m.spec["date_in"]:
        if c in raw:
            present = raw[c].astype("string").str.strip().fillna("").ne("")
            month, _ = _date_feature_names(m.spec, c)
            report(present & X[month].isna(), f"Lỗi ở cột '{c}': ngày không hợp lệ.", blocked=True)

    pre = getattr(m.pipeline, "named_steps", {}).get("pre")
    for name, transformer, columns in getattr(pre, "transformers_", ()):
        if name not in ("low", "high"):
            continue
        encoder = transformer["ohe" if name == "low" else "te"]
        for c, seen in zip(columns, encoder.categories_):
            values = X[c]
            report(values.notna() & values.ne("") & ~values.isin(seen),
                   f"Cảnh báo ở cột '{c}': danh mục chưa gặp khi huấn luyện.")
    return invalid, notes


def predict_df(m: TrainedModel, raw: pd.DataFrame) -> pd.DataFrame:
    """Dự đoán dòng hợp lệ, giữ thứ tự gốc. Ghi thông báo theo vị trí dòng vào attrs."""
    X = _as_object(_derive(raw, m.spec))
    invalid, notes = _prediction_input_checks(m, raw, X)
    rows = np.flatnonzero(~invalid)
    predictions = np.full((len(raw), 3), np.nan)
    if rows.size:
        z = m.pipeline.predict(X.iloc[rows])
        iv = m.meta["interval"]
        with np.errstate(over="ignore", invalid="ignore"):
            if m.meta["log_target"]:
                pred = np.exp(z)
                lo, hi = pred * np.exp(iv["q10"]), pred * np.exp(iv["q90"])
            else:
                pred = z
                lo, hi = pred + iv["q10"], pred + iv["q90"]
            values = np.column_stack((pred, np.minimum(lo, pred), np.maximum(hi, pred)))
        finite = np.isfinite(values).all(axis=1)
        predictions[rows[finite]] = values[finite]
        for i in rows[~finite]:
            notes.setdefault(int(i), []).append("Lỗi: mô hình không trả về kết quả hữu hạn.")
    result = pd.DataFrame(predictions, columns=["du_doan", "can_duoi", "can_tren"], index=raw.index)
    result.attrs["input_notes"] = notes
    return result


def missing_columns(m: TrainedModel, raw: pd.DataFrame) -> list:
    need = m.spec["numeric_in"] + m.spec["category_in"] + list(m.spec["date_in"])
    return [c for c in need if c not in raw.columns]


# ------------------------------------------------------------------ lưu / nạp
def _slug(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name.strip().lower().replace("đ", "d"))
    plain = "".join(char for char in normalized if not unicodedata.combining(char))
    s = re.sub(r"[^a-z0-9_-]+", "_", plain)[:40].strip("_")
    if not s:
        raise ValueError("Tên mô hình cần có chữ Latin hoặc chữ số.")
    if re.fullmatch(r"con|prn|aux|nul|(?:com|lpt)[1-9]", s):
        return f"model_{s}"
    return s


def _owner_dir(owner_id: int) -> pathlib.Path:
    if type(owner_id) is not int or owner_id <= 0:
        raise ValueError("Cần tài khoản hợp lệ để lưu hoặc nạp mô hình.")
    return MODEL_DIR / str(owner_id)


def existing_model_key(name: str, *, owner_id: int) -> str | None:
    try:
        key = _slug(name)
    except ValueError:
        return None
    return key if (_owner_dir(owner_id) / f"{key}.zip").is_file() else None


def save(m: TrainedModel, name: str, *, owner_id: int, overwrite: bool = False) -> str:
    slug = _slug(name)
    directory = _owner_dir(owner_id)
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{slug}.zip"
    with _storage_lock, tempfile.TemporaryDirectory(dir=directory) as tmp:
        if destination.exists() and not overwrite:
            raise FileExistsError("Tên này đã có mô hình. Đổi tên hoặc xác nhận ghi đè.")
        others = [p for p in directory.glob("*.zip") if p != destination]
        if len(others) >= MODEL_LIMIT:
            raise ValueError(f"Mỗi tài khoản được lưu tối đa {MODEL_LIMIT} mô hình.")
        path = pathlib.Path(tmp) / "model.zip"
        with ZipFile(path, "w") as bundle:
            bundle.writestr("name.txt", name.strip())
            bundle.writestr("meta.json", json.dumps(m.meta, ensure_ascii=False))
            with bundle.open("model.joblib", "w", force_zip64=True) as artifact:
                joblib.dump({"pipeline": m.pipeline, "spec": m.spec}, artifact)
        if path.stat().st_size + sum(p.stat().st_size for p in others) > MODEL_BYTES:
            raise ValueError("Tổng dung lượng mô hình vượt 100 MB.")
        path.replace(destination)
    return slug


def delete_saved(name, *, owner_id: int):
    with _storage_lock:
        (_owner_dir(owner_id) / f"{_slug(name)}.zip").unlink(missing_ok=True)


def list_saved(*, owner_id: int) -> list:
    out = []
    for path in sorted(_owner_dir(owner_id).glob("*.zip")):
        try:
            with ZipFile(path) as bundle:
                meta = json.loads(bundle.read("meta.json"))
                title = bundle.read("name.txt").decode("utf-8") if "name.txt" in bundle.namelist() else path.stem
            out.append({"name": path.stem, "display_name": title, "target": meta["target"],
                        "trained_at": meta["trained_at"], "mae": meta["test"]["model"]["MAE"]})
        except (OSError, ValueError, KeyError, TypeError, BadZipFile, DecompressionError):
            continue
    return out


def load(name: str, *, owner_id: int) -> TrainedModel:
    """Nạp mô hình do chính ứng dụng này đã lưu trong models/user (không nhận tệp từ bên ngoài)."""
    path = _owner_dir(owner_id) / f"{_slug(name)}.zip"
    try:
        with ZipFile(path) as bundle:
            meta = json.loads(bundle.read("meta.json"))
            with bundle.open("model.joblib") as artifact, warnings.catch_warnings():
                warnings.simplefilter("error", InconsistentVersionWarning)
                model = joblib.load(artifact)
        if not isinstance(meta, dict) or not isinstance(model, dict):
            raise ValueError("Sai cấu trúc dữ liệu mô hình.")
        pipeline, spec = model["pipeline"], model["spec"]
        if not callable(getattr(pipeline, "predict", None)) or not isinstance(spec, dict):
            raise ValueError("Thiếu bộ dự đoán hoặc cấu hình đặc trưng hợp lệ.")
    except (BadZipFile, KeyError, ValueError, EOFError, UnpicklingError, DecompressionError) as exc:
        raise ValueError("Tệp mô hình bị hỏng hoặc không đúng định dạng.") from exc
    return TrainedModel(pipeline, spec, meta, {})
