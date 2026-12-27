from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from app.api import auth_routes, chat_routes, commerce_routes, eval_routes, order_routes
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
app.include_router(chat_routes.router)

# MCP lives at exactly /mcp (no redirect to /mcp/), for Claude Desktop, Cursor, Inspector and tests.
app.router.routes.append(Route("/mcp", endpoint=mcp_handler))


@app.exception_handler(TwiggyError)
def handle_twiggy_error(request: Request, exc: TwiggyError):
    """Turn a business-rule refusal into a clear JSON reply instead of a crash."""
    status = 404 if exc.code.endswith("NOT_FOUND") else 400
    return JSONResponse(status_code=status, content={"error": exc.to_dict()})


@app.api_route("/health", methods=["GET", "HEAD"])      # uptime monitors often send HEAD ("are you there?")
def health():
    return {"status": "ok"}


# The website (built by `npm run build`). Added last, so /api, /mcp and /docs always win.
WEBSITE = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if WEBSITE.exists():
    app.mount("/", StaticFiles(directory=WEBSITE, html=True))
