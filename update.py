from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
import json
import sys
from functools import partial
import frontier
import markets
import news

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "edition.json"


def update():
    old = json.loads(DATA.read_text()) if DATA.exists() else {}
    now = datetime.now(timezone.utc)
    jobs = {name: partial(markets.history, name) for name in markets.QUOTES}
    jobs.update(
        usage=frontier.usage,
        capability=frontier.capability,
        horizon=frontier.horizon,
        compute=frontier.compute,
    )
    jobs["wire"] = partial(news.collect, now, old.get("items", []))
    result = old.copy()
    failures = []
    with ThreadPoolExecutor(max_workers=7) as pool:
        futures = {pool.submit(job): key for key, job in jobs.items()}
        for future in as_completed(futures):
            key = futures[future]
            try:
                value = future.result()
                if key == "wire":
                    result["items"], result["feeds"] = value
                    result["press_time"] = now.isoformat()
                elif (
                    key in markets.QUOTES
                    and key in old
                    and old[key]["stamp"] > value["stamp"]
                ):
                    failures.append(key)
                else:
                    result[key] = value
            except Exception as exc:
                print(
                    f"Retaining prior {key}: {type(exc).__name__} {str(exc)[:105]}",
                    file=sys.stderr,
                )
                failures.append(key)
    if "wire" in failures:
        raise RuntimeError("No new wire. Retained previous edition.")
    result["cached"] = failures
    result["sections"] = news.curate(result["items"])
    return result
