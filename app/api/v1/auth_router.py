from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import hashlib

# Import your actual database, models, and schemas
from app.config.database import get_db
from app.models import User
from app.schemas import UserCreate, UserLogin

# 🌟 Create the router
router = APIRouter()

def hash_password(password: str):
    return hashlib.sha256(password.encode()).hexdigest()

# 🌟 1. The Signup Route (Matches React's /api/signup exactly)
@router.post("/api/signup")
def signup(user: UserCreate, db: Session = Depends(get_db)):
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create new user and save to PostgreSQL
    new_user = User(
        name=user.name,
        email=user.email,
        hashed_password=hash_password(user.password)
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return {"message": "User created successfully", "name": new_user.name}

# 🌟 2. The Login Route (Matches React's /api/login exactly)
@router.post("/api/login")
def login(user: UserLogin, db: Session = Depends(get_db)):
    # Check email and hashed password
    db_user = db.query(User).filter(
        User.email == user.email, 
        User.hashed_password == hash_password(user.password)
    ).first()
    
    if db_user:
        return {"message": "Login successful", "name": db_user.name}
    else:
        raise HTTPException(status_code=401, detail="Invalid email or password")

# 🌟 3. Ensure user exists (creates user by name if not already in DB)
@router.post("/api/users/ensure")
def ensure_user(data: dict, db: Session = Depends(get_db)):
    name = data.get("name", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Name is required")
    
    # Check if user with this name already exists
    existing_user = db.query(User).filter(User.name == name).first()
    if existing_user:
        return {"message": "User found", "name": existing_user.name, "id": existing_user.id}
    
    # Create a new user with a dummy email/password for name-based auth
    import uuid
    dummy_email = f"{name.lower().replace(' ', '_')}_{uuid.uuid4().hex[:8]}@placeholder.ai"
    new_user = User(
        name=name,
        email=dummy_email,
        hashed_password=hash_password(uuid.uuid4().hex)
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {"message": "User created", "name": new_user.name, "id": new_user.id}