from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, FloatField, SelectField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Optional
from sqlalchemy import desc
from app import db
from app.models.user import Student, Teacher
from app.models.academic import Class, Enrollment
from app.models.grades import Assignment, Submission, Grade
from app.models.gamification import PointTransaction

grades_bp = Blueprint("grades", __name__)


class GradeForm(FlaskForm):
    total_score = FloatField("Score", validators=[DataRequired()])
    feedback = TextAreaField("Feedback")
    private_feedback = TextAreaField("Private Feedback (Only visible to you)")
    ai_assisted = BooleanField("AI Assisted Grading")
    submit = SubmitField("Save Grade")


@grades_bp.route("/grades")
@login_required
def index():
    if current_user.role == "student":
        return redirect(url_for("grades.student_grades"))
    elif current_user.role == "teacher":
        return redirect(url_for("grades.teacher_grades"))
    elif current_user.role == "parent":
        return redirect(url_for("grades.parent_grades"))
    return redirect(url_for("dashboard.index"))


@grades_bp.route("/grades/student")
@login_required
def student_grades():
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash("Student profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
    classes = [e.class_ for e in enrollments]
    
    subject_grades = {}
    for class_obj in classes:
        submissions = Submission.query.filter_by(student_id=student.id).join(Assignment).filter(
            Assignment.class_id == class_obj.id
        ).all()
        
        graded_submissions = [s for s in submissions if s.grade]
        
        if graded_submissions:
            total_percentage = sum(s.grade.percentage for s in graded_submissions)
            avg_percentage = total_percentage / len(graded_submissions)
            letter_grade = calculate_letter_grade(avg_percentage)
            
            subject_grades[class_obj.id] = {
                "class": class_obj,
                "grade": letter_grade,
                "percentage": round(avg_percentage, 1),
                "graded_count": len(graded_submissions),
                "total_count": len(submissions),
            }
        else:
            subject_grades[class_obj.id] = {
                "class": class_obj,
                "grade": "—",
                "percentage": 0,
                "graded_count": 0,
                "total_count": 0,
            }
    
    overall_avg = student.get_average_grade()
    overall_letter = student.get_letter_grade()
    
    recent_submissions = Submission.query.filter_by(student_id=student.id).join(Assignment).order_by(
        Submission.submitted_at.desc()
    ).limit(10).all()
    
    for sub in recent_submissions:
        sub.grade_obj = Grade.query.filter_by(submission_id=sub.id).first()
    
    return render_template(
        "grades/student_grades.html",
        student=student,
        subject_grades=subject_grades,
        overall_avg=overall_avg,
        overall_letter=overall_letter,
        recent_submissions=recent_submissions,
    )


@grades_bp.route("/grades/teacher")
@login_required
def teacher_grades():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash("Teacher profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    classes = Class.query.filter_by(teacher_id=teacher.id, is_active=True).all()
    class_id = request.args.get("class_id", type=int)
    
    if class_id:
        selected_class = Class.query.get(class_id)
        if selected_class and selected_class.teacher_id == teacher.id:
            enrollments = Enrollment.query.filter_by(class_id=class_id, is_active=True).all()
            students = [e.student for e in enrollments]
            
            assignments = Assignment.query.filter_by(
                class_id=class_id,
                status="published"
            ).order_by(Assignment.due_date.desc()).all()
            
            student_grades = {}
            for student in students:
                student_grades[student.id] = {
                    "student": student,
                    "submissions": [],
                    "average": None,
                }
                
                total_percentage = 0
                graded_count = 0
                
                for assignment in assignments:
                    submission = Submission.query.filter_by(
                        assignment_id=assignment.id,
                        student_id=student.id
                    ).first()
                    
                    if submission and submission.grade:
                        student_grades[student.id]["submissions"].append({
                            "assignment": assignment,
                            "submission": submission,
                            "grade": submission.grade,
                        })
                        total_percentage += submission.grade.percentage
                        graded_count += 1
                
                if graded_count > 0:
                    student_grades[student.id]["average"] = round(total_percentage / graded_count, 1)
        else:
            selected_class = None
            student_grades = {}
            assignments = []
    else:
        selected_class = None
        student_grades = {}
        assignments = []
    
    return render_template(
        "grades/teacher_grades.html",
        teacher=teacher,
        classes=classes,
        selected_class=selected_class,
        student_grades=student_grades,
        assignments=assignments,
    )


@grades_bp.route("/grades/parent")
@login_required
def parent_grades():
    from app.models.user import Parent, StudentParent
    
    parent = Parent.query.filter_by(user_id=current_user.id).first()
    if not parent:
        flash("Parent profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    student_parent_links = StudentParent.query.filter_by(parent_id=parent.id).all()
    children = [link.student for link in student_parent_links]
    
    child_grades = {}
    for child in children:
        enrollments = Enrollment.query.filter_by(student_id=child.id, is_active=True).all()
        classes = [e.class_ for e in enrollments]
        
        subject_grades = {}
        for class_obj in classes:
            submissions = Submission.query.filter_by(student_id=child.id).join(Assignment).filter(
                Assignment.class_id == class_obj.id
            ).all()
            
            graded = [s for s in submissions if s.grade]
            if graded:
                avg = sum(s.grade.percentage for s in graded) / len(graded)
                subject_grades[class_obj.id] = {
                    "class": class_obj,
                    "grade": calculate_letter_grade(avg),
                    "percentage": round(avg, 1),
                }
        
        child_grades[child.id] = {
            "student": child,
            "subjects": subject_grades,
            "overall": child.get_letter_grade(),
        }
    
    return render_template(
        "grades/parent_grades.html",
        parent=parent,
        children=children,
        child_grades=child_grades,
    )


@grades_bp.route("/grades/submission/<int:submission_id>")
@login_required
def submission_detail(submission_id):
    submission = Submission.query.get_or_404(submission_id)
    
    if current_user.role == "student":
        if submission.student.user_id != current_user.id:
            flash("Access denied.", "danger")
            return redirect(url_for("grades.student_grades"))
    
    assignment = submission.assignment
    grade = Grade.query.filter_by(submission_id=submission_id).first()
    
    return render_template(
        "grades/submission_detail.html",
        submission=submission,
        assignment=assignment,
        grade=grade,
    )


@grades_bp.route("/grades/submission/<int:submission_id>/grade", methods=["GET", "POST"])
@login_required
def grade_submission(submission_id):
    if current_user.role != "teacher":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    submission = Submission.query.get_or_404(submission_id)
    
    if submission.assignment.class_.teacher_id != teacher.id:
        flash("Access denied.", "danger")
        return redirect(url_for("grades.teacher_grades"))
    
    form = GradeForm()
    
    existing_grade = Grade.query.filter_by(submission_id=submission_id).first()
    
    if form.validate_on_submit():
        if existing_grade:
            grade = existing_grade
        else:
            grade = Grade(submission_id=submission_id)
            db.session.add(grade)
        
        grade.total_score = form.total_score.data
        grade.feedback = form.feedback.data
        grade.private_feedback = form.private_feedback.data
        grade.ai_assisted = form.ai_assisted.data
        grade.graded_by_id = teacher.id
        grade.calculate_percentage()
        grade.graded_at = db.func.now()
        
        submission.status = "graded"
        
        if submission.student.xp_points is None:
            submission.student.xp_points = 0
        
        xp_earned = calculate_xp(grade)
        submission.student.xp_points += xp_earned
        
        transaction = PointTransaction(
            student_id=submission.student_id,
            amount=xp_earned,
            balance_after=submission.student.xp_points,
            reason="assignment_graded",
            description=f"XP earned for {assignment.title}",
            awarded_by_id=current_user.id,
            reference_type="submission",
            reference_id=submission_id,
        )
        db.session.add(transaction)
        
        check_and_award_badges(submission.student)
        
        db.session.commit()
        
        flash(f"Grade saved! Student earned {xp_earned} XP.", "success")
        return redirect(url_for("grades.submission_detail", submission_id=submission_id))
    
    if existing_grade:
        form.total_score.data = existing_grade.total_score
        form.feedback.data = existing_grade.feedback
        form.private_feedback.data = existing_grade.private_feedback
        form.ai_assisted.data = existing_grade.ai_assisted
    
    return render_template(
        "grades/grade_form.html",
        form=form,
        submission=submission,
        existing_grade=existing_grade,
    )


def calculate_letter_grade(percentage: float) -> str:
    if percentage >= 90:
        return "A"
    elif percentage >= 80:
        return "B"
    elif percentage >= 70:
        return "C"
    elif percentage >= 60:
        return "D"
    return "F"


def calculate_xp(grade: Grade) -> int:
    xp = 10
    if grade.percentage == 100:
        xp += 5
    elif grade.percentage >= 90:
        xp += 3
    elif grade.percentage >= 80:
        xp += 2
    return xp


def check_and_award_badges(student: Student):
    from app.models.gamification import Badge, StudentBadge, Streak
    
    submissions = Submission.query.filter_by(student_id=student.id).all()
    submission_count = len(submissions)
    
    badge = Badge.query.filter_by(code="first_submission").first()
    if badge:
        existing = StudentBadge.query.filter_by(student_id=student.id, badge_id=badge.id).first()
        if not existing and submission_count >= 1:
            student_badge = StudentBadge(
                student_id=student.id,
                badge_id=badge.id,
                context={"submission_id": submissions[0].id if submissions else None}
            )
            db.session.add(student_badge)
    
    streak = Streak.query.filter_by(student_id=student.id).first()
    if streak:
        badge = Badge.query.filter_by(code="streak_7").first()
        if badge and streak.current_streak >= 7:
            existing = StudentBadge.query.filter_by(student_id=student.id, badge_id=badge.id).first()
            if not existing:
                student_badge = StudentBadge(
                    student_id=student.id,
                    badge_id=badge.id,
                    context={"streak_days": streak.current_streak}
                )
                db.session.add(student_badge)
    
    perfect_count = sum(1 for s in submissions if s.grade and s.grade.percentage == 100)
    if perfect_count >= 5:
        badge = Badge.query.filter_by(code="perfectionist").first()
        if badge:
            existing = StudentBadge.query.filter_by(student_id=student.id, badge_id=badge.id).first()
            if not existing:
                student_badge = StudentBadge(
                    student_id=student.id,
                    badge_id=badge.id,
                    context={"perfect_scores": perfect_count}
                )
                db.session.add(student_badge)
