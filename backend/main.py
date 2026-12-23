import json
from pathlib import Path
from fastapi import FastAPI
from auth import router
from cart import router as cart_router
from orders import router as order_router

app = FastAPI()
app.include_router(router)
app.include_router(cart_router)
app.include_router(order_router)

DATA = Path(__file__).parent.parent / "twiggy_genie_v1"

def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))

restaurants = load("restaurants.json")
dishes = load("dishes.json")

@app.get("/")
def home():
    return {"restaurants": len(restaurants), "dishes": len(dishes)}

@app.get("/restaurants")
def search_restaurants(city: str, min_rating: float = 0):
    result = []
    for r in restaurants:
        if (r["city"].lower() == city.lower()
                and r["rating"] >= min_rating
                and r["is_open"]):
            result.append(r)
    return {"count": len(result), "restaurants": result}

@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):
    menu = []
    for d in dishes:
        if d["restaurant_id"] == restaurant_id:
            menu.append(d)
    return {"count": len(menu), "dishes": menu}

