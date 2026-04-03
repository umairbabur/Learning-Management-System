from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, DateTimeField, FloatField, SelectField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length, Optional
from werkzeug.utils import secure_filename
from sqlalchemy import or_, and_, desc
import os
import uuid
from app import db
from app.models.user import Student, Teacher
from app.models.academic import Class, Enrollment
from app.models.grades import Assignment, Submission, Grade, AssignmentAttachment
from app.models.gamification import Streak, Badge, StudentBadge, PointTransaction
from app.models.communication import Notification

assignments_bp = Blueprint("assignments", __name__)


class AssignmentForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=255)])
    description = TextAreaField("Description", validators=[Optional()])
    instructions = TextAreaField("Instructions", validators=[Optional()])
    due_date = DateTimeField("Due Date", format="%Y-%m-%d %H:%M", validators=[Optional()])
    available_from = DateTimeField("Available From", format="%Y-%m-%d %H:%M", validators=[Optional()])
    available_until = DateTimeField("Available Until", format="%Y-%m-%d %H:%M", validators=[Optional()])
    points_possible = FloatField("Points", validators=[DataRequired()], default=100)
    category = SelectField("Category", choices=[
        ("assignment", "Assignment"),
        ("quiz", "Quiz"),
        ("test", "Test"),
        ("project", "Project"),
        ("homework", "Homework"),
        ("participation", "Participation"),
    ], default="assignment")
    allow_late = BooleanField("Allow Late Submissions", default=True)
    allow_resubmit = BooleanField("Allow Resubmissions", default=False)
    max_resubmits = SelectField("Max Resubmits", choices=[
        ("0", "0"), ("1", "1"), ("2", "2"), ("3", "3")
    ], default="0")
    submit = SubmitField("Create Assignment")


class SubmissionForm(FlaskForm):
    content = TextAreaField("Your Work")
    submit = SubmitField("Submit")


def allowed_file(filename: str) -> bool:
    allowed = current_app.config.get("ALLOWED_EXTENSIONS", {"txt", "pdf", "png", "jpg", "jpeg", "gif"})
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed


@assignments_bp.route("/assignments")
@login_required
def index():
    if current_user.role == "student":
        return redirect(url_for("assignments.student_index"))
    elif current_user.role == "teacher":
        return redirect(url_for("assignments.teacher_index"))
    return redirect(url_for("dashboard.index"))


@assignments_bp.route("/assignments/student")
@login_required
def student_index():
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        flash("Student profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
    classes = [e.class_ for e in enrollments]
    class_ids = [c.id for c in classes]
    
    filter_type = request.args.get("filter", "all")
    sort_by = request.args.get("sort", "due_date")
    
    query = Assignment.query.filter(
        Assignment.class_id.in_(class_ids),
        Assignment.status == "published"
    )
    
    if filter_type == "upcoming":
        query = query.filter(Assignment.due_date >= datetime.utcnow())
    elif filter_type == "past":
        query = query.filter(Assignment.due_date < datetime.utcnow())
    elif filter_type == "submitted":
        submission_ids = [s.assignment_id for s in student.submissions]
        query = query.filter(Assignment.id.in_(submission_ids))
    elif filter_type == "pending":
        submission_ids = [s.assignment_id for s in student.submissions]
        query = query.filter(~Assignment.id.in_(submission_ids))
    
    if sort_by == "due_date":
        query = query.order_by(Assignment.due_date.asc().nullslast())
    elif sort_by == "title":
        query = query.order_by(Assignment.title.asc())
    elif sort_by == "points":
        query = query.order_by(Assignment.points_possible.desc())
    
    assignments = query.all()
    
    submission_map = {s.assignment_id: s for s in student.submissions}
    
    for assignment in assignments:
        assignment.user_submission = submission_map.get(assignment.id)
    
    return render_template(
        "assignments/student_index.html",
        assignments=assignments,
        filter_type=filter_type,
        sort_by=sort_by,
    )


@assignments_bp.route("/assignments/teacher")
@login_required
def teacher_index():
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash("Teacher profile not found.", "danger")
        return redirect(url_for("dashboard.index"))
    
    classes = Class.query.filter_by(teacher_id=teacher.id, is_active=True).all()
    class_ids = [c.id for c in classes]
    
    filter_type = request.args.get("filter", "all")
    
    query = Assignment.query.filter(Assignment.class_id.in_(class_ids))
    
    if filter_type == "draft":
        query = query.filter(Assignment.status == "draft")
    elif filter_type == "published":
        query = query.filter(Assignment.status == "published")
    elif filter_type == "archived":
        query = query.filter(Assignment.status == "archived")
    
    assignments = query.order_by(desc(Assignment.created_at)).all()
    
    for assignment in assignments:
        assignment.submission_count = len(assignment.submissions)
        assignment.graded_count = len([s for s in assignment.submissions if s.grade])
    
    return render_template(
        "assignments/teacher_index.html",
        assignments=assignments,
        classes=classes,
        filter_type=filter_type,
    )


@assignments_bp.route("/classes/<int:class_id>/assignments/create", methods=["GET", "POST"])
@login_required
def create(class_id):
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    if not teacher:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    class_obj = Class.query.get_or_404(class_id)
    if class_obj.teacher_id != teacher.id:
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    form = AssignmentForm()
    form.category.choices = [
        ("assignment", "Assignment"),
        ("quiz", "Quiz"),
        ("test", "Test"),
        ("project", "Project"),
        ("homework", "Homework"),
        ("participation", "Participation"),
    ]
    
    if form.validate_on_submit():
        assignment = Assignment(
            class_id=class_id,
            created_by_id=teacher.id,
            title=form.title.data,
            description=form.description.data,
            instructions=form.instructions.data,
            due_date=form.due_date.data,
            available_from=form.available_from.data,
            available_until=form.available_until.data,
            points_possible=form.points_possible.data,
            category=form.category.data,
            allow_late=form.allow_late.data,
            allow_resubmit=form.allow_resubmit.data,
            max_resubmits=int(form.max_resubmits.data),
            status="draft",
        )
        
        db.session.add(assignment)
        db.session.commit()
        
        flash("Assignment created. You can now publish it.", "success")
        return redirect(url_for("assignments.detail", assignment_id=assignment.id))
    
    return render_template(
        "assignments/create.html",
        form=form,
        class_obj=class_obj,
    )


@assignments_bp.route("/assignments/<int:assignment_id>")
@login_required
def detail(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    
    if current_user.role == "student":
        student = Student.query.filter_by(user_id=current_user.id).first()
        enrollment = Enrollment.query.filter_by(
            student_id=student.id,
            class_id=assignment.class_id,
            is_active=True
        ).first()
        
        if not enrollment:
            flash("You are not enrolled in this class.", "danger")
            return redirect(url_for("assignments.student_index"))
        
        submission = Submission.query.filter_by(
            assignment_id=assignment_id,
            student_id=student.id
        ).first()
        
        return render_template(
            "assignments/student_detail.html",
            assignment=assignment,
            submission=submission,
        )
    
    elif current_user.role == "teacher":
        teacher = Teacher.query.filter_by(user_id=current_user.id).first()
        if assignment.class_.teacher_id != teacher.id:
            flash("Access denied.", "danger")
            return redirect(url_for("assignments.teacher_index"))
        
        submissions = Submission.query.filter_by(assignment_id=assignment_id).all()
        for sub in submissions:
            sub.grade_obj = Grade.query.filter_by(submission_id=sub.id).first()
        
        return render_template(
            "assignments/teacher_detail.html",
            assignment=assignment,
            submissions=submissions,
        )
    
    return redirect(url_for("dashboard.index"))


@assignments_bp.route("/assignments/<int:assignment_id>/submit", methods=["POST"])
@login_required
def submit(assignment_id):
    if current_user.role != "student":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    assignment = Assignment.query.get_or_404(assignment_id)
    
    enrollment = Enrollment.query.filter_by(
        student_id=student.id,
        class_id=assignment.class_id,
        is_active=True
    ).first()
    
    if not enrollment:
        flash("You are not enrolled in this class.", "danger")
        return redirect(url_for("assignments.student_index"))
    
    submission = Submission.query.filter_by(
        assignment_id=assignment_id,
        student_id=student.id
    ).first()
    
    if submission and not assignment.allow_resubmit:
        flash("Resubmissions are not allowed for this assignment.", "warning")
        return redirect(url_for("assignments.detail", assignment_id=assignment_id))
    
    content = request.form.get("content", "")
    
    file_urls = []
    if "files" in request.files:
        files = request.files.getlist("files")
        upload_folder = current_app.config.get("UPLOAD_FOLDER", "uploads")
        os.makedirs(upload_folder, exist_ok=True)
        
        for file in files:
            if file and file.filename and allowed_file(file.filename):
                ext = file.filename.rsplit(".", 1)[1].lower()
                filename = f"{uuid.uuid4()}.{ext}"
                file.save(os.path.join(upload_folder, filename))
                file_urls.append(filename)
    
    if submission:
        submission.content = content
        submission.file_urls = file_urls if file_urls else submission.file_urls
        submission.submitted_at = datetime.utcnow()
        submission.resubmit_count += 1
        submission.check_late()
    else:
        submission = Submission(
            assignment_id=assignment_id,
            student_id=student.id,
            content=content,
            file_urls=file_urls,
            submitted_at=datetime.utcnow(),
        )
        submission.check_late()
        db.session.add(submission)
    
    streak = Streak.query.filter_by(student_id=student.id).first()
    if not streak:
        streak = Streak(student_id=student.id)
        db.session.add(streak)
    streak.record_activity()
    
    db.session.commit()
    
    flash("Assignment submitted successfully!", "success")
    return redirect(url_for("assignments.detail", assignment_id=assignment_id))


@assignments_bp.route("/assignments/<int:assignment_id>/publish", methods=["POST"])
@login_required
def publish(assignment_id):
    if current_user.role != "teacher":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    assignment = Assignment.query.get_or_404(assignment_id)
    
    if assignment.class_.teacher_id != teacher.id:
        flash("Access denied.", "danger")
        return redirect(url_for("assignments.teacher_index"))
    
    assignment.status = "published"
    assignment.published_at = datetime.utcnow()
    db.session.commit()
    
    flash("Assignment published!", "success")
    return redirect(url_for("assignments.detail", assignment_id=assignment_id))


@assignments_bp.route("/assignments/<int:assignment_id>/delete", methods=["POST"])
@login_required
def delete(assignment_id):
    if current_user.role != "teacher":
        flash("Access denied.", "danger")
        return redirect(url_for("dashboard.index"))
    
    teacher = Teacher.query.filter_by(user_id=current_user.id).first()
    assignment = Assignment.query.get_or_404(assignment_id)
    
    if assignment.class_.teacher_id != teacher.id:
        flash("Access denied.", "danger")
        return redirect(url_for("assignments.teacher_index"))
    
    db.session.delete(assignment)
    db.session.commit()
    
    flash("Assignment deleted.", "info")
    return redirect(url_for("assignments.teacher_index"))
