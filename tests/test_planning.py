"""Planning (Module 4), AI (Module 5) and performance (Module 6) working together."""
import json
from datetime import timedelta

from app.core.time import now_local
from app.services import ai_service


def setup_semester(client, auth):
    """Three courses and tasks similar to the example in the project idea."""
    now = now_local()
    db = client.post("/api/courses", json={"name": "قواعد البيانات", "difficulty": 4}, headers=auth).json()["id"]
    vp = client.post("/api/courses", json={"name": "البرمجة المرئية", "difficulty": 3}, headers=auth).json()["id"]
    sw = client.post("/api/courses", json={"name": "برمجيات جاهزة", "difficulty": 2}, headers=auth).json()["id"]
    t = lambda **kw: client.post("/api/tasks", json=kw, headers=auth).json()["id"]  # noqa: E731
    ids = {
        "db_exam": t(course_id=db, title="Midterm DB", task_type="exam",
                     due_date=(now + timedelta(days=2)).isoformat(), weight=25, estimated_minutes=300),
        "vp_hw": t(course_id=vp, title="Visual programming HW", task_type="assignment",
                   due_date=(now + timedelta(days=4)).isoformat(), weight=5, estimated_minutes=90),
        "sw_quiz": t(course_id=sw, title="Quiz 2", task_type="quiz",
                     due_date=(now + timedelta(days=6)).isoformat(), weight=5, estimated_minutes=60),
    }
    client.post("/api/performance/grades", json={"course_id": db, "title": "Quiz 1", "score": 6, "max_score": 10},
                headers=auth)
    return ids


def test_priorities_rank_the_close_heavy_exam_first(client, auth):
    ids = setup_semester(client, auth)
    ranked = client.get("/api/planning/priorities", headers=auth).json()
    assert ranked[0]["task_id"] == ids["db_exam"]
    assert ranked[0]["explanation"]
    assert set(ranked[0]["breakdown"]) == {"urgency", "importance", "weakness", "pressure"}


def test_rule_plan_fits_available_time(client, auth):
    setup_semester(client, auth)
    plan = client.post("/api/planning/generate", json={"available_minutes": 120, "use_ai": True}, headers=auth).json()
    assert plan["source"] == "rules"               # no key in tests -> rules
    assert plan["notice"]                          # tells the student why
    assert 0 < plan["planned_minutes"] <= 120
    assert plan["items"][0]["task_title"] == "Midterm DB"


def test_ticking_a_block_moves_task_progress(client, auth):
    ids = setup_semester(client, auth)
    plan = client.post("/api/planning/generate", json={"available_minutes": 60, "use_ai": False}, headers=auth).json()
    item = plan["items"][0]
    client.patch(f"/api/planning/items/{item['id']}", json={"completed": True}, headers=auth)
    task = client.get(f"/api/tasks/{item['task_id']}", headers=auth).json()
    assert task["progress"] == 20                  # 60 of 300 minutes
    client.patch(f"/api/planning/items/{item['id']}", json={"completed": False}, headers=auth)
    assert client.get(f"/api/tasks/{ids['db_exam']}", headers=auth).json()["progress"] == 0


def test_regenerating_keeps_finished_blocks(client, auth):
    setup_semester(client, auth)
    plan = client.post("/api/planning/generate", json={"available_minutes": 120, "use_ai": False}, headers=auth).json()
    first = plan["items"][0]
    client.patch(f"/api/planning/items/{first['id']}", json={"completed": True}, headers=auth)
    again = client.post("/api/planning/generate", json={"available_minutes": 120, "use_ai": False}, headers=auth).json()
    assert again["items"][0]["id"] == first["id"] and again["items"][0]["completed"]
    assert again["planned_minutes"] <= 120


def test_ai_plan_is_validated(client, auth, monkeypatch):
    ids = setup_semester(client, auth)
    monkeypatch.setattr(ai_service.settings, "GEMINI_API_KEY", "fake-key")
    fake = {
        "summary": "ابدأ بقواعد البيانات",
        "items": [
            {"task_id": ids["db_exam"], "minutes": 60, "reason": "اختبار بعد يومين"},
            {"task_id": 9999, "minutes": 30, "reason": "invented task"},          # must be dropped
            {"task_id": ids["vp_hw"], "minutes": 500, "reason": "too long"},      # must be clamped
            {"task_id": ids["sw_quiz"], "minutes": 30, "reason": "كويز"},
        ],
        "tips": ["استخدم الاسترجاع النشط"],
    }
    monkeypatch.setattr(ai_service, "call_gemini", lambda system, payload: json.dumps(fake))
    plan = client.post("/api/planning/generate", json={"available_minutes": 120}, headers=auth).json()
    assert plan["source"] == "ai"
    assert 9999 not in [i["task_id"] for i in plan["items"]]
    assert plan["planned_minutes"] <= 120
    assert plan["tips"] == ["استخدم الاسترجاع النشط"]


def test_ai_failure_falls_back_to_rules(client, auth, monkeypatch):
    setup_semester(client, auth)
    monkeypatch.setattr(ai_service.settings, "GEMINI_API_KEY", "fake-key")

    def boom(system, payload):
        raise ai_service.AIError("network down")

    monkeypatch.setattr(ai_service, "call_gemini", boom)
    plan = client.post("/api/planning/generate", json={"available_minutes": 90}, headers=auth).json()
    assert plan["source"] == "rules" and plan["items"] and plan["notice"]


def test_availability_and_summary(client, auth):
    setup_semester(client, auth)
    r = client.put("/api/planning/availability", json={"days": [{"weekday": 4, "minutes": 0}]}, headers=auth)
    assert {d["weekday"]: d["minutes"] for d in r.json()["days"]}[4] == 0
    s = client.get("/api/performance/summary", headers=auth).json()
    assert s["open_tasks"] == 3
    db_course = next(c for c in s["courses"] if c["course_name"] == "قواعد البيانات")
    assert db_course["average_percent"] == 60.0


def test_cannot_plan_the_past(client, auth):
    r = client.post("/api/planning/generate", json={"plan_date": "2000-01-01"}, headers=auth)
    assert r.status_code == 400
