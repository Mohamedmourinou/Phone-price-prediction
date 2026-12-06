"""Catalogue of recent phones for the recommender: one row per phone, comparable prices, scores per use."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

MIN_RELEASE = pd.Timestamp("2023-01-01")  # still on sale
# Price more than twice (or less than half) the expected one: most likely a wrong currency.
SUSPECT_RATIO = 2.0
USES = ["photo", "batterie", "performance", "ecran", "compact", "resistance"]

_NOISE = re.compile(
    r"\((?:[^()]|\([^()]*\))*\)"  # "(Samsung Muse 3)"
    r"|\b(?:Dual SIM|TD-LTE|LTE|UW|Global|Version|Edition|Standard|Premium|Top|Base|NFC|Dual|SIM|"
    r"CN|HK|TW|US|JP|IN|KR|EU|AU|CA|MX|SA|NA|LATAM|EMEA|APAC|\d+(?:GB|TB)"
    # model codes, not names: SM-S928U, XT2239-9, SO-51D / 25042PN24C / RMX3201, GWVK6 / V2054A
    r"|[\w-]*\d[\w-]*/[\w/-]+|V\d|[A-Z]\d{3}[A-Z]{2,}|(?=\w*\d)(?=\w*[A-Z]\w*[A-Z])[A-Z0-9]{5,}"
    r"|[A-Z]+-[A-Z]*\d[\w-]*|\d{4,}[A-Z]\w*|[A-Z]{3,}\d+\w*|[A-Z]{2}\d{3,}[\w-]*|[A-Z]\d{4,}[A-Z]?)(?=\s|$)"
    r"|\s/\s.*$"
)


def display_name(title: str, brand: str) -> str:
    """'Samsung SM-S928U Galaxy S24 Ultra 5G UW TD-LTE US 256GB / SM-S928V (Samsung Muse 3)'
    -> 'Samsung Galaxy S24 Ultra 5G' (storage is shown apart)"""
    words = title.split()
    if words and words[0] in ("BBK", "Oppo", "Huawei") and len(words) > 1 and words[1].lower() == brand.lower():
        title = " ".join(words[1:])  # "BBK vivo Y31s" -> "vivo Y31s"
    name = re.sub(r"\s+", " ", _NOISE.sub(" ", title)).strip()
    if not name.lower().startswith(brand.lower()):
        name = f"{brand} {name}"
    return brand + name[len(brand) :]


def percentile(values: pd.Series, higher_is_better: bool = True) -> pd.Series:
    ranked = values.rank(pct=True, ascending=higher_is_better)
    return ranked.fillna(ranked.median() if ranked.notna().any() else 0.5)


def use_scores(c: pd.DataFrame) -> pd.DataFrame:
    """0-1 score per use, relative to the catalogue. Spec sheets only: no lab measurements."""
    return pd.DataFrame(
        {
            "photo": (
                0.35 * percentile(c["main_camera_mp"])
                + 0.35 * percentile(c["optical_zoom"])
                + 0.3 * percentile(c["rear_cameras"])
            ),
            "batterie": percentile(c["battery_mah"]),
            "performance": (
                0.35 * percentile(c["soc_nm"], higher_is_better=False)
                + 0.25 * percentile(c["cpu_mhz"])
                + 0.2 * percentile(c["soc_year"])
                + 0.2 * percentile(c["ram_gb"])
            ),
            "ecran": (
                0.4 * c["oled"].astype(float)
                + 0.3 * percentile(c["refresh_hz"])
                + 0.3 * percentile(c["screen_pixels"] / c["screen_in"] ** 2)
            ),
            "compact": 0.5 * percentile(c["mass_g"], False) + 0.5 * percentile(c["screen_in"], False),
            "resistance": (c["ip_liquids"].fillna(0) / 8).clip(0, 1) * 0.8 + 0.2 * c["water_resistant"],
        },
        index=c.index,
    ).round(3)


def build_catalogue(phones: pd.DataFrame, model) -> pd.DataFrame:
    """phones needs `fair_price_eur`: out-of-fold prediction in the phone's own market."""
    c = phones[phones["released"] >= MIN_RELEASE].copy()
    # > 1: dearer than its specifications suggest in its market; < 1: a good deal.
    c["price_ratio"] = (c["price_eur"] / c["fair_price_eur"]).round(3)
    suspect = (c["price_ratio"] > SUSPECT_RATIO) | (c["price_ratio"] < 1 / SUSPECT_RATIO)
    print(f"catalogue : {suspect.sum()} prix douteux écartés")
    c = c[~suspect]
    # Prices are not comparable across markets (taxes, positioning): bring every phone to the
    # European market with the model, keeping its own gap to the expected price.
    europe = model.predict(c.assign(market="Europe"))
    c["price_europe_eur"] = np.where(c["market"] == "Europe", c["price_eur"], europe * c["price_ratio"]).round(0)
    c["price_is_estimate"] = c["market"] != "Europe"
    c["name"] = [display_name(t, b) for t, b in zip(c["title"], c["brand"], strict=True)]

    # One row per phone: the European listing when there is one, else the most recent.
    c = c.sort_values(["name", "price_is_estimate", "released"], ascending=[True, True, False])
    c = c.drop_duplicates(["name", "ram_gb", "storage_gb"]).reset_index(drop=True)
    scores = use_scores(c)
    c[USES] = scores
    c["id"] = c.index.astype(str)
    return c
