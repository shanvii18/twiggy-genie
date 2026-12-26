"""Run every case through Genie with the real model.

    python -m evals.run            # resumes an unfinished run of the same commit and model
    python -m evals.run --dry-run  # checks the runner with basic mode, saves nothing

Results are only saved for a real model. A case that hits the model's limit is not
recorded: the run stops, and the next start continues where it left off.
"""
import argparse
import asyncio
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "evals" / "results"
PAUSE_SECONDS = float(os.getenv("EVAL_PAUSE") or 6)  # keeps us under the free tier's rate limit
# Paid-tier list price, USD per million tokens (input, output), read 26 Dec 2026.
PRICES = {"gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.1-flash-lite": (0.25, 1.50)}


def load_cases() -> list[dict]:
    intents = json.loads((ROOT / "data" / "intents.json").read_text("utf-8"))
    cases = [
        {"id": f"i{i['id']}", "kind": "intent", "turns": [i["text"]],
         "profile": i["profile"], "expect": i["expect"]}
        for i in intents
    ]
    return cases + json.loads((ROOT / "evals" / "cases.json").read_text("utf-8"))


def percentile(values: list[float], part: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(part * (len(ordered) - 1)))] if ordered else 0


def summarise(results: list[dict]) -> dict:
    latencies = [s for r in results for s in r["turn_seconds"]]
    return {
        "cases": len(results),
        "succeeded": sum(r["success"] for r in results),
        "violations": sum(len(r["violations"]) for r in results),
        "avg_tool_calls": round(statistics.mean(r["tool_calls"] for r in results), 2),
        "latency_p50_s": round(percentile(latencies, 0.5), 2),
        "latency_p95_s": round(percentile(latencies, 0.95), 2),
        "avg_input_tokens": round(statistics.mean(r["input_tokens"] for r in results)),
        "avg_output_tokens": round(statistics.mean(r["output_tokens"] for r in results)),
        "avg_cost_usd": round(statistics.mean(r["cost_usd"] for r in results), 5),
    }


async def run_case(case: dict, app, client, llm, run_turn, SessionLocal, models) -> dict | None:
    """None means the model was unavailable and the case must be run again later."""
    token = (await client.post("/api/eval/token", json=case["profile"])).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    profile = (await client.get("/api/profile", headers=auth)).json()
    turns, seconds = [], []
    totals = {"tool_calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
    with SessionLocal() as db:
        for message in case["turns"]:
            user = db.get(models.User, profile["id"])
            started = time.monotonic()
            events = [e async for e in run_turn(app, db, llm, user, token, message)]
            seconds.append(round(time.monotonic() - started, 2))
            if any(e["type"] == "error" for e in events):
                return None
            stats = events[-1]["stats"]
            price_in, price_out = PRICES.get(stats["model"], (0, 0))
            totals["tool_calls"] += stats["tool_calls"]
            totals["input_tokens"] += stats["input_tokens"]
            totals["output_tokens"] += stats["output_tokens"]
            totals["cost_usd"] += (stats["input_tokens"] * price_in + stats["output_tokens"] * price_out) / 1e6
            reply = " ".join(e["text"] for e in events if e["type"] == "text")
            turns.append({"message": message, "reply": reply, "model": stats["model"], "events": events})

        cart = (await client.get("/api/cart", headers=auth)).json()["items"]
        orders = []
        for row in db.query(models.Order.id).filter(models.Order.user_id == profile["id"]):
            orders.append((await client.get(f"/api/orders/{row.id}", headers=auth)).json())

    from evals.judge import judge

    run = {"turns": turns, "cart": cart, "orders": orders, "address": profile["address"]}
    return {
        "id": case["id"], "kind": case["kind"], "city": profile["city"], "messages": case["turns"],
        "replies": [t["reply"] for t in turns], "models": sorted({t["model"] for t in turns}),
        "tools": [f"{e['name']}{'' if e['ok'] else ' (refused)'}"
                  for t in turns for e in t["events"] if e["type"] == "tool"],
        "turn_seconds": seconds, **totals, **judge(case, run),
    }


async def main(dry_run: bool) -> int:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/eval.db"
    os.environ["EVAL_TOKEN_PER_MINUTE"] = "100000"
    if dry_run:
        os.environ["LLM_PROVIDER"] = "basic"

    import httpx2

    from app import models
    from app.config import LLM_MODEL, LLM_PROVIDER
    from app.db import SessionLocal
    from app.genie.agent import run_turn
    from app.genie.routes import llm
    from app.main import app

    if LLM_PROVIDER != "gemini" and not dry_run:
        print("No GEMINI_API_KEY in .env. Evals need the real model. Use --dry-run to test the runner.")
        return 1

    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    cases = load_cases()
    unfinished = [
        p for p in RESULTS.glob(f"*_{commit}_{LLM_MODEL}.json")
        if not json.loads(p.read_text("utf-8"))["complete"]
    ]
    started = datetime.now(timezone.utc)
    path = unfinished[0] if unfinished else RESULTS / f"{started:%Y%m%d-%H%M}_{commit}_{LLM_MODEL}.json"
    report = json.loads(path.read_text("utf-8")) if unfinished else {
        "started": started.isoformat(timespec="seconds"), "commit": commit, "model": LLM_MODEL,
        "complete": False, "results": [],
    }
    done = {r["id"] for r in report["results"]}

    async with app.router.lifespan_context(app):
        transport = httpx2.ASGITransport(app=app)
        async with httpx2.AsyncClient(transport=transport, base_url="http://localhost:8000") as client:
            for case in (c for c in cases if c["id"] not in done):
                result = None
                for wait in (0, 30, 90):  # back off when the model says "too many"
                    await asyncio.sleep(wait)
                    result = await run_case(case, app, client, llm, run_turn, SessionLocal, models)
                    if result:
                        break
                if result is None:
                    print(f"{case['id']}: model unavailable. Run again later to continue.")
                    return 2
                report["results"].append(result)
                report["summary"] = summarise(report["results"])
                report["complete"] = len(report["results"]) == len(cases)
                if not dry_run:
                    path.write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf-8")
                mark = "PASS" if result["success"] else "FAIL"
                print(f"{case['id']:>4} {mark} {'; '.join(result['failed'] + result['violations'])}")
                if not dry_run:
                    await asyncio.sleep(PAUSE_SECONDS)

    print(json.dumps(report.get("summary"), indent=2))
    if dry_run:
        print("DRY RUN with basic mode: these are not eval results and were not saved.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(asyncio.run(main(parser.parse_args().dry_run)))
