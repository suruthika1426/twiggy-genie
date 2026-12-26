from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import Session
from auth import User, current_user
from database import Base, engine, Dish, Restaurant

router = APIRouter()

class CartItem(Base):
    __tablename__ = "cart_items"
    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    dish_id = Column(String, ForeignKey("dishes.id"), primary_key=True)
    quantity = Column(Integer)

Base.metadata.create_all(engine)

class AddItem(BaseModel):
    dish_id: str
    quantity: int = Field(1, ge=1, le=20)

def check_dish(user, dish, restaurant):
    if not restaurant.is_open:
        raise HTTPException(400, "Restaurant is closed")
    bad = ({a.strip().lower().replace(" ", "_").rstrip("s") for a in user.allergens}
           & {a.strip().lower().replace(" ", "_").rstrip("s") for a in dish.allergens})
    if bad:
        raise HTTPException(400, f"Contains your allergen: {', '.join(bad)}")
    allowed = {
        "veg": dish.veg_type == "veg",
        "jain": dish.veg_type == "veg" and dish.jain_friendly,
        "eggetarian": dish.veg_type in ("veg", "egg"),
        "nonveg": True,
    }
    if not allowed[user.diet]:
        raise HTTPException(400, f"Dish does not match your {user.diet} diet")

def cart_summary(db, user):
    items, total = [], 0
    for row in db.query(CartItem).filter_by(user_id=user.id):
        dish = db.get(Dish, row.dish_id)
        total += dish.price * row.quantity
        items.append({"dish_id": dish.id, "name": dish.name,
                      "price": dish.price, "quantity": row.quantity})
    return {"items": items, "total": total}

def add_item(db, user, dish_id, quantity):
    dish = db.get(Dish, dish_id)
    if not dish:
        raise HTTPException(404, "Dish not found")
    item = db.get(CartItem, (user.id, dish_id))
    if quantity < 0:
        if not item:
            raise HTTPException(400, "Dish is not in the cart")
        item.quantity += quantity
        if item.quantity <= 0:
            db.delete(item)
    else:
        check_dish(user, dish, db.get(Restaurant, dish.restaurant_id))
        for row in db.query(CartItem).filter_by(user_id=user.id):
            if db.get(Dish, row.dish_id).restaurant_id != dish.restaurant_id:
                raise HTTPException(400, "Cart has another restaurant. Clear it first")
        if item:
            item.quantity += quantity
        else:
            db.add(CartItem(user_id=user.id, dish_id=dish_id, quantity=quantity))
    db.commit()
    return cart_summary(db, user)

@router.post("/cart/add")
def add_to_cart(data: AddItem, user: User = Depends(current_user)):
    with Session(engine) as db:
        return add_item(db, user, data.dish_id, data.quantity)

@router.get("/cart")
def view_cart(user: User = Depends(current_user)):
    with Session(engine) as db:
        return cart_summary(db, user)

@router.delete("/cart")
def clear_cart(user: User = Depends(current_user)):
    with Session(engine) as db:
        db.query(CartItem).filter_by(user_id=user.id).delete()
        db.commit()
        return cart_summary(db, user)