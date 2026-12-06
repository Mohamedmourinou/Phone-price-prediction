"""PhoneDB JSON dump -> one typed row per smartphone with a usable launch price.

uv run python -m phones.parse      # data/raw/phonedb.json -> data/phones.parquet
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "phonedb.json"
OUT = ROOT / "data" / "phones.parquet"

# Launch prices are in the currency of the market. Only markets with an unambiguous
# currency are kept ("Global" editions listed under Algeria or Armenia are not).
# Euros per unit: ECB reference rates, 2024 yearly average.
MARKETS = {
    "USA": ("USD", 1 / 1.0824),
    "Canada": ("CAD", 1 / 1.4821),
    "China": ("CNY", 1 / 7.7875),
    "India": ("INR", 1 / 90.556),
    "Japan": ("JPY", 1 / 163.85),
    "South Korea": ("KRW", 1 / 1475.4),
    "Australia": ("AUD", 1 / 1.6397),
    "Austria": ("EUR", 1.0),  # European editions
}
MARKET_LABELS = {
    "USA": "États-Unis", "Canada": "Canada", "China": "Chine", "India": "Inde", "Japan": "Japon",
    "South Korea": "Corée du Sud", "Australia": "Australie", "Austria": "Europe",
}  # fmt: skip
MONTHS = {
    m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)
}
# Plausible launch price; outside, the price was typed in another currency than the market's.
PRICE_RANGE_EUR = (40, 3000)
MIN_YEAR = 2019  # older phones are too few to learn from
# PhoneDB files some brands under their parent company ("BBK Vivo iQOO Z6", "Oppo Realme C21").
SUB_BRANDS = ["Vivo", "Realme", "OnePlus", "iQOO", "Poco", "Redmi", "Honor"]
SOC_VENDORS = {
    "apple": "Apple", "qualcomm": "Qualcomm", "mediatek": "MediaTek", "samsung": "Samsung", "google": "Google",
    "hisilicon": "HiSilicon", "unisoc": "Unisoc", "spreadtrum": "Unisoc", "xiaomi": "Xiaomi",
}  # fmt: skip


def value(specs: dict, key: str) -> str | None:
    field = specs.get(key)
    return field.get("value") if isinstance(field, dict) else None


def number(text: str | None, pattern: str = r"([\d.]+)") -> float | None:
    if not text:
        return None
    match = re.search(pattern, text.replace(",", ""))
    return float(match.group(1)) if match else None


def release_date(text: str | None) -> pd.Timestamp | None:
    """'2025 May', '2021 Sep 24' or '2022' -> first day of the month."""
    if not text:
        return None
    parts = text.split()
    year = int(parts[0]) if parts[0].isdigit() else None
    month = MONTHS.get(parts[1][:3].lower(), 1) if len(parts) > 1 else 1
    return pd.Timestamp(year=year, month=month, day=1) if year else None


def ram_gb(text: str | None) -> float | None:
    x = number(text)
    if x is None:
        return None
    return x / 1024 if "MiB" in text else x


def storage_gb(text: str | None) -> float | None:
    x = number(text)
    if x is None:
        return None
    return x / 1000 if " MB" in text else x


def soc(cpu: str | None) -> dict:
    """'Qualcomm Snapdragon 8 Elite SM8750-AB (Sun), 2024, 64 bit, octa-core, ..., 3 nm, ...'"""
    if not cpu:
        return {"soc_vendor": None, "soc_name": None, "soc_year": None, "soc_nm": None, "cores": None}
    head = cpu.split(",")[0].strip()
    vendor = next((name for key, name in SOC_VENDORS.items() if head.lower().startswith(key)), "Other")
    cores = {"single": 1, "dual": 2, "quad": 4, "hexa": 6, "octa": 8, "deca": 10}
    core_word = re.search(r"(single|dual|quad|hexa|octa|deca)-core", cpu)
    return {
        "soc_vendor": vendor,
        "soc_name": re.sub(r"\s*\(.*?\)", "", head),
        "soc_year": float(year.group(1)) if (year := re.search(r",\s*((?:19|20)\d\d)\s*,", cpu)) else None,
        "soc_nm": number(cpu, r"([\d.]+)\s*nm"),
        "cores": cores[core_word.group(1)] if core_word else None,
    }


def commercial_brand(brand: str | None, title: str) -> str | None:
    words = title.split()
    sub = words[1].capitalize() if len(words) > 1 else ""
    if brand in ("BBK", "Oppo", "Huawei") and sub.lower() in (b.lower() for b in SUB_BRANDS):
        return "Vivo" if sub == "Iqoo" else next(b for b in SUB_BRANDS if b.lower() == sub.lower())
    return brand


def parse_device(device: dict) -> dict | None:
    s = device["specs"]
    if value(s, "Device Category") != "Smartphone":
        return None
    market = value(s, "Market Countries")
    price = number(value(s, "Price"))
    released = release_date(value(s, "Released"))
    if market not in MARKETS or not price or released is None:
        return None
    currency, to_eur = MARKETS[market]
    width, height = (int(x) for x in value(s, "Resolution").split("x")) if value(s, "Resolution") else (None, None)
    liquids = value(s, "Protection from liquids")
    aux = ["Aux. Camera Number of Pixels ", "Aux. 2 Camera Number of Pixels", "Aux. 3 Camera Number of Pixels"]
    return {
        "title": device["title"].strip(),
        "url": device.get("url"),
        "image_url": device.get("img"),
        "brand": commercial_brand(value(s, "Brand"), device["title"]),
        "model": value(s, "Model"),
        "released": released,
        "market": MARKET_LABELS.get(market, market),
        "currency": currency,
        "price_local": price,
        "price_eur": round(price * to_eur, 2),
        "os": "iOS" if (value(s, "Platform") or "").startswith("iOS") else "Android",
        "ram_gb": ram_gb(value(s, "RAM Capacity (converted)")),
        "storage_gb": storage_gb(value(s, "Non-volatile Memory Capacity (converted)")),
        "screen_in": round(number(value(s, "Display Diagonal")) / 25.4, 2) if value(s, "Display Diagonal") else None,
        "screen_pixels": width * height if width else None,
        "oled": "OLED" in (value(s, "Display Type") or ""),
        "refresh_hz": number(value(s, "Display Refresh Rate")) or 60.0,
        "battery_mah": number(value(s, "Nominal Battery Capacity")),
        "mass_g": number(value(s, "Mass")),
        "main_camera_mp": number(value(s, "Number of effective pixels")),
        "rear_cameras": 1 + sum(value(s, k) is not None for k in aux),
        "optical_zoom": number(value(s, "Zoom")) or 1.0,
        "front_camera_mp": number(value(s, "Secondary Camera Number of pixels")),
        "cpu_mhz": number(value(s, "CPU Clock")),
        **soc(value(s, "CPU")),
        "five_g": bool(re.search(r"\b5G\b", device["title"])),
        "nfc": value(s, "NFC") is not None,
        "wireless_charging": value(s, "Wireless Charging") is not None,
        "ip_liquids": number(liquids, r"^(\d)") if liquids else None,
        "water_resistant": liquids is not None,
    }


def parse(raw: Path = RAW) -> pd.DataFrame:
    rows = [r for r in (parse_device(d) for d in json.loads(raw.read_text(encoding="utf-8"))) if r]
    df = pd.DataFrame(rows)
    # Same title listed twice (re-crawled pages): keep one.
    df = df.drop_duplicates("title")
    low, high = PRICE_RANGE_EUR
    kept = df[df["price_eur"].between(low, high) & (df["released"].dt.year >= MIN_YEAR)]
    print(f"{len(df) - len(kept)} écartés (prix hors de {low}-{high} € ou sortie avant {MIN_YEAR})")
    return kept.sort_values("released").reset_index(drop=True)


if __name__ == "__main__":
    phones = parse()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    phones.to_parquet(OUT, index=False)
    print(f"{len(phones):,} smartphones -> {OUT}")
    print(phones.groupby("market")["price_eur"].describe()[["count", "50%"]].round(0))
