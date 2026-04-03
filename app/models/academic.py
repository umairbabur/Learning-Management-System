from datetime import datetime, date
from typing import Optional, List
from app import db


class Term(db.Model):
    __tablename__ = "terms"
    
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    short_name = db.Column(db.String(20))
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    weight = db.Column(db.Float, default=1.0)
    is_current = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    classes = db.relationship("Class", backref="term", lazy=True)
    
    @property
    def is_in_progress(self) -> bool:
        today = date.today()
        return self.start_date <= today <= self.end_date
    
    def __repr__(self) -> str:
        return f"<Term {self.name}>"


class Subject(db.Model):
    __tablename__ = "subjects"
    
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20))
    category = db.Column(db.String(50))
    color = db.Column(db.String(7), default="#6366F1")
    icon = db.Column(db.String(50))
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    classes = db.relationship("Class", backref="subject", lazy=True)
    
    def __repr__(self) -> str:
        return f"<Subject {self.name}>"


class Class(db.Model):
    __tablename__ = "classes"
    
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    code = db.Column(db.String(20))
    section = db.Column(db.String(20))
    schedule_days = db.Column(db.String(20))
    start_time = db.Column(db.Time)
    end_time = db.Column(db.Time)
    location = db.Column(db.String(100))
    max_students = db.Column(db.Integer, default=30)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    enrollments = db.relationship("Enrollment", backref="class", lazy=True, cascade="all, delete-orphan")
    assignments = db.relationship("Assignment", backref="class", lazy=True, cascade="all, delete-orphan")
    announcements = db.relationship("Announcement", backref="class", lazy=True, cascade="all, delete-orphan")
    
    @property
    def student_count(self) -> int:
        return len([e for e in self.enrollments if e.is_active])
    
    @property
    def current_assignments(self) -> List["Assignment"]:
        return [a for a in self.assignments if a.is_published]
    
    def get_class_average(self) -> Optional[float]:
        from app.models.grades import Grade
        grades = []
        for enrollment in self.enrollments:
            if enrollment.is_active:
                student_grades = Grade.query.join(
                    db.models.submission
                ).filter(
                    db.models.submission.student_id == enrollment.student_id
                ).all()
                grades.extend([g.percentage for g in student_grades])
        return sum(grades) / len(grades) if grades else None


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    enrolled_date = db.Column(db.DateTime, default=datetime.utcnow)
    dropped_date = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    
    __table_args__ = (
        db.UniqueConstraint("student_id", "class_id"),
    )
    
    def __repr__(self) -> str:
        return f"<Enrollment {self.student_id} in {self.class_id}>"
