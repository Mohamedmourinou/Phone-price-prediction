import pytest

from phones.catalogue import USES, display_name


@pytest.mark.parametrize(
    ("title", "brand", "expected"),
    [
        ("Samsung SM-S928U Galaxy S24 Ultra 5G UW TD-LTE US 256GB / SM-S928V (Samsung Muse 3)", "Samsung",
         "Samsung Galaxy S24 Ultra 5G"),
        ("BBK vivo Y31s 5G Dual SIM TD-LTE CN 128GB V2054A", "Vivo", "Vivo Y31s 5G"),
        ("Apple iPhone 16 Pro Max 5G A3084 Dual SIM TD-LTE JP 512GB", "Apple", "Apple iPhone 16 Pro Max 5G"),
        ("Xiaomi Redmi Note 13 Pro 5G Global Dual SIM TD-LTE 256GB 23117RA68G", "Xiaomi",
         "Xiaomi Redmi Note 13 Pro 5G"),
    ],
)  # fmt: skip
def test_display_name(title, brand, expected):
    assert display_name(title, brand) == expected


def test_catalogue(catalogue):
    assert catalogue["released"].min().year >= 2023
    assert catalogue["id"].is_unique
    assert not catalogue.duplicated(["name", "ram_gb", "storage_gb"]).any()
    for use in USES:
        assert catalogue[use].between(0, 1).all()
    europe = catalogue[catalogue["market"] == "Europe"]
    assert (europe["price_europe_eur"] == europe["price_eur"].round(0)).all()
    assert not europe["price_is_estimate"].any()
