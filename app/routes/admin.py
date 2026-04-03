from datetime import datetime, date
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length, Optional
from sqlalchemy import desc, func
from app import db
from app.models.user import User, Student, Teacher, Parent, School, SchoolAdmin
from app.models.academic import Class, Enrollment, Term, Subject
from app.models.gamification import Badge

admin_bp = Blueprint("admin", __name__)


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.role != "admin":
            admin_link = SchoolAdmin.query.filter_by(user_id=current_user.id).first()
            if not admin_link:
                flash("Admin access required.", "danger")
                return redirect(url_for("dashboard.index"))
        return f(*args, **kwargs)
    return decorated_function


@admin_bp.route("/admin")
@login_required
@admin_required
def index():
    admin_link = SchoolAdmin.query.filter_by(user_id=current_user.id).first()
    school = admin_link.school if admin_link else None
    
    student_count = Student.query.join(User).filter(User.school_id == school.id).count() if school else User.query.filter_by(role="student").count()
    teacher_count = Teacher.query.join(User).filter(User.school_id == school.id).count() if school else User.query.filter_by(role="teacher").count()
    parent_count = Parent.query.join(User).filter(User.school_id == school.id).count() if school else User.query.filter_by(role="parent").count()
    class_count = Class.query.filter_by(school_id=school.id, is_active=True).count() if school else Class.query.filter_by(is_active=True).count()
    
    stats = {
        "students": student_count,
        "teachers": teacher_count,
        "parents": parent_count,
        "classes": class_count,
    }
    
    return render_template("admin/index.html", school=school, stats=stats)


@admin_bp.route("/admin/users")
@login_required
@admin_required
def users():
    role_filter = request.args.get("role", "all")
    status_filter = request.args.get("status", "active")
    search = request.args.get("search", "")
    
    query = User.query
    
    if role_filter != "all":
        query = query.filter(User.role == role_filter)
    
    if status_filter == "active":
        query = query.filter(User.is_active == True)
    elif status_filter == "inactive":
        query = query.filter(User.is_active == False)
    
    if search:
        query = query.filter(
            db.or_(
                User.first_name.ilike(f"%{search}%"),
                User.last_name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%")
            )
        )
    
    users_list = query.order_by(User.last_name.asc()).all()
    
    return render_template(
        "admin/users.html",
        users=users_list,
        role_filter=role_filter,
        status_filter=status_filter,
        search=search,
    )


@admin_bp.route("/admin/users/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_user():
    from flask_wtf import FlaskForm
    from wtforms import StringField, SelectField, IntegerField, PasswordField, SubmitField
    from wtforms.validators import DataRequired, Email, Length, Optional
    
    class CreateUserForm(FlaskForm):
        first_name = StringField("First Name", validators=[DataRequired(), Length(max=100)])
        last_name = StringField("Last Name", validators=[DataRequired(), Length(max=100)])
        email = StringField("Email", validators=[DataRequired(), Email()])
        password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])
        role = SelectField("Role", choices=[
            ("student", "Student"),
            ("teacher", "Teacher"),
            ("parent", "Parent"),
            ("admin", "Administrator"),
        ], validators=[DataRequired()])
        grade_level = IntegerField("Grade Level (for students)", validators=[Optional()])
        submit = SubmitField("Create User")
    
    form = CreateUserForm()
    
    if form.validate_on_submit():
        existing = User.query.filter_by(email=form.email.data.lower()).first()
        if existing:
            flash("Email already exists.", "danger")
            return render_template("admin/create_user.html", form=form)
        
        user = User(
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            email=form.email.data.lower(),
            role=form.role.data,
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.flush()
        
        if user.role == "student":
            student = Student(
                user_id=user.id,
                grade_level=form.grade_level.data or 1
            )
            db.session.add(student)
        elif user.role == "teacher":
            teacher = Teacher(user_id=user.id)
            db.session.add(teacher)
        elif user.role == "parent":
            parent = Parent(user_id=user.id)
            db.session.add(parent)
        
        db.session.commit()
        
        flash(f"User {user.full_name} created successfully!", "success")
        return redirect(url_for("admin.users"))
    
    return render_template("admin/create_user.html", form=form)


@admin_bp.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def edit_user(user_id):
    user = User.query.get_or_404(user_id)
    
    from flask_wtf import FlaskForm
    from wtforms import StringField, SelectField, IntegerField, BooleanField, SubmitField
    from wtforms.validators import DataRequired, Email, Length, Optional
    
    class EditUserForm(FlaskForm):
        first_name = StringField("First Name", validators=[DataRequired(), Length(max=100)])
        last_name = StringField("Last Name", validators=[DataRequired(), Length(max=100)])
        email = StringField("Email", validators=[DataRequired(), Email()])
        role = SelectField("Role", choices=[
            ("student", "Student"),
            ("teacher", "Teacher"),
            ("parent", "Parent"),
            ("admin", "Administrator"),
        ], validators=[DataRequired()])
        is_active = BooleanField("Active")
        submit = SubmitField("Save Changes")
    
    form = EditUserForm()
    
    if form.validate_on_submit():
        user.first_name = form.first_name.data
        user.last_name = form.last_name.data
        user.email = form.email.data.lower()
        user.role = form.role.data
        user.is_active = form.is_active.data
        
        db.session.commit()
        
        flash(f"User {user.full_name} updated!", "success")
        return redirect(url_for("admin.users"))
    
    form.first_name.data = user.first_name
    form.last_name.data = user.last_name
    form.email.data = user.email
    form.role.data = user.role
    form.is_active.data = user.is_active
    
    return render_template("admin/edit_user.html", form=form, user=user)


@admin_bp.route("/admin/classes")
@login_required
@admin_required
def classes():
    classes_list = Class.query.order_by(Class.name.asc()).all()
    
    class_data = []
    for class_obj in classes_list:
        enrollment_count = Enrollment.query.filter_by(class_id=class_obj.id, is_active=True).count()
        class_data.append({
            "class": class_obj,
            "enrollment_count": enrollment_count,
            "teacher": class_obj.teacher.user if class_obj.teacher else None,
            "subject": class_obj.subject,
            "term": class_obj.term,
        })
    
    return render_template("admin/classes.html", class_data=class_data)


@admin_bp.route("/admin/classes/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_class():
    from flask_wtf import FlaskForm
    from wtforms import StringField, SelectField, IntegerField, SubmitField
    from wtforms.validators import DataRequired, Optional
    
    class CreateClassForm(FlaskForm):
        name = StringField("Class Name", validators=[DataRequired()])
        code = StringField("Code", validators=[Optional()])
        section = StringField("Section", validators=[Optional()])
        subject_id = SelectField("Subject", coerce=int, validators=[DataRequired()])
        teacher_id = SelectField("Teacher", coerce=int, validators=[DataRequired()])
        term_id = SelectField("Term", coerce=int, validators=[DataRequired()])
        max_students = IntegerField("Max Students", default=30)
        submit = SubmitField("Create Class")
    
    form = CreateClassForm()
    
    subjects = Subject.query.all()
    form.subject_id.choices = [(s.id, s.name) for s in subjects]
    
    teachers = Teacher.query.join(User).all()
    form.teacher_id.choices = [(t.id, t.user.full_name) for t in teachers]
    
    terms = Term.query.filter_by(is_active=True).all()
    form.term_id.choices = [(t.id, t.name) for t in terms]
    
    if form.validate_on_submit():
        class_obj = Class(
            name=form.name.data,
            code=form.code.data,
            section=form.section.data,
            subject_id=form.subject_id.data,
            teacher_id=form.teacher_id.data,
            term_id=form.term_id.data,
            max_students=form.max_students.data,
        )
        
        db.session.add(class_obj)
        db.session.commit()
        
        flash(f"Class {class_obj.name} created!", "success")
        return redirect(url_for("admin.classes"))
    
    return render_template("admin/create_class.html", form=form)


@admin_bp.route("/admin/enrollments")
@login_required
@admin_required
def enrollments():
    enrollment_list = Enrollment.query.order_by(Enrollment.enrolled_date.desc()).limit(100).all()
    
    enrollment_data = []
    for enrollment in enrollment_list:
        enrollment_data.append({
            "enrollment": enrollment,
            "student": enrollment.student,
            "class": enrollment.class_,
        })
    
    return render_template("admin/enrollments.html", enrollment_data=enrollment_data)


@admin_bp.route("/admin/enrollments/create", methods=["GET", "POST"])
@login_required
@admin_required
def create_enrollment():
    from flask_wtf import FlaskForm
    from wtforms import SelectField, SubmitField
    from wtforms.validators import DataRequired
    
    class CreateEnrollmentForm(FlaskForm):
        student_id = SelectField("Student", coerce=int, validators=[DataRequired()])
        class_id = SelectField("Class", coerce=int, validators=[DataRequired()])
        submit = SubmitField("Enroll Student")
    
    form = CreateEnrollmentForm()
    
    students = Student.query.join(User).filter(User.is_active == True).order_by(User.last_name).all()
    form.student_id.choices = [(s.id, s.user.full_name) for s in students]
    
    classes_list = Class.query.filter_by(is_active=True).order_by(Class.name).all()
    form.class_id.choices = [(c.id, f"{c.name} ({c.teacher.user.full_name if c.teacher else 'No Teacher'})") for c in classes_list]
    
    if form.validate_on_submit():
        existing = Enrollment.query.filter_by(
            student_id=form.student_id.data,
            class_id=form.class_id.data
        ).first()
        
        if existing:
            existing.is_active = True
            flash("Student already enrolled. Re-activated enrollment.", "info")
        else:
            enrollment = Enrollment(
                student_id=form.student_id.data,
                class_id=form.class_id.data,
            )
            db.session.add(enrollment)
            flash("Student enrolled successfully!", "success")
        
        db.session.commit()
        return redirect(url_for("admin.enrollments"))
    
    return render_template("admin/create_enrollment.html", form=form)


@admin_bp.route("/admin/badges")
@login_required
@admin_required
def badges():
    badge_list = Badge.query.order_by(Badge.name.asc()).all()
    return render_template("admin/badges.html", badges=badge_list)


@admin_bp.route("/admin/settings")
@login_required
@admin_required
def settings():
    return render_template("admin/settings.html")


@admin_bp.route("/admin/reports")
@login_required
@admin_required
def reports():
    return render_template("admin/reports.html")
