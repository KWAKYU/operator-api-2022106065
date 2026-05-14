import uuid
import time
import logging
import json
from datetime import datetime
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from tenacity import retry, stop_after_attempt, wait_exponential
from pydantic import BaseModel
from typing import List

# ── Structured Logging (JSON) ────────────────────────────────────────────────
class JsonFormatter(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "time": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
        })

handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger = logging.getLogger("api")
logger.addHandler(handler)
logger.setLevel(logging.INFO)

# ── Rate Limit ───────────────────────────────────────────────────────────────
limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="Operator API", version="1.0.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── Idempotency Key 미들웨어 ──────────────────────────────────────────────────
idempotency_store: dict = {}

@app.middleware("http")
async def idempotency_middleware(request: Request, call_next):
    idem_key = request.headers.get("Idempotency-Key")
    if idem_key:
        if idem_key in idempotency_store:
            logger.info(f"Idempotency hit: {idem_key}")
            cached = idempotency_store[idem_key]
            return JSONResponse(content=cached, headers={"X-Idempotent-Replayed": "true"})
    response = await call_next(request)
    return response

# ── Retry + Exponential Backoff (tenacity) ───────────────────────────────────
call_count = {"n": 0}

@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
def unstable_external_call():
    call_count["n"] += 1
    if call_count["n"] < 3:
        logger.info(f"External call attempt {call_count['n']} — failing")
        raise ConnectionError("Simulated failure")
    call_count["n"] = 0
    logger.info("External call succeeded")
    return "success"

# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/hello")
@limiter.limit("10/minute")
async def hello(request: Request):
    logger.info("GET /hello called")
    return {"message": "안녕하세요!", "status": "ok"}


@app.get("/retry-demo")
async def retry_demo():
    result = unstable_external_call()
    return {"result": result, "message": "Retry + backoff 성공!"}


class Item(BaseModel):
    id: str
    text: str

@app.post("/batch")
@limiter.limit("5/minute")
async def batch_endpoint(request: Request, items: List[Item]):
    logger.info(f"Batch request: {len(items)} items")
    results = [{"id": item.id, "echo": item.text, "processed": True} for item in items]
    return {"count": len(results), "results": results}


@app.post("/idempotent-action")
async def idempotent_action(request: Request, body: dict = None):
    idem_key = request.headers.get("Idempotency-Key")
    if not idem_key:
        raise HTTPException(status_code=400, detail="Idempotency-Key 헤더가 필요합니다")
    result = {"action": "completed", "key": idem_key, "timestamp": datetime.utcnow().isoformat()}
    idempotency_store[idem_key] = result
    logger.info(f"Idempotent action stored: {idem_key}")
    return result
