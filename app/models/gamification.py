from datetime import datetime, date
from typing import Optional, List
from app import db


class Badge(db.Model):
    __tablename__ = "badges"
    
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    long_description = db.Column(db.Text)
    icon_url = db.Column(db.String(500))
    color = db.Column(db.String(7), default="#6366F1")
    rarity = db.Column(db.String(20), default="common")
    rules = db.Column(db.JSON)
    points = db.Column(db.Integer, default=0)
    xp_reward = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    available_from = db.Column(db.DateTime)
    available_until = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student_badges = db.relationship("StudentBadge", backref="badge", lazy=True)
    
    def __repr__(self) -> str:
        return f"<Badge {self.code}>"


class StudentBadge(db.Model):
    __tablename__ = "student_badges"
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    badge_id = db.Column(db.Integer, db.ForeignKey("badges.id"), nullable=False)
    earned_at = db.Column(db.DateTime, default=datetime.utcnow)
    context = db.Column(db.JSON, default=dict)
    is_shared = db.Column(db.Boolean, default=False)
    shared_at = db.Column(db.DateTime)
    
    __table_args__ = (
        db.UniqueConstraint("student_id", "badge_id", "earned_at"),
    )


class Streak(db.Model):
    __tablename__ = "streaks"
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), unique=True, nullable=False)
    current_streak = db.Column(db.Integer, default=0)
    streak_start_date = db.Column(db.Date)
    last_activity_date = db.Column(db.Date)
    longest_streak = db.Column(db.Integer, default=0)
    longest_streak_start = db.Column(db.Date)
    longest_streak_end = db.Column(db.Date)
    has_freeze = db.Column(db.Boolean, default=False)
    freeze_start = db.Column(db.Date)
    freeze_end = db.Column(db.Date)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    student = db.relationship("Student", backref=db.backref("streak", uselist=False))
    
    def record_activity(self) -> bool:
        today = date.today()
        
        if self.last_activity_date == today:
            return False
        
        if self.last_activity_date == today - timedelta(days=1):
            self.current_streak += 1
        elif self.last_activity_date and self.last_activity_date < today - timedelta(days=1):
            self.current_streak = 1
        
        self.last_activity_date = today
        
        if not self.streak_start_date:
            self.streak_start_date = today
        
        if self.current_streak > self.longest_streak:
            self.longest_streak = self.current_streak
            self.longest_streak_start = self.streak_start_date
            self.longest_streak_end = today
        
        student = Student.query.get(self.student_id)
        if student:
            student.current_streak = self.current_streak
        
        db.session.commit()
        return True
    
    def activate_freeze(self, start: date, end: date) -> None:
        self.has_freeze = True
        self.freeze_start = start
        self.freeze_end = end


class Leaderboard(db.Model):
    __tablename__ = "leaderboards"
    
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=True)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    period_type = db.Column(db.String(20), default="weekly")
    period_start = db.Column(db.Date)
    period_end = db.Column(db.Date)
    scope = db.Column(db.String(20), default="school")
    grade_level = db.Column(db.Integer)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    entries = db.relationship("LeaderboardEntry", backref="leaderboard", lazy=True, cascade="all, delete-orphan")


class LeaderboardEntry(db.Model):
    __tablename__ = "leaderboard_entries"
    
    id = db.Column(db.Integer, primary_key=True)
    leaderboard_id = db.Column(db.Integer, db.ForeignKey("leaderboards.id"), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    rank = db.Column(db.Integer, nullable=False)
    score = db.Column(db.Integer, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    student = db.relationship("Student", backref="leaderboard_entries")
    
    __table_args__ = (
        db.UniqueConstraint("leaderboard_id", "student_id"),
    )


class PointTransaction(db.Model):
    __tablename__ = "point_transactions"
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False)
    balance_after = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    awarded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship("Student", backref="point_transactions")
    awarded_by = db.relationship("User", backref="awarded_points")


from datetime import timedelta
