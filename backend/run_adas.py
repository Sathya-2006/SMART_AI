# Send risk data to backend (non-blocking)
try:
    risk_payload = {
        "speed": speed,
        "collision_risk": collision_risk,
        "lane_departure": lane_departure,
        "driver_drowsiness": driver_drowsiness,
        "environment_risk": environment_risk,
        "v2v_risk": v2v_risk,
        "overall": overall
    }
    requests.post(
        "http://localhost:8080/adas/update",
        json={"data": risk_payload},
        timeout=0.1
    )
except Exception:
    pass  # Don't block pipeline on network errors