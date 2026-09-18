"""
Application entrypoint.
Run with:  uvicorn app.main:app --reload
Docs at:   http://127.0.0.1:8000/docs

As teammates finish their modules, they each add one line here:
    from app.routers import courses
    app.include_router(courses.router)
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routers import auth

# Import every model module here so Base.metadata knows about all tables
# before create_all() runs. Teammates add their own model import below.
from app.models import student  # noqa: F401

app = FastAPI(title="AI Student Study Planner API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this before production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Creates tables that don't exist yet. For real migrations later, swap
# this for Alembic - fine for now while the schema is still moving.
Base.metadata.create_all(bind=engine)

app.include_router(auth.router)


@app.get("/")
def root():
    return {"status": "ok", "service": "AI Student Study Planner API"}


@app.get("/health")
def health():
    return {"status": "healthy"}
