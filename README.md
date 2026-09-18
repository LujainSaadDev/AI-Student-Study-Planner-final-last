# AI Student Study Planner — Backend (Module 1: Foundation + Auth)

FastAPI + MySQL backend for the AI Student Study Planner project.
This is **Person 1's** deliverable: the project foundation and the
`/api/auth` module (register, login, me). Everyone else builds their
module (courses, tasks, planning, ai, performance) on top of this
same structure.

## 1. Setup (PyCharm or terminal)

```bash
# create and activate a virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# install dependencies
pip install -r requirements.txt
```

In PyCharm: **Settings → Project → Python Interpreter → Add Interpreter →
Virtualenv Environment**, point it at the `venv` folder above, then open
this folder as the project root so `app/` and `tests/` are recognized.

## 2. Configure the database

1. Create a MySQL database:
   ```sql
   CREATE DATABASE study_planner CHARACTER SET utf8mb4;
   ```
2. Copy `.env.example` to `.env` and fill in your real MySQL credentials
   and a random `SECRET_KEY`:
   ```bash
   cp .env.example .env
   ```

Tables are created automatically on first run (`Base.metadata.create_all`
in `app/main.py`) — no manual migration needed yet.

## 3. Run the server

```bash
uvicorn app.main:app --reload
```

- API root: http://127.0.0.1:8000
- Interactive docs (Swagger): http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

## 4. Run the tests

Tests use an in-memory/local SQLite file, so they run without a MySQL
server:

```bash
pytest -v
```

## 5. Endpoints in this module

| Method | Path              | Auth required | Description               |
|--------|-------------------|----------------|----------------------------|
| POST   | /api/auth/register| No             | Create a new student       |
| POST   | /api/auth/login   | No             | Get a JWT access token     |
| GET    | /api/auth/me      | Yes (Bearer)   | Get current student's data |
| PUT    | /api/auth/me      | Yes (Bearer)   | Update name/major          |

Call protected endpoints with header: `Authorization: Bearer <token>`.

## 6. How teammates plug in their module

1. Pull `main`, create your branch: `git checkout -b feature/<yourmodule>`.
2. Add your table in `app/models/<yourmodule>.py`, importing `Base` from
   `app.database`. Give it a `student_id` column exactly like
   `app/models/student.py`, so every table can be linked to a student.
3. Add Pydantic schemas in `app/schemas/<yourmodule>.py`.
4. Add business logic in `app/services/<yourmodule>_service.py`.
5. Add your router in `app/routers/<yourmodule>.py`, following
   `app/routers/auth.py` as the template. Use
   `Depends(get_current_student)` from `app.core.security` to protect
   endpoints, exactly like `/api/auth/me` does.
6. In `app/main.py`, add:
   ```python
   from app.models import <yourmodule>   # so create_all() sees the table
   from app.routers import <yourmodule>
   app.include_router(<yourmodule>.router)
   ```
7. Test with Postman / `/docs`, commit, push your branch, open a PR into
   `main`.

## 7. Project structure

```
AI-Student-Study-Planner/
├── app/
│   ├── main.py          # FastAPI app, mounts all routers
│   ├── config.py         # Settings loaded from .env
│   ├── database.py       # SQLAlchemy engine/session/Base
│   ├── core/
│   │   └── security.py   # password hashing, JWT, get_current_student
│   ├── models/
│   │   └── student.py
│   ├── schemas/
│   │   └── student.py
│   ├── services/
│   │   └── auth_service.py
│   └── routers/
│       └── auth.py
├── tests/
│   └── test_auth.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```
