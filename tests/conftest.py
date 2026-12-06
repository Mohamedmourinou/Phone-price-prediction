"""Synthetic phones: the tests run without the PhoneDB dump (and in CI)."""

import numpy as np
import pandas as pd
import pytest

BRANDS = [("Samsung", "Android"), ("Apple", "iOS"), ("Xiaomi", "Android"), ("Google", "Android")]
MARKETS = ["Europe", "États-Unis", "Chine", "Inde"]


def make_phones(n: int = 400, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    brand = rng.integers(0, len(BRANDS), n)
    storage = rng.choice([64, 128, 256, 512], n)
    ram = rng.choice([4, 6, 8, 12], n)
    year = rng.integers(2020, 2026, n)
    oled = rng.random(n) < 0.6
    ip = rng.choice([np.nan, 4, 7, 8], n)
    battery = rng.integers(3000, 6000, n)
    camera = rng.choice([12, 48, 50, 108, 200], n)
    # Price driven by the specifications, so that the model has something to learn.
    price = 120 + 0.6 * storage + 35 * ram + 150 * oled + 2 * camera + 200 * (brand == 1) + rng.normal(0, 30, n)
    return pd.DataFrame(
        {
            "title": [f"{BRANDS[b][0]} Phone {i} {s}GB" for i, (b, s) in enumerate(zip(brand, storage, strict=True))],
            "url": "https://example.org",
            "brand": [BRANDS[b][0] for b in brand],
            "released": pd.to_datetime([f"{y}-{m:02d}-01" for y, m in zip(year, rng.integers(1, 13, n), strict=True)]),
            "market": rng.choice(MARKETS, n),
            "currency": "EUR",
            "price_local": price.round(0),
            "price_eur": price.round(0),
            "os": [BRANDS[b][1] for b in brand],
            "ram_gb": ram.astype(float),
            "storage_gb": storage.astype(float),
            "screen_in": rng.uniform(5.4, 6.9, n).round(2),
            "screen_pixels": rng.choice([1080 * 2400, 1440 * 3200], n),
            "oled": oled,
            "refresh_hz": rng.choice([60.0, 90.0, 120.0], n),
            "battery_mah": battery.astype(float),
            "mass_g": rng.integers(150, 240, n).astype(float),
            "main_camera_mp": camera.astype(float),
            "rear_cameras": rng.integers(1, 5, n),
            "optical_zoom": rng.choice([1.0, 2.0, 3.0, 5.0], n),
            "front_camera_mp": rng.choice([8.0, 12.0, 32.0], n),
            "cpu_mhz": rng.integers(2000, 3400, n).astype(float),
            "soc_vendor": rng.choice(["Qualcomm", "MediaTek", "Apple"], n),
            "soc_name": "Snapdragon 8",
            "soc_year": (year - rng.integers(0, 2, n)).astype(float),
            "soc_nm": rng.choice([3.0, 4.0, 6.0], n),
            "cores": 8.0,
            "five_g": rng.random(n) < 0.7,
            "nfc": rng.random(n) < 0.8,
            "wireless_charging": rng.random(n) < 0.3,
            "ip_liquids": ip,
            "water_resistant": ~np.isnan(ip),
        }
    )


@pytest.fixture(scope="session")
def phones() -> pd.DataFrame:
    return make_phones()


@pytest.fixture(scope="session")
def model(phones):
    from phones.model import PriceModel

    return PriceModel.fit(phones, n_estimators=200)


@pytest.fixture(scope="session")
def catalogue(phones, model):
    from phones.catalogue import build_catalogue

    with_fair = phones.assign(fair_price_eur=model.predict(phones))
    return build_catalogue(with_fair, model)
