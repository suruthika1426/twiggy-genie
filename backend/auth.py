import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, ForeignKey
from sqlalchemy.orm import Session
from database import Base, engine

router = APIRouter()
bearer = HTTPBearer()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True)
    password_hash = Column(String)
    diet = Column(String)
    allergens = Column(JSON)
    city = Column(String)
    address = Column(String)
    lat = Column(Float)
    lng = Column(Float)
    budget = Column(Float)

class Token(Base):
    __tablename__ = "tokens"
    token_hash = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    expires_at = Column(DateTime)

Base.metadata.create_all(engine)

class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = []
    city: str
    address: str = ""
    lat: Optional[float] = None
    lng: Optional[float] = None
    budget: float = Field(500, gt=0)

class Login(BaseModel):
    email: str
    password: str = Field(min_length=8)

class Signup(Profile, Login):
    pass

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600_000).hex()
    return f"{salt}${digest}"

def check_password(password, stored):
    salt = stored.split("$")[0]
    return secrets.compare_digest(hash_password(password, salt), stored)

def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()

def create_token(db, user_id):
    token = secrets.token_urlsafe(32)
    db.add(Token(token_hash=hash_token(token), user_id=user_id,
                 expires_at=datetime.now() + timedelta(days=7)))
    db.commit()
    return token

def current_user(cred: HTTPAuthorizationCredentials = Depends(bearer)):
    with Session(engine) as db:
        row = db.get(Token, hash_token(cred.credentials))
        if not row or row.expires_at < datetime.now():
            raise HTTPException(401, "Invalid or expired token")
        return db.get(User, row.user_id)

@router.post("/auth/signup")
def signup(data: Signup):
    with Session(engine) as db:
        if db.query(User).filter_by(email=data.email.lower()).first():
            raise HTTPException(400, "Email already registered")
        user = User(email=data.email.lower(), password_hash=hash_password(data.password),
                    **data.model_dump(exclude={"email", "password"}))
        db.add(user)
        db.commit()
        return {"token": create_token(db, user.id)}

@router.post("/auth/login")
def login(data: Login):
    with Session(engine) as db:
        user = db.query(User).filter_by(email=data.email.lower()).first()
        if not user or not check_password(data.password, user.password_hash):
            raise HTTPException(401, "Wrong email or password")
        return {"token": create_token(db, user.id)}

@router.post("/api/eval/token")
def eval_token(profile: Profile):
    with Session(engine) as db:
        user = User(email=f"eval-{secrets.token_hex(8)}@test.local",
                    password_hash=hash_password(secrets.token_urlsafe(16)),
                    **profile.model_dump())
        db.add(user)
        db.commit()
        return {"token": create_token(db, user.id)}

@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "diet": user.diet, "allergens": user.allergens,
            "city": user.city, "address": user.address, "budget": user.budget}