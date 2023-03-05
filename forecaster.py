"""
Demand forecasting toolkit for high-SKU electronics distribution.
LightGBM with time-series features for multi-horizon SKU-level forecasting.
"""

from dataclasses import dataclass, field
import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import mean_absolute_percentage_error, mean_squared_error


@dataclass
class ForecastOutput:
    sku_id: str
    horizon: int
    predictions: list
    lower_bound: list
    upper_bound: list
    mape_cv: float = 0.0
    feature_importance: dict = field(default_factory=dict)


def build_features(df: pd.DataFrame, lags: list = None, windows: list = None) -> pd.DataFrame:
    lags = lags or [1, 7, 14, 21, 28]
    windows = windows or [7, 14, 28]
    df = df.copy()
    for lag in lags:
        df[f"lag_{lag}"] = df["demand"].shift(lag)
    for w in windows:
        df[f"roll_mean_{w}"] = df["demand"].rolling(w).mean()
        df[f"roll_std_{w}"] = df["demand"].rolling(w).std()
        df[f"roll_max_{w}"] = df["demand"].rolling(w).max()
    df["dow"] = df.index.dayofweek
    df["month"] = df.index.month
    df["week"] = df.index.isocalendar().week.astype(int)
    df["is_weekend"] = (df["dow"] >= 5).astype(int)
    df["trend"] = np.arange(len(df))
    return df.dropna()


class DemandForecaster:
    def __init__(self, horizon: int = 14, n_splits: int = 3):
        self.horizon = horizon
        self.n_splits = n_splits
        self.model = None
        self.feature_cols = []
        self.params = {
            "objective": "regression_l1",
            "metric": "mape",
            "num_leaves": 31,
            "learning_rate": 0.05,
            "feature_fraction": 0.8,
            "bagging_fraction": 0.8,
            "bagging_freq": 5,
            "min_child_samples": 20,
            "verbose": -1,
        }

    def fit(self, demand_series: pd.Series) -> dict:
        df = pd.DataFrame({"demand": demand_series})
        df = build_features(df)
        self.feature_cols = [c for c in df.columns if c != "demand"]
        X, y = df[self.feature_cols], df["demand"]
        tscv = TimeSeriesSplit(n_splits=self.n_splits)
        cv_scores = []
        for train_idx, val_idx in tscv.split(X):
            dtrain = lgb.Dataset(X.iloc[train_idx], label=y.iloc[train_idx])
            dval = lgb.Dataset(X.iloc[val_idx], label=y.iloc[val_idx], reference=dtrain)
            m = lgb.train(
                self.params, dtrain, 500, valid_sets=[dval],
                callbacks=[lgb.early_stopping(40, verbose=False), lgb.log_evaluation(period=-1)]
            )
            preds = m.predict(X.iloc[val_idx])
            cv_scores.append(mean_absolute_percentage_error(y.iloc[val_idx], preds))
        self.model = lgb.train(self.params, lgb.Dataset(X, label=y), 500)
        return {"cv_mape": round(np.mean(cv_scores), 4), "cv_std": round(np.std(cv_scores), 4)}

    def predict(self, sku_id: str, recent_sales: pd.Series) -> ForecastOutput:
        df = pd.DataFrame({"demand": recent_sales})
        df = build_features(df)
        X = df[self.feature_cols].tail(self.horizon)
        preds = self.model.predict(X)
        std_est = recent_sales.std() * 0.12
        importance = dict(zip(self.feature_cols, self.model.feature_importance("gain").tolist()))
        top_importance = dict(sorted(importance.items(), key=lambda x: x[1], reverse=True)[:5])
        return ForecastOutput(
            sku_id=sku_id,
            horizon=self.horizon,
            predictions=np.maximum(preds, 0).tolist(),
            lower_bound=np.maximum(preds - 1.96 * std_est, 0).tolist(),
            upper_bound=(preds + 1.96 * std_est).tolist(),
            feature_importance=top_importance,
        )

    def batch_predict(self, skus: dict) -> list:
        return [self.predict(sku_id, series) for sku_id, series in skus.items()]
