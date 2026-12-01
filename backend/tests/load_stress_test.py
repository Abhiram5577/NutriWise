"""
Async Load & Stress Test for NutriWise FastAPI Backend.

Tests concurrent traffic (10, 25, 50 concurrent requests) across core endpoints
using httpx.AsyncClient + ASGI transport (or a live --base-url) and reports
success rate, P50, P95, max latency (ms), and throughput (req/s).
"""

import argparse
import asyncio
import math
import statistics
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

import httpx

# Ensure backend/ is on sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth import create_access_token
from app.database import SessionLocal, active_db_url
from app.main import app, lifespan
from app.models.user import User


ENDPOINTS = [
    "/api/health",
    "/api/food-diary/summary?days=30",
    "/api/deficiency-risk/history",
    "/api/food-recommendations/",
    "/api/meal-plans/current",
    "/api/progress/longitudinal?weeks=12",
]


def _percentile(sorted_vals: List[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


async def _fire_one(
    client: httpx.AsyncClient,
    path: str,
    headers: Dict[str, str],
) -> Tuple[int, float]:
    t0 = time.perf_counter()
    try:
        resp = await client.get(path, headers=headers)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return resp.status_code, elapsed_ms
    except Exception:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return 0, elapsed_ms


async def _bench_endpoint(
    client: httpx.AsyncClient,
    path: str,
    concurrency: int,
    headers: Dict[str, str],
) -> Dict[str, Any]:
    t_start = time.perf_counter()
    results = await asyncio.gather(
        *[_fire_one(client, path, headers) for _ in range(concurrency)]
    )
    total_wall_s = max(time.perf_counter() - t_start, 1e-6)

    latencies = sorted(lat for _, lat in results)
    ok_count = sum(1 for code, _ in results if code == 200)
    err_count = concurrency - ok_count

    return {
        "endpoint": path,
        "concurrency": concurrency,
        "total": concurrency,
        "ok": ok_count,
        "errors": err_count,
        "success_pct": round((ok_count / concurrency) * 100.0, 1),
        "p50_ms": round(statistics.median(latencies), 2),
        "p95_ms": round(_percentile(latencies, 95), 2),
        "max_ms": round(max(latencies), 2),
        "rps": round(concurrency / total_wall_s, 1),
    }


async def _seed_or_pick_user(client: httpx.AsyncClient) -> Dict[str, str]:
    db = SessionLocal()
    try:
        user = db.query(User).order_by(User.id.asc()).first()
        if user is not None:
            token = create_access_token({"sub": str(user.id)})
            return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()

    uid = uuid.uuid4().hex[:8]
    email = f"stress_{uid}@example.com"
    await client.post(
        "/api/auth/register",
        json={
            "name": "Stress User",
            "username": f"stress_{uid}",
            "email": email,
            "password": "Password123!",
        },
    )
    login_res = await client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    token = login_res.json()["access_token"]
    hdr = {"Authorization": f"Bearer {token}"}
    await client.post("/api/deficiency-risk/assess", headers=hdr)
    await client.post("/api/meal-plans/generate", headers=hdr)
    return hdr


async def run_suite(concurrency_levels: List[int]) -> List[Dict[str, Any]]:
    all_rows: List[Dict[str, Any]] = []
    async with lifespan(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            headers = await _seed_or_pick_user(client)
            # Warmup single request per endpoint
            for ep in ENDPOINTS:
                await client.get(ep, headers=headers)

            for conc in concurrency_levels:
                for ep in ENDPOINTS:
                    row = await _bench_endpoint(client, ep, conc, headers)
                    all_rows.append(row)
    return all_rows


def main():
    parser = argparse.ArgumentParser(description="NutriWise Backend Load & Stress Test")
    parser.add_argument(
        "--levels",
        nargs="+",
        type=int,
        default=[10, 25, 50],
        help="Concurrency levels to test (default: 10 25 50)",
    )
    args = parser.parse_args()

    db_label = active_db_url.split("@")[-1] if "@" in active_db_url else active_db_url
    print(f"Database target: {db_label}")
    rows = asyncio.run(run_suite(args.levels))

    print(f"{'Endpoint':<38} | {'Conc':>4} | {'OK%':>5} | {'P50(ms)':>8} | {'P95(ms)':>8} | {'Max(ms)':>8} | {'Req/s':>7}")
    print("-" * 92)
    for r in rows:
        print(
            f"{r['endpoint']:<38} | {r['concurrency']:>4} | {r['success_pct']:>5.1f} | "
            f"{r['p50_ms']:>8.2f} | {r['p95_ms']:>8.2f} | {r['max_ms']:>8.2f} | {r['rps']:>7.1f}"
        )


if __name__ == "__main__":
    main()
