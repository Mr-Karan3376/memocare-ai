"""Automated Red-Hat Security, Map-Header, CSV-ML & Edge-Case Test Suite for MemoCare AI v2.0 (Project #27)."""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
CAREGIVER_PIN = "2026"


def req(path, method="GET", body=None, headers=None):
    hdrs = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    r = urllib.request.Request(f"{BASE}{path}", data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            lower_hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, lower_hdrs, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, {}, json.loads(raw)
        except Exception:
            return e.code, {}, raw[:160]


# 1. Health + Map-Safe Referrer Header + CSV-Loaded Model Metrics
st, hdrs, res = req("/api/health")
assert st == 200 and hdrs.get("x-frame-options") == "DENY" and hdrs.get("x-content-type-options") == "nosniff"
assert hdrs.get("referrer-policy") == "strict-origin-when-cross-origin", f"Expected map-safe Referrer-Policy, got {hdrs.get('referrer-policy')}"
assert res["model_metrics"]["dataset_source"] == "csv:adaptive_training.csv" and res["model_metrics"]["holdout_accuracy_pct"] >= 90.0
print(f"[PASS] 1. Health, Map-Safe Referrer & CSV-ML -> Acc={res['model_metrics']['holdout_accuracy_pct']}%, F1={res['model_metrics']['holdout_macro_f1']}")

# 2. Valid Adaptive ML Game Submission (High score -> scales difficulty)
st, _, res = req("/api/games/submit", "POST", {
    "game_type": "card_match", "difficulty": "easy", "score_pct": 95, "errors": 0, "reaction_time_sec": 3.8, "items_total": 6
})
assert st == 200 and res["evaluation"]["next_difficulty"] == "medium"
print(f"[PASS] 2. Adaptive ML Upgrade -> easy + 95% => next_difficulty={res['evaluation']['next_difficulty']}, score={res['evaluation']['cognitive_score']}")

# 3. Cognitive Dip Detection (Low accuracy -> triggers caregiver dip alert)
st, _, res = req("/api/games/submit", "POST", {
    "game_type": "sequence_recall", "difficulty": "medium", "score_pct": 35, "errors": 4, "reaction_time_sec": 15.0, "items_total": 5
})
assert st == 200 and res["evaluation"]["dip_detected"] is True and res["evaluation"]["next_difficulty"] == "easy"
print(f"[PASS] 3. Cognitive Dip & Gentle Step-Down -> dip={res['evaluation']['dip_detected']}, next={res['evaluation']['next_difficulty']}")

# 4. Adversarial NaN / Out-of-Bounds / SQLi Rejection (expect 400, NEVER 500)
for label, payload in [
    ("NaN score", {"game_type": "card_match", "difficulty": "easy", "score_pct": "NaN", "reaction_time_sec": 4}),
    ("Score > 100", {"game_type": "card_match", "difficulty": "easy", "score_pct": 150, "reaction_time_sec": 4}),
    ("SQLi game_type", {"game_type": "'; DROP TABLE game_sessions; --", "difficulty": "easy", "score_pct": 80, "reaction_time_sec": 4}),
    ("Invalid GPS lat", {"lat": 120.5, "lng": 79.1}),
    ("NaN GPS lng", {"lat": 18.4, "lng": "Infinity"}),
]:
    path = "/api/location/check" if "lat" in payload else "/api/games/submit"
    st, _, _ = req(path, "POST", payload)
    assert st == 400, f"Expected 400 for {label}, got {st}"
print("[PASS] 4. All 5 Adversarial/NaN/SQLi/GPS Payloads cleanly rejected with HTTP 400")

# 5. Geofence Safe vs Breach + Google Maps Route-Home URL
st, _, safe_res = req("/api/location/check", "POST", {"lat": 18.4390, "lng": 79.1290})
st2, _, breach_res = req("/api/location/check", "POST", {"lat": 18.4500, "lng": 79.1400})
assert st == 200 and safe_res["breached"] is False
assert st2 == 200 and breach_res["breached"] is True and "google.com/maps/dir" in breach_res["google_maps_route_url"]
print(f"[PASS] 5. Geofence & Google Maps Route-Home -> inside={safe_res['distance_m']}m, breach={breach_res['distance_m']}m")

# 6. Unauthenticated Caregiver Edit Blocked (expect 401)
st, _, _ = req("/api/reminders", "POST", {"title": "Unauthorized Edit", "time_label": "10:00 AM"})
assert st == 401
print("[PASS] 6. Unauthenticated Caregiver Reminder Creation blocked with HTTP 401")

# 7. Clean Reset with Valid Caregiver PIN
st, _, res = req("/api/demo/reset", "POST", headers={"X-Caregiver-Pin": CAREGIVER_PIN})
assert st == 200 and res["status"] == "reset_complete"
print("[PASS] 7. Authorized Caregiver PIN accepted & Demo Reset clean")

# 8. Caregiver PIN Brute-Force Lockout (5x401 -> 6th returns 429)
codes = []
for i in range(6):
    c, _, _ = req("/api/caregiver/verify-pin", "POST", {"pin": f"999{i}"})
    codes.append(c)
assert codes[-1] == 429, f"Expected 429 on 6th wrong PIN, got {codes}"
print(f"[PASS] 8. Caregiver PIN Brute-Force Lockout -> {codes} (all 8 Red-Hat suites PASSED!)")
