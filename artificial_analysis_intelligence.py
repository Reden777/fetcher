#!/usr/bin/env python3
"""Fetch Artificial Analysis Intelligence Index scores by model and effort."""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_URL = "https://artificialanalysis.ai/api/v2/language/models/free"
INDEX_KEY = "artificial_analysis_intelligence_index"
EFFORTS = {"minimal", "low", "medium", "high", "xhigh", "extra high", "maximum", "max", "none", "thinking", "reasoning", "fast", "standard", "api default"}


def fetch_models(api_key: str) -> tuple[list[dict[str, Any]], Any]:
    """Download every page of Artificial Analysis' live free-tier model catalog."""
    models: list[dict[str, Any]] = []
    page = 1
    version: Any = None
    while True:
        request = Request(
            f"{API_URL}?{urlencode({'page': page})}",
            headers={"x-api-key": api_key, "Accept": "application/json"},
        )
        try:
            with urlopen(request, timeout=30) as response:
                payload = json.load(response)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise RuntimeError(f"Artificial Analysis API returned HTTP {exc.code}: {detail}") from exc
        except URLError as exc:
            raise RuntimeError(f"Could not reach Artificial Analysis: {exc.reason}") from exc
        models.extend(payload.get("data", []))
        version = payload.get("intelligence_index_version", version)
        pagination = payload.get("pagination", {})
        if not pagination.get("has_more"):
            return models, version
        page += 1


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def effort_and_family(name: str) -> tuple[str | None, str]:
    """Split a trailing parenthesized effort label from a displayed model name."""
    match = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", name)
    if not match:
        return None, name
    effort = match.group(2).strip()
    if normalize(effort) not in {normalize(value) for value in EFFORTS}:
        return None, name
    return effort, match.group(1).strip()


def search_models(query: str, models: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    """Rank current models by fuzzy similarity to their name, slug, and family."""
    needle = normalize(query)
    if not needle:
        return []
    ranked = []
    for model in models:
        name = str(model.get("name", ""))
        slug = str(model.get("slug", ""))
        _, family = effort_and_family(name)
        choices = [normalize(name), normalize(slug), normalize(family)]
        score = max(difflib.SequenceMatcher(None, needle, choice).ratio() for choice in choices)
        if any(choice.startswith(needle) or needle in choice for choice in choices):
            score = max(score, 0.9)
        ranked.append((score, model))
    ranked.sort(key=lambda item: (-item[0], str(item[1].get("name", "")).lower()))
    return [model for score, model in ranked[:limit] if score >= 0.35]


def select_model(query: str, models: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    matches = search_models(query, models)
    if not matches:
        raise RuntimeError(f"No models matched {query!r}. Try a shorter or different name.")

    best = matches[0]
    _, family = effort_and_family(str(best.get("name", "")))
    family = family or str(best.get("name", ""))

    def rows_for_family(selected_family: str) -> list[dict[str, Any]]:
        key = normalize(selected_family)
        return [m for m in models if normalize(effort_and_family(str(m.get("name", "")))[1]) == key]

    selected = rows_for_family(family)
    # Ask only when the top hits represent distinct model families.
    distinct = []
    for model in matches:
        _, candidate = effort_and_family(str(model.get("name", "")))
        candidate = candidate or str(model.get("name", ""))
        if normalize(candidate) not in [normalize(item) for item in distinct]:
            distinct.append(candidate)
    if len(distinct) > 1:
        print("Possible models:", file=sys.stderr)
        for i, candidate in enumerate(distinct, 1):
            print(f"  {i}. {candidate}", file=sys.stderr)
        choice = input("Choose a number, or press Enter for the best match: ").strip()
        if choice:
            try:
                family = distinct[int(choice) - 1]
            except (ValueError, IndexError) as exc:
                raise RuntimeError("Invalid model selection.") from exc
            selected = rows_for_family(family)
    return family, selected or [best]


def make_result(family: str, models: list[dict[str, Any]], version: Any) -> dict[str, Any]:
    variants = []
    for model in models:
        effort, _ = effort_and_family(str(model.get("name", "")))
        variants.append({
            "name": model.get("name"),
            "reasoning_effort": effort,
            "intelligence_index": model.get("evaluations", {}).get(INDEX_KEY),
            "slug": model.get("slug"),
        })
    variants.sort(key=lambda item: (item["reasoning_effort"] is not None, str(item["reasoning_effort"] or "").lower()))
    return {"model": family, "intelligence_index_version": version, "variants": variants}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", nargs="?", help="Model name or partial/fuzzy name")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()
    api_key = os.environ.get("ARTIFICIAL_ANALYSIS_API_KEY")
    if not api_key:
        print("Set ARTIFICIAL_ANALYSIS_API_KEY to an Artificial Analysis API key.", file=sys.stderr)
        return 2
    try:
        models, version = fetch_models(api_key)
        query = args.model
        while not query:
            query = input("Search Artificial Analysis models (name or partial name): ").strip()
            if not query:
                print("Enter at least one character.", file=sys.stderr)
        family, selected = select_model(query, models)
        result = make_result(family, selected, version)
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['model']} — Artificial Analysis Intelligence Index v{version}")
        for variant in result["variants"]:
            effort = variant["reasoning_effort"] or "default"
            score = variant["intelligence_index"]
            print(f"  {effort}: {score if score is not None else 'N/A'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
