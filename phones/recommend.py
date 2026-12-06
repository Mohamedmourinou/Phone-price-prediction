"""Rank the catalogue for a need: hard filters, then a score weighted by the user's priorities."""

from __future__ import annotations

import numpy as np
import pandas as pd

from phones.needs import USES, Need

USE_LABELS = {
    "photo": "Photo", "batterie": "Autonomie", "performance": "Performances", "ecran": "Écran",
    "compact": "Compacité", "resistance": "Résistance",
}  # fmt: skip
DEAL_WEIGHT = 0.15  # a phone 20 % cheaper than expected gains 0.03 on a 0-1 scale


def apply_filters(catalogue: pd.DataFrame, need: Need) -> pd.DataFrame:
    c = catalogue
    if need.budget_max is not None:
        c = c[c["price_europe_eur"] <= need.budget_max]
    if need.budget_min is not None:
        c = c[c["price_europe_eur"] >= need.budget_min]
    if need.os:
        c = c[c["os"] == ("iOS" if need.os == "ios" else "Android")]
    if need.brands:
        c = c[c["brand"].str.lower().isin([b.lower() for b in need.brands])]
    if need.excluded_brands:
        c = c[~c["brand"].str.lower().isin([b.lower() for b in need.excluded_brands])]
    for flag in ("five_g", "nfc", "wireless_charging"):
        if getattr(need, flag):
            c = c[c[flag]]
    if need.water_resistant:
        c = c[c["ip_liquids"].fillna(0) >= 7]  # IP67 / IP68
    if need.min_storage_gb:
        c = c[c["storage_gb"] >= need.min_storage_gb * 0.95]
    return c


def weights(need: Need) -> dict[str, float]:
    chosen = {u: float(level) for u, level in need.priorities.items() if level > 0}
    return chosen or dict.fromkeys(USES, 1.0)  # nothing said: a good all-rounder


def recommend(catalogue: pd.DataFrame, need: Need, k: int = 6) -> pd.DataFrame:
    c = apply_filters(catalogue, need).copy()
    if c.empty:
        return c
    w = weights(need)
    total = sum(w.values())
    c["fit"] = sum(c[u] * x for u, x in w.items()) / total
    c["deal"] = np.clip(1 - c["price_ratio"], -0.5, 0.5)
    c["score"] = c["fit"] + DEAL_WEIGHT * c["deal"]
    # Several storage sizes of one phone: keep the best scored, then the cheapest.
    c = c.sort_values(["score", "price_europe_eur"], ascending=[False, True]).drop_duplicates("name")
    return c.head(k)


def reasons(phone: pd.Series, need: Need) -> list[str]:
    """Short, factual reasons: the strongest of the requested uses, and the price."""
    w = weights(need)
    best = sorted(w, key=lambda u: -phone[u] * w[u])[:2]
    details = {
        "photo": f"capteur {phone['main_camera_mp']:.0f} Mpx, {int(phone['rear_cameras'])} caméras"
        + (f", zoom x{phone['optical_zoom']:.0f}" if phone["optical_zoom"] > 1 else ""),
        "batterie": f"{phone['battery_mah']:.0f} mAh",
        "performance": f"puce {phone['soc_name']}, {phone['ram_gb']:.0f} Go de RAM",
        "ecran": f"{phone['screen_in']:.1f} pouces {'OLED' if phone['oled'] else 'LCD'}, {phone['refresh_hz']:.0f} Hz",
        "compact": f"{phone['screen_in']:.1f} pouces, {phone['mass_g']:.0f} g",
        "resistance": f"IPX{int(phone['ip_liquids'])}" if pd.notna(phone["ip_liquids"]) else "résistant à l'eau",
    }
    out = [f"{USE_LABELS[u]} : {details[u]} (note {phone[u] * 10:.1f}/10)".replace(".", ",", 1) for u in best]
    gap = (phone["price_ratio"] - 1) * 100
    if gap <= -10:
        out.append(f"Bonne affaire : {-gap:.0f} % moins cher que ce que ses caractéristiques laissent prévoir")
    elif gap >= 15:
        out.append(f"Prix élevé : {gap:.0f} % plus cher que ce que ses caractéristiques laissent prévoir")
    return out
