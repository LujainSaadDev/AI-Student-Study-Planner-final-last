"""
Basic smoke tests for the auth module, using an in-memory SQLite DB
so no MySQL server is required just to run the tests.

Run with:  pytest
"""
import os

# Point the app at a throwaway SQLite file BEFORE importing app.main, so the
# module-level create_all() in main.py never tries to reach a real MySQL server.
os.environ["DATABASE_URL"] = "sqlite:///./test.db"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db

engine = create_engine("sqlite:///./test.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def test_register_and_login():
    register_payload = {
        "student_id": "S1001",
        "full_name": "Sara Ahmed",
        "email": "sara@example.com",
        "password": "strongpassword",
        "major": "Computer Science",
    }
    r = client.post("/api/auth/register", json=register_payload)
    assert r.status_code == 200
    assert r.json()["email"] == "sara@example.com"

    r = client.post(
        "/api/auth/login",
        json={"email": "sara@example.com", "password": "strongpassword"},
    )
    assert r.status_code == 200
    token = r.json()["access_token"]
    assert token

    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["student_id"] == "S1001"


def test_register_duplicate_email_fails():
    payload = {
        "student_id": "S1002",
        "full_name": "Test User",
        "email": "dup@example.com",
        "password": "password123",
    }
    client.post("/api/auth/register", json=payload)
    r = client.post("/api/auth/register", json=payload)
    assert r.status_code == 400
