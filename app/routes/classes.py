from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from sqlalchemy import desc
from app import db
from app.models.user import Student, Teacher, Parent
from app.models.academic import Class, Enrollment, Subject, Term
from app.models.grades import Assignment, Submission
from app.models.communication import Announcement

classes_bp = Blueprint("classes", __name__)


@classes_bp.route("/classes")
@login_required
def index():
    if current_user.role == "student":
        return student_classes()
    elif current_user.role == "teacher":
        return teacher_classes()
    elif current_user.role == "parent":
        return parent_classes()
    return redirect(url_for("dashboard.index"))


def student_classes():
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash("Student profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
    
    class_data = []
    for enrollment in enrollments:
        class_obj = enrollment.class_
        assignments = Assignment.query.filter_by(
            class_id=class_obj.id,
            status="published"
        ).all()
        
        submissions = Submission.query.filter_by(student_id=student.id).all()
        submission_ids = [s.assignment_id for s in submissions]
        
        completed = sum(1 for a in assignments if a.id in submission_ids)
        total = len(assignments)
        completion_rate = round((completed / total) * 100) if total > 0 else 0
        
        class_data.append({
            "class": class_obj,
            "enrollment": enrollment,
            "assignment_count": total,
            "completed_count": completed,
            "completion_rate": completion_rate,
        })
    
    return render_template("classes/student_classes.html", class_data=class_data)


def teacher_classes():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash("Teacher profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    classes = Class.query.filter_by(teacher_id=teacher.id, is_active=True).order_by(
        Class.section.asc().nullslast()
    ).all()
    
    class_data = []
    for class_obj in classes:
        enrollments = Enrollment.query.filter_by(class_id=class_obj.id, is_active=True).all()
        student_count = len(enrollments)
        
        assignments = Assignment.query.filter_by(class_id=class_obj.id, status="published").all()
        
        pending_grade_count = 0
        for assignment in assignments:
            for enrollment in enrollments:
                submission = Submission.query.filter_by(
                    assignment_id=assignment.id,
                    student_id=enrollment.student_id
                ).first()
                if submission and not submission.grade:
                    pending_grade_count += 1
        
        class_data.append({
            "class": class_obj,
            "student_count": student_count,
            "assignment_count": len(assignments),
            "pending_grade_count": pending_grade_count,
        })
    
    return render_template("classes/teacher_classes.html", class_data=class_data)


def parent_classes():
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    if not parent:
        flash("Parent profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    from app.models.user import StudentParent
    
    student_links = StudentParent.query.filter_by(parent_id=parent.id).all()
    
    child_data = []
    for link in student_links:
        student = link.student
        enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
        
        classes = []
        for enrollment in enrollments:
            class_obj = enrollment.class_
            teacher_user = class_obj.teacher.user if class_obj.teacher else None
            
            assignments = Assignment.query.filter_by(
                class_id=class_obj.id,
                status="published"
            ).all()
            
            submissions = Submission.query.filter_by(student_id=student.id).all()
            submission_ids = [s.assignment_id for s in submissions]
            
            completed = sum(1 for a in assignments if a.id in submission_ids)
            
            classes.append({
                "class": class_obj,
                "teacher": teacher_user,
                "assignment_count": len(assignments),
                "completed_count": completed,
            })
        
        child_data.append({
            "student": student,
            "relationship": link.relationship,
            "classes": classes,
        })
    
    return render_template("classes/parent_classes.html", child_data=child_data)


@classes_bp.route("/classes/<int:class_id>")
@login_required
def detail(class_id):
    class_obj = Class.query.get_or_404(class_id)
    
    if current_user.role == "student":
        student = Student.query.filter_by(user_id=current_user.id).first()
        enrollment = Enrollment.query.filter_by(
            student_id=student.id,
            class_id=class_id,
            is_active=True
        ).first()
        
        if not enrollment:
            flash("You are not enrolled in this class.", "danger")
            return redirect(url_for("classes.index"))
        
        assignments = Assignment.query.filter_by(
            class_id=class_id,
            status="published"
        ).order_by(Assignment.due_date.desc().nullslast()).all()
        
        submissions = Submission.query.filter_by(student_id=student.id).all()
        submission_map = {s.assignment_id: s for s in submissions}
        
        for assignment in assignments:
            assignment.user_submission = submission_map.get(assignment.id)
        
        announcements = Announcement.query.filter_by(
            class_id=class_id,
            status="published"
        ).order_by(Announcement.published_at.desc()).limit(5).all()
        
        teacher_user = class_obj.teacher.user if class_obj.teacher else None
        
        return render_template(
            "classes/student_class_detail.html",
            class_obj=class_obj,
            assignments=assignments,
            announcements=announcements,
            teacher=teacher_user,
        )
    
    elif current_user.role == "teacher":
        teacher = Teacher.query.filter_by(user_id=current_user.id).first()
        
        if class_obj.teacher_id != teacher.id:
            flash("Access denied.", "danger")
            return redirect(url_for("classes.index"))
        
        enrollments = Enrollment.query.filter_by(class_id=class_id, is_active=True).all()
        students = [e.student for e in enrollments]
        
        assignments = Assignment.query.filter_by(
            class_id=class_id
        ).order_by(Assignment.created_at.desc()).all()
        
        announcements = Announcement.query.filter_by(
            class_id=class_id
        ).order_by(Announcement.published_at.desc()).all()
        
        return render_template(
            "classes/teacher_class_detail.html",
            class_obj=class_obj,
            students=students,
            assignments=assignments,
            announcements=announcements,
            student_count=len(students),
        )
    
    return redirect(url_for("dashboard.index"))


@classes_bp.route("/classes/<int:class_id>/roster")
@login_required
def roster(class_id):
    if current_user.role != "teacher":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    class_obj = Class.query.get_or_404(class_id)
    
    if class_obj.teacher_id != teacher.id:
        flash("Access denied.", "danger")
        return redirect(url_for("classes.index"))
    
    enrollments = Enrollment.query.filter_by(class_id=class_id, is_active=True).all()
    
    student_data = []
    for enrollment in enrollments:
        student = enrollment.student
        submissions = Submission.query.filter_by(student_id=student.id).join(Assignment).filter(
            Assignment.class_id == class_id
        ).all()
        
        graded = [s for s in submissions if s.grade]
        avg = sum(s.grade.percentage for s in graded) / len(graded) if graded else None
        
        student_data.append({
            "student": student,
            "enrollment": enrollment,
            "submission_count": len(submissions),
            "graded_count": len(graded),
            "average": round(avg, 1) if avg else None,
        })
    
    student_data.sort(key=lambda x: x["student"].user.last_name)
    
    return render_template(
        "classes/roster.html",
        class_obj=class_obj,
        student_data=student_data,
    )


@classes_bp.route("/classes/<int:class_id>/announcements/create", methods=["POST"])
@login_required
def create_announcement(class_id):
    if current_user.role != "teacher":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    class_obj = Class.query.get_or_404(class_id)
    
    if class_obj.teacher_id != teacher.id:
        flash("Access denied.", "danger")
        return redirect(url_for("classes.index"))
    
    title = request.form.get("title")
    body = request.form.get("body")
    is_pinned = request.form.get("is_pinned") == "on"
    
    if not title or not body:
        flash("Title and body are required.", "danger")
        return redirect(url_for("classes.detail", class_id=class_id))
    
    announcement = Announcement(
        class_id=class_id,
        author_id=current_user.id,
        title=title,
        body=body,
        is_pinned=is_pinned,
        status="published",
    )
    
    db.session.add(announcement)
    db.session.commit()
    
    flash("Announcement posted!", "success")
    return redirect(url_for("classes.detail", class_id=class_id))
