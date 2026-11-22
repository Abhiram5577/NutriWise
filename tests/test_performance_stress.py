"""
Performance & Stress Test for ML Prediction and Recommendation Engine.
Executes concurrent synthetic loads to measure endpoint latency, throughput,
and p95 response time.
"""

import time
import concurrent.futures
from pathlib import Path
import sys

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

CONCURRENT_REQUESTS = 25
SAMPLE_PAYLOAD = {
    "health_profile": {
        "age": 34,
        "gender": "female",
        "height_cm": 165.0,
        "weight_kg": 60.0,
        "dietary_preference": "omnivore",
        "allergies": "dairy",
    },
    "food_diary_entries": [
        {
            "food_name": "Oatmeal with Almond Milk",
            "entry_date": "2026-11-10",
            "calories": 280,
            "iron_mg": 2.1,
            "calcium_mg": 150,
            "vitamin_d_mcg": 1.0,
            "vitamin_b12_mcg": 0.0,
            "folate_mcg": 35,
        }
    ],
    "symptoms": [
        {"symptom_name": "fatigue", "severity": "mild"},
        {"symptom_name": "hair_loss", "severity": "mild"},
    ],
    "target_date": "2026-11-10",
    "allow_zero_baseline": True,
}


def make_prediction_request():
    start = time.perf_counter()
    resp = client.post("/predict/demo", json=SAMPLE_PAYLOAD)
    duration = time.perf_counter() - start
    return resp.status_code, duration


def run_benchmark():
    print(f"--- Running Concurrent Stress Test ({CONCURRENT_REQUESTS} parallel requests) ---")
    start_total = time.perf_counter()
    latencies = []
    status_codes = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(make_prediction_request) for _ in range(CONCURRENT_REQUESTS)]
        for f in concurrent.futures.as_completed(futures):
            status, duration = f.result()
            status_codes.append(status)
            latencies.append(duration)

    total_time = time.perf_counter() - start_total
    avg_latency = sum(latencies) / len(latencies)
    sorted_latencies = sorted(latencies)
    p95_latency = sorted_latencies[int(len(sorted_latencies) * 0.95)]
    success_rate = (status_codes.count(200) / len(status_codes)) * 100

    print(f"Total Test Duration: {total_time:.2f} seconds")
    print(f"Total Requests: {len(status_codes)}")
    print(f"Successful (200 OK): {status_codes.count(200)} ({success_rate:.1f}%)")
    print(f"Average Latency: {avg_latency*1000:.1f} ms")
    print(f"p95 Latency: {p95_latency*1000:.1f} ms")

    assert success_rate == 100.0, "Benchmark failed: Some requests failed"
    print("✅ Performance benchmark passed with 100% success rate.")


if __name__ == "__main__":
    run_benchmark()

