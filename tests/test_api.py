import joblib
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory, catalogue, model, monkeypatch_module):
    data = tmp_path_factory.mktemp("data")
    catalogue.to_parquet(data / "catalogue.parquet", index=False)
    joblib.dump(model, data / "price_model.joblib")
    monkeypatch_module.setenv("DATA_DIR", str(data))
    monkeypatch_module.setenv("MODEL_PATH", str(data / "price_model.joblib"))
    monkeypatch_module.setenv("NEED_PARSER", "regles")
    monkeypatch_module.setenv("COHERE_API_KEY", "")

    from phones.api import app, get_settings

    get_settings.cache_clear()
    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture(scope="module")
def monkeypatch_module():
    with pytest.MonkeyPatch.context() as mp:
        yield mp


def test_recommend(client):
    body = client.post("/api/recommend", json={"text": "un Samsung avec une grosse batterie, moins de 900 €"}).json()
    assert body["parser"] == "regles"
    assert body["need"]["budget_max"] == 900
    assert body["need"]["priorities"] == {"batterie": 2}
    assert body["phones"]
    for phone in body["phones"]:
        assert phone["brand"] == "Samsung" and phone["price_europe_eur"] <= 900
        assert phone["reasons"][0].startswith("Autonomie")


def test_budget_is_relaxed(client):
    body = client.post("/api/recommend", json={"text": "moins de 10 euros"}).json()
    assert body["relaxed"]["reason"] == "budget"
    assert body["phones"]


def test_question_too_short(client):
    assert client.post("/api/recommend", json={"text": "a"}).status_code == 422


def test_phone_and_estimate(client):
    phone = client.get("/api/phones/0").json()
    fair = phone["fair_price"]
    assert fair["low_eur"] < fair["predicted_eur"] < fair["high_eur"]
    assert fair["factors"]
    bigger = client.post("/api/phones/0/estimate", json={"storage_gb": 1000}).json()
    smaller = client.post("/api/phones/0/estimate", json={"storage_gb": 64}).json()
    assert bigger["predicted_eur"] > smaller["predicted_eur"]


def test_unknown_phone(client):
    assert client.get("/api/phones/999999").status_code == 404


def test_search_and_model(client):
    assert client.get("/api/search", params={"q": "samsung"}).json()
    info = client.get("/api/model").json()
    assert info["catalogue"] > 0 and info["parser"] == "regles"
