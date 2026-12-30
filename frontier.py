"""Independent measurements of AI adoption, capability and capital intensity."""

import csv
from io import StringIO, BytesIO
from zipfile import ZipFile
from datetime import date
import math
import json
import yaml
from news import fetch

USAGE = "https://dashboard.interconnects.ai/data/openrouter_usage.json"
METR = "https://metr.org/assets/benchmark_results_1_1.yaml"
EPOCH = "https://epoch.ai/data/frontier_ai_models.csv"


def usage():
    rows = json.loads(fetch(USAGE))["days"]
    data = [
        (
            r["date"],
            round(r["total_tokens"] / 1e12, 4),
        )
        for r in rows
        if r["total_tokens"] > 0
    ]
    if len(data) < 100:
        raise ValueError("Incomplete usage")
    return data[-365:]


ECI = "https://epoch.ai/data/benchmark_data.zip"


def capability():
    # Epoch AI, Capabilities & benchmarking (CC BY 4.0). Only read the score table.
    with ZipFile(BytesIO(fetch(ECI))) as archive:
        entry = archive.getinfo("epoch_capabilities_index/eci_scores.csv")
        if entry.file_size > 2000000:
            raise ValueError("Unexpected ECI table size")
        rows = csv.DictReader(StringIO(archive.read(entry).decode("utf-8-sig")))
        scores = {}
        for r in rows:
            if not r["eci"] or not r["date"]:
                continue
            day = date.fromisoformat(r["date"]).isoformat()
            score = float(r["eci"])
            if math.isfinite(score) and (day not in scores or score > scores[day][1]):
                scores[day] = (day, score, r["Display name"])
        return records(scores.values())


def horizon():
    source = yaml.safe_load(fetch(METR))
    by_model = []
    for model, record in source["results"].items():
        if not record["metrics"].get("is_sota"):
            continue
        metric = record["metrics"]["p50_horizon_length"]
        label = (
            model.replace("_inspect", "")
            .replace("_", " ")
            .title()
            .replace("Gpt ", "GPT ")
        )
        by_model.append(
            (
                str(record["release_date"]),
                metric["estimate"],
                label,
                metric["ci_low"],
                metric["ci_high"],
                record["metrics"].get("p80_horizon_length", {}).get("estimate"),
            )
        )
    return records(by_model)


def compute():
    rows = csv.DictReader(StringIO(fetch(EPOCH).decode("utf-8-sig")))
    return records(
        [
            (r["Publication date"], float(r["Training compute (FLOP)"]), r["Model"])
            for r in rows
            if r["Training compute (FLOP)"] and len(r["Publication date"]) == 10
        ]
    )


def records(rows):
    result = []
    for r in sorted(rows):
        if not result or result[-1][1] < r[1]:
            result.append(r)
    if len(result) < 3:
        raise ValueError("Insufficient records")
    return result
