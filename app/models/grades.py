from datetime import datetime
from typing import Optional, List
from app import db


class Assignment(db.Model):
    __tablename__ = "assignments"
    
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    created_by_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    instructions = db.Column(db.Text)
    due_date = db.Column(db.DateTime)
    available_from = db.Column(db.DateTime)
    available_until = db.Column(db.DateTime)
    points_possible = db.Column(db.Float, default=100)
    category = db.Column(db.String(50), default="assignment")
    allow_late = db.Column(db.Boolean, default=True)
    allow_resubmit = db.Column(db.Boolean, default=False)
    max_resubmits = db.Column(db.Integer, default=0)
    rubric = db.Column(db.JSON)
    status = db.Column(db.String(20), default="draft")
    published_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    submissions = db.relationship("Submission", backref="assignment", lazy=True, cascade="all, delete-orphan")
    attachments = db.relationship("AssignmentAttachment", backref="assignment", lazy=True, cascade="all, delete-orphan")
    
    @property
    def is_published(self) -> bool:
        return self.status == "published" and (
            self.available_from is None or datetime.utcnow() >= self.available_from
        )
    
    @property
    def is_past_due(self) -> bool:
        return self.due_date and datetime.utcnow() > self.due_date
    
    @property
    def submission_count(self) -> int:
        return len(self.submissions)
    
    @property
    def graded_count(self) -> int:
        return len([s for s in self.submissions if s.grade])
    
    @property
    def completion_rate(self) -> float:
        class_enrollment_count = self.class_.enrollment_count if self.class_ else 0
        if class_enrollment_count == 0:
            return 0.0
        return (self.submission_count / class_enrollment_count) * 100
    
    def get_student_submission(self, student_id: int) -> Optional["Submission"]:
        return Submission.query.filter_by(
            assignment_id=self.id,
            student_id=student_id
        ).first()


class Submission(db.Model):
    __tablename__ = "submissions"
    
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignments.id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    content = db.Column(db.Text)
    file_urls = db.Column(db.JSON, default=list)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_late = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default="submitted")
    resubmit_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    grade = db.relationship("Grade", backref="submission", uselist=False, lazy=True)
    
    __table_args__ = (
        db.UniqueConstraint("assignment_id", "student_id"),
    )
    
    def check_late(self) -> bool:
        if self.assignment.due_date:
            self.is_late = self.submitted_at > self.assignment.due_date
        return self.is_late


class Grade(db.Model):
    __tablename__ = "grades"
    
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("submissions.id"), unique=True, nullable=False)
    graded_by_id = db.Column(db.Integer, db.ForeignKey("teachers.id"), nullable=True)
    total_score = db.Column(db.Float)
    percentage = db.Column(db.Float)
    letter_grade = db.Column(db.String(2))
    late_penalty = db.Column(db.Float, default=0)
    rubric_scores = db.Column(db.JSON)
    feedback = db.Column(db.Text)
    private_feedback = db.Column(db.Text)
    ai_assisted = db.Column(db.Boolean, default=False)
    graded_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    graded_by = db.relationship("Teacher", backref="grades")
    
    def calculate_percentage(self) -> float:
        if self.submission and self.submission.assignment:
            max_points = self.submission.assignment.points_possible
            if max_points > 0:
                self.percentage = (self.total_score / max_points) * 100
                self.apply_letter_grade()
        return self.percentage or 0
    
    def apply_letter_grade(self) -> str:
        pct = self.percentage or 0
        if pct >= 90:
            self.letter_grade = "A"
        elif pct >= 80:
            self.letter_grade = "B"
        elif pct >= 70:
            self.letter_grade = "C"
        elif pct >= 60:
            self.letter_grade = "D"
        else:
            self.letter_grade = "F"
        return self.letter_grade
    
    def apply_late_penalty(self, penalty_percent: float = 10) -> float:
        if self.submission and self.submission.is_late:
            self.late_penalty = (self.total_score * penalty_percent) / 100
            self.total_score -= self.late_penalty
            self.calculate_percentage()
        return self.late_penalty


class AssignmentAttachment(db.Model):
    __tablename__ = "assignment_attachments"
    
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey("assignments.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(50))
    file_size = db.Column(db.Integer)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("teachers.id"))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
