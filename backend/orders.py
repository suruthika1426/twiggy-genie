import math
import uuid
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, JSON
from sqlalchemy.orm import Session
from auth import User, current_user
from cart import CartItem, cart_summary, check_dish
from database import Base, engine, Dish, Restaurant

router = APIRouter()

class Confirmation(Base):
    __tablename__ = "confirmations"
    id = Column(String, primary_key=True)
    user_id = Column(Integer)
    items = Column(JSON)
    total = Column(Float)
    eta_minutes = Column(Integer)
    expires_at = Column(DateTime)

class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    user_id = Column(Integer)
    items = Column(JSON)
    total = Column(Float)
    eta_minutes = Column(Integer)
    created_at = Column(DateTime)
    cancelled = Column(Boolean, default=False)

Base.metadata.create_all(engine)

class PlaceOrder(BaseModel):
    confirmation_id: str
    confirm_large: bool = False

def travel_minutes(db, user, restaurant):
    lat, lng = user.lat, user.lng
    if lat is None or lng is None:
        nearby = db.query(Restaurant).filter(Restaurant.city.ilike(user.city)).all()
        if not nearby:
            raise HTTPException(400, "We do not deliver to your city")
        lat = sum(r.lat for r in nearby) / len(nearby)
        lng = sum(r.lng for r in nearby) / len(nearby)
    dy = (restaurant.lat - lat) * 111
    dx = (restaurant.lng - lng) * 111 * math.cos(math.radians(lat))
    return math.hypot(dx, dy) / 25 * 60

def checked_cart(db, user):
    cart = cart_summary(db, user)
    if not cart["items"]:
        raise HTTPException(400, "Cart is empty")
    eta = 0
    for item in cart["items"]:
        dish = db.get(Dish, item["dish_id"])
        restaurant = db.get(Restaurant, dish.restaurant_id)
        check_dish(user, dish, restaurant)
        if restaurant.city.lower() != user.city.lower():
            raise HTTPException(400, "Restaurant is in another city")
        eta = max(eta, dish.prep_minutes + travel_minutes(db, user, restaurant))
    return cart, round(eta)

def status(order):
    if order.cancelled:
        return "CANCELLED"
    minutes = (datetime.now() - order.created_at).total_seconds() / 60
    for limit, name in [(1, "PLACED"), (2, "ACCEPTED"), (4, "PREPARING"), (6, "OUT_FOR_DELIVERY")]:
        if minutes < limit:
            return name
    return "DELIVERED"

def order_info(order):
    return {"order_id": order.id, "status": status(order), "items": order.items,
            "total": order.total, "eta_minutes": order.eta_minutes}

def get_order(db, user, order_id):
    order = db.get(Order, order_id)
    if not order or order.user_id != user.id:
        raise HTTPException(404, "Order not found")
    return order

@router.post("/orders/preview")
def preview_order(user: User = Depends(current_user)):
    with Session(engine) as db:
        cart, eta = checked_cart(db, user)
        warnings = []
        if cart["total"] > user.budget:
            warnings.append(f"Total is above your budget of {user.budget}")
        if cart["total"] > 2000:
            warnings.append("Above 2000: please confirm again")
        confirmation = Confirmation(id=uuid.uuid4().hex, user_id=user.id,
                                    items=cart["items"], total=cart["total"], eta_minutes=eta,
                                    expires_at=datetime.now() + timedelta(minutes=5))
        db.add(confirmation)
        db.commit()
        return {"confirmation_id": confirmation.id, **cart,
                "eta_minutes": eta, "warnings": warnings}

@router.post("/orders/place")
def place_order(data: PlaceOrder, user: User = Depends(current_user)):
    with Session(engine) as db:
        c = db.get(Confirmation, data.confirmation_id)
        if not c or c.user_id != user.id or c.expires_at < datetime.now():
            raise HTTPException(400, "Invalid or expired confirmation id")
        cart, _ = checked_cart(db, user)
        if cart["items"] != c.items:
            raise HTTPException(400, "Cart changed. Preview again")
        if c.total > 2000 and not data.confirm_large:
            raise HTTPException(400, "Above 2000: confirm_large is required")
        order = Order(id=uuid.uuid4().hex[:8], user_id=user.id, items=c.items,
                      total=c.total, eta_minutes=c.eta_minutes, created_at=datetime.now())
        db.add(order)
        db.delete(c)
        db.query(CartItem).filter_by(user_id=user.id).delete()
        db.commit()
        return order_info(order)

@router.get("/orders/{order_id}")
def track_order(order_id: str, user: User = Depends(current_user)):
    with Session(engine) as db:
        return order_info(get_order(db, user, order_id))

@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, user: User = Depends(current_user)):
    with Session(engine) as db:
        order = get_order(db, user, order_id)
        if status(order) not in ("PLACED", "ACCEPTED"):
            raise HTTPException(400, "Too late to cancel")
        order.cancelled = True
        db.commit()
        return order_info(order)



