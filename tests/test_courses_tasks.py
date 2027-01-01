"""Courses (Module 2) and tasks (Module 3), including data isolation between students."""
from tests.conftest import register_and_login


def make_course(client, auth, name="Databases"):
    r = client.post("/api/courses", json={"name": name, "code": "CPIT-240", "difficulty": 4}, headers=auth)
    assert r.status_code == 201
    return r.json()["id"]


def test_course_crud(client, auth):
    cid = make_course(client, auth)
    assert len(client.get("/api/courses", headers=auth).json()) == 1
    r = client.put(f"/api/courses/{cid}", json={"difficulty": 5}, headers=auth)
    assert r.json()["difficulty"] == 5
    assert client.delete(f"/api/courses/{cid}", headers=auth).status_code == 204
    assert client.get("/api/courses", headers=auth).json() == []


def test_task_crud_and_status_sync(client, auth):
    cid = make_course(client, auth)
    r = client.post("/api/tasks", json={
        "course_id": cid, "title": "ER diagram", "task_type": "assignment",
        "due_date": "2030-01-10T23:59:00", "weight": 10, "estimated_minutes": 120,
    }, headers=auth)
    assert r.status_code == 201
    task = r.json()
    assert task["course_name"] == "Databases" and task["status"] == "pending"

    r = client.put(f"/api/tasks/{task['id']}", json={"progress": 40}, headers=auth)
    assert r.json()["status"] == "in_progress"
    r = client.put(f"/api/tasks/{task['id']}", json={"progress": 100}, headers=auth)
    assert r.json()["status"] == "done"
    assert len(client.get("/api/tasks?status=done", headers=auth).json()) == 1


def test_deleting_course_deletes_its_tasks(client, auth):
    cid = make_course(client, auth)
    client.post("/api/tasks", json={"course_id": cid, "title": "x", "due_date": "2030-01-01T10:00:00"}, headers=auth)
    client.delete(f"/api/courses/{cid}", headers=auth)
    assert client.get("/api/tasks", headers=auth).json() == []


def test_students_cannot_see_each_other(client, auth):
    cid = make_course(client, auth)
    other = register_and_login(client, student_id="S2002", email="noor@example.com")
    assert client.get("/api/courses", headers=other).json() == []
    assert client.get(f"/api/courses/{cid}", headers=other).status_code == 404
    r = client.post("/api/tasks", json={"course_id": cid, "title": "steal", "due_date": "2030-01-01T10:00:00"},
                    headers=other)
    assert r.status_code == 404
