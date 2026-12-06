"""What the user wants, from a sentence in French: an LLM extractor and a rule-based baseline."""

from __future__ import annotations

import json
import re
import time
import unicodedata
from typing import Literal, Protocol

from pydantic import BaseModel, Field

Use = Literal["photo", "batterie", "performance", "ecran", "compact", "resistance"]
USES: list[str] = ["photo", "batterie", "performance", "ecran", "compact", "resistance"]
BRANDS = [
    "Apple", "Samsung", "Xiaomi", "Google", "OnePlus", "Oppo", "Vivo", "Realme", "Motorola", "Huawei", "Honor",
    "Sony", "Nokia", "Asus", "ZTE", "Nothing", "Fairphone",
]  # fmt: skip


class Need(BaseModel):
    budget_min: float | None = Field(None, description="Prix minimum en euros")
    budget_max: float | None = Field(None, description="Prix maximum en euros")
    os: Literal["android", "ios"] | None = None
    brands: list[str] = Field(default_factory=list, description="Marques souhaitées (vide : toutes)")
    excluded_brands: list[str] = Field(default_factory=list)
    priorities: dict[Use, int] = Field(
        default_factory=dict, description="0 : sans importance, 1 : apprécié, 2 : important, 3 : essentiel"
    )
    five_g: bool = False
    nfc: bool = False
    wireless_charging: bool = False
    water_resistant: bool = False
    min_storage_gb: int | None = None

    def important(self) -> set[str]:
        return {use for use, level in self.priorities.items() if level >= 2}


class NeedParser(Protocol):
    name: str

    def parse(self, text: str) -> Need: ...


# --------------------------------------------------------------------------- LLM

PROMPT = """Tu transformes la demande d'un client qui cherche un smartphone en critères structurés (JSON).

Conventions :
- Budget en euros (0 si non précisé). « moins de 400 € », « 400 € max » -> budget_max 400. « entre 300 et 500 » -> min 300, max 500.
  « environ 400 € », « autour de 400 » -> min 320, max 440. « pas cher », « petit budget » -> max 250.
  « milieu de gamme » -> min 250, max 600. « haut de gamme » -> min 700.
- os : "ios" pour iPhone/Apple, "android" si demandé explicitement ou si une marque Android est imposée, sinon "aucun".
- brands : marques imposées ou préférées, avec ces noms exacts : {brands}. excluded_brands : marques refusées.
- priorities : 0 si l'usage n'est pas évoqué, 1 (apprécié), 2 (important) ou 3 (essentiel, « surtout », « avant tout ») :
  photo (photos, vidéos, selfies, zoom), batterie (autonomie, tenir la journée),
  performance (jeux, rapidité, puissance, multitâche), ecran (beau/grand écran, films, séries),
  compact (petit, léger, tient dans une main, poche), resistance (étanche, robuste, chantier, piscine, chutes).
- five_g, nfc (paiement sans contact), wireless_charging (charge sans fil, induction), water_resistant (étanche) :
  true seulement si c'est explicitement exigé.
- min_storage_gb : stockage minimal demandé en Go (« beaucoup de stockage » sans chiffre -> 256), 0 sinon.

Demande : {text}"""


# Minimal schema for the API: every field required, no null and no numeric bounds (Cohere rejects them).
# 0 / "aucun" mean "not said", turned into None afterwards.
LLM_SCHEMA = {
    "type": "object",
    "properties": {
        "budget_min": {"type": "number"},
        "budget_max": {"type": "number"},
        "os": {"type": "string", "enum": ["android", "ios", "aucun"]},
        "brands": {"type": "array", "items": {"type": "string"}},
        "excluded_brands": {"type": "array", "items": {"type": "string"}},
        "priorities": {"type": "object", "properties": {u: {"type": "integer"} for u in USES}, "required": USES},
        "five_g": {"type": "boolean"},
        "nfc": {"type": "boolean"},
        "wireless_charging": {"type": "boolean"},
        "water_resistant": {"type": "boolean"},
        "min_storage_gb": {"type": "integer"},
    },
    "required": [
        "budget_min",
        "budget_max",
        "os",
        "brands",
        "excluded_brands",
        "priorities",
        "five_g",
        "nfc",
        "wireless_charging",
        "water_resistant",
        "min_storage_gb",
    ],  # fmt: skip
}


def from_llm(data: dict) -> Need:
    for key in ("budget_min", "budget_max", "min_storage_gb"):
        data[key] = data.get(key) or None
    if data.get("os") not in ("android", "ios"):
        data["os"] = None
    data["priorities"] = {u: min(int(v), 3) for u, v in (data.get("priorities") or {}).items() if v and v > 0}
    return Need.model_validate(data)


class LLMNeedParser:
    name = "llm"

    def __init__(self, api_key: str, model: str = "command-a-03-2025"):
        import cohere

        self.client = cohere.ClientV2(api_key=api_key)
        self.model = model

    def parse(self, text: str) -> Need:
        from cohere.errors import TooManyRequestsError

        for attempt in range(4):
            try:
                response = self.client.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": PROMPT.format(text=text, brands=", ".join(BRANDS))}],
                    temperature=0,
                    response_format={"type": "json_object", "json_schema": LLM_SCHEMA},
                )
                break
            except TooManyRequestsError:  # only rate limits are retried: other errors would fail again
                if attempt == 3:
                    raise
                time.sleep(15 * (attempt + 1))
        return from_llm(json.loads(response.message.content[0].text))


# --------------------------------------------------------------------------- rules (baseline, offline)

KEYWORDS: dict[str, list[str]] = {
    "photo": ["photo", "appareil photo", "camera", "selfie", "zoom", "video", "instagram"],
    "batterie": ["batterie", "autonomie", "tenir la journee", "tient la journee", "recharger"],
    "performance": ["jeu", "jeux", "gaming", "gamer", "puissant", "rapide", "performance", "fluide", "multitache"],
    "ecran": ["ecran", "film", "serie", "netflix", "youtube"],
    "compact": ["petit", "compact", "leger", "une main", "poche"],
    "resistance": ["etanche", "robuste", "chantier", "piscine", "solide", "chute", "incassable"],
}
STRONG = ["surtout", "avant tout", "essentiel", "indispensable", "priorite", "absolument", "tres important"]


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


class RuleNeedParser:
    name = "regles"

    def parse(self, text: str) -> Need:
        t = plain(text)
        need = Need()
        euros = r"(\d[\d\s]*)\s*(?:€|e\b|euros?)"
        if m := re.search(r"entre\s+(\d[\d\s]*)\s*(?:€|euros?)?\s*et\s+" + euros, t):
            need.budget_min, need.budget_max = float(m[1].replace(" ", "")), float(m[2].replace(" ", ""))
        elif m := re.search(r"(?:environ|autour de|dans les|vers)\s+" + euros, t):
            amount = float(m[1].replace(" ", ""))
            need.budget_min, need.budget_max = round(amount * 0.8), round(amount * 1.1)
        elif m := re.search(euros, t):
            need.budget_max = float(m[1].replace(" ", ""))
        elif re.search(r"pas cher|petit budget|premier prix", t):
            need.budget_max = 250
        elif "haut de gamme" in t:
            need.budget_min = 700
        elif "milieu de gamme" in t:
            need.budget_min, need.budget_max = 250, 600

        if re.search(r"iphone|\bios\b|apple", t):
            need.os = "ios"
        elif "android" in t:
            need.os = "android"
        for brand in BRANDS:
            b = brand.lower()
            if re.search(rf"(?:pas de|sauf|sans|pas un|evite[rz]?|deteste)\s+(?:\w+\s+)?{b}\b", t):
                need.excluded_brands.append(brand)
            elif re.search(rf"\b{b}\b", t) and brand != "Apple":
                need.brands.append(brand)

        clauses = re.split(r"[,.;!?]|\bet\b|\bmais\b", t)
        for use, words in KEYWORDS.items():
            for clause in clauses:
                if any(w in clause for w in words):
                    level = 3 if any(s in clause for s in STRONG) else 2
                    need.priorities[use] = max(level, need.priorities.get(use, 0))
        need.five_g = bool(re.search(r"\b5g\b", t))
        need.nfc = bool(re.search(r"nfc|sans contact|payer avec", t))
        need.wireless_charging = bool(re.search(r"sans fil|induction", t))
        need.water_resistant = bool(re.search(r"etanche", t))
        if m := re.search(r"(\d{2,4})\s*(?:go|gb)\b", t):
            need.min_storage_gb = int(m[1])
        elif re.search(r"beaucoup de stockage|beaucoup de place", t):
            need.min_storage_gb = 256
        return need
