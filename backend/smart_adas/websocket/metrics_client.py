import httpx

METRICS_SERVER_URL = "http://localhost:8002/metrics/update"

async def push_metrics(payload: dict):
    """
    Push ADAS metrics into metrics_ws server
    SAFE: non-blocking, no dependency backflow
    """
    try:
        async with httpx.AsyncClient(timeout=0.5) as client:
            await client.post(METRICS_SERVER_URL, params=payload)
    except Exception:
        pass  # Silent fail – ADAS pipeline must never block
