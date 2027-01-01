"""
Fill the database with a realistic demo student, so the presentation starts
with a living semester instead of an empty screen.

    python -m scripts.seed_demo

Login:  demo@student.kau.edu.sa  /  Demo1234
Running it again resets the demo student's data (other students are untouched).
"""
import random
from datetime import datetime, time, timedelta

from app.core.security import hash_password
from app.core.time import now_local, today_local
from app.database import Base, SessionLocal, engine
from app.models import student, course, task, availability, grade, plan  # noqa: F401  (register tables)
from app.models.availability import Availability
from app.models.course import Course
from app.models.grade import Grade
from app.models.plan import StudyPlan, PlanItem
from app.models.student import Student
from app.models.task import Task

DEMO_ID = "DEMO001"
DEMO_EMAIL = "demo@student.kau.edu.sa"


def at(days: int, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(today_local() + timedelta(days=days), time(hour, minute))


def run():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        old = db.query(Student).filter(Student.student_id == DEMO_ID).first()
        if old:
            for model in (StudyPlan, Grade, Task, Course, Availability):
                for row in db.query(model).filter(model.student_id == DEMO_ID).all():
                    db.delete(row)
            db.delete(old)
            db.commit()

        db.add(Student(student_id=DEMO_ID, full_name="سارة أحمد", email=DEMO_EMAIL,
                       password_hash=hash_password("Demo1234"), major="علوم الحاسب"))
        db.flush()

        # Sunday..Thursday are lecture days in Saudi universities, the weekend is Fri/Sat.
        for weekday, minutes in {6: 150, 0: 120, 1: 150, 2: 120, 3: 90, 4: 60, 5: 180}.items():
            db.add(Availability(student_id=DEMO_ID, weekday=weekday, minutes=minutes))

        c = {}
        for key, name, code, diff, color in [
            ("db", "قواعد البيانات", "CPIT-240", 4, "#3A6FD8"),
            ("vp", "البرمجة المرئية", "CPIT-221", 3, "#2F7D74"),
            ("sw", "برمجيات جاهزة", "CPIT-110", 2, "#C9771A"),
            ("se", "هندسة البرمجيات", "CPIT-251", 4, "#8A4FB0"),
        ]:
            c[key] = Course(student_id=DEMO_ID, name=name, code=code, credit_hours=3, difficulty=diff, color=color)
            db.add(c[key])
        db.flush()

        def add_task(ck, title, ttype, due, weight, est, progress=0):
            t = Task(student_id=DEMO_ID, course_id=c[ck].id, title=title, task_type=ttype, due_date=due,
                     weight=weight, estimated_minutes=est, progress=progress,
                     status="in_progress" if progress else "pending")
            db.add(t)
            return t

        t_db = add_task("db", "الاختبار الفصلي: النمذجة والتطبيع", "exam", at(3, 10), 25, 360, 20)
        t_vp = add_task("vp", "واجب 3: نموذج تسجيل بـ C#", "assignment", at(2, 23, 59), 5, 120, 35)
        t_sw = add_task("sw", "كويز 2: Excel المتقدم", "quiz", at(5, 9), 5, 60)
        add_task("se", "مشروع: وثيقة المتطلبات SRS", "project", at(12, 23, 59), 15, 600, 15)
        add_task("se", "قراءة الفصل 4: نماذج العمليات", "reading", at(6, 12), None, 90)
        add_task("db", "تمرين SQL: الاستعلامات المتداخلة", "assignment", at(8, 23, 59), 3, 90)
        add_task("vp", "مراجعة المحاضرات 5-7", "reading", at(9, 12), None, 60)

        for ck, title, score, mx, days_ago in [
            ("db", "كويز 1", 6, 10, 20), ("db", "واجب 1", 7, 10, 14),
            ("vp", "واجب 1", 9, 10, 18), ("vp", "واجب 2", 8.5, 10, 9),
            ("sw", "كويز 1", 9, 10, 12), ("se", "كويز 1", 13, 20, 10),
        ]:
            db.add(Grade(student_id=DEMO_ID, course_id=c[ck].id, title=title, score=score, max_score=mx,
                         taken_on=today_local() - timedelta(days=days_ago)))
        db.flush()

        # Six past days of plans, mostly followed - gives a streak and a completion rate.
        random.seed(7)
        for days_ago in range(6, 0, -1):
            p = StudyPlan(student_id=DEMO_ID, plan_date=today_local() - timedelta(days=days_ago),
                          available_minutes=120, source="ai", summary="", tips="[]")
            db.add(p)
            db.flush()
            for pos, (t, m) in enumerate([(t_db, 60), (t_vp, 30), (t_sw, 30)]):
                done = days_ago <= 4 and (pos < 2 or random.random() > 0.4)
                db.add(PlanItem(plan_id=p.id, task_id=t.id, position=pos, minutes=m,
                                reason="", completed=done))
        db.commit()
        print(f"Demo ready. Log in with {DEMO_EMAIL} / Demo1234  (now: {now_local():%Y-%m-%d %H:%M})")
    finally:
        db.close()


if __name__ == "__main__":
    run()
