from datetime import datetime
from typing import Optional
from flask_login import UserMixin
from app import db, bcrypt


class User(UserMixin, db.Model):
    __tablename__ = "users"
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255))
    role = db.Column(db.String(20), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    avatar_url = db.Column(db.String(500))
    phone = db.Column(db.String(20))
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=True)
    email_verified = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    last_login = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    student = db.relationship("Student", backref="user", uselist=False, lazy=True)
    teacher = db.relationship("Teacher", backref="user", uselist=False, lazy=True)
    parent = db.relationship("Parent", backref="user", uselist=False, lazy=True)
    school = db.relationship("School", backref="users", lazy=True)
    sent_messages = db.relationship("Message", foreign_keys="Message.sender_id", backref="sender", lazy=True)
    
    def set_password(self, password: str) -> None:
        self.password_hash = bcrypt.generate_password_hash(password).decode("utf-8")
    
    def check_password(self, password: str) -> bool:
        return bcrypt.check_password_hash(self.password_hash, password)
    
    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"
    
    @property
    def initials(self) -> str:
        return f"{self.first_name[0]}{self.last_name[0]}".upper()
    
    def __repr__(self) -> str:
        return f"<User {self.email}>"


class Student(db.Model):
    __tablename__ = "students"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    student_number = db.Column(db.String(50))
    grade_level = db.Column(db.Integer, nullable=False)
    graduation_year = db.Column(db.Integer)
    onboarding_completed = db.Column(db.Boolean, default=False)
    last_active = db.Column(db.DateTime)
    xp_points = db.Column(db.Integer, default=0)
    current_streak = db.Column(db.Integer, default=0)
    streak_start_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    enrollments = db.relationship("Enrollment", backref="student", lazy=True, cascade="all, delete-orphan")
    submissions = db.relationship("Submission", backref="student", lazy=True)
    badges = db.relationship("StudentBadge", backref="student", lazy=True)
    
    @property
    def grade_level_display(self) -> str:
        if self.grade_level == 0:
            return "Kindergarten"
        return f"Grade {self.grade_level}"
    
    def get_average_grade(self) -> Optional[float]:
        from app.models.grades import Grade, Submission
        grades = Grade.query.join(Submission).filter(Submission.student_id == self.id).all()
        if not grades:
            return None
        return sum(g.percentage for g in grades) / len(grades)
    
    def get_letter_grade(self) -> Optional[str]:
        avg = self.get_average_grade()
        if avg is None:
            return None
        if avg >= 90:
            return "A"
        elif avg >= 80:
            return "B"
        elif avg >= 70:
            return "C"
        elif avg >= 60:
            return "D"
        return "F"


class Teacher(db.Model):
    __tablename__ = "teachers"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    employee_number = db.Column(db.String(50))
    title = db.Column(db.String(100))
    department = db.Column(db.String(100))
    hire_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    classes = db.relationship("Class", backref="teacher", lazy=True)
    
    @property
    def full_title(self) -> str:
        return f"{self.title or 'Teacher'} {self.user.full_name}" if self.title else self.user.full_name


class Parent(db.Model):
    __tablename__ = "parents"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    relationship = db.Column(db.String(50), default="parent")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student_parents = db.relationship("StudentParent", backref="parent", lazy=True)
    
    @property
    def children(self):
        return [sp.student for sp in self.student_parents]


class StudentParent(db.Model):
    __tablename__ = "student_parents"
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey("parents.id"), nullable=False)
    relationship = db.Column(db.String(50), nullable=False)
    is_primary = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship("Student", backref="parent_links")
    
    __table_args__ = (
        db.UniqueConstraint("student_id", "parent_id"),
    )


class School(db.Model):
    __tablename__ = "schools"
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    timezone = db.Column(db.String(50), default="America/New_York")
    address = db.Column(db.Text)
    city = db.Column(db.String(100))
    state = db.Column(db.String(50))
    zip_code = db.Column(db.String(20))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(255))
    logo_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    terms = db.relationship("Term", backref="school", lazy=True)
    subjects = db.relationship("Subject", backref="school", lazy=True)
    classes = db.relationship("Class", backref="school", lazy=True)
    admins = db.relationship("SchoolAdmin", backref="school", lazy=True)


class SchoolAdmin(db.Model):
    __tablename__ = "school_admins"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False)
    role = db.Column(db.String(50), default="admin")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship("User", backref="admin_schools")
