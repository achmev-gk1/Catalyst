# demand-forecasting-toolkit

SKU-level demand forecasting for electronics distribution at scale.
Built for **Transfer Multisort Elektronik** — one of Europe's largest electronics distributors with 400k+ SKUs.

## Overview

End-to-end forecasting pipeline combining LightGBM with rich time-series feature engineering.
Handles multi-horizon forecasts, seasonal patterns, and promotional effects.

## Features

- Automated lag and rolling window feature engineering
- LightGBM with TimeSeriesSplit cross-validation
- Multi-SKU batch forecasting
- Inventory optimization integration (safety stock, reorder point)

## Usage

```python
from forecaster import DemandForecaster
model = DemandForecaster(horizon=14)
model.fit(sales_df)
forecast = model.predict(sku_id="TME-123456", recent_sales=sales_series)
```

## Tech Stack

`Python` `LightGBM` `pandas` `NumPy` `scikit-learn` `statsmodels`
