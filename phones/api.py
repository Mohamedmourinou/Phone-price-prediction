from __future__ import annotations

import json
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from phones.needs import USES, LLMNeedParser, Need, RuleNeedParser
from phones.recommend import apply_filters, reasons, recommend

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    cohere_api_key: str | None = None
    need_parser: Literal["llm", "regles"] = "llm"  # falls back to rules without an API key
    data_dir: Path = ROOT / "data"
    model_path: Path = ROOT / "models" / "price_model.joblib"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3002"]


@lru_cache
def get_settings() -> Settings:
    return Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    app.state.catalogue = pd.read_parquet(s.data_dir / "catalogue.parquet")
    app.state.model = joblib.load(s.model_path)
    report = ROOT / "reports" / "model.json"
    app.state.report = json.loads(report.read_text()) if report.exists() else None
    use_llm = s.need_parser == "llm" and s.cohere_api_key
    app.state.parser = LLMNeedParser(s.cohere_api_key) if use_llm else RuleNeedParser()
    yield


app = FastAPI(title="Conseiller smartphone", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins, allow_methods=["GET", "POST"])


def plain(value):
    """numpy / pandas scalars -> JSON-friendly Python values."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    return value.item() if hasattr(value, "item") else value


def card(phone: pd.Series, need: Need | None = None) -> dict:
    data = {
        "id": phone["id"],
        "name": phone["name"],
        "brand": phone["brand"],
        "os": phone["os"],
        "released": phone["released"].strftime("%Y-%m"),
        "storage_gb": phone["storage_gb"],
        "ram_gb": phone["ram_gb"],
        "price_europe_eur": phone["price_europe_eur"],
        "price_is_estimate": bool(phone["price_is_estimate"]),
        "market": phone["market"],
        "price_local": phone["price_local"],
        "currency": phone["currency"],
        "price_ratio": phone["price_ratio"],
        "url": phone["url"],
    }
    return {
        **{k: plain(v) for k, v in data.items()},
        "scores": {u: plain(phone[u]) for u in USES},
        "reasons": reasons(phone, need or Need()),
    }


class Question(BaseModel):
    text: str = Field(min_length=3, max_length=500)


@app.post("/api/recommend")
async def recommend_phones(question: Question, request: Request) -> dict:
    state = request.app.state
    need: Need = await run_in_threadpool(state.parser.parse, question.text)
    found = recommend(state.catalogue, need)
    relaxed = None
    if found.empty and (need.budget_max or need.budget_min):
        # Nothing in the budget: show the closest phones that meet everything else.
        without_budget = need.model_copy(update={"budget_min": None, "budget_max": None})
        matching = apply_filters(state.catalogue, without_budget)
        if not matching.empty:
            found = recommend(state.catalogue, without_budget)
            relaxed = {"reason": "budget", "cheapest_eur": float(matching["price_europe_eur"].min())}
    return {
        "need": need.model_dump(),
        "parser": state.parser.name,
        "relaxed": relaxed,
        "phones": [card(p, need) for _, p in found.iterrows()],
    }


def get_phone(request: Request, phone_id: str) -> pd.Series:
    c = request.app.state.catalogue
    match = c[c["id"] == phone_id]
    if match.empty:
        raise HTTPException(404, "Téléphone inconnu")
    return match.iloc[0]


def fair_price(model, phone: pd.DataFrame) -> dict:
    """Expected launch price in Europe for these specifications, with the model's 80 % interval."""
    europe = phone.assign(market="Europe")
    predicted = model.predict(europe)
    low, high = model.interval(predicted)
    return {
        "predicted_eur": round(float(predicted[0])),
        "low_eur": round(float(low[0])),
        "high_eur": round(float(high[0])),
        "factors": model.explain(europe),
    }


@app.get("/api/phones/{phone_id}")
async def phone_detail(phone_id: str, request: Request) -> dict:
    phone = get_phone(request, phone_id)
    specs = [
        "screen_in", "refresh_hz", "oled", "battery_mah", "mass_g", "main_camera_mp", "rear_cameras", "optical_zoom",
        "front_camera_mp", "soc_name", "soc_nm", "cpu_mhz", "five_g", "nfc", "wireless_charging", "ip_liquids",
    ]  # fmt: skip
    return {
        **card(phone),
        "specs": {k: plain(phone[k]) for k in specs},
        "fair_price": fair_price(request.app.state.model, phone.to_frame().T.infer_objects()),
    }


class Change(BaseModel):
    storage_gb: float | None = None
    ram_gb: float | None = None
    battery_mah: float | None = None
    screen_in: float | None = None
    main_camera_mp: float | None = None
    optical_zoom: float | None = None
    refresh_hz: float | None = None
    five_g: bool | None = None
    wireless_charging: bool | None = None


@app.post("/api/phones/{phone_id}/estimate")
async def estimate(phone_id: str, change: Change, request: Request) -> dict:
    """What-if: the same phone with other specifications."""
    phone = get_phone(request, phone_id).to_frame().T.infer_objects()
    for key, value in change.model_dump(exclude_none=True).items():
        phone[key] = value
    return fair_price(request.app.state.model, phone)


@app.get("/api/search")
async def search(q: str, request: Request) -> list[dict]:
    c = request.app.state.catalogue
    words = q.lower().split()
    match = c[c["name"].str.lower().apply(lambda name: all(w in name for w in words))]
    return [card(p) for _, p in match.drop_duplicates("name").head(20).iterrows()]


@app.get("/api/model")
async def model_report(request: Request) -> dict:
    state = request.app.state
    return {"report": state.report, "catalogue": len(state.catalogue), "parser": state.parser.name}


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}
