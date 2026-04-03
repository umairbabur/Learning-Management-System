from datetime import datetime, timedelta
from flask import Blueprint, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
from sqlalchemy import or_, and_
from app import db
from app.models.user import Student, Teacher, Parent
from app.models.academic import Class, Enrollment, Term, Subject
from app.models.grades import Assignment, Submission, Grade
from app.models.communication import Announcement, Notification
from app.models.gamification import Streak, Badge, StudentBadge, PointTransaction

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    if current_user.role == "student":
        return student_dashboard()
    elif current_user.role == "teacher":
        return teacher_dashboard()
    elif current_user.role == "parent":
        return parent_dashboard()
    elif current_user.role == "admin":
        return admin_dashboard()
    return render_template("dashboard/index.html")


def student_dashboard():
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash("Student profile not found.", "danger")
        return redirect(url_for("auth.logout"))
    
    enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
    classes = [e.class_ for e in enrollments]
    
    today = datetime.utcnow()
    due_assignments = Assignment.query.join(Class).filter(
        Class.id.in_([c.id for c in classes]),
        Assignment.due_date >= today - timedelta(days=1),
        Assignment.due_date <= today + timedelta(days=7),
        Assignment.status == "published"
    ).order_by(Assignment.due_date).all()
    
    upcoming_assignments = [a for a in due_assignments if a.due_date and a.due_date.date() >= today.date()]
    todays_assignments = [a for a in due_assignments if a.due_date and a.due_date.date() == today.date()]
    
    submissions = Submission.query.filter_by(student_id=student.id).all()
    submitted_assignment_ids = [s.assignment_id for s in submissions]
    
    pending_submissions = []
    for assignment in upcoming_assignments:
        if assignment.id not in submitted_assignment_ids:
            pending_submissions.append(assignment)
    
    recent_announcements = Announcement.query.join(Class).filter(
        Class.id.in_([c.id for c in classes]),
        Announcement.status == "published"
    ).order_by(Announcement.published_at.desc()).limit(5).all()
    
    streak = Streak.query.filter_by(student_id=student.id).first()
    
    badges = StudentBadge.query.filter_by(student_id=student.id).order_by(
        StudentBadge.earned_at.desc()
    ).limit(6).all()
    
    average_grade = student.get_average_grade()
    letter_grade = student.get_letter_grade()
    
    stats = {
        "xp_points": student.xp_points or 0,
        "current_streak": student.current_streak or 0,
        "badge_count": len(badges),
        "assignment_completion": calculate_completion_rate(student),
    }
    
    return render_template(
        "dashboard/student.html",
        student=student,
        classes=classes,
        todays_assignments=todays_assignments,
        upcoming_assignments=upcoming_assignments[:5],
        pending_submissions=pending_submissions,
        recent_announcements=recent_announcements,
        streak=streak,
        badges=badges,
        average_grade=average_grade,
        letter_grade=letter_grade,
        stats=stats,
    )


def teacher_dashboard():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash("Teacher profile not found.", "danger")
        return redirect(url_for("auth.logout"))
    
    classes = Class.query.filter_by(teacher_id=teacher.id, is_active=True).all()
    class_ids = [c.id for c in classes]
    
    today = datetime.utcnow()
    pending_assignments = Assignment.query.filter(
        Assignment.class_id.in_(class_ids),
        Assignment.status == "published"
    ).all()
    
    all_submissions = Submission.query.filter(
        Submission.assignment_id.in_([a.id for a in pending_assignments])
    ).all()
    
    ungraded_submissions = [s for s in all_submissions if not s.grade]
    
    upcoming_deadlines = Assignment.query.filter(
        Assignment.class_id.in_(class_ids),
        Assignment.due_date >= today,
        Assignment.due_date <= today + timedelta(days=7),
        Assignment.status == "published"
    ).order_by(Assignment.due_date).all()
    
    recent_submissions = Submission.query.filter(
        Submission.assignment_id.in_([a.id for a in pending_assignments])
    ).order_by(Submission.submitted_at.desc()).limit(10).all()
    
    student_count = sum(c.student_count for c in classes)
    
    total_submissions = len(all_submissions)
    graded_count = len([s for s in all_submissions if s.grade])
    
    stats = {
        "class_count": len(classes),
        "student_count": student_count,
        "pending_grades": len(ungraded_submissions),
        "total_students": len(all_submissions),
        "graded_count": graded_count,
    }
    
    return render_template(
        "dashboard/teacher.html",
        teacher=teacher,
        classes=classes,
        upcoming_deadlines=upcoming_deadlines,
        recent_submissions=recent_submissions,
        ungraded_submissions=ungraded_submissions[:5],
        stats=stats,
    )


def parent_dashboard():
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    if not parent:
        flash("Parent profile not found.", "danger")
        return redirect(url_for("auth.logout"))
    
    children = parent.children
    
    child_data = []
    for child in children:
        enrollments = Enrollment.query.filter_by(student_id=child.id, is_active=True).all()
        classes = [e.class_ for e in enrollments]
        
        today = datetime.utcnow()
        upcoming_assignments = Assignment.query.join(Class).filter(
            Class.id.in_([c.id for c in classes]),
            Assignment.due_date >= today,
            Assignment.due_date <= today + timedelta(days=7),
            Assignment.status == "published"
        ).order_by(Assignment.due_date).all()
        
        submissions = Submission.query.filter_by(student_id=child.id).all()
        submitted_ids = [s.assignment_id for s in submissions]
        
        overdue_assignments = []
        for assignment in upcoming_assignments:
            if assignment.id not in submitted_ids and assignment.due_date and assignment.due_date.date() < today.date():
                overdue_assignments.append(assignment)
        
        child_data.append({
            "student": child,
            "classes": classes,
            "upcoming_assignments": upcoming_assignments,
            "overdue_assignments": overdue_assignments,
            "average_grade": child.get_average_grade(),
            "letter_grade": child.get_letter_grade(),
        })
    
    return render_template(
        "dashboard/parent.html",
        parent=parent,
        children=children,
        child_data=child_data,
    )


def admin_dashboard():
    from app.models.user import School, User
    from app.models.academic import SchoolAdmin
    
    admin_links = SchoolAdmin.query.filter_by(user_id=current_user.id).first()
    school = None
    if admin_links:
        school = admin_links.school
    
    student_count = User.query.filter_by(role="student").count()
    teacher_count = User.query.filter_by(role="teacher").count()
    parent_count = User.query.filter_by(role="parent").count()
    
    class_count = 0
    if school:
        class_count = Class.query.filter_by(school_id=school.id, is_active=True).count()
    
    recent_announcements = Announcement.query.order_by(
        Announcement.published_at.desc()
    ).limit(5).all()
    
    stats = {
        "students": student_count,
        "teachers": teacher_count,
        "parents": parent_count,
        "classes": class_count,
    }
    
    return render_template(
        "dashboard/admin.html",
        school=school,
        stats=stats,
        recent_announcements=recent_announcements,
    )


def calculate_completion_rate(student: Student) -> float:
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    
    enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
    class_ids = [e.class_id for e in enrollments]
    
    assignments = Assignment.query.filter(
        Assignment.class_id.in_(class_ids),
        Assignment.status == "published",
        Assignment.created_at >= thirty_days_ago
    ).all()
    
    if not assignments:
        return 100.0
    
    submissions = Submission.query.filter(
        Submission.student_id == student.id,
        Submission.submitted_at >= thirty_days_ago
    ).all()
    
    submitted_ids = [s.assignment_id for s in submissions]
    
    completed = sum(1 for a in assignments if a.id in submitted_ids)
    return round((completed / len(assignments)) * 100, 1)
