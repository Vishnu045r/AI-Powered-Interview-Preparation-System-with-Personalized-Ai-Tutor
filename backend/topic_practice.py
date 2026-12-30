"""Opt-in practice. No learner records, executable content or network calls."""
from collections import Counter
from functools import lru_cache
import json
import csv
import math
from pathlib import Path
import re

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

MODEL = Path(__file__).resolve().parents[1] / "datasets/processed/topics.json"


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(default="", max_length=400)
    topic: str = Field(default="", max_length=60)
    index: int = Field(default=0, ge=0, le=100)
    choice: int | None = Field(default=None, ge=0, le=12)


def features(text):
    for token in re.findall(r"[a-z0-9_]+", text.casefold()):
        if len(token) < 2:
            continue
        yield token
        for i in range(len(token)-2):
            yield "#" + token[i:i+3]


def rank(model, query):
    terms = Counter(features(query))
    vec = {k: (1 + math.log(n))*model["idf"][k] for k,n in terms.items() if k in model["idf"]}
    norm = math.sqrt(sum(v*v for v in vec.values()))
    if not norm:
        return []
    scores = model["bias"].copy()
    for term, value in vec.items():
        for i, weight in enumerate(model["weights"][term]):
            scores[i] += weight * value / norm
    return [model["labels"][i] for i in sorted(range(len(scores)), key=scores.__getitem__, reverse=True)]


@lru_cache(maxsize=1)
def load(path, modified, manifest, reviewed):
    with manifest.open(encoding="utf-8-sig") as f:
        row = next((r for r in csv.DictReader(f) if r["name"]=="CodePrep"), None)
    if not row or row["status"] != "PRACTICE":
        raise ValueError("Practice scope missing")
    model = json.loads(path.read_bytes())
    if (model["sha256"] != row["sha256"] or model["schema"] != 1
            or set(model["labels"]) != set(model["cards"])):
        raise ValueError("Invalid topic artifact")
    return model


def respond(req):
    try:
        manifest = MODEL.parents[1]/"dataset_manifest.csv"
        model = load(MODEL, MODEL.stat().st_mtime_ns, manifest, manifest.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError, TypeError):
        raise HTTPException(503, "Topic practice is unavailable. You can still practice stacks and queues.")
    if not req.topic:
        return dict(topics=model["labels"], suggestions=rank(model, req.query)[:3])
    cards = model["cards"].get(req.topic, [])
    if req.index >= len(cards):
        raise HTTPException(422, "Unknown question")
    card = cards[req.index]
    result = dict(prompt=card["prompt"], options=card["options"], count=len(cards))
    if req.choice is not None:
        if req.choice >= len(card["options"]):
            raise HTTPException(422, "Unknown option")
        result.update(correct=req.choice == card["key"], answer=card["options"][card["key"]],
                      explanation=card["explanation"])
    return result
