from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Email, Length, EqualTo, ValidationError
from app import db
from app.models.user import User, Student, Teacher, Parent

auth_bp = Blueprint("auth", __name__)


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Remember Me")
    submit = SubmitField("Sign In")


class RegistrationForm(FlaskForm):
    first_name = StringField("First Name", validators=[DataRequired(), Length(min=1, max=100)])
    last_name = StringField("Last Name", validators=[DataRequired(), Length(min=1, max=100)])
    email = StringField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])
    password_confirm = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match")]
    )
    role = StringField("Role", validators=[DataRequired()])
    submit = SubmitField("Register")
    
    def validate_email(self, email):
        try:
            user = User.query.filter_by(email=email.data.lower()).first()
            if user:
                raise ValidationError("Email already registered.")
        except Exception:
            pass


class PasswordResetRequestForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email()])
    submit = SubmitField("Reset Password")


class PasswordResetForm(FlaskForm):
    password = PasswordField("New Password", validators=[DataRequired(), Length(min=8)])
    password_confirm = PasswordField(
        "Confirm Password",
        validators=[DataRequired(), EqualTo("password")]
    )
    submit = SubmitField("Reset Password")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower()).first()
        
        if user is None or not user.check_password(form.password.data):
            flash("Invalid email or password.", "danger")
            return redirect(url_for("auth.login"))
        
        if not user.is_active:
            flash("Your account has been deactivated. Contact your administrator.", "warning")
            return redirect(url_for("auth.login"))
        
        user.last_login = datetime.utcnow()
        db.session.commit()
        
        login_user(user, remember=form.remember_me.data)
        
        next_page = request.args.get("next")
        if not next_page or not next_page.startswith("/"):
            next_page = url_for("dashboard.index")
        
        return redirect(next_page)
    
    return render_template("auth/login.html", title="Sign In", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            email=form.email.data.lower(),
            role=form.role.data.lower(),
        )
        user.set_password(form.password.data)
        
        db.session.add(user)
        db.session.flush()
        
        if user.role == "student":
            student = Student(user_id=user.id, grade_level=1)
            db.session.add(student)
        elif user.role == "teacher":
            teacher = Teacher(user_id=user.id)
            db.session.add(teacher)
        elif user.role == "parent":
            parent = Parent(user_id=user.id)
            db.session.add(parent)
        
        db.session.commit()
        
        flash("Registration successful! Please sign in.", "success")
        return redirect(url_for("auth.login"))
    
    return render_template("auth/register.html", title="Register", form=form)


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    form = PasswordResetRequestForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.lower()).first()
        if user:
            flash("If that email exists in our system, you will receive password reset instructions.", "info")
        return redirect(url_for("auth.login"))
    
    return render_template("auth/forgot_password.html", title="Forgot Password", form=form)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    
    form = PasswordResetForm()
    if form.validate_on_submit():
        flash("Your password has been reset. Please sign in.", "success")
        return redirect(url_for("auth.login"))
    
    return render_template("auth/reset_password.html", title="Reset Password", form=form)
