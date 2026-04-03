from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import desc
from app import db
from app.models.user import User, Student, Teacher
from app.models.academic import Class, Enrollment, Term
from app.models.grades import Assignment, Submission, Grade
from app.models.communication import Notification

api_bp = Blueprint("api", __name__)


def api_response(success: bool, data=None, message: str = None, status_code: int = 200):
    response = {"success": success}
    if data is not None:
        response["data"] = data
    if message:
        response["message"] = message
    return jsonify(response), status_code


def require_auth(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return api_response(False, message="Authentication required", status_code=401)
        return f(*args, **kwargs)
    return decorated


@api_bp.route("/health")
def health():
    return api_response(True, {"status": "healthy", "timestamp": datetime.utcnow().isoformat()})


@api_bp.route("/auth/me")
@require_auth
def auth_me():
    user_data = {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
        "first_name": current_user.first_name,
        "last_name": current_user.last_name,
        "full_name": current_user.full_name,
        "initials": current_user.initials,
        "avatar_url": current_user.avatar_url,
    }
    return api_response(True, user_data)


@api_bp.route("/students/me")
@require_auth
def student_me():
    if current_user.role != "student":
        return api_response(False, message="Not a student", status_code=403)
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        return api_response(False, message="Student not found", status_code=404)
    
    return api_response(True, {
        "id": student.id,
        "grade_level": student.grade_level,
        "grade_level_display": student.grade_level_display,
        "xp_points": student.xp_points,
        "current_streak": student.current_streak,
        "average_grade": student.get_average_grade(),
        "letter_grade": student.get_letter_grade(),
    })


@api_bp.route("/assignments")
@require_auth
def get_assignments():
    if current_user.role == "student":
        student = Student.query.filter_by(user_id=current_user.id).first()
        if not student:
            return api_response(False, message="Student not found", status_code=404)
        
        enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
        class_ids = [e.class_id for e in enrollments]
        
        assignments = Assignment.query.filter(
            Assignment.class_id.in_(class_ids),
            Assignment.status == "published"
        ).order_by(Assignment.due_date.asc().nullslast()).all()
        
        submissions = Submission.query.filter_by(student_id=student.id).all()
        submission_map = {s.assignment_id: s for s in submissions}
        
        data = []
        for assignment in assignments:
            submission = submission_map.get(assignment.id)
            data.append({
                "id": assignment.id,
                "title": assignment.title,
                "description": assignment.description,
                "due_date": assignment.due_date.isoformat() if assignment.due_date else None,
                "points_possible": assignment.points_possible,
                "category": assignment.category,
                "class_id": assignment.class_id,
                "class_name": assignment.class_.name,
                "is_submitted": submission is not None,
                "is_graded": submission.grade is not None if submission else False,
                "is_late": submission.is_late if submission else False,
                "submitted_at": submission.submitted_at.isoformat() if submission else None,
            })
        
        return api_response(True, data)
    
    return api_response(False, message="Not implemented for this role", status_code=501)


@api_bp.route("/assignments/<int:assignment_id>")
@require_auth
def get_assignment(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    
    data = {
        "id": assignment.id,
        "title": assignment.title,
        "description": assignment.description,
        "instructions": assignment.instructions,
        "due_date": assignment.due_date.isoformat() if assignment.due_date else None,
        "available_from": assignment.available_from.isoformat() if assignment.available_from else None,
        "available_until": assignment.available_until.isoformat() if assignment.available_until else None,
        "points_possible": assignment.points_possible,
        "category": assignment.category,
        "allow_late": assignment.allow_late,
        "allow_resubmit": assignment.allow_resubmit,
        "class_id": assignment.class_id,
        "class_name": assignment.class_.name,
        "status": assignment.status,
        "created_at": assignment.created_at.isoformat() if assignment.created_at else None,
    }
    
    return api_response(True, data)


@api_bp.route("/assignments/<int:assignment_id>/submit", methods=["POST"])
@require_auth
def submit_assignment(assignment_id):
    if current_user.role != "student":
        return api_response(False, message="Only students can submit", status_code=403)
    
    student = Student.query.filter_by(user_id=current_user.id).first()
    if not student:
        return api_response(False, message="Student not found", status_code=404)
    
    assignment = Assignment.query.get_or_404(assignment_id)
    
    enrollment = Enrollment.query.filter_by(
        student_id=student.id,
        class_id=assignment.class_id,
        is_active=True
    ).first()
    
    if not enrollment:
        return api_response(False, message="Not enrolled in this class", status_code=403)
    
    data = request.get_json()
    content = data.get("content", "")
    file_urls = data.get("file_urls", [])
    
    submission = Submission.query.filter_by(
        assignment_id=assignment_id,
        student_id=student.id
    ).first()
    
    if submission:
        if not assignment.allow_resubmit:
            return api_response(False, message="Resubmission not allowed", status_code=400)
        submission.content = content
        submission.file_urls = file_urls
        submission.submitted_at = datetime.utcnow()
        submission.resubmit_count += 1
    else:
        submission = Submission(
            assignment_id=assignment_id,
            student_id=student.id,
            content=content,
            file_urls=file_urls,
        )
        db.session.add(submission)
    
    submission.check_late()
    db.session.commit()
    
    return api_response(True, {
        "id": submission.id,
        "submitted_at": submission.submitted_at.isoformat(),
        "is_late": submission.is_late,
    }, "Assignment submitted successfully")


@api_bp.route("/grades/me")
@require_auth
def get_my_grades():
    if current_user.role == "student":
        student = Student.query.filter_by(user_id=current_user.id).first()
        if not student:
            return api_response(False, message="Student not found", status_code=404)
        
        enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
        class_ids = [e.class_id for e in enrollments]
        
        submissions = Submission.query.filter_by(student_id=student.id).join(Assignment).filter(
            Assignment.class_id.in_(class_ids)
        ).all()
        
        graded = [s for s in submissions if s.grade]
        
        data = {
            "overall_average": student.get_average_grade(),
            "letter_grade": student.get_letter_grade(),
            "total_graded": len(graded),
            "total_submissions": len(submissions),
            "grades": []
        }
        
        for submission in graded:
            data["grades"].append({
                "assignment_id": submission.assignment_id,
                "assignment_title": submission.assignment.title,
                "class_name": submission.assignment.class_.name,
                "submitted_at": submission.submitted_at.isoformat() if submission.submitted_at else None,
                "total_score": submission.grade.total_score,
                "percentage": submission.grade.percentage,
                "letter_grade": submission.grade.letter_grade,
                "feedback": submission.grade.feedback,
            })
        
        return api_response(True, data)
    
    return api_response(False, message="Not implemented for this role", status_code=501)


@api_bp.route("/classes")
@require_auth
def get_classes():
    if current_user.role == "student":
        student = Student.query.filter_by(user_id=current_user.id).first()
        if not student:
            return api_response(False, message="Student not found", status_code=404)
        
        enrollments = Enrollment.query.filter_by(student_id=student.id, is_active=True).all()
        
        data = []
        for enrollment in enrollments:
            class_obj = enrollment.class_
            teacher = class_obj.teacher.user if class_obj.teacher else None
            
            data.append({
                "id": class_obj.id,
                "name": class_obj.name,
                "code": class_obj.code,
                "section": class_obj.section,
                "subject": class_obj.subject.name if class_obj.subject else None,
                "teacher_name": teacher.full_name if teacher else None,
                "location": class_obj.location,
                "schedule": class_obj.schedule_days,
            })
        
        return api_response(True, data)
    
    elif current_user.role == "teacher":
        teacher = Teacher.query.filter_by(user_id=current_user.id).first()
        if not teacher:
            return api_response(False, message="Teacher not found", status_code=404)
        
        classes = Class.query.filter_by(teacher_id=teacher.id, is_active=True).all()
        
        data = []
        for class_obj in classes:
            enrollment_count = Enrollment.query.filter_by(class_id=class_obj.id, is_active=True).count()
            
            data.append({
                "id": class_obj.id,
                "name": class_obj.name,
                "code": class_obj.code,
                "section": class_obj.section,
                "subject": class_obj.subject.name if class_obj.subject else None,
                "student_count": enrollment_count,
                "max_students": class_obj.max_students,
                "location": class_obj.location,
            })
        
        return api_response(True, data)
    
    return api_response(False, message="Not implemented", status_code=501)


@api_bp.route("/notifications")
@require_auth
def get_notifications():
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(50).all()
    
    data = []
    for notification in notifications:
        data.append({
            "id": notification.id,
            "type": notification.type,
            "title": notification.title,
            "body": notification.body,
            "priority": notification.priority,
            "is_read": notification.is_read,
            "action_url": notification.action_url,
            "created_at": notification.created_at.isoformat() if notification.created_at else None,
        })
    
    return api_response(True, data)


@api_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@require_auth
def mark_notification_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    
    if notification.user_id != current_user.id:
        return api_response(False, message="Access denied", status_code=403)
    
    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()
    
    return api_response(True, message="Marked as read")


@api_bp.route("/notifications/read-all", methods=["POST"])
@require_auth
def mark_all_notifications_read():
    Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).update({
        "is_read": True,
        "read_at": datetime.utcnow()
    })
    db.session.commit()
    
    return api_response(True, message="All notifications marked as read")


@api_bp.route("/analytics/engagement")
@require_auth
def analytics_engagement():
    if current_user.role not in ["admin", "teacher"]:
        return api_response(False, message="Access denied", status_code=403)
    
    if current_user.role == "teacher":
        teacher = Teacher.query.filter_by(user_id=current_user.id).first()
        classes = Class.query.filter_by(teacher_id=teacher.id, is_active=True).all()
        class_ids = [c.id for c in classes]
    else:
        classes = Class.query.filter_by(is_active=True).all()
        class_ids = [c.id for c in classes]
    
    total_students = Enrollment.query.filter(
        Enrollment.class_id.in_(class_ids),
        Enrollment.is_active == True
    ).distinct(Enrollment.student_id).count()
    
    total_assignments = Assignment.query.filter(
        Assignment.class_id.in_(class_ids),
        Assignment.status == "published"
    ).count()
    
    total_submissions = Submission.query.filter(
        Submission.assignment_id.in_([a.id for a in Assignment.query.filter(Assignment.class_id.in_(class_ids)).all()])
    ).count()
    
    expected_submissions = total_students * total_assignments if total_students and total_assignments else 0
    completion_rate = (total_submissions / expected_submissions * 100) if expected_submissions > 0 else 0
    
    return api_response(True, {
        "total_students": total_students,
        "total_assignments": total_assignments,
        "total_submissions": total_submissions,
        "completion_rate": round(completion_rate, 1),
    })
