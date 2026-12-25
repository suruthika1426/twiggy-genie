import os
from mcp.server.transport_security import TransportSecuritySettings
import json
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from starlette.routing import Mount
from auth import router
from cart import router as cart_router
from orders import router as order_router
from mcp_server import mcp
from agent import router as agent_router
from fastapi.responses import FileResponse

public = os.environ.get("RENDER_EXTERNAL_URL", "http://127.0.0.1:8000")
security = TransportSecuritySettings(
    allowed_hosts=[public.split("://")[1], "127.0.0.1:*", "localhost:*"],
    allowed_origins=[public])
mcp_app = mcp.streamable_http_app(stateless_http=True, json_response=True,
                                  transport_security=security)


@asynccontextmanager
async def lifespan(app):
    async with mcp.session_manager.run():
        yield

app = FastAPI(lifespan=lifespan)
app.include_router(router)
app.include_router(cart_router)
app.include_router(order_router)
app.include_router(agent_router)

DATA = Path(__file__).parent.parent / "twiggy_genie_v1"

def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

restaurants = load("restaurants.json")
dishes = load("dishes.json")

@app.get("/")
def home():
    return {"restaurants": len(restaurants), "dishes": len(dishes)}
@app.get("/genie")
def genie():
    return FileResponse(Path(__file__).parent / "index.html")

@app.get("/restaurants")
def search_restaurants(city: str, min_rating: float = 0):
    result = [r for r in restaurants
              if r["city"].lower() == city.lower()
              and r["rating"] >= min_rating and r["is_open"]]
    return {"count": len(result), "restaurants": result}

@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):
    menu = [d for d in dishes if d["restaurant_id"] == restaurant_id]
    return {"count": len(menu), "dishes": menu}

# keep this as the last line
app.router.routes.append(Mount("/", app=mcp_app))

