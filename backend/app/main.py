"""FastAPI application: opens the database, starts the default run and serves the API routes.

Start with:  uvicorn app.main:app --port 8000
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config, db
from app.api.routes import router
from app.api.schemas import ResetRequest
from app.services.runtime import runtime


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime.conn = db.connect(app.state.db_path)
    runtime.reset(ResetRequest())
    yield
    runtime.conn.close()


app = FastAPI(title="Intelligent Traffic Management and Coordination System", lifespan=lifespan)
app.state.db_path = config.DB_PATH
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
