import numpy as np

from phones.model import FEATURES, PriceModel, features
from phones.train import group_key, metrics


def test_features_have_fixed_columns(phones):
    X = features(phones)
    assert list(X.columns) == FEATURES
    assert X["months_since_2019"].min() >= 12


def test_unseen_category_is_handled(phones, model):
    odd = phones.head(1).assign(brand="Marque inconnue")
    assert np.isfinite(model.predict(odd)).all()


def test_model_learns_the_price(phones, model):
    m = metrics(phones["price_eur"].to_numpy(), model.predict(phones))
    assert m["median_abs_pct_error"] < 10


def test_more_storage_costs_more(phones, model):
    phone = phones.head(1)
    small, big = model.predict(phone.assign(storage_gb=64.0)), model.predict(phone.assign(storage_gb=512.0))
    assert big[0] > small[0]


def test_interval_contains_prediction(model):
    low, high = model.interval(np.array([500.0]))
    assert low[0] < 500 < high[0]


def test_explain(phones, model):
    factors = model.explain(phones.head(1), top=4)
    assert len(factors) == 4
    assert {"feature", "label", "value", "effect_pct"} <= factors[0].keys()
    effects = [abs(f["effect_pct"]) for f in factors]
    assert effects == sorted(effects, reverse=True)


def test_importance_sums_to_one(model):
    assert abs(sum(share for _, share in model.importance()) - 1) < 1e-6


def test_group_key_tolerates_missing(phones):
    keys = group_key(phones.assign(soc_name=None))
    assert keys.notna().all()


def test_fit_params_override(phones):
    small = PriceModel.fit(phones.head(100), n_estimators=10)
    assert small.booster.n_estimators == 10
