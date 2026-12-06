"""Launch price model: specifications -> expected price in euros.

The model learns log(price): errors are relative (10 % off on a 150 € phone
matters as much as on a 1 500 € one), and the price spread is very skewed.
"""

from __future__ import annotations

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd

# The chip's name is left out: recent phones use chips the model has never seen, and it made the
# 2024-2025 test worse (README). Its characteristics (process node, clock, year) stay in.
CATEGORICAL = ["market", "brand", "os", "soc_vendor"]
NUMERIC = [
    "months_since_2019", "chip_age_years", "ram_gb", "storage_gb", "screen_in", "screen_pixels", "refresh_hz",
    "battery_mah", "mass_g", "main_camera_mp", "rear_cameras", "optical_zoom", "front_camera_mp", "cpu_mhz",
    "soc_nm", "cores", "ip_liquids",
]  # fmt: skip
BOOLEAN = ["oled", "five_g", "nfc", "wireless_charging", "water_resistant"]
FEATURES = CATEGORICAL + NUMERIC + BOOLEAN

LABELS = {
    "market": "marché", "brand": "marque", "os": "système", "soc_vendor": "fabricant de la puce",
    "months_since_2019": "date de sortie", "chip_age_years": "âge de la puce",
    "ram_gb": "mémoire vive", "storage_gb": "stockage", "screen_in": "taille d'écran",
    "screen_pixels": "définition d'écran", "refresh_hz": "fréquence d'écran", "battery_mah": "batterie",
    "mass_g": "poids", "main_camera_mp": "capteur photo principal", "rear_cameras": "nombre de caméras",
    "optical_zoom": "zoom optique", "front_camera_mp": "caméra frontale", "cpu_mhz": "fréquence du processeur",
    "soc_nm": "finesse de gravure", "cores": "nombre de cœurs", "ip_liquids": "étanchéité (IP)",
    "oled": "écran OLED", "five_g": "5G", "nfc": "NFC", "wireless_charging": "charge sans fil",
    "water_resistant": "résistance à l'eau",
}  # fmt: skip

PARAMS = {
    "objective": "regression_l1",  # robust to the remaining mislabelled prices
    "learning_rate": 0.03,
    "n_estimators": 1500,
    "num_leaves": 31,
    "min_child_samples": 10,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.7,
    "reg_lambda": 1.0,
    "cat_smooth": 20,
    "min_data_per_group": 20,
    "verbose": -1,
    "random_state": 0,
}


def features(phones: pd.DataFrame, categories: dict[str, list[str]] | None = None) -> pd.DataFrame:
    """Model inputs. `categories` fixes the category levels (those seen in training)."""
    X = pd.DataFrame(index=phones.index)
    released = pd.to_datetime(phones["released"])
    X["months_since_2019"] = (released.dt.year - 2019) * 12 + released.dt.month
    X["chip_age_years"] = released.dt.year - phones["soc_year"]
    for col in NUMERIC:
        if col not in X:
            X[col] = pd.to_numeric(phones[col], errors="coerce")
    for col in BOOLEAN:
        X[col] = phones[col].astype(float)
    for col in CATEGORICAL:
        levels = (categories or {}).get(col)
        values = phones[col] if levels is None else phones[col].where(phones[col].isin(levels))  # unseen: missing
        X[col] = pd.Categorical(values, categories=levels)
    return X[FEATURES]


@dataclass
class PriceModel:
    booster: lgb.LGBMRegressor
    categories: dict[str, list[str]]
    # Quantiles of log(actual / predicted) on phones the model never saw: the price interval.
    residual_quantiles: tuple[float, float] = (-0.25, 0.25)

    @classmethod
    def fit(cls, phones: pd.DataFrame, **params) -> PriceModel:
        X = features(phones)
        categories = {c: list(X[c].cat.categories) for c in CATEGORICAL}
        booster = lgb.LGBMRegressor(**{**PARAMS, **params})
        booster.fit(X, np.log(phones["price_eur"]))
        return cls(booster, categories)

    def predict(self, phones: pd.DataFrame) -> np.ndarray:
        return np.exp(self.booster.predict(features(phones, self.categories)))

    def interval(self, predicted: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        low, high = self.residual_quantiles
        return predicted * np.exp(low), predicted * np.exp(high)

    def explain(self, phone: pd.DataFrame, top: int = 6) -> list[dict]:
        """Largest contributions (SHAP values computed by LightGBM) for one phone, as % of the price."""
        X = features(phone, self.categories)
        contributions = self.booster.predict(X, pred_contrib=True)[0][:-1]  # last column: baseline
        order = np.argsort(-np.abs(contributions))[:top]
        return [
            {
                "feature": FEATURES[i],
                "label": LABELS[FEATURES[i]],
                "value": _plain(X.iloc[0, i]),
                "effect_pct": round((np.exp(contributions[i]) - 1) * 100, 1),
            }
            for i in order
        ]

    def importance(self) -> list[tuple[str, float]]:
        gains = self.booster.booster_.feature_importance("gain")
        total = gains.sum()
        return sorted(((LABELS[f], g / total) for f, g in zip(FEATURES, gains, strict=True)), key=lambda x: -x[1])


def _plain(value):
    if isinstance(value, (np.floating, float)):
        return None if np.isnan(value) else round(float(value), 2)
    if isinstance(value, np.integer):
        return int(value)
    return value
