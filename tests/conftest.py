"""
Shared test setup: every test runs against a fresh SQLite database, so no
MySQL server is needed to run `pytest`.
"""
import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"
os.environ["GEMINI_API_KEY"] = ""  # tests never call the real AI

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.main import app  # noqa: E402
from app.database import Base, get_db  # noqa: E402

engine = create_engine("sqlite:///./test.db", connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    return TestClient(app)


def register_and_login(client, student_id="S1001", email="sara@example.com"):
    client.post("/api/auth/register", json={
        "student_id": student_id, "full_name": "Sara Ahmed", "email": email,
        "password": "strongpassword", "major": "Computer Science",
    })
    r = client.post("/api/auth/login", json={"email": email, "password": "strongpassword"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return register_and_login(client)
