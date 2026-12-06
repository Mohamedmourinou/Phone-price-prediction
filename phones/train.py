"""Train and evaluate the price model, then build the catalogue used by the recommender.

    uv run python -m phones.train

Evaluation: trained on phones released before 2024, tested on 2024-2025 releases
(the real use: pricing a phone that just came out). Compared with simpler models.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from phones.catalogue import build_catalogue
from phones.model import BOOLEAN, CATEGORICAL, NUMERIC, PriceModel, features

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"
CUTOFF = pd.Timestamp("2024-01-01")


def metrics(actual: np.ndarray, predicted: np.ndarray) -> dict:
    ratio = predicted / actual
    log_error = np.log(predicted) - np.log(actual)
    return {
        "median_abs_pct_error": float(np.median(np.abs(ratio - 1)) * 100),
        "mean_abs_error_eur": float(np.mean(np.abs(predicted - actual))),
        "within_20_pct": float(np.mean(np.abs(ratio - 1) <= 0.2) * 100),
        "r2_log": float(1 - np.sum(log_error**2) / np.sum((np.log(actual) - np.log(actual).mean()) ** 2)),
    }


def sklearn_model(estimator, one_hot: bool):
    """Same features for the scikit-learn baselines (categoricals encoded, gaps imputed)."""
    if one_hot:
        categorical = OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=10)
        numeric = make_pipeline(SimpleImputer(strategy="median"), StandardScaler())
    else:
        categorical = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1, encoded_missing_value=-1)
        numeric = SimpleImputer(strategy="median")
    columns = ColumnTransformer(
        [("cat", categorical, CATEGORICAL), ("num", numeric, NUMERIC + BOOLEAN)], sparse_threshold=0
    )
    return make_pipeline(columns, estimator)


def as_sklearn_input(phones: pd.DataFrame) -> pd.DataFrame:
    X = features(phones)
    for col in CATEGORICAL:
        X[col] = X[col].astype(object).where(X[col].notna(), "inconnu")
    return X


def group_key(phones: pd.DataFrame) -> pd.Series:
    """Storage/market variants of one phone share brand, chip, screen and battery."""
    columns = ["brand", "soc_name", "screen_in", "battery_mah"]
    return phones[columns].astype(object).fillna("").astype(str).agg("|".join, axis=1)


def evaluate(phones: pd.DataFrame) -> tuple[list[dict], PriceModel, pd.DataFrame]:
    train, test = phones[phones["released"] < CUTOFF], phones[phones["released"] >= CUTOFF]
    y_train, y_test = np.log(train["price_eur"]), test["price_eur"].to_numpy()
    results = []

    market_median = train.groupby("market")["price_eur"].median()
    results.append(("Prix médian du marché", test["market"].map(market_median).to_numpy()))

    for name, estimator, one_hot in [
        ("Régression linéaire (Ridge)", RidgeCV(alphas=np.logspace(-2, 3, 20)), True),
        ("Forêt aléatoire", RandomForestRegressor(n_estimators=400, min_samples_leaf=2, n_jobs=-1, random_state=0),
         False),
    ]:  # fmt: skip
        model = sklearn_model(estimator, one_hot).fit(as_sklearn_input(train), y_train)
        results.append((name, np.exp(model.predict(as_sklearn_input(test)))))

    l2 = PriceModel.fit(train, objective="regression")
    results.append(("LightGBM, erreur quadratique", l2.predict(test)))
    gbm = PriceModel.fit(train)
    predicted = gbm.predict(test)
    results.append(("LightGBM (retenu, sans le nom de la puce)", predicted))

    rows = [{"model": name, **metrics(y_test, pred)} for name, pred in results]
    held_out = test.assign(predicted_eur=predicted)
    return rows, gbm, held_out


def out_of_fold(phones: pd.DataFrame) -> np.ndarray:
    """Prediction for each phone by a model that never saw it nor its variants (for the deal score)."""
    predicted = np.zeros(len(phones))
    for train_idx, test_idx in GroupKFold(n_splits=5).split(phones, groups=group_key(phones)):
        model = PriceModel.fit(phones.iloc[train_idx])
        predicted[test_idx] = model.predict(phones.iloc[test_idx])
    return predicted


def report(rows: list[dict], held_out: pd.DataFrame, final: PriceModel, n_train: int) -> str:
    lines = [
        "# Modèle de prix",
        "",
        f"{date.today().isoformat()} · {n_train} téléphones sortis avant 2024 pour apprendre, "
        f"{len(held_out)} sortis en 2024-2025 pour tester",
        "",
        "| Modèle | Erreur médiane | Erreur moyenne | Prédictions à ±20 % | R² (log) |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['model']} | {r['median_abs_pct_error']:.1f} % | {r['mean_abs_error_eur']:.0f} € "
            f"| {r['within_20_pct']:.0f} % | {r['r2_log']:.2f} |"
        )
    by_market = held_out.groupby("market").apply(
        lambda g: pd.Series(metrics(g["price_eur"].to_numpy(), g["predicted_eur"].to_numpy())), include_groups=False
    )
    lines += ["", "## Par marché (LightGBM, test 2024-2025)", "", "| Marché | Téléphones | Erreur médiane |",
              "|---|---|---|"]  # fmt: skip
    counts = held_out["market"].value_counts()
    for market, r in by_market.sort_values("median_abs_pct_error").iterrows():
        lines.append(f"| {market} | {counts[market]} | {r['median_abs_pct_error']:.1f} % |")
    low, high = final.residual_quantiles
    lines += [
        "",
        f"Intervalle de prix affiché : de {np.exp(low) * 100 - 100:+.0f} % à {np.exp(high) * 100 - 100:+.0f} % "
        "autour de la prédiction (80 % des téléphones de test y tombent).",
        "",
        "## Ce qui fait le prix (modèle final, part du gain)",
        "",
        "| Caractéristique | Importance |",
        "|---|---|",
        *[f"| {label} | {share * 100:.1f} % |" for label, share in final.importance()[:12]],
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    phones = pd.read_parquet(DATA / "phones.parquet")
    rows, test_model, held_out = evaluate(phones)
    residuals = np.log(held_out["price_eur"] / held_out["predicted_eur"])
    quantiles = (float(residuals.quantile(0.1)), float(residuals.quantile(0.9)))

    final = PriceModel.fit(phones)
    final.residual_quantiles = quantiles
    MODELS.mkdir(exist_ok=True)
    joblib.dump(final, MODELS / "price_model.joblib")

    phones["fair_price_eur"] = out_of_fold(phones)
    catalogue = build_catalogue(phones, final)
    catalogue.to_parquet(DATA / "catalogue.parquet", index=False)

    REPORTS.mkdir(exist_ok=True)
    n_train = int((phones["released"] < CUTOFF).sum())
    markdown = report(rows, held_out, final, n_train)
    (REPORTS / "model.md").write_text(markdown, encoding="utf-8")
    (REPORTS / "model.json").write_text(
        json.dumps(
            {
                "date": date.today().isoformat(),
                "test": rows,
                "interval_log": quantiles,
                "importance": final.importance(),
            },
            indent=2,
            ensure_ascii=False,
        ),  # fmt: skip
        encoding="utf-8",
    )
    print(markdown)
    print(f"catalogue : {len(catalogue):,} téléphones")


if __name__ == "__main__":
    main()
