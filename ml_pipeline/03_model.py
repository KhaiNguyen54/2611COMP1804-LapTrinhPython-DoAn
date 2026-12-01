import marimo
app = marimo.App()

@app.cell
def _():
    import json, time, warnings
    import numpy as np, pandas as pd, joblib
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.dummy import DummyRegressor
    from sklearn.linear_model import Ridge
    from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
    from sklearn.pipeline import Pipeline
    from sklearn.model_selection import ParameterSampler
    from sklearn.inspection import permutation_importance
    import features as F
    warnings.filterwarnings("ignore")
    def save(fig, name):
        fig.tight_layout()
        fig.savefig("figures/" + name, dpi=110)
        plt.close(fig)
    # Chỉ nạp train + validation. Tập test KHÔNG được đọc ở notebook này.
    tr = pd.read_csv("data/train.csv", parse_dates=["Date"])
    va = pd.read_csv("data/val.csv", parse_dates=["Date"])
    def metrics(y_true, y_pred):
        e = y_pred - y_true
        return {"MAE": float(np.abs(e).mean()), "MAPE": float((np.abs(e) / y_true).mean() * 100),
                "RMSE": float(np.sqrt((e ** 2).mean())), "R2": float(1 - (e ** 2).sum() / ((y_true - y_true.mean()) ** 2).sum())}
    def make(model):
        return Pipeline([("pre", F.build_preprocessor()), ("model", model)])
    def fit_eval(model):
        _p = make(model).fit(tr[F.FEATURES], tr["y"])
        _pred = np.exp(_p.predict(va[F.FEATURES]))
        return _p, _pred, metrics(va["Price"].values, _pred)
    return (F, HistGradientBoostingRegressor, ParameterSampler, DummyRegressor, RandomForestRegressor, Ridge,
            fit_eval, joblib, json, make, metrics, np, pd, permutation_importance, plt, save, time, tr, va)

@app.cell
def _(DummyRegressor, Ridge, fit_eval):
    # BƯỚC 9: baseline
    _, _, m_dummy = fit_eval(DummyRegressor(strategy="median"))
    p_ridge, pred_ridge, m_ridge = fit_eval(Ridge(alpha=1.0))
    results = {"Dummy (median)": m_dummy, "Ridge (baseline)": m_ridge}
    results
    return m_dummy, m_ridge, p_ridge, pred_ridge, results

@app.cell
def _(HistGradientBoostingRegressor, RandomForestRegressor, fit_eval, results, time):
    # BƯỚC 10: huấn luyện ứng viên với cấu hình mặc định
    _t = time.time()
    p_hgb0, _, m_hgb0 = fit_eval(HistGradientBoostingRegressor(random_state=0))
    p_rf0, _, m_rf0 = fit_eval(RandomForestRegressor(n_estimators=200, min_samples_leaf=2, n_jobs=-1, random_state=0))
    results2 = {**results, "HistGB (mặc định)": m_hgb0, "RandomForest (mặc định)": m_rf0}
    return m_hgb0, m_rf0, p_hgb0, p_rf0, results2

@app.cell
def _(HistGradientBoostingRegressor, ParameterSampler, RandomForestRegressor, fit_eval):
    # BƯỚC 11: tinh chỉnh — chỉ dùng validation
    _grid = {"learning_rate": [0.03, 0.05, 0.1], "max_leaf_nodes": [15, 31, 63], "max_depth": [None, 6, 10],
             "min_samples_leaf": [10, 20, 50], "l2_regularization": [0, 1, 10], "max_iter": [300, 600]}
    hgb_log = []
    for _prm in ParameterSampler(_grid, n_iter=20, random_state=0):
        _, _, _m = fit_eval(HistGradientBoostingRegressor(random_state=0, **_prm))
        hgb_log.append({**_prm, **_m})
    _rfg = {"max_depth": [None, 15, 25], "min_samples_leaf": [1, 2, 5], "max_features": [0.4, 0.7, 1.0]}
    rf_log = []
    for _prm in ParameterSampler(_rfg, n_iter=8, random_state=0):
        _, _, _m = fit_eval(RandomForestRegressor(n_estimators=200, n_jobs=-1, random_state=0, **_prm))
        rf_log.append({**_prm, **_m})
    best_hgb = min(hgb_log, key=lambda r: r["MAE"])
    best_rf = min(rf_log, key=lambda r: r["MAE"])
    return best_hgb, best_rf, hgb_log, rf_log

@app.cell
def _(HistGradientBoostingRegressor, RandomForestRegressor, best_hgb, best_rf, fit_eval, results2):
    _keys = ["MAE", "MAPE", "RMSE", "R2"]
    p_hgb, pred_hgb, m_hgb = fit_eval(HistGradientBoostingRegressor(random_state=0, **{k: v for k, v in best_hgb.items() if k not in _keys}))
    p_rf, pred_rf, m_rf = fit_eval(RandomForestRegressor(n_estimators=200, n_jobs=-1, random_state=0, **{k: v for k, v in best_rf.items() if k not in _keys}))
    final = {**results2, "HistGB (tuned)": m_hgb, "RandomForest (tuned)": m_rf}
    return final, m_hgb, m_rf, p_hgb, p_rf, pred_hgb, pred_rf

@app.cell
def _(F, final, joblib, json, np, p_hgb, p_rf, permutation_importance, plt, pred_hgb, pred_rf, save, va):
    # BƯỚC 12: đánh giá trên validation + biểu đồ
    _names = list(final)
    _mae = [final[n]["MAE"] for n in _names]
    _f, _ax = plt.subplots(figsize=(9, 3.8))
    _b = _ax.barh(_names, _mae, color=["#999", "#999", "#4f81bd", "#4f81bd", "#c0504d", "#c0504d"])
    _ax.bar_label(_b, fmt="%.0f")
    _ax.set_xlabel("MAE trên validation (AUD) — càng thấp càng tốt")
    _ax.set_title("So sánh mô hình")
    save(_f, "12_model_comparison.png")

    _best_name = min(("HistGB (tuned)", "RandomForest (tuned)"), key=lambda n: final[n]["MAE"])
    _pred = pred_hgb if _best_name.startswith("HistGB") else pred_rf
    _pipe = p_hgb if _best_name.startswith("HistGB") else p_rf
    _y = va["Price"].values
    _res = _pred - _y
    _f, _axs = plt.subplots(1, 3, figsize=(15, 4.2))
    _axs[0].scatter(_y / 1e6, _pred / 1e6, s=4, alpha=.4)
    _axs[0].plot([0, 5], [0, 5], "r--")
    _axs[0].set_xlim(0, 5)
    _axs[0].set_ylim(0, 5)
    _axs[0].set_xlabel("Giá thật (triệu AUD)")
    _axs[0].set_ylabel("Giá dự đoán")
    _axs[0].set_title(f"Dự đoán vs thực tế — {_best_name}")
    _axs[1].hist(_res / 1e3, bins=80, range=(-800, 800))
    _axs[1].axvline(0, color="r")
    _axs[1].set_title("Phân phối sai số (nghìn AUD)")
    _axs[2].scatter(_pred / 1e6, _res / 1e3, s=4, alpha=.4)
    _axs[2].axhline(0, color="r")
    _axs[2].set_xlim(0, 4)
    _axs[2].set_ylim(-1500, 1500)
    _axs[2].set_xlabel("Giá dự đoán (triệu AUD)")
    _axs[2].set_ylabel("Sai số (nghìn AUD)")
    _axs[2].set_title("Residual theo mức giá")
    save(_f, "12_residuals.png")

    _pi = permutation_importance(_pipe, va[F.FEATURES], va["y"], n_repeats=5, random_state=0, scoring="neg_mean_absolute_error")
    _imp = sorted(zip(F.FEATURES, _pi.importances_mean), key=lambda t: t[1])
    _f, _ax = plt.subplots(figsize=(7, 5))
    _ax.barh([a for a, _ in _imp], [b for _, b in _imp], color="#4f81bd")
    _ax.set_title("Mức quan trọng đặc trưng (validation)")
    _ax.set_xlabel("Tăng sai số log-giá khi xáo trộn")
    save(_f, "12_feature_importance.png")

    from sklearn import __version__ as _sklearn_version
    _pipe.model_version = f"{_best_name.split()[0]}-sklearn{_sklearn_version}"[:40]
    joblib.dump(_pipe, "models/best_pipeline.joblib")
    out = {"best": _best_name, "val_results": final, "importance_top": [a for a, _ in _imp[::-1][:6]],
           "resid_median_AUD": float(np.median(_res)), "mape_by_price_band": {}}
    for _lo, _hi in [(0, 6e5), (6e5, 1e6), (1e6, 1.5e6), (1.5e6, 1e8)]:
        _mk = (_y >= _lo) & (_y < _hi)
        out["mape_by_price_band"][f"{int(_lo/1e3)}k-{int(min(_hi,1e8)/1e3)}k"] = [int(_mk.sum()), float((np.abs(_res[_mk]) / _y[_mk]).mean() * 100)]
    json.dump(out, open("val_results.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return

@app.cell
def _(best_hgb, best_rf, json):
    print("best HGB params:", json.dumps(best_hgb))
    print("best RF params:", json.dumps(best_rf))
    return

if __name__ == "__main__":
    app.run()
