import pandas as pd

from phones.parse import commercial_brand, parse_device, ram_gb, release_date, soc, storage_gb


def test_release_date():
    assert release_date("2025 May") == pd.Timestamp("2025-05-01")
    assert release_date("2021 Sep 24") == pd.Timestamp("2021-09-01")
    assert release_date("2022") == pd.Timestamp("2022-01-01")
    assert release_date(None) is None


def test_memory_units():
    assert ram_gb("12 GiB RAM") == 12
    assert ram_gb("512 MiB RAM") == 0.5
    assert storage_gb("256 GB ROM") == 256
    assert storage_gb("512 MB ROM") == 0.512


def test_soc():
    chip = soc("Qualcomm Snapdragon 8 Elite SM8750-AB (Sun), 2024, 64 bit, octa-core, 3 nm, Adreno 830 GPU")
    assert chip == {
        "soc_vendor": "Qualcomm",
        "soc_name": "Qualcomm Snapdragon 8 Elite SM8750-AB",
        "soc_year": 2024.0,
        "soc_nm": 3.0,
        "cores": 8,
    }
    assert soc(None)["soc_vendor"] is None


def test_commercial_brand():
    assert commercial_brand("BBK", "BBK Vivo Y31s 5G") == "Vivo"
    assert commercial_brand("BBK", "BBK iQOO Z6") == "Vivo"
    assert commercial_brand("Oppo", "Oppo Realme C21") == "Realme"
    assert commercial_brand("Oppo", "Oppo Find X8") == "Oppo"


def spec(value):
    return {"value": value}


def device(**overrides):
    specs = {
        "Device Category": spec("Smartphone"),
        "Market Countries": spec("USA"),
        "Price": spec("1,082 USD"),
        "Released": spec("2024 Jan 31"),
        "Brand": spec("Samsung"),
        "Platform": spec("Android"),
        "RAM Capacity (converted)": spec("12 GiB RAM"),
        "Non-volatile Memory Capacity (converted)": spec("256 GB ROM"),
        "Display Diagonal": spec("172.7 mm"),
        "Resolution": spec("1440x3120"),
        "Display Type": spec("Color AM-OLED display"),
        "Protection from liquids": spec("8 - Immersion up to 1.5 m"),
        **overrides,
    }
    return {"title": "Samsung SM-S928U Galaxy S24 Ultra 5G UW TD-LTE US 256GB", "specs": specs}


def test_parse_device():
    row = parse_device(device())
    assert row["market"] == "États-Unis"
    assert row["price_eur"] == round(1082 / 1.0824, 2)
    assert row["screen_in"] == 6.8
    assert row["oled"] and row["five_g"] and row["water_resistant"]
    assert row["ip_liquids"] == 8
    assert row["refresh_hz"] == 60  # not given: assumed 60 Hz


def test_parse_device_rejects():
    assert parse_device(device(**{"Device Category": spec("Tablet")})) is None
    assert parse_device(device(**{"Market Countries": spec("Algeria")})) is None  # ambiguous currency
    assert parse_device(device(Price=None)) is None
