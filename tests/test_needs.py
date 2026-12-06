import pytest

from phones.needs import Need, RuleNeedParser, from_llm

parse = RuleNeedParser().parse


def test_budget():
    assert parse("moins de 400 €").budget_max == 400
    need = parse("entre 300 et 500 euros")
    assert (need.budget_min, need.budget_max) == (300, 500)
    need = parse("autour de 600 €")
    assert (need.budget_min, need.budget_max) == (480, 660)
    assert parse("un téléphone pas cher").budget_max == 250
    assert parse("haut de gamme").budget_min == 700


def test_os_and_brands():
    assert parse("je veux un iPhone").os == "ios"
    need = parse("un Samsung mais pas de Xiaomi")
    assert need.brands == ["Samsung"]
    assert need.excluded_brands == ["Xiaomi"]


def test_flags_and_storage():
    need = parse("étanche, avec NFC et charge sans fil, 256 Go")
    assert need.water_resistant and need.nfc and need.wireless_charging
    assert need.min_storage_gb == 256


@pytest.mark.parametrize("text", ["", "bonjour"])
def test_nothing_said(text):
    assert parse(text) == Need()


def test_from_llm_maps_empty_values():
    need = from_llm(
        {
            "budget_min": 0, "budget_max": 500, "os": "aucun", "brands": [], "excluded_brands": ["Xiaomi"],
            "priorities": {"photo": 5, "batterie": 0}, "five_g": False, "nfc": True, "wireless_charging": False,
            "water_resistant": False, "min_storage_gb": 0,
        }
    )  # fmt: skip
    assert need.budget_min is None and need.budget_max == 500
    assert need.os is None and need.min_storage_gb is None
    assert need.priorities["photo"] == 3
    assert need.important() == {"photo"}
