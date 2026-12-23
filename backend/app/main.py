from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api import auth_routes, commerce_routes, eval_routes, order_routes
from app.seed import seed
from app.services.errors import TwiggyError


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()      # runs once when the server starts: create tables + load the dataset if empty
    yield       # the server runs while we are "paused" here


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth_routes.router)
app.include_router(eval_routes.router)
app.include_router(commerce_routes.router)
app.include_router(order_routes.router)


@app.exception_handler(TwiggyError)
def handle_twiggy_error(request: Request, exc: TwiggyError):
    """Turn a business-rule refusal into a clear JSON reply instead of a crash."""
    status = 404 if exc.code.endswith("NOT_FOUND") else 400
    return JSONResponse(status_code=status, content={"error": exc.to_dict()})


@app.get("/health")
def health():
    return {"status": "ok"}
