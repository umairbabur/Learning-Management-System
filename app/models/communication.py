from datetime import datetime
from typing import Optional, List
from app import db


class Message(db.Model):
    __tablename__ = "messages"
    
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=True)
    thread_id = db.Column(db.String(36), nullable=False)
    subject = db.Column(db.String(255))
    body = db.Column(db.Text, nullable=False)
    priority = db.Column(db.String(20), default="normal")
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    is_archived = db.Column(db.Boolean, default=False)
    parent_visible = db.Column(db.Boolean, default=True)
    student_visible = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    recipient = db.relationship("User", foreign_keys=[recipient_id], backref="received_messages")
    attachments = db.relationship("MessageAttachment", backref="message", lazy=True, cascade="all, delete-orphan")
    
    def mark_as_read(self) -> None:
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.utcnow()


class MessageThread(db.Model):
    __tablename__ = "message_threads"
    
    id = db.Column(db.Integer, primary_key=True)
    thread_id = db.Column(db.String(36), unique=True, nullable=False)
    type = db.Column(db.String(20), default="direct")
    participant_ids = db.Column(db.JSON, default=list)
    subject = db.Column(db.String(255))
    last_message_at = db.Column(db.DateTime)
    last_message_preview = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class MessageAttachment(db.Model):
    __tablename__ = "message_attachments"
    
    id = db.Column(db.Integer, primary_key=True)
    message_id = db.Column(db.Integer, db.ForeignKey("messages.id"), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(50))
    file_size = db.Column(db.Integer)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class Announcement(db.Model):
    __tablename__ = "announcements"
    
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=True)
    school_id = db.Column(db.Integer, db.ForeignKey("schools.id"), nullable=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_pinned = db.Column(db.Boolean, default=False)
    is_public = db.Column(db.Boolean, default=False)
    allow_comments = db.Column(db.Boolean, default=True)
    attachments = db.Column(db.JSON, default=list)
    status = db.Column(db.String(20), default="published")
    published_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    author = db.relationship("User", backref="announcements")
    
    def __repr__(self) -> str:
        return f"<Announcement {self.title}>"


class Notification(db.Model):
    __tablename__ = "notifications"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text)
    reference_type = db.Column(db.String(50))
    reference_id = db.Column(db.Integer)
    action_url = db.Column(db.String(500))
    priority = db.Column(db.String(20), default="normal")
    delivery_channels = db.Column(db.JSON, default=["in_app"])
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    delivered_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship("User", backref="notifications")
    
    @classmethod
    def create(
        cls,
        user_id: int,
        notification_type: str,
        title: str,
        body: Optional[str] = None,
        reference_type: Optional[str] = None,
        reference_id: Optional[int] = None,
        action_url: Optional[str] = None,
        priority: str = "normal"
    ) -> "Notification":
        notification = cls(
            user_id=user_id,
            type=notification_type,
            title=title,
            body=body,
            reference_type=reference_type,
            reference_id=reference_id,
            action_url=action_url,
            priority=priority
        )
        db.session.add(notification)
        return notification


class EngagementLog(db.Model):
    __tablename__ = "engagement_logs"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    event_type = db.Column(db.String(100), nullable=False)
    event_data = db.Column(db.JSON, default=dict)
    session_id = db.Column(db.String(100))
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    device_type = db.Column(db.String(50))
    resource_type = db.Column(db.String(50))
    resource_id = db.Column(db.Integer)
    duration_seconds = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship("User", backref="engagement_logs")
