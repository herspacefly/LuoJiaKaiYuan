from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from urllib.parse import quote
from .db import get_db
from .models import Assignment, Project, ProjectMember, Workspace, Submission, Publication, User, Job, Enrollment
from .auth import current_user, course_role, project_access, submission_access, serialize, record
from .jobs import enqueue, latest_submissions
from .gitea import git, validate_repo
from .api import commit, project_public
from .schemas import ProjectIn
from .responses import WorkspaceView, JobOut, CourseProgressOut, ProjectView

router = APIRouter(prefix="/api/v1")


class SnapshotPublishIn(ProjectIn):
    category: str = Field(default="作业成果", pattern="^(竞赛|社团|校园工具|作业成果)$")


class ImportIn(BaseModel):
    project_id: int
    ref: str = Field(min_length=1, max_length=100)


def assignment_access(db, user, assignment_id):
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(404, "作业不存在")
    course_role(db, user, assignment.course_id)
    return assignment


def workspace_view(db, user, workspace):
    job = db.get(Job, workspace.job_id) if workspace.job_id else None
    return {**serialize(workspace), "project": project_public(db, user, db.get(Project, workspace.project_id)),
        "status": job.status if job else "completed", "error": job.error if job else "",
        "progress": (job.result or {}).get("progress", "等待处理") if job else "已就绪"}


@router.get("/courses/{course_id}/progress", response_model=list[CourseProgressOut])
def course_progress(course_id: int, db=Depends(get_db), user=Depends(current_user)):
    staff = course_role(db, user, course_id) in ("teacher", "ta")
    result = []
    for assignment in db.scalars(select(Assignment).where(Assignment.course_id == course_id).order_by(Assignment.id.desc())):
        rows = []
        for row in latest_submissions(db, assignment):
            try:
                submission_access(db, user, row.id)
                rows.append(row)
            except HTTPException:
                pass
        latest = max(rows, key=lambda x: x.id) if rows else None
        result.append({**serialize(assignment), "my_status": latest.status if latest else "not_submitted",
            "score": latest.score if latest and not staff else None, "feedback": latest.feedback if latest and not staff else "",
            "submissions": len(rows), "pending": sum(x.status == "awaiting_review" for x in rows)})
    return result


@router.get("/courses/{course_id}/templates", response_model=list[ProjectView])
def course_templates(course_id: int, db=Depends(get_db), user=Depends(current_user)):
    from .auth import course_staff
    course_staff(db, user, course_id)
    workspace_projects = select(Workspace.project_id)
    staff_users = select(User.id).where(User.role.in_(("teacher", "ta", "admin")))
    rows = db.scalars(select(Project).where(Project.course_id == course_id, Project.purpose == "coursework",
        Project.owner_id.in_(staff_users), Project.id.not_in(workspace_projects)))
    return [project_public(db, user, project) for project in rows]


def create_workspace(db, assignment, actor, *, source=None, sha=None):
    existing = db.scalar(select(Workspace).where(Workspace.assignment_id == assignment.id, Workspace.owner_id == actor.id))
    if existing:
        return existing
    # Separate each assignment and owner; reserve the name in SQLite before Git side effects.
    repo = f"coursework-a{assignment.id}-u{actor.id}"
    if db.scalar(select(Project).where(Project.gitea_owner == actor.username, Project.repo == repo)):
        raise HTTPException(409, "作业工作区仓库标识被占用，请联系管理员")
    project = Project(name=assignment.title + " · 私有工作区", repo=repo, gitea_owner=actor.username,
        owner_id=actor.id, course_id=assignment.course_id, purpose="coursework", published=False)
    db.add(project)
    db.flush()
    if not source and assignment.template_project_id:
        source, sha = db.get(Project, assignment.template_project_id), assignment.template_sha
    job = enqueue(db, "workspace_init", actor, {"project_id": project.id,
        "source_id": source.id if source else None, "sha": sha})
    workspace = Workspace(assignment_id=assignment.id, owner_id=actor.id, project_id=project.id,
        legacy_project_id=source.id if source else None, job_id=job.id)
    db.add(workspace)
    if source and assignment.team:
        for member in db.scalars(select(ProjectMember).where(ProjectMember.project_id == source.id)):
            course_role(db, db.get(User, member.user_id), assignment.course_id)
            db.add(ProjectMember(project_id=project.id, user_id=member.user_id, permission=member.permission))
    db.flush()
    return workspace


@router.get("/assignments/{assignment_id}/workspaces", response_model=list[WorkspaceView])
def workspaces(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    assignment = assignment_access(db, user, assignment_id)
    staff = course_role(db, user, assignment.course_id) in ("teacher", "ta")
    result = []
    for item in db.scalars(select(Workspace).where(Workspace.assignment_id == assignment_id)):
        if staff or item.owner_id == user.id or (assignment.team and db.scalar(select(ProjectMember).where(
                ProjectMember.project_id == item.project_id, ProjectMember.user_id == user.id))):
            result.append(workspace_view(db, user, item))
    return result


@router.post("/assignments/{assignment_id}/workspaces", status_code=201, response_model=WorkspaceView)
def initialize_workspace(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    assignment = assignment_access(db, user, assignment_id)
    if course_role(db, user, assignment.course_id) != "student":
        raise HTTPException(403, "学生在自己的作业中创建工作区，教师通过管理入口查看")
    if assignment.team:
        shared = db.scalar(select(Workspace).join(ProjectMember, Workspace.project_id == ProjectMember.project_id).where(
            Workspace.assignment_id == assignment_id, ProjectMember.user_id == user.id))
        if shared:
            return workspace_view(db, user, shared)
    workspace = create_workspace(db, assignment, user)
    commit(db)
    return workspace_view(db, user, workspace)


@router.get("/projects/{project_id}/location")
def project_location(project_id: int, db=Depends(get_db), user=Depends(current_user)):
    project = project_access(db, user, project_id)
    workspace = db.scalar(select(Workspace).where(Workspace.project_id == project_id))
    return {"purpose": project.purpose, "assignment_id": workspace.assignment_id if workspace else None,
        "course_id": project.course_id}


@router.get("/assignments/{assignment_id}/legacy-versions")
def legacy_versions(assignment_id: int, db=Depends(get_db), user=Depends(current_user)):
    assignment_access(db, user, assignment_id)
    result = []
    for row in db.scalars(select(Submission).where(Submission.assignment_id == assignment_id).order_by(Submission.id.desc())):
        try:
            submission_access(db, user, row.id)
        except HTTPException:
            continue
        result.append({"submission_id": row.id, "project_id": row.project_id, "sha": row.commit_sha})
    return result


@router.post("/workspaces/{workspace_id}/import", response_model=JobOut)
def import_version(workspace_id: int, data: ImportIn, db=Depends(get_db), user=Depends(current_user)):
    workspace = db.get(Workspace, workspace_id)
    if not workspace:
        raise HTTPException(404, "工作区不存在")
    project_access(db, user, workspace.project_id, owner=True)
    previous = db.get(Job, workspace.job_id)
    if previous and previous.status in ("pending", "running"):
        raise HTTPException(409, "工作区正在初始化，请稍后导入")
    source = project_access(db, user, data.project_id)
    if source.purpose != "coursework":
        raise HTTPException(400, "此入口用于导入有权限访问的课程历史版本")
    assignment = assignment_access(db, user, workspace.assignment_id)
    if source.course_id != assignment.course_id:
        raise HTTPException(403, "不能导入其他课程的私有版本")
    sha = git.request("GET", git.repo_path(source) + "/git/commits/" + quote(data.ref, safe=""))["sha"]
    job = enqueue(db, "workspace_import", user, {"project_id": workspace.project_id, "source_id": source.id, "sha": sha})
    commit(db)
    return serialize(job)


@router.post("/submissions/{submission_id}/publish", status_code=202, response_model=JobOut)
def publish_submission(submission_id: int, data: SnapshotPublishIn, db=Depends(get_db), user=Depends(current_user)):
    submission = submission_access(db, user, submission_id)
    assignment = db.get(Assignment, submission.assignment_id)
    source = db.get(Project, submission.project_id)
    if (assignment.team and source.owner_id != user.id) or (not assignment.team and submission.author_id != user.id):
        raise HTTPException(403, "个人作业由本人发布，小组作业由负责人发布")
    if data.course_id is not None:
        raise HTTPException(400, "发布后是独立开源项目，不关联课程")
    validate_repo(data.repo)
    if db.scalar(select(Project).where(Project.gitea_owner == user.username, Project.repo == data.repo)):
        raise HTTPException(409, "仓库标识已存在；失败的发布请重试原任务")
    project = Project(name=data.name, repo=data.repo, summary=data.summary, tags=data.tags, category=data.category,
        owner_id=user.id, gitea_owner=user.username, purpose="open", published=False)
    db.add(project)
    db.flush()
    job = enqueue(db, "publish_snapshot", user, {"project_id": project.id, "submission_id": submission.id,
        "source_id": source.id, "sha": submission.commit_sha})
    db.add(Publication(submission_id=submission.id, project_id=project.id, job_id=job.id))
    record(db, user, "submission.publish_requested", submission.id, {"project_id": project.id, "sha": submission.commit_sha})
    commit(db)
    return serialize(job)


def migrate_workspaces():
    """Idempotent data migration; never updates any old submission or review."""
    from .db import SessionLocal
    with SessionLocal() as db:
        count = 0
        for assignment in db.scalars(select(Assignment)):
            for submission in latest_submissions(db, assignment):
                source = db.get(Project, submission.project_id)
                actor = db.get(User, source.owner_id if assignment.team else submission.author_id)
                if db.scalar(select(Workspace).where(Workspace.assignment_id == assignment.id, Workspace.owner_id == actor.id)):
                    continue
                create_workspace(db, assignment, actor, source=source, sha=submission.commit_sha)
                count += 1
        commit(db)
        for project in db.scalars(select(Project)):
            try:
                publication = db.scalar(select(Publication).where(Publication.project_id == project.id))
                workspace = db.scalar(select(Workspace).where(Workspace.project_id == project.id))
                task_id = publication.job_id if publication else workspace.job_id if workspace else None
                task = db.get(Job, task_id) if task_id else None
                if task and task.status != "completed":
                    continue
                git.request("PATCH", git.repo_path(project), json={"private": not (project.purpose == "open" and project.published), "description": project.summary})
            except HTTPException as exc:
                # New workspace repositories are created by their durable initialization jobs.
                if exc.status_code != 404:
                    raise
    print(f"已登记 {count} 个独立作业工作区，启动后将恢复各作业最新提交的文件树；原记录保持不变。")
