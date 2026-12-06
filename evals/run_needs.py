"""Evaluate the need extraction: LLM vs rules, on 40 requests written with their expected criteria.

    uv run python evals/run_needs.py            # LLM answers cached in evals/cache/ (trial key: 1000 calls/month)

Per field: is the criterion extracted as expected? Then, end to end: does the extraction
change the recommendations compared with the expected criteria?
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from phones.needs import PROMPT, LLMNeedParser, Need, RuleNeedParser  # noqa: E402
from phones.recommend import recommend  # noqa: E402

DATASET = ROOT / "evals" / "needs.json"
CACHE = ROOT / "evals" / "cache" / "llm_needs.json"
RESULTS = ROOT / "evals" / "results"
FLAGS = ["five_g", "nfc", "wireless_charging", "water_resistant"]
FIELDS = ["budget", "os", "brands", "excluded_brands", "uses", "flags", "min_storage_gb"]
TOLERANCE = 0.10  # budget bounds within 10 %


def expected_need(e: dict) -> Need:
    return Need(
        budget_min=e.get("budget_min"),
        budget_max=e.get("budget_max"),
        os=e.get("os"),
        brands=e.get("brands", []),
        excluded_brands=e.get("excluded_brands", []),
        priorities=dict.fromkeys(e.get("uses", []), 2),
        min_storage_gb=e.get("min_storage_gb"),
        **{f: e.get(f, False) for f in FLAGS},
    )


def close(a: float | None, b: float | None, tolerance: float = TOLERANCE) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tolerance * b


def lower(xs: list[str]) -> set[str]:
    return {x.lower() for x in xs}


def brands(need: Need) -> set[str]:
    """'iPhone' may come out as os=ios, brands=[Apple] or both: the same request."""
    names = lower(need.brands)
    return names - {"apple"} if need.os == "ios" else names


def compare(got: Need, want: Need) -> dict[str, bool]:
    return {
        "budget": close(got.budget_min, want.budget_min) and close(got.budget_max, want.budget_max),
        "os": got.os == want.os,
        "brands": brands(got) == brands(want),
        "excluded_brands": lower(got.excluded_brands) == lower(want.excluded_brands),
        "uses": set(got.priorities) == set(want.priorities),
        "flags": all(getattr(got, f) == getattr(want, f) for f in FLAGS),
        "min_storage_gb": close(got.min_storage_gb, want.min_storage_gb, 0.05),
    }


def uses_f1(got: Need, want: Need) -> float:
    g, w = set(got.priorities), set(want.priorities)
    if not g and not w:
        return 1.0
    return 2 * len(g & w) / (len(g) + len(w))


class CachedLLM:
    """The LLM parser, with answers stored per (prompt, request): re-running costs no API call."""

    name = "llm"

    def __init__(self):
        self.cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
        self.parser = None
        self.version = hashlib.sha1(PROMPT.encode()).hexdigest()[:8]

    def parse(self, text: str) -> Need:
        key = f"{self.version}:{text}"
        if key not in self.cache:
            if self.parser is None:
                self.parser = LLMNeedParser(os.environ["COHERE_API_KEY"])
            started = time.time()
            self.cache[key] = self.parser.parse(text).model_dump()
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_text(json.dumps(self.cache, indent=1, ensure_ascii=False))
            time.sleep(max(0.0, 3.2 - (time.time() - started)))  # 20 calls per minute
        return Need.model_validate(self.cache[key])


def load_env() -> None:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main() -> None:
    load_env()
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    catalogue = pd.read_parquet(ROOT / "data" / "catalogue.parquet")
    parsers = [RuleNeedParser(), CachedLLM()]
    rows, failures = [], []
    for parser in parsers:
        per_field = {f: 0 for f in FIELDS}
        exact = f1 = same_top = 0.0
        for item in dataset:
            want = expected_need(item["expected"])
            got = parser.parse(item["text"])
            checks = compare(got, want)
            for f, ok in checks.items():
                per_field[f] += ok
            exact += all(checks.values())
            f1 += uses_f1(got, want)
            ideal = set(recommend(catalogue, want, 5)["id"])
            actual = set(recommend(catalogue, got, 5)["id"])
            same_top += len(ideal & actual) / len(ideal | actual) if ideal | actual else 1.0
            if not all(checks.values()):
                wrong = [f for f, ok in checks.items() if not ok]
                failures.append((parser.name, item, wrong, got))
        n = len(dataset)
        rows.append(
            {
                "parser": parser.name,
                "exact": exact / n,
                "uses_f1": f1 / n,
                "same_top5": same_top / n,
                **{f: per_field[f] / n for f in FIELDS},
            }
        )

    pct = lambda x: f"{x * 100:.0f} %"  # noqa: E731
    lines = [
        "# Évaluation de l'extraction du besoin",
        "",
        f"{date.today().isoformat()} · {len(dataset)} demandes ([needs.json](../needs.json)) · LLM `command-a-03-2025`",
        "",
        "| Extracteur | Demandes entièrement comprises | Usages (F1) | Budget | Système | Marques voulues "
        "| Marques exclues | Exigences (5G, NFC…) | Stockage | Même top 5 qu'avec les critères attendus |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['parser']} | {pct(r['exact'])} | {r['uses_f1']:.2f} | {pct(r['budget'])} | {pct(r['os'])} "
            f"| {pct(r['brands'])} | {pct(r['excluded_brands'])} | {pct(r['flags'])} | {pct(r['min_storage_gb'])} "
            f"| {pct(r['same_top5'])} |"
        )
    lines += ["", "## Erreurs du LLM", ""]
    for name, item, wrong, got in failures:
        if name == "llm":
            lines.append(f"- « {item['text']} » : {', '.join(wrong)} → `{got.model_dump(exclude_defaults=True)}`")
    markdown = "\n".join(lines) + "\n"
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "needs.md").write_text(markdown, encoding="utf-8")
    (RESULTS / "needs.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
