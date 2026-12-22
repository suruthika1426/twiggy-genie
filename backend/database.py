import json
from pathlib import Path
from sqlalchemy import create_engine, Column, String, Float, Boolean, JSON
from sqlalchemy.orm import declarative_base, Session

ROOT = Path(__file__).parent.parent
engine = create_engine(f"sqlite:///{ROOT / 'backend' / 'twiggy.db'}")
Base = declarative_base()

class Restaurant(Base):
    __tablename__ = "restaurants"
    id = Column(String, primary_key=True)
    name = Column(String)
    city = Column(String)
    cuisine = Column(JSON)
    description = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    rating = Column(Float)
    open_hours = Column(JSON)
    is_open = Column(Boolean)
    price_band = Column(Float)

class Dish(Base):
    __tablename__ = "dishes"
    id = Column(String, primary_key=True)
    restaurant_id = Column(String)
    name = Column(String)
    veg_type = Column(String)
    jain_friendly = Column(Boolean)
    spice_level = Column(Float)
    allergens = Column(JSON)
    price = Column(Float)
    prep_minutes = Column(Float)
    rating = Column(Float)

def seed():
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for model, file in [(Restaurant, "restaurants.json"), (Dish, "dishes.json")]:
            text = (ROOT / "twiggy_genie_v1" / file).read_text(encoding="utf-8")
            for row in json.loads(text):
                db.merge(model(**{c.name: row[c.name] for c in model.__table__.columns}))
        db.commit()
        print("restaurants:", db.query(Restaurant).count())
        print("dishes:", db.query(Dish).count())

if __name__ == "__main__":
    seed()