from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.seed import seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()      # runs once when the server starts: create tables + load the dataset if empty
    yield       # the server runs while we are "paused" here


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}
