import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Import your database and routers
from app.config.database import Base, engine
from app.api.v1.auth_router import router as auth_router
from app.api.v1.chat_router import router as chat_router

# 1. Initialize Database Tables automatically!
# This ensures your new `chat_messages` table is created without throwing SQL errors.
try:
    Base.metadata.create_all(bind=engine)
    print("Database tables verified/created successfully.")
except Exception as e:
    print(f"Error creating database tables: {e}")

# 2. Initialize FastAPI
app = FastAPI(title="Twinkle AI Backend")

# 3. Configure CORS to allow React to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 4. Register Routers
app.include_router(auth_router)
app.include_router(chat_router)

@app.get("/")
def home():
    return {"message": "FastAPI Engine Running on Port 8000!"}

if __name__ == "__main__":
    # 5. Run the server on port 8000
    # Note: "main:app" assumes this file is named main.py
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)