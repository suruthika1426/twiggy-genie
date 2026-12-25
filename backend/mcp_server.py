import os
from contextlib import contextmanager
from typing import Optional
from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.settings import AuthSettings

import orders
from auth import User, Token, hash_token
from cart import add_item, cart_summary, check_dish
from database import engine, Dish, Restaurant
from datetime import datetime

BASE_URL = os.environ.get("RENDER_EXTERNAL_URL", "http://127.0.0.1:8000")
RESOURCE = BASE_URL + "/mcp"

class Verifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        with Session(engine) as db:
            row = db.get(Token, hash_token(token))
            if not row or row.expires_at < datetime.now():
                return None
            return AccessToken(token=token, client_id=str(row.user_id),
                               scopes=[], resource=RESOURCE)

mcp = MCPServer("Twiggy", token_verifier=Verifier(),
                auth=AuthSettings(issuer_url=BASE_URL, resource_server_url=RESOURCE,
                                  validate_token_resource=True))

class RestaurantOut(BaseModel):
    id: str
    name: str
    rating: float
    eta_minutes: int

class DishOut(BaseModel):
    id: str
    name: str
    price: float
    veg_type: str
    spice_level: float
    allergens: list[str]
    allowed: bool

class CartLine(BaseModel):
    dish_id: str
    name: str
    price: float
    quantity: int

class CartOut(BaseModel):
    items: list[CartLine]
    total: float

class PreviewOut(CartOut):
    confirmation_id: str
    eta_minutes: int
    warnings: list[str]

class OrderOut(CartOut):
    order_id: str
    status: str
    eta_minutes: int

@contextmanager
def session():
    try:
        with Session(engine) as db:
            yield db, db.get(User, int(get_access_token().client_id))
    except HTTPException as e:
        raise ToolError(e.detail)

def is_allowed(user, dish, restaurant):
    try:
        check_dish(user, dish, restaurant)
        return True
    except HTTPException:
        return False

@mcp.tool()
def search_restaurants(cuisine: Optional[str] = None, max_price: Optional[float] = None,
                       min_rating: float = 0, max_eta: Optional[int] = None) -> list[RestaurantOut]:
    """Find open restaurants in the user's city that have dishes the user can eat."""
    with session() as (db, user):
        found = []
        query = db.query(Restaurant).filter(Restaurant.city.ilike(user.city),
                                            Restaurant.is_open, Restaurant.rating >= min_rating)
        for r in query:
            if cuisine and cuisine.lower() not in str(r.cuisine).lower():
                continue
            dishes = [d for d in db.query(Dish).filter_by(restaurant_id=r.id)
                      if is_allowed(user, d, r) and (max_price is None or d.price <= max_price)]
            if not dishes:
                continue
            eta = round(min(d.prep_minutes for d in dishes) + orders.travel_minutes(db, user, r))
            if max_eta is None or eta <= max_eta:
                found.append(RestaurantOut(id=r.id, name=r.name, rating=r.rating, eta_minutes=eta))
        return sorted(found, key=lambda x: -x.rating)[:10]

@mcp.tool()
def get_menu(restaurant_id: str) -> list[DishOut]:
    """Menu of a restaurant. Only order dishes where allowed is true."""
    with session() as (db, user):
        r = db.get(Restaurant, restaurant_id)
        if not r:
            raise ToolError("Restaurant not found")
        return [DishOut(id=d.id, name=d.name, price=d.price, veg_type=d.veg_type,
                        spice_level=d.spice_level, allergens=d.allergens,
                        allowed=is_allowed(user, d, r))
                for d in db.query(Dish).filter_by(restaurant_id=r.id)]

@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> CartOut:
    """Add a dish. Use a negative quantity to reduce or remove."""
    if quantity == 0 or abs(quantity) > 20:
        raise ToolError("Quantity must be between -20 and 20, not 0")
    with session() as (db, user):
        return add_item(db, user, dish_id, quantity)

@mcp.tool()
def view_cart() -> CartOut:
    """Show the cart."""
    with session() as (db, user):
        return cart_summary(db, user)

@mcp.tool()
def preview_order() -> PreviewOut:
    """Preview the order. Show it to the user and ask for yes before place_order."""
    with session() as (db, user):
        return orders.preview_order(user=user)

@mcp.tool()
def place_order(confirmation_id: str, confirm_large: bool = False) -> OrderOut:
    """Place the order only after the user says yes to the preview."""
    with session() as (db, user):
        data = orders.PlaceOrder(confirmation_id=confirmation_id, confirm_large=confirm_large)
        return orders.place_order(data, user=user)

@mcp.tool()
def track_order(order_id: str) -> OrderOut:
    """Current status of an order."""
    with session() as (db, user):
        return orders.track_order(order_id, user=user)

@mcp.tool()
def cancel_order(order_id: str) -> OrderOut:
    """Cancel an order that is still PLACED or ACCEPTED."""
    with session() as (db, user):
        return orders.cancel_order(order_id, user=user)