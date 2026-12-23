from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.routing import Route

from app.api import auth_routes, commerce_routes, eval_routes, order_routes
from app.mcp_server import mcp, mcp_asgi_handler
from app.seed import seed
from app.services.errors import TwiggyError

mcp_handler = mcp_asgi_handler()   # build the MCP endpoint once


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed()                                   # create tables + load the dataset if empty
    async with mcp.session_manager.run():    # start the MCP engine; it stops when the server stops
        yield                                # the server runs while we are "paused" here


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth_routes.router)
app.include_router(eval_routes.router)
app.include_router(commerce_routes.router)
app.include_router(order_routes.router)

# MCP lives at exactly /mcp (no redirect to /mcp/), for Claude Desktop, Cursor, Inspector and tests.
app.router.routes.append(Route("/mcp", endpoint=mcp_handler))


@app.exception_handler(TwiggyError)
def handle_twiggy_error(request: Request, exc: TwiggyError):
    """Turn a business-rule refusal into a clear JSON reply instead of a crash."""
    status = 404 if exc.code.endswith("NOT_FOUND") else 400
    return JSONResponse(status_code=status, content={"error": exc.to_dict()})


@app.get("/health")
def health():
    return {"status": "ok"}
