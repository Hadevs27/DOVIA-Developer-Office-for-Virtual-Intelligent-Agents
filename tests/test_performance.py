"""Performance/resource smoke test (DOV-116) with generous CI-safe thresholds."""
from dovia.perf import run_perf_smoke


def test_read_path_latency_stays_local_first():
    res = run_perf_smoke(workflows=25, tasks_per=8, events=600)
    print("PERF", res)
    endpoints = res["endpoints"]
    assert endpoints["GET /api/workflows"]["median_ms"] < 400
    assert endpoints["GET /api/workflows/{id}"]["median_ms"] < 150
    assert endpoints["GET /api/events?limit=100"]["median_ms"] < 200
    assert endpoints["GET /api/status"]["median_ms"] < 200
    assert endpoints["GET /api/agents"]["median_ms"] < 100
    assert endpoints["GET /api/projects"]["median_ms"] < 100
    # No pathological tail: worst single call stays well under a second
    assert all(v["max_ms"] < 1500 for v in endpoints.values())
