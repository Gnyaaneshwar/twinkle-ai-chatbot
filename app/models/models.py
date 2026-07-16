from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text, Boolean
from sqlalchemy.orm import relationship
import datetime
from app.config.database import Base
from sqlalchemy.dialects.postgresql import JSONB

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    chats = relationship("Chat", back_populates="owner", cascade="all, delete-orphan")
    memory = relationship("UserMemory", back_populates="owner", uselist=False, cascade="all, delete-orphan")

class UserMemory(Base):
    __tablename__ = "user_memories"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    
    profession = Column(String, default="")
    skills = Column(Text, default="")
    preferences = Column(Text, default="")
    
    owner = relationship("User", back_populates="memory")

class Chat(Base):
    __tablename__ = "chats"
    id = Column(String, primary_key=True, index=True) 
    title = Column(String, default="New Chat...")
    is_pinned = Column(Boolean, default=False)
    folder_name = Column(String, nullable=True, default=None)
    share_id = Column(String, unique=True, index=True, nullable=True, default=None) # <-- NEW COLUMN
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    
    user_id = Column(Integer, ForeignKey("users.id"))
    owner = relationship("User", back_populates="chats")
    
    messages = relationship("ChatMessage", back_populates="chat", cascade="all, delete-orphan", order_by="ChatMessage.id")

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id = Column(Integer, primary_key=True, index=True)
    chat_id = Column(String, ForeignKey("chats.id"))
    
    role = Column(String, nullable=False)
    text = Column(Text, nullable=False)
    image = Column(Text, nullable=True)
    
    chat = relationship("Chat", back_populates="messages")

class Workflow(Base):
    __tablename__ = "workflows"
    id = Column(String, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    name = Column(String, default="Untitled Flow")
    nodes = Column(JSONB, default=list)
    edges = Column(JSONB, default=list)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
