from phones.needs import Need
from phones.recommend import apply_filters, recommend, weights


def test_filters(catalogue):
    need = Need(budget_max=900, os="android", excluded_brands=["Xiaomi"], water_resistant=True, min_storage_gb=256)
    found = apply_filters(catalogue, need)
    assert not found.empty
    assert (found["price_europe_eur"] <= 900).all()
    assert (found["os"] == "Android").all()
    assert "Xiaomi" not in set(found["brand"])
    assert (found["ip_liquids"] >= 7).all()
    assert (found["storage_gb"] >= 256 * 0.95).all()


def test_brand_filter_ignores_case(catalogue):
    assert set(apply_filters(catalogue, Need(brands=["samsung"]))["brand"]) == {"Samsung"}


def test_default_weights_are_equal():
    assert set(weights(Need()).values()) == {1.0}
    assert weights(Need(priorities={"photo": 3, "batterie": 0})) == {"photo": 3.0}


def test_recommend_follows_priority(catalogue):
    battery = recommend(catalogue, Need(priorities={"batterie": 3}), k=5)
    assert len(battery) == 5
    assert battery["name"].is_unique
    assert battery["batterie"].mean() > catalogue["batterie"].quantile(0.75)


def test_impossible_need(catalogue):
    assert recommend(catalogue, Need(budget_max=1)).empty
