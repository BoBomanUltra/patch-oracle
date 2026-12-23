"""The web app: python -m uvicorn patch_oracle.api:app"""

import logging
import threading
import time
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

from cachetools import TTLCache
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse

from patch_oracle import config
from patch_oracle.answer import AnswerError, answer_question
from patch_oracle.schemas import AskRequest, AskResponse, Source
from patch_oracle.search import search
from patch_oracle.store import get_collection

app = FastAPI(title="Patch Oracle")
cache = TTLCache(maxsize=500, ttl=config.CACHE_TTL_SECONDS)
lock = threading.Lock()
logger = logging.getLogger("uvicorn.error")


class RateLimiter:
    """Every uncached answer costs money, so limit each visitor and the whole day."""

    def __init__(self, per_minute, per_day):
        self.per_minute, self.per_day = per_minute, per_day
        self.reset()

    def reset(self):
        self.recent = defaultdict(deque)
        self.today = deque()

    def allow(self, who, now=None):
        now = time.monotonic() if now is None else now
        mine = self.recent[who]
        while mine and now - mine[0] > 60:
            mine.popleft()
        while self.today and now - self.today[0] > 86400:
            self.today.popleft()
        if len(mine) >= self.per_minute or len(self.today) >= self.per_day:
            return False
        mine.append(now)
        self.today.append(now)
        return True


limiter = RateLimiter(config.ASKS_PER_MINUTE, config.ASKS_PER_DAY)


@lru_cache
def collection():
    return get_collection()


def claude_client():
    """None means answer.py makes a real client. Tests swap in a fake one."""
    return None


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health(db=Depends(collection)):
    count = db.count()
    if count == 0:
        raise HTTPException(503, "No patch notes stored. Run the pipeline first.")
    return {"status": "ok", "changes": count}


@app.get("/search")
def search_changes(
    q: str = Query(min_length=3, max_length=300),
    k: int = Query(default=config.TOP_K, ge=1, le=20),
    db=Depends(collection),
) -> list[Source]:
    return search(db, q, k)


@app.get("/patches/{version}")
def one_patch(version: str, db=Depends(collection)):
    found = db.get(where={"patch": version}, include=["documents", "metadatas"])
    if not found["ids"]:
        raise HTTPException(404, f"No patch {version}")
    return {
        "patch": version,
        "released": found["metadatas"][0]["released"],
        "url": found["metadatas"][0]["url"],
        "changes": [
            {"text": doc, "tag": meta.get("tag") or None}
            for doc, meta in zip(found["documents"], found["metadatas"])
        ],
    }


@app.post("/ask")
def ask(
    body: AskRequest,
    request: Request,
    db=Depends(collection),
    client=Depends(claude_client),
) -> AskResponse:
    question = " ".join(body.question.split())
    key = question.lower().rstrip("?!. ")
    with lock:
        if key in cache:
            return cache[key].model_copy(update={"cached": True})
        if not limiter.allow(request.client.host if request.client else "unknown"):
            raise HTTPException(429, "Too many questions. Try again in a minute.")
    try:
        response = answer_question(question, search(db, question), client)
    except AnswerError as exc:
        logger.error("No answer: %s", exc)  # the visitor only sees a short message
        raise HTTPException(503, "Couldn't get an answer right now. Try again.") from exc
    with lock:
        cache[key] = response
    return response
