from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField, SelectField, SubmitField
from wtforms.validators import DataRequired, Optional
from sqlalchemy import or_, desc, and_
import uuid
from app import db
from app.models.user import User, Student, Teacher, Parent
from app.models.academic import Class, Enrollment
from app.models.communication import Message, MessageThread, MessageAttachment, Notification

messages_bp = Blueprint("messages", __name__)


class MessageForm(FlaskForm):
    recipient_id = SelectField("To", coerce=int, validators=[Optional()])
    class_id = SelectField("Class", coerce=int, validators=[Optional()])
    subject = StringField("Subject", validators=[Optional(), DataRequired()])
    body = TextAreaField("Message", validators=[DataRequired()])
    priority = SelectField("Priority", choices=[
        ("normal", "Normal"),
        ("high", "High"),
        ("urgent", "Urgent"),
    ], default="normal")
    submit = SubmitField("Send")


@messages_bp.route("/messages")
@login_required
def index():
    threads = get_user_threads(current_user.id)
    
    return render_template("messages/index.html", threads=threads)


@messages_bp.route("/messages/<thread_id>")
@login_required
def thread(thread_id):
    thread_obj = MessageThread.query.filter_by(thread_id=thread_id).first()
    
    if not thread_obj:
        flash("Conversation not found.", "danger")
        return redirect(url_for("messages.index"))
    
    if current_user.id not in thread_obj.participant_ids:
        flash("Access denied.", "danger")
        return redirect(url_for("messages.index"))
    
    messages = Message.query.filter_by(thread_id=thread_id).order_by(
        Message.created_at.asc()
    ).all()
    
    for message in messages:
        if not message.is_read and message.recipient_id == current_user.id:
            message.mark_as_read()
    
    db.session.commit()
    
    thread_obj.last_message_at = datetime.utcnow()
    db.session.commit()
    
    return render_template("messages/thread.html", thread=thread_obj, messages=messages)


@messages_bp.route("/messages/new", methods=["GET", "POST"])
@login_required
def new():
    form = MessageForm()
    
    recipients = get_recipient_choices(current_user)
    form.recipient_id.choices = [(0, "-- Select recipient --")] + recipients
    
    classes = get_teachable_or_enrolled_classes(current_user)
    form.class_id.choices = [(0, "-- Select class --")] + [(c.id, c.name) for c in classes]
    
    if form.validate_on_submit():
        recipient_id = form.recipient_id.data if form.recipient_id.data != 0 else None
        class_id = form.class_id.data if form.class_id.data != 0 else None
        priority = form.priority.data
        
        if not recipient_id and not class_id:
            flash("Please select a recipient or class.", "danger")
            return render_template("messages/new.html", form=form)
        
        participant_ids = [current_user.id]
        if recipient_id:
            participant_ids.append(recipient_id)
        elif class_id:
            enrollments = Enrollment.query.filter_by(class_id=class_id, is_active=True).all()
            if current_user.role == "teacher":
                for e in enrollments:
                    if e.student.user_id not in participant_ids:
                        participant_ids.append(e.student.user_id)
            elif current_user.role == "student":
                teacher = Class.query.get(class_id).teacher
                if teacher and teacher.user_id not in participant_ids:
                    participant_ids.append(teacher.user_id)
        
        thread_id = str(uuid.uuid4())
        
        thread = MessageThread(
            thread_id=thread_id,
            type="direct" if recipient_id else "class",
            participant_ids=participant_ids,
            subject=form.subject.data,
            last_message_at=datetime.utcnow(),
            last_message_preview=form.body.data[:100] if len(form.body.data) > 100 else form.body.data,
        )
        db.session.add(thread)
        
        recipient_id_for_msg = recipient_id
        if class_id:
            recipient_id_for_msg = None
        
        message = Message(
            sender_id=current_user.id,
            recipient_id=recipient_id_for_msg,
            class_id=class_id,
            thread_id=thread_id,
            subject=form.subject.data,
            body=form.body.data,
            priority=priority,
        )
        db.session.add(message)
        
        if recipient_id_for_msg:
            notification = Notification.create(
                user_id=recipient_id_for_msg,
                notification_type="new_message",
                title=f"New message from {current_user.full_name}",
                body=form.subject.data,
                action_url=url_for("messages.thread", thread_id=thread_id),
                reference_type="message",
                reference_id=message.id,
            )
            db.session.add(notification)
        
        db.session.commit()
        
        flash("Message sent!", "success")
        return redirect(url_for("messages.thread", thread_id=thread_id))
    
    return render_template("messages/new.html", form=form)


@messages_bp.route("/messages/<thread_id>/reply", methods=["POST"])
@login_required
def reply(thread_id):
    thread_obj = MessageThread.query.filter_by(thread_id=thread_id).first()
    
    if not thread_obj or current_user.id not in thread_obj.participant_ids:
        flash("Access denied.", "danger")
        return redirect(url_for("messages.index"))
    
    body = request.form.get("body")
    priority = request.form.get("priority", "normal")
    
    if not body:
        flash("Message cannot be empty.", "danger")
        return redirect(url_for("messages.thread", thread_id=thread_id))
    
    recipient_id = None
    for pid in thread_obj.participant_ids:
        if pid != current_user.id:
            recipient_id = pid
            break
    
    message = Message(
        sender_id=current_user.id,
        recipient_id=recipient_id,
        thread_id=thread_id,
        subject=thread_obj.subject,
        body=body,
        priority=priority,
    )
    db.session.add(message)
    
    thread_obj.last_message_at = datetime.utcnow()
    thread_obj.last_message_preview = body[:100] if len(body) > 100 else body
    
    if recipient_id:
        notification = Notification.create(
            user_id=recipient_id,
            notification_type="new_message",
            title=f"New message from {current_user.full_name}",
            body=thread_obj.subject,
            action_url=url_for("messages.thread", thread_id=thread_id),
            reference_type="message",
            reference_id=message.id,
        )
        db.session.add(notification)
    
    db.session.commit()
    
    flash("Reply sent!", "success")
    return redirect(url_for("messages.thread", thread_id=thread_id))


def get_user_threads(user_id: int):
    threads = MessageThread.query.filter(
        MessageThread.participant_ids.contains([user_id])
    ).order_by(MessageThread.last_message_at.desc()).all()
    
    thread_data = []
    for thread in threads:
        last_message = Message.query.filter_by(thread_id=thread.thread_id).order_by(
            Message.created_at.desc()
        ).first()
        
        other_participants = []
        for pid in thread.participant_ids:
            if pid != user_id:
                user = User.query.get(pid)
                if user:
                    other_participants.append(user)
        
        unread_count = Message.query.filter(
            Message.thread_id == thread.thread_id,
            Message.recipient_id == user_id,
            Message.is_read == False
        ).count()
        
        thread_data.append({
            "thread": thread,
            "last_message": last_message,
            "participants": other_participants,
            "unread_count": unread_count,
        })
    
    return thread_data


def get_recipient_choices(user):
    choices = []
    
    if user.role == "teacher":
        teacher = Teacher.query.filter_by(user_id=user.id).first()
        if teacher:
            classes = Class.query.filter_by(teacher_id=teacher.id, is_active=True).all()
            for class_obj in classes:
                enrollments = Enrollment.query.filter_by(class_id=class_obj.id, is_active=True).all()
                for enrollment in enrollments:
                    student_user = enrollment.student.user
                    if student_user not in [c[1] for c in choices]:
                        choices.append((student_user.id, f"{student_user.full_name} (Student)"))
    
    elif user.role == "student":
        student = Student.query.filter_by(user_id=user.id).first()
        if student:
            enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
            for enrollment in enrollments:
                class_obj = enrollment.class_
                if class_obj.teacher:
                    teacher_user = class_obj.teacher.user
                    if teacher_user not in [c[1] for c in choices]:
                        choices.append((teacher_user.id, f"{teacher_user.full_name} (Teacher)"))
    
    elif user.role == "parent":
        parent = Parent.query.filter_by(user_id=user.id).first()
        if parent:
            for child in parent.children:
                choices.append((child.user_id, f"{child.user.full_name} (Child)"))
    
    return choices


def get_teachable_or_enrolled_classes(user):
    if user.role == "teacher":
        teacher = Teacher.query.filter_by(user_id=user.id).first()
        if teacher:
            return Class.query.filter_by(teacher_id=teacher.id, is_active=True).all()
    
    elif user.role == "student":
        student = Student.query.filter_by(user_id=user.id).first()
        if student:
            enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
            return [e.class_ for e in enrollments]
    
    return []
