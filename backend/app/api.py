import asyncio
import base64
import csv
import io
import json
import secrets
import hashlib
import hmac
from datetime import timedelta
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, Request, Response, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func, or_
from sqlalchemy.exc import IntegrityError
from .db import get_db, SessionLocal, now
from .models import *
from .schemas import *
from .responses import (SessionOut, UserOut, CourseOut, CourseView, ProjectView, AssignmentOut,
                        AssignmentView, SubmissionView, SubmissionCreated, DashboardOut)
from .auth import current_user, require_admin, course_role, course_staff, project_access, submission_access, serialize, record, hash_token
from .gitea import git, validate_path, validate_repo
from .config import settings
from .jobs import enqueue, latest_submissions
from .analysis import language_for
from . import ai

router = APIRouter(prefix="/api/v1")


def commit(db):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "记录已存在或关联数据无效") from exc


def user_public(user):
    return serialize(user)


def create_user(db, data):
    if db.scalar(select(User).where(or_(User.username == data.username, User.identity == data.identity))):
        raise HTTPException(409, "用户名或学工号已存在")
    account = git.request("POST", "/admin/users", json={"username": data.username, "full_name": data.name,
        "email": data.email or f"{data.username}@luojia.local", "password": data.password, "must_change_password": False,
        "send_notify": False})
    user = User(username=data.username, identity=data.identity, name=data.name, email=account["email"],
                role=data.role, gitea_id=account["id"])
    db.add(user)
    try:
        db.flush()
    except Exception:
        db.rollback()
        git.request("DELETE", "/admin/users/" + quote(data.username, safe=""))
        raise
    return user


@router.get("/health")
def health():
    try:
        version = git.request("GET", "/version")
        git_status = {"available": True, "version": version.get("version")}
    except HTTPException as exc:
        git_status = {"available": False, "message": exc.detail}
    return {"app": settings.app_name, "gitea": git_status,
            "ai": {"available": not bool(settings.ai_error), "mode": settings.ai_mode, "model": settings.ai_model,
                   "message": settings.ai_error or "模型已配置，连接状态请通过检测确认"},
            "sso": {"enabled": False, "message": "学校统一身份认证尚未启用，已预留适配接口"}}


@router.post("/auth/login", response_model=SessionOut)
def login(data: LoginIn, response: Response, request: Request, db=Depends(get_db)):
    # 凭据仅转交本机 Gitea 验证，不写入数据库或日志。
    user = db.scalar(select(User).where(User.username == data.username, User.active == True))
    if not user:
        raise HTTPException(401, "账号或密码不正确")
    identity = git.authenticate(data.username, data.password)
    if identity["id"] != user.gitea_id:
        raise HTTPException(401, "账号绑定不一致，请联系管理员")
    token, csrf = secrets.token_urlsafe(40), secrets.token_urlsafe(24)
    db.add(LoginSession(token_hash=hash_token(token), user_id=user.id, csrf=csrf,
                        expires_at=now() + timedelta(hours=settings.session_hours)))
    record(db, user, "login", user.id)
    commit(db)
    response.set_cookie("luojia_session", token, httponly=True, samesite="lax", secure=request.url.scheme == "https",
                        max_age=settings.session_hours * 3600)
    return {"user": user_public(user), "csrf": csrf}


@router.post("/hooks/gitea")
async def git_event(request: Request, db=Depends(get_db)):
    raw = await request.body()
    if len(raw) > 2_000_000 or not settings.webhook_secret:
        raise HTTPException(400, "Webhook 未配置或消息过大")
    signature = hmac.new(settings.webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, request.headers.get("X-Gitea-Signature", "")):
        raise HTTPException(403, "Git 事件签名无效")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Git 事件格式无效")
    repository = payload.get("repository", {})
    owner = (repository.get("owner") or {}).get("login") or (repository.get("owner") or {}).get("username")
    project = db.scalar(select(Project).where(Project.gitea_owner == owner, Project.repo == repository.get("name")))
    if not project:
        return {"ok": True}
    pusher = payload.get("pusher") or payload.get("sender") or {}
    person = db.scalar(select(User).where(User.gitea_id == pusher.get("id", -1)))
    event = request.headers.get("X-Gitea-Event", "unknown")
    delivery = request.headers.get("X-Gitea-Delivery", "")
    if delivery and db.scalar(select(Audit).where(Audit.action == "git." + event, Audit.entity == str(project.id),
                                                 Audit.details["delivery"].as_string() == delivery)):
        return {"ok": True}
    record(db, person, "git." + event, project.id, {"delivery": delivery, "authenticated_login": pusher.get("login") or pusher.get("username"),
        "ref": payload.get("ref"), "after": payload.get("after"), "commits": len(payload.get("commits", []))})
    commit(db)
    return {"ok": True}


@router.get("/auth/me", response_model=SessionOut)
def me(request: Request, user=Depends(current_user)):
    return {"user": user_public(user), "csrf": request.state.session.csrf}


@router.post("/auth/logout")
def logout(request: Request, response: Response, db=Depends(get_db), user=Depends(current_user)):
    db.delete(request.state.session)
    commit(db)
    response.delete_cookie("luojia_session")
    return {"ok": True}


@router.get("/auth/sso/providers")
def sso_providers():
    return {"enabled": False, "providers": [], "message": "尚未接入学校 SSO"}


@router.get("/auth/sso/start")
@router.get("/auth/sso/callback")
def sso_reserved():
    raise HTTPException(501, "学校统一身份认证尚未启用")


@router.get("/users", response_model=list[UserOut])
def users(db=Depends(get_db), user=Depends(current_user)):
    require_admin(user)
    return [user_public(x) for x in db.scalars(select(User).order_by(User.id))]


@router.post("/users", status_code=201, response_model=UserOut)
def add_user(data: UserIn, db=Depends(get_db), user=Depends(current_user)):
    require_admin(user)
    created = create_user(db, data)
    record(db, user, "user.create", created.id)
    commit(db)
    return user_public(created)


@router.post("/users/import")
async def import_users(file: UploadFile = File(...), db=Depends(get_db), user=Depends(current_user)):
    require_admin(user)
    raw = await file.read(1_000_001)
    if len(raw) > 1_000_000:
        raise HTTPException(413, "CSV 文件上限为 1MB")
    try:
        rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
        if len(rows) > 300:
            raise HTTPException(413, "每批最多导入 300 个账号")
    except UnicodeDecodeError:
        raise HTTPException(400, "请使用 UTF-8 编码的 CSV")
    results = []
    for index, row in enumerate(rows, 2):
        try:
            data = UserIn(**row)
            created = create_user(db, data)
            record(db, user, "user.import", created.id)
            commit(db)
            results.append({"row": index, "username": created.username, "ok": True})
        except HTTPException as exc:
            db.rollback()
            results.append({"row": index, "username": row.get("username", ""), "ok": False, "error": exc.detail})
        except ValueError:
            db.rollback()
            results.append({"row": index, "username": row.get("username", ""), "ok": False,
                            "error": "字段格式无效，请检查必填列和密码长度"})
    return {"results": results}


@router.post("/users/{user_id}/password")
def reset_password(user_id: int, data: PasswordIn, db=Depends(get_db), user=Depends(current_user)):
    if user.role != "admin" and user.id != user_id:
        raise HTTPException(403, "无法修改其他账号密码")
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "账号不存在")
    git.request("PATCH", "/admin/users/" + quote(target.username, safe=""), json={"password": data.password,
                 "must_change_password": False})
    for item in db.scalars(select(LoginSession).where(LoginSession.user_id == user_id)):
        db.delete(item)
    record(db, user, "user.password_reset", user_id)
    commit(db)
    return {"ok": True, "message": "密码已更新，请重新登录"}


@router.get("/courses", response_model=list[CourseView])
def courses(db=Depends(get_db), user=Depends(current_user)):
    query = select(Course).order_by(Course.id.desc())
    if user.role != "admin":
        query = query.join(Enrollment).where(Enrollment.user_id == user.id)
    return [{**serialize(x), "my_role": course_role(db, user, x.id),
             "members": db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.course_id == x.id))}
            for x in db.scalars(query)]


@router.post("/courses", status_code=201, response_model=CourseOut)
def add_course(data: CourseIn, db=Depends(get_db), user=Depends(current_user)):
    if user.role not in ("teacher", "admin"):
        raise HTTPException(403, "仅教师或管理员可创建课程")
    course = Course(**data.model_dump(), owner_id=user.id)
    db.add(course)
    db.flush()
    db.add(Enrollment(course_id=course.id, user_id=user.id, role="teacher"))
    record(db, user, "course.create", course.id)
    commit(db)
    return serialize(course)


@router.get("/courses/{course_id}/members")
def members(course_id: int, db=Depends(get_db), user=Depends(current_user)):
    course_role(db, user, course_id)
    return [{"user_id": person.id, "username": person.username, "name": person.name, "role": enrollment.role,
             "identity": person.identity if course_role(db, user, course_id) != "student" else ""}
            for enrollment, person in db.execute(select(Enrollment, User).join(User).where(Enrollment.course_id == course_id))]


@router.post("/courses/{course_id}/members")
def enroll(course_id: int, data: EnrollmentIn, db=Depends(get_db), user=Depends(current_user)):
    course_staff(db, user, course_id)
    target = db.get(User, data.user_id) if data.user_id else db.scalar(select(User).where(User.username == data.username))
    if not target or not target.active:
        raise HTTPException(404, "账号不存在或已停用")
    if data.role == "teacher" and target.role not in ("teacher", "admin"):
        raise HTTPException(400, "课程教师必须使用教师或管理员账号")
    if data.role == "ta" and target.role not in ("teacher", "ta", "admin"):
        raise HTTPException(400, "课程助教必须使用教师、助教或管理员账号")
    if course_role(db, user, course_id) == "ta" and data.role != "student":
        raise HTTPException(403, "助教只能添加学生")
    item = db.scalar(select(Enrollment).where(Enrollment.course_id == course_id, Enrollment.user_id == target.id))
    if item and item.user_id == db.get(Course, course_id).owner_id:
        raise HTTPException(400, "不能更改课程负责人的教师角色")
    if not item:
        item = Enrollment(course_id=course_id, user_id=target.id, role=data.role)
        db.add(item)
    else:
        item.role = data.role
    record(db, user, "course.enroll", course_id, {"user_id": target.id, "role": data.role})
    commit(db)
    return {"ok": True}


@router.get("/courses/{course_id}/assignments", response_model=list[AssignmentOut])
def assignments(course_id: int, db=Depends(get_db), user=Depends(current_user)):
    course_role(db, user, course_id)
    return [serialize(x) for x in db.scalars(select(Assignment).where(Assignment.course_id == course_id).order_by(Assignment.id.desc()))]


def assignment_values(data, db, user, course_id):
    values = data.model_dump()
    if data.template_project_id:
        project = project_access(db, user, data.template_project_id)
        if project.course_id != course_id:
            raise HTTPException(400, "模板必须来自当前课程项目")
        info = git.request("GET", git.repo_path(project) + "/branches/main")
        values["template_sha"] = info["commit"]["id"]
    else:
        values["template_sha"] = None
    return values


@router.post("/courses/{course_id}/assignments", status_code=201, response_model=AssignmentOut)
def add_assignment(course_id: int, data: AssignmentIn, db=Depends(get_db), user=Depends(current_user)):
    course_staff(db, user, course_id)
    item = Assignment(course_id=course_id, **assignment_values(data, db, user, course_id))
    db.add(item)
    db.flush()
    record(db, user, "assignment.create", item.id)
    commit(db)
    return serialize(item)


@router.get("/assignments/{assignment_id}", response_model=AssignmentView)
def assignment_detail(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    item = db.get(Assignment, assignment_id)
    if not item:
        raise HTTPException(404, "作业不存在")
    role = course_role(db, user, item.course_id)
    return {**serialize(item), "my_role": role, "course_name": db.get(Course, item.course_id).name}


@router.put("/assignments/{assignment_id}", response_model=AssignmentOut)
def edit_assignment(assignment_id: int, data: AssignmentIn, db=Depends(get_db), user=Depends(current_user)):
    item = db.get(Assignment, assignment_id)
    if not item:
        raise HTTPException(404, "作业不存在")
    course_staff(db, user, item.course_id)
    if db.scalar(select(Submission).where(Submission.assignment_id == item.id).limit(1)):
        # 已交作业保留原题目及评分契约，只允许改截止时间和查重阈值。
        previous = {key: getattr(item, key) for key in data.model_dump() if key not in ("deadline", "similarity_threshold")}
        requested = {key: value for key, value in data.model_dump().items() if key not in ("deadline", "similarity_threshold")}
        if previous != requested:
            raise HTTPException(409, "已有提交时仅可调整截止时间和查重阈值；新题目请发布新作业")
        item.deadline, item.similarity_threshold = data.deadline, data.similarity_threshold
    else:
        for key, value in assignment_values(data, db, user, item.course_id).items():
            setattr(item, key, value)
    record(db, user, "assignment.update", item.id)
    commit(db)
    return serialize(item)


def project_public(db, user, project):
    try:
        project_access(db, user, project.id, write=True)
        writable = True
    except HTTPException:
        writable = False
    return {**serialize(project), "owner_name": db.get(User, project.owner_id).name,
            "writable": writable, "is_owner": bool(user and (project.owner_id == user.id or user.role == "admin")),
            "clone_url": f"{settings.gitea_url}/{project.gitea_owner}/{project.repo}.git"}


@router.get("/projects", response_model=list[ProjectView])
def projects(db=Depends(get_db), user=Depends(current_user)):
    result = []
    for project in db.scalars(select(Project).where(Project.purpose == "open").order_by(Project.id.desc())):
        owned = project.owner_id == user.id or user.role == "admin" or db.scalar(select(ProjectMember).where(ProjectMember.project_id == project.id, ProjectMember.user_id == user.id))
        staff = False
        if project.course_id:
            try:
                staff = course_role(db, user, project.course_id) in ("teacher", "ta")
            except HTTPException:
                pass
        if owned or staff:
            result.append(project_public(db, user, project))
    return result


@router.post("/projects", status_code=201, response_model=ProjectView)
def add_project(data: ProjectIn, db=Depends(get_db), user=Depends(current_user)):
    validate_repo(data.repo)
    if db.scalar(select(Project).where(Project.owner_id == user.id, Project.repo == data.repo)):
        raise HTTPException(409, "项目仓库标识已存在")
    if data.course_id:
        course_staff(db, user, data.course_id)
    git.request("POST", "/user/repos", actor=user, json={"name": data.repo, "description": data.summary,
                "private": True, "auto_init": True, "default_branch": "main"})
    project = Project(**data.model_dump(), owner_id=user.id, gitea_owner=user.username,
                      purpose="coursework" if data.course_id else "open")
    db.add(project)
    try:
        db.flush()
        git.ensure_hook(project)
        record(db, user, "project.create", project.id)
        commit(db)
    except Exception:
        db.rollback()
        # 只回收刚刚由本次请求创建的仓库，避免初始化失败后留下无主项目。
        git.request("DELETE", git.repo_path(project))
        raise
    return project_public(db, user, project)


@router.get("/projects/{project_id}", response_model=ProjectView)
def project_detail(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    return project_public(db, user, project_access(db, user, project_id))


@router.get("/projects/{project_id}/members")
def project_members(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    owner = db.get(User, project.owner_id)
    return [{"user_id": owner.id, "name": owner.name, "username": owner.username, "permission": "owner"}] + [
        {"user_id": person.id, "name": person.name, "username": person.username, "permission": member.permission}
        for member, person in db.execute(select(ProjectMember, User).join(User).where(ProjectMember.project_id == project_id))]


@router.post("/projects/{project_id}/members")
def add_project_member(project_id: int, data: MemberIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, owner=True)
    workspace = db.scalar(select(Workspace).where(Workspace.project_id == project_id))
    if workspace and not db.get(Assignment, workspace.assignment_id).team:
        raise HTTPException(400, "个人作业工作区不允许添加协作者")
    target = db.get(User, data.user_id) if data.user_id else db.scalar(select(User).where(User.username == data.username))
    if not target or not target.active:
        raise HTTPException(404, "账号不存在")
    if target.id == project.owner_id:
        raise HTTPException(400, "该账号已是项目负责人")
    if project.course_id:
        course_role(db, target, project.course_id)
    git.request("PUT", git.repo_path(project) + "/collaborators/" + quote(target.username, safe=""),
                json={"permission": data.permission})
    member = db.scalar(select(ProjectMember).where(ProjectMember.project_id == project_id, ProjectMember.user_id == target.id))
    if member:
        member.permission = data.permission
    else:
        db.add(ProjectMember(project_id=project_id, user_id=target.id, permission=data.permission))
    record(db, user, "project.member", project_id, {"user_id": target.id, "permission": data.permission})
    commit(db)
    return {"ok": True}


@router.post("/projects/{project_id}/publish")
def publish(project_id: int, data: PublishIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, owner=True)
    if project.purpose != "open":
        raise HTTPException(400, "课程作业请从提交记录发布独立版本")
    publication = db.scalar(select(Publication).where(Publication.project_id == project_id))
    if publication and db.get(Job, publication.job_id).status != "completed":
        raise HTTPException(409, "快照发布任务尚未完成")
    git.request("PATCH", git.repo_path(project), json={"private": not data.published, "description": data.summary})
    project.published, project.summary, project.tags = data.published, data.summary, data.tags
    record(db, user, "project.publish", project_id, {"published": data.published})
    commit(db)
    return project_public(db, user, project)


@router.get("/showcase", response_model=list[ProjectView])
def showcase(q: str = "", db=Depends(get_db), user=Depends(current_user)):
    query = select(Project).where(Project.purpose == "open", Project.published == True).order_by(Project.id.desc())
    return [project_public(db, user, x) for x in db.scalars(query)
            if q.lower() in (x.name + " " + x.summary + " " + " ".join(x.tags)).lower()]


@router.get("/projects/{project_id}/tree")
def project_tree(project_id: int, ref: str = "main", db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    return git.tree(project, ref)


@router.get("/projects/{project_id}/file")
def read_file(project_id: int, path: str, ref: str = "main", db=Depends(get_db), user=Depends(current_user)):
    return git.file(project_access(db, user, project_id), path, ref)


@router.put("/projects/{project_id}/file")
def write_file(project_id: int, data: FileIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, write=True)
    validate_path(data.path)
    payload = {"content": base64.b64encode(data.content.encode()).decode(), "message": data.message, "branch": data.branch,
               "author": {"name": user.name, "email": user.email}, "committer": {"name": user.name, "email": user.email}}
    if data.sha:
        payload["sha"] = data.sha
    # sha 是读取文件时的 blob SHA；由 Gitea 拒绝并发覆盖。
    result = git.request("PUT" if data.sha else "POST", git.repo_path(project) + "/contents/" + quote(data.path, safe="/"),
                         json=payload, actor=user if user.role != "admin" else None)
    record(db, user, "git.file_commit", project_id, {"path": data.path, "branch": data.branch, "commit_sha": result.get("commit", {}).get("sha")})
    commit(db)
    return result


@router.get("/projects/{project_id}/branches")
def branches(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    return git.request("GET", git.repo_path(project) + "/branches", params={"limit": 100})


@router.post("/projects/{project_id}/upload")
async def upload_project_file(project_id: int, file: UploadFile = File(...), path: str = Form(...),
        branch: str = Form("main"), sha: str | None = Form(None), db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, write=True)
    validate_path(path)
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "仓库网页上传单文件上限为 5MB，大文件可使用 Git 或 Release 附件")
    payload = {"content": base64.b64encode(content).decode(), "message": "上传文件 " + path, "branch": branch}
    if sha:
        payload["sha"] = sha
    result = git.request("PUT" if sha else "POST", git.repo_path(project) + "/contents/" + quote(path, safe="/"), actor=user if user.role != "admin" else None, json=payload)
    record(db, user, "git.file_upload", project_id, {"path": path, "branch": branch, "commit_sha": result.get("commit", {}).get("sha")})
    commit(db)
    return result


@router.post("/projects/{project_id}/branches")
def add_branch(project_id: int, data: BranchIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, write=True)
    result = git.request("POST", git.repo_path(project) + "/branches", actor=user if user.role != "admin" else None,
                         json={"new_branch_name": data.name, "old_ref_name": data.source})
    record(db, user, "git.branch_create", project_id, data.model_dump())
    commit(db)
    return result


@router.get("/projects/{project_id}/commits")
def commits(project_id: int, ref: str = "main", db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    return git.request("GET", git.repo_path(project) + "/commits", params={"sha": ref, "limit": 100})


@router.get("/projects/{project_id}/compare")
def compare(project_id: int, base: str, head: str, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    return git.request("GET", git.repo_path(project) + "/compare/" + quote(base, safe="") + "..." + quote(head, safe=""))


@router.get("/projects/{project_id}/pulls")
def pulls(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    return git.request("GET", git.repo_path(project) + "/pulls", params={"state": "all", "limit": 100})


@router.post("/projects/{project_id}/pulls")
def add_pull(project_id: int, data: PullIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, write=True)
    result = git.request("POST", git.repo_path(project) + "/pulls", actor=user if user.role != "admin" else None, json=data.model_dump())
    record(db, user, "git.pull_create", project_id, {"number": result["number"]})
    commit(db)
    return result


@router.post("/projects/{project_id}/pulls/{number}/merge")
def merge_pull(project_id: int, number: int, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, owner=True)
    result = git.request("POST", git.repo_path(project) + f"/pulls/{number}/merge", json={"Do": "merge"},
                         actor=user if user.role != "admin" else None)
    record(db, user, "git.pull_merge", project_id, {"number": number})
    commit(db)
    return {"ok": True, "result": result}


@router.get("/projects/{project_id}/issues")
def issues(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    return git.request("GET", git.repo_path(project) + "/issues", params={"state": "all", "type": "issues", "limit": 100})


@router.post("/projects/{project_id}/issues")
def add_issue(project_id: int, data: IssueIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, write=True)
    people = {x["username"] for x in project_members(project_id, db, user)}
    if not set(data.assignees).issubset(people):
        raise HTTPException(400, "任务只能分配给项目成员")
    result = git.request("POST", git.repo_path(project) + "/issues", json=data.model_dump(), actor=user if user.role != "admin" else None)
    record(db, user, "git.issue_create", project_id, {"number": result["number"]})
    commit(db)
    return result


@router.patch("/projects/{project_id}/issues/{number}")
def change_issue(project_id: int, number: int, data: StateIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id, write=True)
    result = git.request("PATCH", git.repo_path(project) + f"/issues/{number}", json=data.model_dump(), actor=user if user.role != "admin" else None)
    record(db, user, "git.issue_state", project_id, {"number": number, "state": data.state})
    commit(db)
    return result


@router.get("/projects/{project_id}/contributions")
def contributions(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    commits_data = git.request("GET", git.repo_path(project) + "/commits", params={"limit": 100})
    counts = {}
    for item in commits_data:
        author = item.get("author") or {}
        name = author.get("full_name") or author.get("login") or item["commit"]["author"].get("name", "未知作者")
        counts[name] = counts.get(name, 0) + 1
    return {"authors": [{"name": k, "commits": v} for k, v in counts.items()], "limited_to": 100,
            "events": [serialize(x) for x in db.scalars(select(Audit).where(Audit.entity == str(project_id), Audit.action.like("git.%")).order_by(Audit.id.desc()).limit(50))],
            "note": "Git 作者信息可由客户端填写；平台操作人记录独立保存，提交数量不等于贡献质量。"}


def submission_public(db, item):
    return {**serialize(item), "author_name": db.get(User, item.author_id).name,
            "project_name": db.get(Project, item.project_id).name,
            "reviews": [{**serialize(x), "reviewer_name": db.get(User, x.reviewer_id).name}
                        for x in db.scalars(select(Review).where(Review.submission_id == item.id).order_by(Review.id.desc()))]}


@router.get("/assignments/{assignment_id}/submissions", response_model=list[SubmissionView])
def submissions(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    item = db.get(Assignment, assignment_id)
    if not item:
        raise HTTPException(404, "作业不存在")
    role = course_role(db, user, item.course_id)
    result = []
    for row in db.scalars(select(Submission).where(Submission.assignment_id == assignment_id).order_by(Submission.id.desc())):
        try:
            submission_access(db, user, row.id)
            source = db.get(Project, row.project_id)
            result.append({**submission_public(db, row), "can_publish": source.owner_id == user.id if item.team else row.author_id == user.id})
        except HTTPException:
            pass
    return result


@router.post("/assignments/{assignment_id}/submissions", status_code=201, response_model=SubmissionCreated)
def submit(assignment_id: int, data: SubmissionIn, db=Depends(get_db), user=Depends(current_user)):
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(404, "作业不存在")
    course_role(db, user, assignment.course_id)
    project = project_access(db, user, data.project_id, write=True)
    if project.course_id != assignment.course_id:
        raise HTTPException(400, "请选择属于当前课程的项目")
    workspace = db.scalar(select(Workspace).where(Workspace.project_id == project.id))
    if not workspace:
        raise HTTPException(400, "请在本作业的独立工作区提交，历史仓库仅用于版本查看与导入")
    if workspace.assignment_id != assignment_id:
        raise HTTPException(400, "工作区属于其他作业，不能跨作业提交")
    if workspace and workspace.job_id and db.get(Job, workspace.job_id).status != "completed":
        raise HTTPException(409, "作业工作区尚未就绪")
    if assignment.deadline and now() > assignment.deadline:
        raise HTTPException(400, "作业已截止，请联系教师调整截止时间")
    if not assignment.team:
        classmates = db.scalars(select(ProjectMember).where(ProjectMember.project_id == project.id)).all()
        if project.owner_id != user.id or any(course_role(db, db.get(User, m.user_id), assignment.course_id) == "student" for m in classmates):
            raise HTTPException(400, "个人作业请使用本人独立仓库；小组共享仓库仅用于小组作业")
    branch = git.request("GET", git.repo_path(project) + "/branches/" + quote(data.branch, safe=""))
    sha = branch["commit"]["id"]
    files = git.sources(project, sha)
    if not files:
        raise HTTPException(400, "该版本没有支持的源代码文件")
    if any(language_for(path) not in assignment.languages and not (path.lower().endswith(".h") and set(assignment.languages) & {"c", "cpp"}) for path in files):
        raise HTTPException(400, "仓库包含题目不允许的编程语言")
    submission = Submission(assignment_id=assignment_id, project_id=project.id, author_id=user.id,
                            commit_sha=sha, branch=data.branch)
    db.add(submission)
    db.flush()
    review_job = enqueue(db, "review", user, {"submission_id": submission.id})
    # 查重以任课教师身份运行，只向课程教师和助教开放报告。
    teacher = db.get(User, db.get(Course, assignment.course_id).owner_id)
    enqueue(db, "integrity", teacher, {"assignment_id": assignment_id})
    record(db, user, "submission.create", submission.id, {"commit_sha": sha})
    commit(db)
    return {**submission_public(db, submission), "job_id": review_job.id}


@router.get("/submissions/{submission_id}", response_model=SubmissionView)
def submission_detail(submission_id: int, db=Depends(get_db), user=Depends(current_user)):
    return submission_public(db, submission_access(db, user, submission_id))


@router.post("/submissions/{submission_id}/review", response_model=SubmissionView)
def review_submission(submission_id: int, data: ReviewIn, db=Depends(get_db), user=Depends(current_user)):
    submission = submission_access(db, user, submission_id, staff=True)
    assignment = db.get(Assignment, submission.assignment_id)
    if data.outcome != "approved" and not data.reason.strip():
        raise HTTPException(400, "请说明功能或题目限制方面的问题；规范和注释不能作为扣分理由")
    score = assignment.max_score if data.outcome == "approved" else data.score if data.outcome == "graded" else None
    if data.outcome == "graded" and (score is None or score > assignment.max_score):
        raise HTTPException(400, "人工成绩必须在 0 与该作业满分之间")
    submission.status, submission.score, submission.feedback = data.outcome, score, data.reason
    db.add(Review(submission_id=submission.id, reviewer_id=user.id, outcome=data.outcome, score=score, reason=data.reason))
    record(db, user, "submission.review", submission.id, {"outcome": data.outcome, "score": score, "commit_sha": submission.commit_sha})
    commit(db)
    return submission_public(db, submission)


@router.post("/submissions/{submission_id}/analyze")
def analyze_submission(submission_id: int, db=Depends(get_db), user=Depends(current_user)):
    submission_access(db, user, submission_id)
    job = enqueue(db, "review", user, {"submission_id": submission_id})
    commit(db)
    return serialize(job)


@router.post("/assignments/{assignment_id}/batch-analyze")
def batch_analyze(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(404, "作业不存在")
    course_staff(db, user, assignment.course_id)
    jobs = [enqueue(db, "review", user, {"submission_id": x.id}) for x in latest_submissions(db, assignment)]
    commit(db)
    return {"jobs": [serialize(x) for x in jobs]}


@router.post("/assignments/{assignment_id}/integrity")
def integrity_check(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(404, "作业不存在")
    course_staff(db, user, assignment.course_id)
    job = enqueue(db, "integrity", user, {"assignment_id": assignment_id})
    commit(db)
    return serialize(job)


@router.get("/assignments/{assignment_id}/integrity")
def integrity_reports(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(404, "作业不存在")
    course_staff(db, user, assignment.course_id)
    return [{**serialize(x), "verdicts": [serialize(v) for v in db.scalars(select(IntegrityVerdict).where(IntegrityVerdict.report_id == x.id))]}
            for x in db.scalars(select(IntegrityReport).where(IntegrityReport.assignment_id == assignment_id).order_by(IntegrityReport.id.desc()).limit(10))]


@router.post("/integrity/{report_id}/verdict")
def integrity_verdict(report_id: int, data: VerdictIn, db=Depends(get_db), user=Depends(current_user)):
    report = db.get(IntegrityReport, report_id)
    if not report:
        raise HTTPException(404, "报告不存在")
    assignment = db.get(Assignment, report.assignment_id)
    course_staff(db, user, assignment.course_id)
    if not any(p["left_id"] == data.left_id and p["right_id"] == data.right_id for p in report.pairs):
        raise HTTPException(400, "该报告中不存在此提交对")
    item = db.scalar(select(IntegrityVerdict).where(IntegrityVerdict.report_id == report_id,
                IntegrityVerdict.left_id == data.left_id, IntegrityVerdict.right_id == data.right_id))
    if item:
        item.verdict, item.note, item.reviewer_id, item.created_at = data.verdict, data.note, user.id, now()
    else:
        item = IntegrityVerdict(report_id=report_id, reviewer_id=user.id, **data.model_dump())
        db.add(item)
    record(db, user, "integrity.verdict", report_id, data.model_dump())
    commit(db)
    return serialize(item)


@router.get("/jobs")
def jobs(db=Depends(get_db), user=Depends(current_user)):
    query = select(Job).order_by(Job.id.desc()).limit(100)
    if user.role != "admin":
        query = query.where(Job.actor_id == user.id)
    return [serialize(x) for x in db.scalars(query)]


def job_access(db, user, job_id):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "任务不存在")
    if job.actor_id != user.id and user.role != "admin":
        raise HTTPException(403, "无权访问该任务")
    return job


@router.get("/jobs/{job_id}")
def job_detail(job_id: int, db=Depends(get_db), user=Depends(current_user)):
    return serialize(job_access(db, user, job_id))


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: int, db=Depends(get_db), user=Depends(current_user)):
    job = job_access(db, user, job_id)
    if job.status != "failed":
        raise HTTPException(409, "仅失败任务可重试")
    job.status, job.error, job.attempts, job.started_at, job.finished_at = "pending", "", 0, None, None
    commit(db)
    return serialize(job)


@router.post("/ai/test")
async def test_ai(user=Depends(current_user)):
    require_admin(user)
    text = await ai.completion([{"role": "user", "content": "请用中文回答：连接正常。"}])
    return {"ok": True, "response": text}


@router.post("/ai/generate")
def generate(data: GenerateIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, data.project_id, write=data.path is not None)
    ai.check_config()
    # 固定目标 SHA，后续仓库更新不改变草稿来源。
    resolved = git.request("GET", git.repo_path(project) + "/git/commits/" + quote(data.ref, safe=""))
    payload = {**data.model_dump(exclude={"path", "content", "blob_sha"}), "ref": resolved["sha"]}
    if data.path is not None:
        validate_path(data.path)
        try:
            original = git.file(project, data.path, resolved["sha"])
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            original = {"sha": None, "text": ""}
        if original["sha"] != data.blob_sha:
            raise HTTPException(409, "仓库文件已修改，请更新代码后生成说明")
        if original["text"] == data.content:
            raise HTTPException(400, "当前代码没有改动")
        payload["pending"] = {"path": data.path, "content": data.content, "original": original["text"]}
    if data.base:
        base = git.request("GET", git.repo_path(project) + "/git/commits/" + quote(data.base, safe=""))
        payload["base"] = base["sha"]
    job = enqueue(db, "generate", user, payload)
    commit(db)
    return serialize(job)


@router.get("/ai/conversations")
def conversations(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project_access(db, user, project_id)
    return [serialize(x) for x in db.scalars(select(Conversation).where(Conversation.user_id == user.id,
                Conversation.project_id == project_id).order_by(Conversation.id.desc()))]


@router.post("/ai/chat")
async def chat(data: ChatIn, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, data.project_id)
    ai.check_config()
    file = await asyncio.to_thread(git.file, project, data.path, data.ref)
    if len(file["text"]) > 60_000:
        raise HTTPException(413, "文件超过陪读上下文上限，请拆分为较小文件")
    if data.conversation_id:
        conversation = db.get(Conversation, data.conversation_id)
        if not conversation or conversation.user_id != user.id or conversation.project_id != project.id:
            raise HTTPException(403, "不能访问该对话")
    else:
        conversation = Conversation(user_id=user.id, project_id=project.id, title=data.message[:80])
        db.add(conversation)
        db.flush()
    prior = conversation.messages[-12:]
    # 只限制模型上下文，不截断已持久化的对话历史。
    conversation.messages = conversation.messages + [{"role": "user", "content": data.message}]
    commit(db)
    conversation_id = conversation.id
    messages = [{"role": "user", "content": f"待分析源文件 {data.path}，版本 {data.ref}：\n" + file["text"]}] + prior + [{"role": "user", "content": data.message}]

    async def events():
        chunks = []
        try:
            async for delta in ai.stream_chat(messages):
                chunks.append(delta)
                yield "event: delta\ndata: " + json.dumps({"text": delta}, ensure_ascii=False) + "\n\n"
            if not chunks:
                raise HTTPException(502, "模型未返回有效内容")
            with SessionLocal() as session:
                item = session.get(Conversation, conversation_id)
                item.messages = item.messages + [{"role": "assistant", "content": "".join(chunks)}]
                session.commit()
            yield "event: done\ndata: " + json.dumps({"conversation_id": conversation_id}) + "\n\n"
        except HTTPException as exc:
            yield "event: error\ndata: " + json.dumps({"message": exc.detail}, ensure_ascii=False) + "\n\n"
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db=Depends(get_db), user=Depends(current_user)):
    course_list = courses(db, user)
    project_list = projects(db, user)
    assignment_list, visible_submissions = [], []
    for course in course_list:
        for item in db.scalars(select(Assignment).where(Assignment.course_id == course["id"])):
            rows = latest_submissions(db, item)
            total = db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.course_id == course["id"], Enrollment.role == "student"))
            if course["my_role"] not in ("teacher", "ta"):
                allowed = []
                for row in rows:
                    try:
                        submission_access(db, user, row.id)
                        allowed.append(row)
                    except HTTPException:
                        pass
                rows, total = allowed, 1
            submitted = len(rows)
            if item.team and course["my_role"] in ("teacher", "ta", "admin"):
                students = set(db.scalars(select(Enrollment.user_id).where(Enrollment.course_id == course["id"], Enrollment.role == "student")))
                covered = set()
                for row in rows:
                    covered.add(db.get(Project, row.project_id).owner_id)
                    covered.update(db.scalars(select(ProjectMember.user_id).where(ProjectMember.project_id == row.project_id)))
                submitted = len(covered & students)
            visible_submissions.extend(rows)
            assignment_list.append({**serialize(item), "course_name": course["name"], "my_role": course["my_role"],
                                    "submitted": submitted, "total": total, "submission_count": len(rows),
                                    "my_status": max(rows, key=lambda x: x.id).status if rows else "not_submitted",
                                    "pending": sum(x.status == "awaiting_review" for x in rows)})
    latest_reports = []
    for item in assignment_list:
        if item["my_role"] not in ("teacher", "ta"):
            continue
        report = db.scalar(select(IntegrityReport).where(IntegrityReport.assignment_id == item["id"]).order_by(IntegrityReport.id.desc()).limit(1))
        if report:
            latest_reports.append(report)
    errors = {}
    bins = {"未评分": 0, "低于60%": 0, "60–79%": 0, "80–99%": 0, "满分": 0}
    for row in visible_submissions:
        maximum = db.get(Assignment, row.assignment_id).max_score
        ratio = row.score / maximum if row.score is not None else None
        key = "未评分" if ratio is None else "低于60%" if ratio < .6 else "60–79%" if ratio < .8 else "80–99%" if ratio < 1 else "满分"
        bins[key] += 1
        for issue in (row.ai_report or {}).get("static", {}).get("issues", []):
            category = issue["category"]
            errors[category] = errors.get(category, 0) + 1
    return {"courses": course_list, "assignments": assignment_list, "projects": project_list,
            "stats": {"courses": len(course_list), "projects": len(project_list), "submissions": len(visible_submissions),
                      "pending": sum(x.status == "awaiting_review" for x in visible_submissions), "similar_pairs": sum(len(x.pairs) for x in latest_reports)},
            "grade_distribution": [{"name": k, "value": v} for k, v in bins.items()],
            "common_issues": [{"name": k, "value": v} for k, v in errors.items()]}


@router.get("/audit")
def audit_log(db=Depends(get_db), user=Depends(current_user)):
    require_admin(user)
    return [{**serialize(x), "actor_name": db.get(User, x.actor_id).name if x.actor_id else "系统"}
            for x in db.scalars(select(Audit).order_by(Audit.id.desc()).limit(200))]
