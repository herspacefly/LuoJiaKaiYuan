import hashlib
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from .db import get_db, now
from .models import User, LoginSession, Course, Enrollment, Project, ProjectMember, Submission, Assignment, Audit


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(request: Request, db=Depends(get_db)):
    session = db.get(LoginSession, hash_token(request.cookies.get("luojia_session", "")))
    if not session or session.expires_at <= now():
        raise HTTPException(401, "请先登录")
    user = db.get(User, session.user_id)
    if not user or not user.active:
        raise HTTPException(401, "账号已停用")
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("X-CSRF-Token") != session.csrf:
        raise HTTPException(403, "会话校验失败，请刷新页面后重试")
    request.state.session = session
    return user


def optional_user(request: Request, db=Depends(get_db)):
    if not request.cookies.get("luojia_session"):
        return None
    try:
        return current_user(request, db)
    except HTTPException as exc:
        if exc.status_code == 401:
            return None
        raise


def require_admin(user):
    if user.role != "admin":
        raise HTTPException(403, "需要管理员权限")


def course_role(db, user, course_id):
    course = db.get(Course, course_id)
    if not course:
        raise HTTPException(404, "课程不存在")
    if user.role == "admin":
        return "teacher"
    item = db.scalar(select(Enrollment).where(Enrollment.course_id == course_id, Enrollment.user_id == user.id))
    if not item:
        raise HTTPException(403, "你不是该课程成员")
    if item.role in ("teacher", "ta") and user.role not in ("teacher", "ta"):
        raise HTTPException(403, "账号角色不具备教学权限，请联系管理员")
    return item.role


def course_staff(db, user, course_id):
    if course_role(db, user, course_id) not in ("teacher", "ta"):
        raise HTTPException(403, "需要该课程教师或助教权限")


def project_access(db, user, project_id, *, write=False, owner=False):
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "项目不存在")
    if user is None:
        if project.purpose == "open" and project.published and not write and not owner:
            return project
        raise HTTPException(404, "项目不存在或未公开")
    if user.role == "admin" or project.owner_id == user.id:
        return project
    if owner:
        raise HTTPException(403, "仅项目负责人可操作")
    member = db.scalar(select(ProjectMember).where(ProjectMember.project_id == project.id, ProjectMember.user_id == user.id))
    if member and (not write or member.permission == "write"):
        return project
    if project.course_id:
        try:
            if not write and course_role(db, user, project.course_id) in ("teacher", "ta"):
                return project
        except HTTPException:
            pass
    if project.purpose == "open" and project.published and not write:
        return project
    raise HTTPException(403, "没有该项目的访问权限")


def submission_access(db, user, submission_id, *, staff=False):
    submission = db.get(Submission, submission_id)
    if not submission:
        raise HTTPException(404, "提交不存在")
    assignment = db.get(Assignment, submission.assignment_id)
    role = course_role(db, user, assignment.course_id)
    if role in ("teacher", "ta"):
        return submission
    if staff:
        raise HTTPException(403, "仅课程教师或助教可复核")
    if submission.author_id == user.id:
        return submission
    if assignment.team:
        member = db.scalar(select(ProjectMember).where(ProjectMember.project_id == submission.project_id,
                                                       ProjectMember.user_id == user.id))
        project = db.get(Project, submission.project_id)
        if member or project.owner_id == user.id:
            return submission
    raise HTTPException(403, "无法访问其他同学的作业")


def record(db, user, action, entity, details=None):
    db.add(Audit(actor_id=user.id if user else None, action=action, entity=str(entity), details=details or {}))


def serialize(obj):
    result = {}
    for column in obj.__table__.columns:
        value = getattr(obj, column.name)
        from datetime import datetime
        result[column.name] = value.isoformat() + "Z" if isinstance(value, datetime) else value
    return result
