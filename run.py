#!/usr/bin/env python3
import os
from app import create_app, db
from app.models import User, Student, Teacher, Parent, School, SchoolAdmin
from app.models import Term, Subject, Class, Enrollment
from app.models import Assignment, Submission, Grade
from app.models import Badge, StudentBadge, Streak

app = create_app(os.environ.get("FLASK_CONFIG", "development"))


@app.shell_context_processor
def make_shell_context():
    return {
        "db": db,
        "User": User,
        "Student": Student,
        "Teacher": Teacher,
        "Parent": Parent,
        "School": School,
        "SchoolAdmin": SchoolAdmin,
        "Term": Term,
        "Subject": Subject,
        "Class": Class,
        "Enrollment": Enrollment,
        "Assignment": Assignment,
        "Submission": Submission,
        "Grade": Grade,
        "Badge": Badge,
        "StudentBadge": StudentBadge,
        "Streak": Streak,
    }


@app.cli.command("init-db")
def init_db():
    db.create_all()
    
    school = School.query.filter_by(slug="demo-school").first()
    if not school:
        school = School(
            name="Demo School",
            slug="demo-school",
            timezone="America/New_York",
        )
        db.session.add(school)
        db.session.flush()
    
    term = Term.query.filter_by(school_id=school.id, name="Fall 2026").first()
    if not term:
        from datetime import date
        term = Term(
            school_id=school.id,
            name="Fall 2026",
            short_name="FA26",
            start_date=date(2026, 8, 25),
            end_date=date(2026, 12, 20),
            is_current=True,
        )
        db.session.add(term)
    
    subjects_data = [
        ("Mathematics", "MATH", "#6366F1"),
        ("English Language Arts", "ELA", "#10B981"),
        ("Science", "SCI", "#F59E0B"),
        ("Social Studies", "SS", "#8B5CF6"),
    ]
    
    for name, code, color in subjects_data:
        subject = Subject.query.filter_by(school_id=school.id, code=code).first()
        if not subject:
            subject = Subject(
                school_id=school.id,
                name=name,
                code=code,
                color=color,
            )
            db.session.add(subject)
    
    db.session.flush()
    
    if not User.query.filter_by(email="admin@demo.com").first():
        admin = User(
            first_name="Admin",
            last_name="User",
            email="admin@demo.com",
            role="admin",
        )
        admin.set_password("admin123")
        db.session.add(admin)
        db.session.flush()
        
        school_admin = SchoolAdmin(user_id=admin.id, school_id=school.id)
        db.session.add(school_admin)
    
    if not User.query.filter_by(email="teacher@demo.com").first():
        teacher_user = User(
            first_name="Jane",
            last_name="Teacher",
            email="teacher@demo.com",
            role="teacher",
        )
        teacher_user.set_password("teacher123")
        db.session.add(teacher_user)
        db.session.flush()
        
        teacher = Teacher(user_id=teacher_user.id, title="Ms.")
        db.session.add(teacher)
        
        math_subject = Subject.query.filter_by(school_id=school.id, code="MATH").first()
        if teacher and math_subject and term:
            class_obj = Class(
                school_id=school.id,
                teacher_id=teacher.id,
                subject_id=math_subject.id,
                term_id=term.id,
                name="Mathematics Grade 5",
                code="MATH-5",
                section="Period 1",
            )
            db.session.add(class_obj)
    
    if not User.query.filter_by(email="student@demo.com").first():
        student_user = User(
            first_name="Billy",
            last_name="Student",
            email="student@demo.com",
            role="student",
        )
        student_user.set_password("student123")
        db.session.add(student_user)
        db.session.flush()
        
        student = Student(user_id=student_user.id, grade_level=5)
        db.session.add(student)
        
        if 'class_obj' in dir() and student and class_obj:
            enrollment = Enrollment(student_id=student.id, class_id=class_obj.id)
            db.session.add(enrollment)
    
    badges_data = [
        ("first_submission", "First Steps", "Complete your first assignment"),
        ("streak_7", "Week Warrior", "Maintain a 7-day streak"),
        ("perfectionist", "Perfectionist", "Get 5 perfect scores"),
        ("helper", "Helping Hand", "Help another student"),
        ("early_bird", "Early Bird", "Submit an assignment early"),
    ]
    
    for code, name, desc in badges_data:
        badge = Badge.query.filter_by(code=code).first()
        if not badge:
            badge = Badge(
                code=code,
                name=name,
                description=desc,
                rarity="common",
                xp_reward=10,
            )
            db.session.add(badge)
    
    db.session.commit()
    print("Database initialized successfully!")
    print("\nDemo accounts:")
    print("  Admin:   admin@demo.com / admin123")
    print("  Teacher: teacher@demo.com / teacher123")
    print("  Student: student@demo.com / student123")


@app.cli.command("reset-db")
def reset_db():
    db.drop_all()
    db.create_all()
    init_db()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
