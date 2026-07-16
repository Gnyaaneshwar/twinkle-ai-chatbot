from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import List, Dict, Any

# ----- USER SCHEMAS -----
# What React sends us when a user signs up
class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str

# What we send back to React (Notice we DO NOT send the password back!)
class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    created_at: datetime

    class Config:
        from_attributes = True

# What React sends us when a user logs in
class UserLogin(BaseModel):
    email: EmailStr
    password: str

# What React sends us to save a chat
class ChatSave(BaseModel):
    chat_id: str
    user_name: str
    title: str
    messages: List[Dict[str, Any]]