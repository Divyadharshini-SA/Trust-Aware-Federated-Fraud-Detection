import os

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from backend.app.core.config import DATA_DIR, BACKEND_HOST, BACKEND_PORT, ALLOWED_ORIGINS
from backend.app.core.database import init_db
from backend.app.api.routes import router

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Initializing SQLite Database...")
    init_db()
    print("Database tables initialized successfully.")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    yield

app = FastAPI(
    title="Trust-Aware Federated Learning Fraud Detection API",
    description="Backend service for Privacy-Preserving Credit Card Fraud Detection using Flower and FastAPI",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration — must be first middleware
origins = [origin.strip() for origin in ALLOWED_ORIGINS.split(",")] if ALLOWED_ORIGINS != "*" else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes BEFORE static mount so /ws/training and other routes take priority
app.include_router(router)

DATA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(DATA_DIR)), name="static")

@app.get("/")
def read_root():
    return {
        "project": "Trust-Aware Federated Learning for Credit Card Fraud Detection",
        "phase": "Phase 1 (7th Semester)",
        "status": "online"
    }

if __name__ == "__main__":
    # Start server using host and port from config
    uvicorn.run("backend.main:app", host=BACKEND_HOST, port=BACKEND_PORT, reload=True)
